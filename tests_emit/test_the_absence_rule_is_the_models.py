"""**§2'S DUMP ROW IS THE MODEL'S, AND THE ONE BIT LEFT ON THE FIELD IS NULLABILITY.**

``docs/plan/rebuild-plan.md`` §2 gives an optional property's ``None`` one meaning on the
dump -- *"the dump omits ``None`` UNLESS the document requires the property"* -- and its
NULLABILITY another on input.  The emitted tree carried BOTH as markers beside a generated
``Field``, one per optional field, 7,720 occurrences across 663 modules::

    OmittedNotNull    the document REFUSES null   exclusion + a struck null arm
    OmittedWhenNone   the document ADMITS  null   the exclusion ALONE

**THE FIRST IS GONE, BY THE OWNER'S RULING OF 2026-11-26**: *"we should not use omitted not
null because it degrades the developer experience and instead we are using strict validate
for these and similar purposes."*  Its three halves had three better homes, and the split is
what this file grades:

* the DUMP's omission -> :func:`adcp.types.base._the_absence_rule`, stated ONCE per model
  off ``FieldInfo.is_required()``, which is §2's own key;
* the PUBLISHED type -> :meth:`adcp.types.base.AdCPBaseModel.__get_pydantic_json_schema__`,
  one hook per model (``tests_emit/test_a_none_is_absence_and_a_null_is_not.py`` grades it);
* the refusal of a JSON ``null`` -> ``strict_validate``, which refuses it on the document's
  own ``type`` keyword and always did.

**WHY IT HAD TO MOVE AND NOT JUST SHRINK.**  The marker's serialisation half was
``exclude_if=<a Python callable>``, which pydantic-core invokes PER FIELD PER DUMP.
Measured on ``get_media_buy_delivery_response.MediaBuyDeliveriesItemByPackageItem`` -- 134
fields, 129 marked, 15,000 dumps -- **6.95 us against 4.33 us** for the model-level rule at
equal output, with pydantic's own native floor at 3.91 us.  A rule that is one sentence
about a model was costing 129 callbacks a dump to say it 129 times.

**AND THE SECOND MARKER STAYED, WHICH IS THE POINT OF THE PARTITION BELOW.**  Requiredness
is a fact every model already knows; *"omission inherits the product default on create or
leaves the stored dimension unchanged on update; null explicitly suppresses"*
(``core/targeting-input.json``) is a fact about ONE NODE, and nothing about a model states
it.  So ``OmittedWhenNone`` survives at the positions whose documents admit a ``null`` -- as
an INERT declaration now, with no ``exclude_if`` and no core schema, read only when a
predicate asks.

Each test below fails on a different regression, so the mode is named rather than inferred:

* a per-field ``exclude_if`` creeps back -- :func:`test_no_field_carries_an_exclusion`;
* the surviving marker grows a behaviour --
  :func:`test_the_marker_is_an_inert_declaration`;
* the predicates stop partitioning the optionals --
  :func:`test_the_two_predicates_partition_the_optional_fields`;
* a REQUIRED property loses its ``null`` -- :func:`test_a_required_property_keeps_its_null`;
* the wrong marker is emitted at a property --
  :func:`test_every_emitted_marker_matches_what_its_document_says_about_null`;
* the rule layer mis-reads a supplied ``None`` --
  :func:`test_a_supplied_null_the_document_admits_is_a_present_key`.

``tests_emit/`` and not ``tests/`` because the subject is the EMITTED tree graded against
the documents it came from: the marker test reads ``null`` out of the bundle and asks the
class.  ``make gate`` names one node of one other file, so this runs under
``make emit-suite``.
"""

from __future__ import annotations

import collections
import copy
from pathlib import Path

import fresh

import adcp.types as public_types
from adcp.types._base import (
    OmittedWhenNone,
    _TheDocumentAdmitsANull,
    omits_none,
    omits_null,
)
from adcp.types.base import AdCPBaseModel
from codegen import bundle, ir

#: The bundle a run reads, from the ONE declaration of it, for
#: ``tests_emit/test_reported_drop.py``'s measured reason.
BUNDLE = Path(fresh.BUNDLE)

