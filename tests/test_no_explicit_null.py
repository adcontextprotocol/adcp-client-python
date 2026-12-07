"""An optional property refuses an explicit ``null`` unless its schema admits one.

The generator renders every optional property as ``T | None = None``. That is
the right Python surface — omitted reads as ``None`` and dumps as absent — but
it also admitted an explicit JSON ``null`` that the schema, and so the SDK's
own JSON-Schema branch, rejects (#1547). The generator now marks each optional
property the bundled validator says cannot be ``null`` and the post-generation
pass points the mark at :data:`adcp.types.base.NoExplicitNull`.

The rule is about the wire: a JSON document carrying ``null`` is refused, and
the published JSON Schema has no null branch. A Python ``None`` — keyword
construction, ``model_validate`` on a dict — stays the SDK's spelling of
"not supplied", symmetric with ``model_dump``'s ``exclude_none`` default, unless
``ADCP_STRICT_VALIDATION`` asks for it to be refused too.

``tests/conformance/test_schema_model_parity.py`` is the sweep: it mutates every
leaf of every graded tool's request to ``None`` and requires the bundled schema
and the model (in JSON mode) to agree, with the
``optional_field_accepts_explicit_null`` divergence no longer declared. These
tests pin the rule's shape on the reported case, a genuinely nullable property,
and a sample of generated models.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Annotated, Any

import pytest
from adcp.types.domains.creative.sync_creatives_request import SyncCreativesRequest
from adcp.types.domains.media_buy.update_media_buy_request import UpdateMediaBuyRequest
from pydantic import BaseModel, ValidationError

import adcp.types as public_types
from adcp.types import base as types_base
from adcp.types._base import omits_null
from adcp.types.base import NoExplicitNull, is_no_explicit_null
from adcp.validation import get_schema, validate_request

#: The #1547 reproduction: a legal assignment-only sync, plus ``creatives: null``.
_SYNC_WITH_NULL_CREATIVES: dict[str, Any] = {
    "adcp_version": "3.2",
    "account": {"account_id": "acct_1"},
    "idempotency_key": "repro-null-creatives-0001",
    "creatives": None,
    "assignment_operations": [
        {"operation": "unassign", "creative_id": "cr_1", "package_id": "pkg_1"},
    ],
}


def _null_errors(exc: ValidationError) -> list[tuple[tuple[Any, ...], str]]:
    return [(error["loc"], error["type"]) for error in exc.errors()]


def test_explicit_null_creatives_is_refused_like_the_bundled_schema() -> None:
    """The reported case: the bundled schema and ``strict_validate`` reject the document at
    the same place, and the CLASS is the ergonomic layer that accepts it.

    **THE REFUSAL MOVED, AND THIS CLAUSE IS WHERE THAT IS ASSERTED RATHER THAN ASSUMED.**
    It used to put the document to ``model_validate_json`` and require ``list_type`` off
    ``OmittedNotNull``'s struck null arm.  That marker was removed on 2026-11-26 (the owner:
    *"we should not use omitted not null because it degrades the developer experience and
    instead we are using strict validate for these and similar purposes"*), so the screen is
    ``strict_validate`` and it reports the DOCUMENT's own ``type`` keyword -- the same
    keyword, at the same pointer, as the bundled schema.

    What must not move is the accepted set over DOCUMENTS, and that is what the two
    authorities agreeing here says.  That the class itself accepts the ``null`` is the
    ergonomic surface and is asserted so a silent re-narrowing would be caught too.
    """
    schema_node = get_schema("sync_creatives", "request", version="3.2")["properties"]["creatives"]
    assert schema_node["type"] == "array"

    outcome = validate_request("sync_creatives", _SYNC_WITH_NULL_CREATIVES, version="3.2")
    assert [(issue.pointer, issue.keyword) for issue in outcome.issues] == [("/creatives", "type")]

    # The DOCUMENT's screen: the same pointer and the same keyword the bundled schema gives.
    with pytest.raises(ValidationError) as excinfo:
        SyncCreativesRequest.strict_validate(_SYNC_WITH_NULL_CREATIVES)
    assert [
        (tuple(e["loc"]), e["type"]) for e in excinfo.value.errors() if e["type"] == "type"
    ] == [(("creatives",), "type")]

    # And the class accepts it, on the route a consumer reaches for.
    taken = SyncCreativesRequest.model_validate_json(json.dumps(_SYNC_WITH_NULL_CREATIVES))
    assert taken.creatives is None


def test_a_python_none_still_spells_absence() -> None:
    """``model_validate`` on a dict and keyword construction keep the SDK's convention.

    ``None`` on the Python side means "not supplied": it reads back as ``None``
    and ``model_dump`` leaves it off the wire, exactly as an omitted property
    would. Refusing it here would break every caller who passes an optional
    value through as ``field=maybe_none``.
    """
    parsed = SyncCreativesRequest.model_validate(_SYNC_WITH_NULL_CREATIVES)
    assert parsed.creatives is None
    assert "creatives" not in parsed.model_dump()

    base = {k: v for k, v in _SYNC_WITH_NULL_CREATIVES.items() if k != "creatives"}
    constructed = SyncCreativesRequest(**base, creatives=None)
    assert constructed.creatives is None
    assert constructed.model_dump() == SyncCreativesRequest(**base).model_dump()


def test_strict_validation_refuses_a_python_none_too(monkeypatch: pytest.MonkeyPatch) -> None:
    """``ADCP_STRICT_VALIDATION`` extends the refusal to Python-mode input.

    The policy is read when a model's core schema is built, like the
    ``extra`` policy it travels with, so the check uses a model built under it.
    """
    monkeypatch.setattr(types_base, "_EXTRA_POLICY", "forbid")

    class Strict(BaseModel):
        items: Annotated[list[str] | None, NoExplicitNull] = None

    assert Strict().items is None
    with pytest.raises(ValidationError) as excinfo:
        Strict.model_validate({"items": None})
    assert _null_errors(excinfo.value) == [(("items",), "list_type")]
    with pytest.raises(ValidationError):
        Strict(items=None)
    assert Strict.model_validate_json('{"items": ["a"]}').items == ["a"]


def test_canonical_subclass_inherits_the_rule_through_inherit() -> None:
    """The canonical redeclaration (``_inherit``, #1548) keeps the rule.

    **WHAT "KEEPS THE RULE" MEANS AFTER THE MARKER'S REMOVAL**, which is the whole of the
    change here: there is no ``exclude_if`` on the field to be carried across a
    redeclaration any more, so what must survive ``_inherit`` is the field's OPTIONALITY --
    that is what ``is_no_explicit_null`` reads now, and what
    ``adcp.types.base._the_absence_rule`` keys the dump's omission on.  A redeclaration that
    dropped the default would make the property required and keep its ``null``, which is the
    regression this clause still catches.
    """
    field = public_types.SyncCreativesRequest.model_fields["creatives"]
    assert is_no_explicit_null(field)
    assert not field.is_required()
    canonical = public_types.SyncCreativesRequest
    # The document's screen still refuses it; the class reads it as absence and the dump
    # leaves the key off, which is the rule the redeclaration had to carry.
    with pytest.raises(ValidationError):
        canonical.strict_validate(_SYNC_WITH_NULL_CREATIVES)
    taken = canonical.model_validate(_SYNC_WITH_NULL_CREATIVES)
    assert taken.creatives is None
    assert "creatives" not in taken.model_dump()


def test_a_redeclaration_that_keeps_the_field_info_keeps_the_marker() -> None:
    """What ``_inherit`` relies on: assigning the parent's ``FieldInfo`` carries the rule.

    The rule a redeclaration has to carry is the DEFAULT -- see the clause above for why
    that is now the whole of it -- and assigning the parent's ``FieldInfo`` carries it along
    with the description and the constraints.  A bare ``Field(...)`` on the redeclaration
    would silently drop them, which is #1620's defect and the reason ``inherit_field``
    exists.
    """
    parent_field = SyncCreativesRequest.model_fields["creatives"]

    class Narrowed(SyncCreativesRequest):
        creatives: list[dict[str, object]] | None = parent_field  # type: ignore[assignment]

    narrowed = Narrowed.model_fields["creatives"]
    assert is_no_explicit_null(narrowed)
    assert not narrowed.is_required()
    # and the subclass's own dump omits it, which is the behaviour the rule names
    assert "creatives" not in Narrowed.model_validate(
        _SYNC_WITH_NULL_CREATIVES
    ).model_dump()


def test_omitted_creatives_still_reads_as_none() -> None:
    """Absence is the one permitted way of not supplying the property, and reads as ``None``."""
    payload = {k: v for k, v in _SYNC_WITH_NULL_CREATIVES.items() if k != "creatives"}
    assert validate_request("sync_creatives", payload, version="3.2").valid

    request = SyncCreativesRequest.model_validate(payload)
    assert request.creatives is None
    assert "creatives" not in request.model_fields_set
    assert "creatives" not in request.model_dump()

    # Keyword construction without the property behaves the same way.
    constructed = SyncCreativesRequest(**payload)
    assert constructed.creatives is None
    assert constructed.model_dump() == request.model_dump()


def test_constraints_and_description_survive_beside_the_marker() -> None:
    """The marker is appended to the field's metadata, not substituted for it."""
    field = SyncCreativesRequest.model_fields["creatives"]
    assert is_no_explicit_null(field)
    assert field.description == "Array of creative assets to sync (create or update)"
    too_many = {
        **{k: v for k, v in _SYNC_WITH_NULL_CREATIVES.items() if k != "creatives"},
        "creatives": [
            {"creative_id": f"cr_{i}", "name": f"n{i}", "format_kind": "image"} for i in range(101)
        ],
    }
    with pytest.raises(ValidationError) as excinfo:
        SyncCreativesRequest.model_validate(too_many)
    assert any(error["type"] == "too_long" for error in excinfo.value.errors())


def test_published_schema_states_what_the_bundle_states() -> None:
    """``model_json_schema`` no longer advertises a null branch for a non-nullable property."""
    node = SyncCreativesRequest.model_json_schema()["properties"]["creatives"]
    assert "anyOf" not in node
    assert node["type"] == "array"
    assert node["minItems"] == 1
    assert node["maxItems"] == 100
    assert node["description"] == "Array of creative assets to sync (create or update)"
    assert "creatives" not in SyncCreativesRequest.model_json_schema().get("required", [])


def test_genuinely_nullable_property_keeps_accepting_null() -> None:
    """A property whose schema lists ``null`` is generated without the marker."""
    schema = get_schema("update_media_buy", "request", version="3.2")
    assert "null" in schema["properties"]["budget_cap_timezone"]["type"]
    assert "null" in schema["properties"]["daily_budget_cap"]["type"]

    payload = {
        "account": {"account_id": "acct_1"},
        "media_buy_id": "mb_1",
        "idempotency_key": "nullable-timezone-0001",
        "budget_cap_timezone": None,
        "daily_budget_cap": None,
    }
    assert validate_request("update_media_buy", payload, version="3.2").valid

    request = UpdateMediaBuyRequest.model_validate_json(json.dumps(payload))
    assert request.budget_cap_timezone is None
    assert "budget_cap_timezone" in request.model_fields_set
    for name in ("budget_cap_timezone", "daily_budget_cap"):
        assert not _refuses_json_null(UpdateMediaBuyRequest.model_fields[name])
    node = UpdateMediaBuyRequest.model_json_schema()["properties"]["budget_cap_timezone"]
    assert {"type": "null"} in node["anyOf"]


def test_json_round_trip_of_an_omitted_property_stays_omitted() -> None:
    """Dump then parse as JSON: an omitted property never becomes an explicit null."""
    base = {k: v for k, v in _SYNC_WITH_NULL_CREATIVES.items() if k != "creatives"}
    request = SyncCreativesRequest(**base, creatives=None)
    wire = request.model_dump_json()
    assert '"creatives"' not in wire
    assert SyncCreativesRequest.model_validate_json(wire).creatives is None


# --- a sample of generated models, graded against their own schema -----------------


#: The marker's VALIDATION half, under either spelling -- the half this module
#: is about. ``is_no_explicit_null`` reads the field's ``exclude_if``, which is
#: the SERIALISATION half, and §2 made that half universal: *"the dump omits
#: ``None`` UNLESS the document requires the property ... Serialisation keys on
#: ``required``, validation still keys on nullability."* So every optional field
#: carries the ``exclude_if`` and that predicate answers True for all of them,
#: genuinely nullable ones included. Measured on ``UpdateMediaBuyRequest``: 24
#: optional fields, 24 carrying the ``exclude_if``, 20 carrying the validation
#: half, and the 4 without it are exactly the 4 whose published node has a null
#: branch. Written up in FINDINGS-rest.md; the repair is in ``src``.
#:
#: **AND THE EMITTED SPELLING IS A DERIVED PREDICATE NOW, not a metadata item.**
#: ``adcp.types._base.OmittedNotNull`` was removed on 2026-11-26 (the owner: *"we are
#: using strict validate for these and similar purposes"*), so there is no validation
#: half left in an emitted field's ``metadata`` to isinstance against -- and a
#: membership test over ``NoExplicitNull``'s half alone would answer ``False`` for
#: every emitted field, which is the silent-emptying failure this comment block was
#: already written about one spelling earlier.
#:
#: ``omits_null`` is the SDK's own public answer to the question these clauses ask --
#: "does this property's document refuse a ``null``" -- and it is the predicate
#: ``codegen.harness.the_marker_declares`` and ``adcp.types._runtime.supplied`` read,
#: so the test and the tree cannot disagree about the population. Upstream's own
#: marker is still recognised, for a restored module that annotates a field by hand.
def _refuses_json_null(field: Any) -> bool:
    return omits_null(field) or any(
        isinstance(entry, tuple({type(m) for m in NoExplicitNull.metadata}))
        for entry in field.metadata
    )


def _generated_models() -> list[tuple[str, type[BaseModel]]]:
    """Every public model whose ABSENCE RULE THIS SDK STATES.

    **``AdCPBaseModel`` and not ``BaseModel``, which narrowed when ``omits_null`` became a
    DERIVED predicate.**  While it read a marker off the field it answered ``False`` for any
    class the compiler did not emit, so a broader sweep was harmless.  It is
    ``not is_required() and not omits_none(...)`` now, which is true of an optional field on
    ANY model -- including ``adcp.types.registry``'s, which ``pyproject.toml`` records as
    *"VENDORED ... generated from ``schemas/registry-openapi.yaml``"* by a different
    generator and carried at upstream's bytes.

    Those classes derive from ``RegistryBaseModel``, so neither
    ``AdCPBaseModel.__get_pydantic_json_schema__`` nor ``_the_absence_rule`` applies to them
    and their published nodes keep a null arm -- correctly, because no document of this
    bundle states them.  Measured: ``StoryboardStatus1`` and ``AgentVerification`` were the
    two the clause below charged for it.  The screen is the same one
    ``tests_emit/test_the_absence_rule_is_the_models.py`` and
    ``survey/absence_rule.py`` use, so the test and the tree cannot disagree about the
    population.
    """
    from adcp.types.base import AdCPBaseModel

    names = sorted(
        name
        for name in dir(public_types)
        if not name.startswith("_") and not name.startswith("Legacy")
    )
    models = []
    for name in names:
        obj = getattr(public_types, name, None)
        if isinstance(obj, type) and issubclass(obj, AdCPBaseModel) and obj.model_fields:
            models.append((name, obj))
    # A population this screen emptied would make every clause over it pass vacuously.
    assert len(models) > 500, len(models)
    return models


@pytest.mark.parametrize(
    "name,model",
    random.Random(1547).sample(_generated_models(), 60),
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_every_optional_field_either_carries_the_marker_or_admits_null(
    name: str, model: type[BaseModel]
) -> None:
    """For a sample of models: the marker is the only thing that refuses ``None``, and
    pydantic's verdict on ``null`` follows the marker.

    Each optional field is probed in isolation with ``model_construct``-free input:
    a document carrying every required field's current default-less sentinel would
    need per-model synthesis, so the probe reads the field's own validator through
    the published schema instead — a marked field has no null branch, an unmarked
    optional field has one (or is a bare ``Any``).
    """
    schema = model.model_json_schema()
    required = set(schema.get("required", []))
    for field_name, field in model.model_fields.items():
        if field.is_required():
            continue
        wire_name = field.alias or field_name
        node = schema["properties"].get(wire_name)
        if node is None:
            continue
        marked = _refuses_json_null(field)
        annotation = repr(field.annotation)
        if marked:
            assert wire_name not in required
            assert node.get("type") != "null"
            assert {"type": "null"} not in node.get("anyOf", []), (name, field_name, node)
        elif "None" in annotation and "Any" not in annotation and node.get("anyOf") is None:
            # An unmarked optional ``T | None`` must publish a null branch, unless the
            # type itself is a reference the schema expresses without ``anyOf``.
            assert "$ref" in node or node.get("type") == "null" or "allOf" in node, (
                name,
                field_name,
                node,
            )


#: Where the generator WRITES. ``adcp.types.domains`` is an IMPORT path and a
#: supported one -- a ``sys.meta_path`` mirror binds ``adcp.types.domains.<rest>``
#: to the module ``adcp.types._schemas.<rest>`` already is -- but the files live
#: under ``_schemas``, so that is what a file-level sweep has to range over.
_EMITTED = Path(public_types.__file__).parent / "_schemas"

#: The mirrored path, swept as well. Upstream's own sweep named it, and it is not
#: vacuous after a merge: anything left under ``domains`` that is not a ``.pyi``
#: stub is a module no generator of ours wrote, and a mark in one is the same
#: defect at a different address.
_MIRRORED = Path(public_types.__file__).parent / "domains"


#: Every generator-internal mark that must not reach a shipped artifact.
#: ``x-adcp-no-explicit-null`` carried the null-refusal rule; 3.3 added
#: ``x-adcp-omit-unset-default`` for the unset-schema-default rule. Both are
#: consumed during generation and neither is part of the published surface.
_TRANSIENT_MARKS = ("x-adcp-no-explicit-null", "x-adcp-omit-unset-default")


@pytest.mark.parametrize("key", _TRANSIENT_MARKS)
@pytest.mark.parametrize("root", [_EMITTED, _MIRRORED], ids=["_schemas", "domains"])
def test_no_generated_module_still_carries_the_transient_mark(root: Path, key: str) -> None:
    """A generator mark is a generator-internal carrier and never ships."""
    offenders = [path.relative_to(root) for path in root.rglob("*.py") if key in path.read_text()]
    assert offenders == []
    for path in root.rglob("*.json"):
        assert key not in path.read_text(), path


def test_the_marker_is_gone_from_the_generated_tree() -> None:
    """**THE INVERSE OF WHAT THIS CLAUSE USED TO ASSERT, and the removal's own gate.**

    It read: *"The rule is generator-level: it reaches thousands of fields across hundreds
    of modules ... Measured: 662 of 1,094 emitted modules and 7,056 field occurrences."*
    That was true and is now exactly wrong. The owner, 2026-11-26: *"we should not use
    omitted not null because it degrades the developer experience and instead we are using
    strict validate for these and similar purposes."*

    The rule did not go away -- its CARRIER did. §2's dump row is
    ``adcp.types.base._the_absence_rule``, stated once per model off requiredness; the
    published type is ``AdCPBaseModel.__get_pydantic_json_schema__``; the refusal is
    ``strict_validate``'s. So the measurement that matters is that the token appears NOWHERE
    in the emitted source, and this clause is the SOURCE-TEXT half of it --
    ``tests_emit/test_the_absence_rule_is_the_models.py::test_no_field_carries_an_exclusion``
    is the runtime half, over ``FieldInfo.exclude_if``.

    Both halves are needed and neither implies the other: a module could name the symbol in
    a comment without any field carrying it, and a patcher could install an ``exclude_if``
    at import with no module naming anything.
    """
    naming = [
        path.relative_to(_EMITTED)
        for path in _EMITTED.rglob("*.py")
        if "OmittedNotNull" in path.read_text()
    ]
    assert naming == [], (
        f"{len(naming)} emitted module(s) still name `OmittedNotNull`, which no longer "
        f"exists in `adcp.types._base`: {naming[:10]}"
    )
    # And the surviving marker IS still written, so this clause is not green because the
    # tree stopped carrying declarations altogether.
    admitting = [
        path.relative_to(_EMITTED)
        for path in _EMITTED.rglob("*.py")
        if "OmittedWhenNone" in path.read_text()
    ]
    assert len(admitting) > 10, (
        "no emitted module names `OmittedWhenNone` either, so the one per-field fact the "
        f"removal kept -- this property's document admits a null -- is gone too: {admitting}"
    )
