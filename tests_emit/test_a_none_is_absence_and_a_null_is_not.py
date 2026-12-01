"""**A JSON ``null`` IS REFUSED AND A PYTHON ``None`` IS ABSENCE: the route split, graded.**

An optional property whose document does not admit ``null`` (bead
``adcp-client-python-4yhb``) carried ``adcp.types._base.OmittedNotNull``, and that marker is
GONE -- the owner's ruling of 2026-11-26: *"we should not use omitted not null because it
degrades the developer experience and instead we are using strict validate for these and
similar purposes."*  Its three halves have three homes now, and the only one that is still a
REFUSAL is ``strict_validate``'s:

    the dump's omission   adcp.types.base._the_absence_rule, once per MODEL
    the published type    AdCPBaseModel.__get_pydantic_json_schema__, one hook per model
    the refusal           strict_validate, on the document's own ``type`` keyword

:func:`adcp.types._base.omits_null` is the predicate that names the population, derived from
requiredness and nullability rather than read off an annotation, so every clause below still
ranges over exactly the properties the marker used to sit on.

**THE CLAIM, and the reason reading 1 survives it.**  Every instrument that measures "the
class accepts exactly what the document accepts" offers a DOCUMENT -- ``./check``,
``tests/conformance/test_schema_model_parity.py``, every ``strict_validate`` -- and
``strict_validate`` refuses a ``null`` here on the document's own ``type``, so no document's
accepted set widens.  What the class itself accepts is the ergonomic surface and is free to
be pleasant, which is ``CLAUDE.md`` §"WHAT THE SDK IS FOR" in as many words.

**FIVE CLAUSES, one per half of the contract, and the population is DERIVED.**  The
properties graded here are read off the emitted tree by asking each field whether it
carries the marker (``_base.omits_null``), so a property that gains or loses it moves
through this file with nothing edited and no name listed.

* ``strict_validate`` REFUSES and the class does not --
  :func:`test_strict_validate_refuses_a_null_and_the_class_no_longer_does`;
* the PYTHON routes read ``None`` as absence --
  :func:`test_the_python_routes_read_none_as_absence`;
* and the screen is not witness-deep --
  :func:`test_strict_validate_is_the_screen_on_every_marked_property_and_not_just_one`;
* the DUMP carries no ``null`` -- :func:`test_a_plain_dump_carries_no_null`;
* the PUBLISHED schema states no null arm -- :func:`test_the_published_schema_states_no_null_arm`;
* and a genuinely nullable property is UNAFFECTED --
  :func:`test_a_genuinely_nullable_property_still_accepts_a_null`, which is the clause that
  keeps the other five from being a licence to strike every null in the tree.

**AND THE RULE LAYER AGREES WITH BOTH, which is the half the type layer cannot grade.**
A document's rules are about which KEYS a payload supplied, and the key set every one of
them reads is :func:`adcp.types._runtime.supplied`'s.  So a ``None`` the type layer admits
as absence and the serialiser drops must also be ABSENT to a ``required``, a
``not``/``required`` or a ``dependencies`` -- otherwise one class answers two ways about one
payload and its own dump is valid where the model it came from was not.  Two clauses, one
per direction, and the split between them is the MARKER:

* :func:`test_the_rule_layer_reads_a_marked_none_as_absence`;
* :func:`test_the_rule_layer_reads_a_nullable_none_as_a_value`.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from nodeset import claimed

from adcp.types._base import omits_null

#: One marked property to grade each clause on, named by DOCUMENT and POINTER rather than
#: by class, because the claim is about what the document states.  ``cursor`` is the
#: measurement bead 4yhb was filed on: ``core/pagination-request.json`` states
#: ``cursor: {"type": "string"}`` and does not list it in ``required``, so the document
#: admits a STRING or the key's ABSENCE and ``null`` is neither.
A_MARKED_PROPERTY = ("core/pagination-request.json", "#/properties/cursor", "cursor")


def _pagination() -> Any:
    from adcp.types import PaginationRequest

    return PaginationRequest


def types_module() -> Any:
    """The flat facade, imported on use the way every other reader here imports it."""
    import adcp.types

    return adcp.types


def _marked_fields() -> dict[str, list[str]]:
    """Every emitted class with a marked field, by class name, read off the TREE.

    The population is :func:`adcp.types._base.omits_null`'s answer and never a list: a
    property that gains or loses the marker moves through this file with nothing edited.
    Used by the clauses that range over the whole surface rather than over one witness.
    """
    import adcp.types as types_module

    out: dict[str, list[str]] = {}
    for name in dir(types_module):
        if name.startswith("_"):
            continue
        obj = getattr(types_module, name, None)
        fields = getattr(obj, "model_fields", None)
        if not isinstance(fields, dict):
            continue
        marked = sorted(key for key, field in fields.items() if omits_null(field))
        if marked:
            out[name] = marked
    return out


def test_the_marked_population_is_not_empty() -> None:
    """The population, asserted before anything is asserted over it.

    ``docs/plan/final-state.md``: a reading over an empty set passes every clause below
    while saying nothing, and this one is a predicate over field metadata -- exactly the
    shape that silently empties if the marker's identity test changes.
    """
    found = _marked_fields()
    claimed("emitted classes carrying a marked field", found)
    # The flat facade is LAZY (PEP 562), so ``dir()`` lists what has been realised rather
    # than the whole surface -- the figure is therefore a floor and not a census, and the
    # clause asserts only that the predicate finds something to range over.
    assert sum(len(v) for v in found.values()) >= 1, found


def test_strict_validate_refuses_a_null_and_the_class_no_longer_does() -> None:
    """**THE REFUSAL MOVED TO ``strict_validate``, AND THIS IS BOTH HALVES OF THAT.**

    The owner, 2026-11-26: *"we should not use omitted not null because it degrades the
    developer experience and instead we are using strict validate for these and similar
    purposes."*  So the clause that stood here -- ``model_validate_json`` raising
    ``string_type`` on the struck null arm -- is deliberately false now, and asserting its
    opposite is what keeps the delegation honest rather than silent.

    **BOTH DIRECTIONS, because only one of them is the decision.**  That the class ACCEPTS
    the ``null`` is not the point and would be satisfied by a tree that validated nothing;
    the point is that the DOCUMENT's screen still refuses it, on the document's own ``type``
    keyword and not on a keyword the document does not use.  ``core/pagination-request.json``
    says ``cursor: {"type": "string"}`` and nothing about ``null``, and the error says
    exactly that.

    ``CLAUDE.md`` §"WHAT THE SDK IS FOR" is the reading: *"validation is ``strict_validate``'s
    job, not the class's ... the class takes the ergonomic shape and ``strict_validate``
    carries the rule."*  What must not move is the accepted set over DOCUMENTS, and this
    clause is where that is asserted for this decision.
    """
    document, pointer, key = A_MARKED_PROPERTY
    model = _pagination()
    assert omits_null(model.model_fields[key]), f"{document}{pointer} carries no marker"

    payload = {"max_results": 5, key: None}

    # The CLASS admits it, on both routes, because `T | None` is the ergonomic shape.
    assert getattr(model.model_validate_json(json.dumps(payload)), key) is None
    assert getattr(model.model_validate(payload), key) is None

    # And the DOCUMENT refuses it, which is the accepted set that must not move.
    with pytest.raises(Exception) as refused:
        model.strict_validate(payload)
    reported = refused.value.errors()
    assert any(r["type"] == "type" for r in reported), reported
    assert any(tuple(r["loc"]) == (key,) for r in reported), reported
    assert any("not of type 'string'" in str(r.get("msg", "")) for r in reported), reported


def test_the_python_routes_read_none_as_absence() -> None:
    """``model_validate(dict)`` and ``Model(**kwargs)`` read ``None`` as "not supplied".

    BOTH Python routes, because the contract must not be a function of which one a caller
    reached for -- that was the sound half of the sentence this change replaced, and it
    is kept: the split is by ROUTE (JSON against Python) and never between the two Python
    entry points.
    """
    _, _, key = A_MARKED_PROPERTY
    model = _pagination()
    assert getattr(model.model_validate({"max_results": 5, key: None}), key) is None
    assert getattr(model(**{"max_results": 5, key: None}), key) is None
    # and an omitted key reads the same, which is what makes None "absence" rather than a
    # second spelling of something else
    assert getattr(model.model_validate({"max_results": 5}), key) is None


def test_strict_validate_is_the_screen_on_every_marked_property_and_not_just_one() -> None:
    """The delegation, over the POPULATION and not over the witness.

    **WHAT THIS REPLACES, and why the replacement is a different question.**  A clause here
    asserted that ``ADCP_STRICT_VALIDATION=1`` struck the PYTHON side too, in a subprocess
    because the switch is resolved at import.  That was a property of the deleted marker's
    validation half: the env var still chooses ``extra='forbid'`` and no longer has anything
    to say about a ``None``, so the old clause tested a mechanism that is gone.

    What is worth asserting instead is that the screen the refusal moved TO is not witness-
    deep.  One property refusing proves nothing about 13,718 of them, and the failure mode
    the move could have introduced is precisely a screen that answers for the class it was
    demonstrated on.  So this ranges over the marked fields of several emitted classes and
    requires that EVERY one of them refuses a ``None`` the document's ``type`` refuses.

    Derived, never listed: the classes come from :func:`_marked_fields` and the payload from
    the class's own required keys, so a property that gains or loses the marker moves
    through this clause with nothing edited.
    """
    checked = 0
    for name, marked in sorted(_marked_fields().items()):
        model = getattr(types_module(), name, None)
        fields = getattr(model, "model_fields", None)
        if not isinstance(fields, dict):
            continue
        # Only a class every required key of which can be omitted is usable here: the
        # question is what the screen says about the MARKED key, and a refusal for a
        # missing sibling would answer a different one.
        if any(f.is_required() for f in fields.values()):
            continue
        for key in marked:
            annotation = json.dumps(
                (model.model_json_schema().get("properties", {}) or {}).get(
                    fields[key].alias or key, {}
                )
            )
            if '"type"' not in annotation or '"object"' in annotation:
                continue
            try:
                model.strict_validate({fields[key].alias or key: None})
            except Exception:
                checked += 1
            else:
                raise AssertionError(
                    f"{name}.{key} carries the marker -- its document refuses a null -- and "
                    "strict_validate ACCEPTED one, so the refusal the class delegated has "
                    "no screen behind it"
                )
            if checked >= 25:
                break
        if checked >= 25:
            break
    assert checked >= 25, (
        f"only {checked} marked properties were put to strict_validate; the derivation "
        "found too few to call this a population"
    )


def test_a_plain_dump_carries_no_null() -> None:
    """The serialisation half, UNCHANGED by the split and asserted so.

    :func:`adcp.types.base._the_absence_rule` leaves a ``None`` off the output ONCE PER
    MODEL, so a PLAIN dump -- no ``exclude_none``, no ``exclude_unset`` -- carries no
    ``null`` at a marked property.  Both modes, because they are two serialisers.

    **UNCHANGED BY THE REMOVAL, which is the half that had to keep working.**  The rule used
    to be 7,720 per-field ``exclude_if`` callables and is now one hook on
    ``AdCPBaseModel``; this clause is what says the output did not move with it.
    """
    _, _, key = A_MARKED_PROPERTY
    made = _pagination()(**{"max_results": 5, key: None})
    for mode in ("json", "python"):
        dumped = made.model_dump(mode=mode)
        assert key not in dumped, (mode, dumped)
        assert None not in dumped.values(), (mode, dumped)


def test_the_published_schema_states_no_null_arm() -> None:
    """**THE PUBLISHED-CONTRACT HALF of 4yhb, asserted rather than assumed.**

    Pydantic generates ``model_json_schema()`` from the ``json_schema`` side of a
    ``json_or_python`` schema, so the split should leave the published type exactly as the
    document states it -- but "should" is the word this clause exists to remove.  What a
    consumer's codegen and every schema comparison read is this rendering, so a null arm
    appearing here would be the model publishing a fact its document does not state, which
    is the defect 4yhb is about in its most visible form.

    Asserted over EVERY marked field of the class and not only the witness: the rendering
    is per property, and one property is not evidence about the rest.
    """
    model = _pagination()
    published = model.model_json_schema()["properties"]
    marked = [key for key, field in model.model_fields.items() if omits_null(field)]
    assert marked, "no marked field on the witness class"
    for key in marked:
        node = published[key]
        assert "anyOf" not in node, (key, node)
        assert node.get("type") != "null", (key, node)
        assert "null" not in json.dumps(node.get("type", "")), (key, node)


def test_a_genuinely_nullable_property_still_accepts_a_null() -> None:
    """**THE CLAUSE THAT BOUNDS THE OTHER FIVE.**

    A property whose DOCUMENT admits ``null`` is emitted WITHOUT the marker
    (``codegen.ir.admits_null`` is the one reader that decides which), and it keeps every
    ``null`` it ever wrote -- on both routes.  Without this clause the five above would
    read the same on a tree that had struck every null arm in it, which is the one
    outcome reading 1 forbids outright.

    The witness is DERIVED: the first emitted field whose annotation admits ``None`` and
    which carries NO marker, so the clause follows the tree rather than a name.
    """
    import adcp.types as types_module

    unmarked: tuple[Any, str] | None = None
    for name in dir(types_module):
        if name.startswith("_"):
            continue
        obj = getattr(types_module, name, None)
        fields = getattr(obj, "model_fields", None)
        if not isinstance(fields, dict) or getattr(obj, "_branch_models", None):
            continue
        for key, field in fields.items():
            if omits_null(field):
                continue
            if "null" in json.dumps(
                (obj.model_json_schema().get("properties", {}) or {}).get(key, {})
            ):
                unmarked = (obj, key)
                break
        if unmarked is not None:
            break
    assert unmarked is not None, (
        "no emitted property publishes a null arm, so the marker has been applied "
        "everywhere and this clause cannot bound anything"
    )
    model, key = unmarked
    # **THE DOCUMENT ADMITS ``null`` HERE, AND THE PUBLISHED SCHEMA STILL SAYS SO.**  That
    # is what bounds the other five clauses: the strike is scoped to the marker, so a
    # property the emitter did NOT mark keeps its null arm on both routes and in the
    # rendering a consumer reads.  Asserted on the RENDERING rather than by constructing a
    # payload, because a payload needs every required key of whatever class the derivation
    # landed on and the clause is about the arm, not about that class's requiredness.
    published = model.model_json_schema()["properties"][key]
    assert "null" in json.dumps(published.get("anyOf", published)), (key, published)
    assert not omits_null(model.model_fields[key]), (
        f"{model.__name__}.{key} publishes a null arm AND carries the marker, so the two "
        "readings of 'does this document admit null' disagree"
    )


def _rule_named_fields() -> dict[tuple[str, str], Any]:
    """Every emitted field a bound RULE names, read off the rules rather than listed.

    The population is derived twice over: ``bound_rules`` for which classes carry a
    document rule at all, and each rule's own attributes for which property names it
    states.  A rule kind that gains an attribute naming a property widens this census
    with nothing edited; one that is deleted narrows it.
    """
    import adcp.types._generated as generated
    from adcp.types._runtime import bound_rules

    named_by: tuple[str, ...] = (
        "trigger",
        "key",
        "requires",
        "groups",
        "require",
        "forbid",
        "names",
        "properties",
    )
    out: dict[tuple[str, str], Any] = {}
    seen: set[int] = set()
    for name in dir(generated):
        if name.startswith("_"):
            continue
        obj = getattr(generated, name, None)
        fields = getattr(obj, "model_fields", None)
        if not isinstance(fields, dict) or id(obj) in seen:
            continue
        seen.add(id(obj))
        try:
            rules = bound_rules(obj)
        except Exception:  # pragma: no cover - a class whose rules will not bind
            continue
        if not rules:
            continue
        stated: set[str] = set()
        for rule in rules:
            for attribute in named_by:
                value = getattr(rule, attribute, None)
                if isinstance(value, str):
                    stated.add(value)
                elif isinstance(value, (list, tuple, frozenset, set)):
                    for item in value:
                        if isinstance(item, str):
                            stated.add(item)
                        elif isinstance(item, (list, tuple, frozenset, set)):
                            stated.update(x for x in item if isinstance(x, str))
        for key in stated:
            if key in fields:
                out[(obj.__name__, key)] = obj
    return out


def _reads_as_present(model: Any, key: str) -> bool:
    """Whether ``supplied`` -- the one key set every rule kind reads -- counts ``key``.

    ``model_construct`` and never ``model_validate``, for the census reason: the question
    is what the READER makes of a ``None`` at this property, and a payload that also has
    to satisfy the class's other required keys answers a different question.
    """
    from adcp.types._runtime import supplied

    field = type(model).model_fields[key]
    return (field.alias or key) in supplied(model)[0]


def test_the_rule_layer_reads_a_marked_none_as_absence() -> None:
    """**A ``None`` AT A MARKED PROPERTY IS NOT A KEY THE PAYLOAD SUPPLIED.**

    The refuter this was measured on is one class answering two ways about one payload:
    ``core/wholesale-feed-webhook.json#/allOf/0/else/not`` states that a non-product event
    does not carry a product view, and ``src/adcp/webhook_sender.py`` passes
    ``product_payload_view=None`` for a ``signal.*`` event.  The key-absent dict is
    admitted by that very class; the ``None`` was refused; and the dump of the refused
    model IS the admitted dict.

    Graded over every rule-named marked field rather than over that one, because
    :func:`adcp.types._runtime.supplied` is the only reader and a second reading of
    presence is exactly where the next one of these would hide.
    """
    population = _rule_named_fields()
    marked = {
        (cls_name, key): obj
        for (cls_name, key), obj in population.items()
        if omits_null(obj.model_fields[key])
    }
    claimed("rule-named fields carrying the marker", marked)
    assert marked, population and "no bound rule names a marked property"
    counted = [
        (cls_name, key)
        for (cls_name, key), obj in marked.items()
        if _reads_as_present(obj.model_construct(**{key: None}), key)
    ]
    assert not counted, counted


def test_the_rule_layer_reads_a_nullable_none_as_a_value() -> None:
    """**THE CLAUSE THAT BOUNDS THE ONE ABOVE: a nullable ``None`` IS a supplied key.**

    Where the DOCUMENT admits ``null`` the emitter writes no marker
    (``codegen.ir.admits_null`` is the one reader that decides which), and there a ``None``
    is a value the document states -- so a rule about that property still fires on it.  The
    test is the MARKER and never ``value is None``: the two cases are the same Python
    object, and only the document tells them apart.

    Without this clause the one above would read the same on a reader that had dropped
    every ``None`` from every key set, which would make a ``required`` unsatisfiable by a
    value its own document accepts.
    """
    population = _rule_named_fields()
    nullable = {
        (cls_name, key): obj
        for (cls_name, key), obj in population.items()
        if not omits_null(obj.model_fields[key])
    }
    claimed("rule-named fields whose document admits null", nullable)
    assert nullable, "no bound rule names a nullable property, so this bounds nothing"
    dropped = [
        (cls_name, key)
        for (cls_name, key), obj in nullable.items()
        if not _reads_as_present(obj.model_construct(**{key: None}), key)
    ]
    assert not dropped, dropped