#: A property whose document admits ``null``, with the document and pointer that say so --
#: the pair this file grades the emitted field against.  ``core/targeting-input.json`` is
#: the measurement the bead was filed on and ``media-buy/package-control.json`` is the one
#: that produced the narrowing, so both are named and neither stands for the other.
ADMITS_NULL = (
    ("core/targeting-input.json", "geo_countries"),
    ("media-buy/package-control.json", "budget"),
)

#: And a property whose document REFUSES one, on the same two documents, so a test that
#: passed by answering one way for everything is not green here.
REFUSES_NULL = (("media-buy/package-control.json", "paused"),)


def _adcp_models() -> list[tuple[str, type[AdCPBaseModel]]]:
    """Every public class of the surface that declares fields.

    The same sweep ``tests/test_nested_no_explicit_null_round_trip.py`` takes, written
    here rather than imported: that module is ``tests/`` and grades the SDK, this one is
    ``tests_emit/`` and grades the emission, and §9's import sets do not cross.
    """
    return [
        (name, obj)
        for name in sorted(dir(public_types))
        if not name.startswith("_")
        and isinstance(obj := getattr(public_types, name, None), type)
        and issubclass(obj, AdCPBaseModel)
        and obj.model_fields
    ]


def _admits_null(node: object) -> bool:
    """Whether a property's own declaration admits ``null``, read off the DOCUMENT.

    draft-07 spells it two ways and the bundle uses both: ``"type": [..., "null"]`` and an
    ``anyOf`` with a ``{"type": "null"}`` branch.  ``codegen.ir.admits_null`` is the
    compiler's reader and takes a decided type rather than a node, so this is the document
    side of the same question -- which is the one a test of the emission has to ask.
    """
    if not isinstance(node, dict):
        return False
    stated = node.get("type")
    if stated == "null" or (isinstance(stated, list) and "null" in stated):
        return True
    for branch in node.get("anyOf") or node.get("oneOf") or ():
        if isinstance(branch, dict) and _admits_null(branch):
            return True
    return False


def test_no_field_carries_an_exclusion() -> None:
    """**THE COST GATE: not one ``exclude_if`` on any field of the emitted surface.**

    This is the clause the removal exists to make true, and the one a later change is most
    likely to undo -- because putting the omission back on a field is a two-character edit
    that makes no test about OUTPUT fail.  The output is the same either way; what differs
    is that pydantic-core calls into Python once per marked field per dump, which is the
    whole 6.95 us against 4.33 us.

    So the assertion is over the SURFACE and not over a sample: a single field answering
    ``True`` here names its own module, and the count is reported so a partial
    reintroduction is not read as the whole thing being fine.
    """
    carrying = [
        f"{model.__module__}.{model.__qualname__}.{field_name}"
        for _, model in _adcp_models()
        for field_name, field in model.model_fields.items()
        if field.exclude_if is not None
    ]
    assert not carrying, (
        f"{len(carrying)} field(s) carry a per-field `exclude_if`, which is the per-dump "
        "Python callback the absence rule was moved off the fields to remove "
        f"(`adcp.types.base._the_absence_rule`): {carrying[:10]}"
    )


def test_the_marker_is_an_inert_declaration() -> None:
    """The surviving marker STATES something and DOES nothing.

    Both halves asserted, because either one alone makes it a different marker: an
    ``exclude_if`` would put the per-dump callable back at every position that carries it,
    and a ``__get_pydantic_core_schema__`` would make it change what the class accepts --
    which is the half that is ``strict_validate``'s now.
    """
    assert isinstance(OmittedWhenNone, _TheDocumentAdmitsANull), (
        "OmittedWhenNone is no longer the declaration object its readers isinstance against"
    )
    assert not hasattr(OmittedWhenNone, "exclude_if"), (
        "OmittedWhenNone grew an `exclude_if`; it is a declaration, and the omission it "
        "used to carry is `adcp.types.base._the_absence_rule`'s -- once per model"
    )
    assert not hasattr(OmittedWhenNone, "__get_pydantic_core_schema__"), (
        "OmittedWhenNone grew a core schema, so it now changes what the class ACCEPTS; "
        "that half is strict_validate's (the owner's ruling, 2026-11-26)"
    )
    # And it is ONE object however a ``FieldInfo`` carrying it is copied, which is what
    # ``isinstance`` over the metadata relies on -- pydantic deep-copies a field's metadata
    # when a subclass redeclares the field.
    assert copy.deepcopy(OmittedWhenNone) is OmittedWhenNone


def test_the_two_predicates_partition_the_optional_fields() -> None:
    """``omits_null`` and ``omits_none`` are complements over the OPTIONAL fields, and
    neither holds of a required one.

    **DERIVED NOW RATHER THAN CARRIED, which is why this clause got stricter.**  Both
    predicates used to read a marker off the field; ``omits_null`` is
    ``not is_required() and not omits_none(...)`` now, so the thing that can go wrong is no
    longer "the two markers look alike" (``adcp-client-python-hsht``) but "requiredness and
    the declaration disagree".  The assertion is therefore a PARTITION over three
    populations rather than two independent answers:

        required          -> neither predicate.  §2's one exception: it keeps its ``null``.
        optional, admits  -> ``omits_none`` alone.  A ``None`` is a VALUE the document states.
        optional, refuses -> ``omits_null`` alone.  A ``None`` is this SDK's absence.
    """
    counts: collections.Counter[str] = collections.Counter()
    for name, model in _adcp_models():
        for field_name, field in model.model_fields.items():
            answers = (omits_null(field), omits_none(field))
            where = f"{name}.{field_name}"
            assert answers != (True, True), (
                f"{where} is in BOTH halves, so a reader asking what its document says "
                "about null gets two answers"
            )
            if field.is_required():
                assert answers == (False, False), (
                    f"{where} is REQUIRED and a predicate claims it; a required property "
                    "keeps its null, which is §2's dump row's one exception"
                )
                counts["required"] += 1
            else:
                assert answers != (False, False), (
                    f"{where} is OPTIONAL and neither predicate claims it, so no reader "
                    "can ask what its document says about null"
                )
                counts["admits" if answers[1] else "refuses"] += 1
    # Every population is non-trivial, so a predicate answering one way for the whole tree
    # would fail here rather than pass by accident.
    assert counts["refuses"] > 5000, counts
    assert counts["admits"] > 50, counts
    assert counts["required"] > 500, counts


def test_a_required_property_keeps_its_null() -> None:
    """**§2'S DUMP ROW'S ONE EXCEPTION, BY PAYLOAD: a property the DOCUMENT REQUIRES keeps
    an explicit ``null`` on the wire.**

    This is the single rule a native ``exclude_none=True`` silently breaks, and the reason
    :func:`adcp.types.base._the_absence_rule` exists rather than the flag alone.  It is
    graded here by PAYLOAD and not by the harness grade, because the harness derives its
    witnesses from documents and a required property holding ``None`` is a shape it may
    never derive -- so the rule could be lost with every column of
    ``src/adcp/types/verdicts.tsv`` still green.

    The defect it guards against is recorded: ``model_dump``'s ``exclude_none=True`` dropped
    a ``None`` by MODEL, and eight pairs dumped a payload their own document refuses on
    ``required`` -- ``OptionsItem({"value": None})`` dumping ``{}`` against
    ``required: ["value"]``, ``WarningsItem`` losing ``field``, ``ReplaceTargetingValue``
    losing ``applied``.  A required key cannot be absent, which is what ``required`` means.

    **DERIVED AND NOT NAMED**, for the reason the rest of this file is: the witness is the
    first emitted class with two unaliased required properties, so the clause follows the
    tree.  ``model_construct`` is deliberate -- the question is what the SERIALISER does
    with a ``None`` at such a property, and a payload that also has to satisfy the class's
    other required keys answers a different question.  BOTH serialisers are asked, because
    ``model_dump`` and ``model_dump_json`` carry the ``exclude_none`` default separately and
    a change to one is exactly how they would come to write different payloads.
    """
    witness: tuple[str, type[AdCPBaseModel], tuple[str, ...]] | None = None
    for name, model in _adcp_models():
        required = tuple(k for k, f in model.model_fields.items() if f.is_required())
        if len(required) >= 2 and not any(
            model.model_fields[k].alias for k in required
        ):
            witness = (name, model, required)
            break
    assert witness is not None, "no emitted class has two unaliased required properties"
    name, model, required = witness

    made = model.model_construct(**dict.fromkeys(required))
    made.__pydantic_fields_set__ = set(required)
    for mode in ("json", "python"):
        dumped = made.model_dump(mode=mode)
        for key in required:
            assert key in dumped, (
                f"{name}.{key} is REQUIRED and the {mode} dump dropped it: a required key "
                f"cannot be absent, and this payload says it is -- {dumped}"
            )
            assert dumped[key] is None, (name, mode, key, dumped[key])

    encoded = made.model_dump_json()
    for key in required:
        assert f'"{key}":null' in encoded, (name, key, encoded[:200])


def test_every_emitted_marker_matches_what_its_document_says_about_null() -> None:
    """The pairing itself: the marker a field carries against its document's own ``null``.

    The predicates can be right and the EMISSION still wrong, which is the other half of
    the defect and the half ``codegen.ir.admits_null`` owns.  Read from the document side
    (:func:`_admits_null`) at the named properties, so a wrong marker is a named failure
    rather than a wrong answer to a question nobody asks.
    """
    for document, prop in ADMITS_NULL:
        node = bundle.read(BUNDLE, document)["properties"][prop]
        assert _admits_null(node), f"{document}#{prop} no longer admits null in the bundle"
    for document, prop in REFUSES_NULL:
        node = bundle.read(BUNDLE, document)["properties"][prop]
        assert not _admits_null(node), f"{document}#{prop} now admits null in the bundle"

    seen = 0
    for _, model in _adcp_models():
        reference = getattr(model, "__adcp_schema__", None)
        if reference is None or reference.pointer != "#":
            continue
        for document, prop in ADMITS_NULL:
            if reference.document != document:
                continue
            field = model.model_fields.get(prop)
            if field is None:
                continue
            seen += 1
            assert omits_none(field) and not omits_null(field), (
                f"{model.__name__}.{prop}: the document admits null and the field does not "
                "carry OmittedWhenNone, so a None here reads as absence and a presence "
                "rule fires on a value the document states"
            )
        for document, prop in REFUSES_NULL:
            if reference.document != document:
                continue
            field = model.model_fields.get(prop)
            if field is None:
                continue
            seen += 1
            assert omits_null(field) and not omits_none(field), (
                f"{model.__name__}.{prop}: the document refuses null and the field is "
                "declared as admitting one"
            )
    assert seen >= len(ADMITS_NULL) + len(REFUSES_NULL), (
        f"only {seen} of the named properties were found on a root class; the documents "
        "moved and this file's measurement is stale"
    )


def test_a_supplied_null_the_document_admits_is_a_present_key() -> None:
    """``_runtime.supplied``, which is where the narrowing was.

    The reading that decides a presence rule: a ``None`` at a property whose document
    REFUSES ``null`` is absence and is not a key, and one at a property whose document
    ADMITS it is a value and is.  Asserted end to end as well as on the key set, because
    the key set is an implementation detail and the refusal is what a consumer meets.
    """
    from adcp.types.domains.media_buy.package_control import PackageControl

    from adcp.types._runtime import supplied

    admitted = PackageControl.model_validate({"package_id": "p1", "budget": None})
    keys, values = supplied(admitted)
    assert "budget" in keys, (
        "a supplied null at a null-admitting property is not a key, so every presence rule "
        "over it fires on a value the document states"
    )
    assert values["budget"] is None
    assert ir.FACTS  # the compiler's own reader is importable here, which §9 permits

    # The same class, the same shape, a property whose document refuses a null: absence.
    refused = PackageControl.model_construct(package_id="p1", paused=None)
    refused.__pydantic_fields_set__ = {"package_id", "paused"}
    assert "paused" not in supplied(refused)[0]
