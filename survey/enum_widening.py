"""Where a CLOSED value set or a wrapped ``format`` is wider on the class than in the document.

    PYTHONPATH=.:src ./.venv/bin/python -m survey enum_widening
    PYTHONPATH=.:src ./.venv/bin/python -m survey enum_widening --kind format --report

**THE QUESTION, AND WHY IT IS NOT "IS THE CLASS FAITHFUL".**  ``CLAUDE.md`` §"WHAT THE SDK IS
FOR" settles that a class accepting what its node refuses is NOT automatically wrong:
*"validation is ``strict_validate``'s job, not the class's ... the class takes the ergonomic
shape and ``strict_validate`` carries the rule. The accepted set over DOCUMENTS is what must
not move; the Python surface is free to be pleasant."*  So a census of "the class is wider
than the node" answers nothing on its own -- it is the owner's intended design at every row
that ``strict_validate`` closes.

**THE ANSWERABLE QUESTION IS THEREFORE A THREE-WAY ONE**, and it is the whole output: hand
the class a value THE NODE REFUSES and ask both authorities.

===========================  ===========================================================
``closed-by-strict``         ``model_validate`` accepts, ``strict_validate`` REFUSES.  The
                             ergonomic shape, the accepted set over documents UNMOVED.
                             **Not a defect** -- this is the ruling, not an exception to it.
``accepted-set-moved``       **BOTH accept.**  The document's own value is refused by
                             nothing, so the accepted set over DOCUMENTS has moved.  This is
                             the only row that is a defect, and it is the lowering's.
``refused-by-both``          ``model_validate`` refuses too: the class is as narrow as its
                             node and no widening exists here at all.
===========================  ===========================================================

**EVERY WITNESS IS CONFIRMED REFUSED BY THE DOCUMENT, NEVER ASSUMED.**  A census whose
witness the node actually ADMITS would report the class as correctly accepting it and call
that a narrowing -- so each candidate value is put to
``jsonschema.Draft7Validator(node, format_checker=...)`` first, with
``codegen.lower.const``'s own checker (``Draft7Validator.FORMAT_CHECKER``, deliberately not
the global registry, which would assert ``uuid`` against a draft-07 document).  **A node that
admits every witness this module can derive becomes a ``no-witness-derivable`` ROW and never
a silent omission**, which is the screen ``query``'s own header says the "8 contradicts" and
"237 collapsed-disjunction" figures lacked.

**AND THE EIGHT WRAPPED FORMATS ARE READ PER DOCUMENT, NOT BY PATTERN.**  The witness for a
``format`` node comes from THAT node's own keywords -- its ``format``, and its ``pattern`` and
``maxLength`` where it states them -- because a pattern that fits seven nodes and not the
eighth is how this tree acquires its wrong figures.  ``format_shapes`` is the companion
reading: it groups the same keyword by the SHAPE of the node stating it, and a format with
more than one shape cannot take one carrier.

**THE PAYLOAD IS BUILT TO THE CLASS'S OWN DEPTH, and refused where it cannot be.**  A node at
``#/properties/status`` under a class rooted at ``#`` needs ``{"status": <witness>}``, so the
pointer suffix between the class and the node is walked and only ``properties/<key>`` and
``items`` are nested through.  **Any other segment makes the row ``no-payload-derivable``**
rather than a guess: ``oneOf``, ``allOf`` and ``patternProperties`` suffixes have no single
instance shape, and inventing one would grade a payload the document never describes.

Built on ``survey/query.py``'s pieces and not on new ones -- :func:`query.nodes` is the one
walk, :func:`query.class_index` is the ``__adcp_schema__`` reading, :func:`query._found` is
the enclosing-class rule and :func:`query.validation` asks both authorities.  Writes
``test-results/enum-widening/``.
"""

from __future__ import annotations

import argparse
import collections
import copy
import json
import pathlib
from collections.abc import Mapping
from typing import Any

import jsonschema

from codegen.lower.const import _DECIDABLE, _FORMATS

OUT = pathlib.Path("test-results/enum-widening")

#: The witness strings, tried in order.  Deliberately ugly and deliberately NOT derived from
#: the node's members: a value built by mutating a member ("draft" -> "draftx") can collide
#: with another member of the same set, and a value built by mutating a URL can accidentally
#: satisfy ``uri``.  Every one is still CONFIRMED refused before it is used.
CANDIDATES: tuple[Any, ...] = (
    "!!NOT-A-MEMBER!!",
    "!!NOT-VALID!!",
    "",
    "not a uri at all",
    "0000-00-00T00:00:00Z",
    -1,
    {},
    [],
)

#: Candidates for the CONTROL -- a value the node ADMITS.  For an ``enum`` or a ``const`` the
#: control is read off the node itself; these are for a ``format``, where no keyword spells a
#: satisfying instance.  Confirmed admitted before use, exactly as the refused witness is
#: confirmed refused.
ADMITTED: tuple[Any, ...] = (
    "https://example.com/a",
    "2026-01-01T00:00:00Z",
    "2026-01-01",
    "00:00:00Z",
    "a@example.com",
    "192.0.2.1",
    "::1",
    "^a$",
    "/a",
    "a",
)

#: Segments that contribute no NESTING to an instance but DO make the node conditional, so a
#: payload can be built through them and the resulting grade still means nothing.
#:
#: **THIS IS THE TRAP ``CLAUDE.md`` NAMES, AND THIS MODULE FELL INTO IT ON ITS SECOND RUN.**
#: §"READ THE DOCUMENT THE WAY reading-a-document.md SAYS": *"REQUIREDNESS IS A CONJUNCTION
#: -- never read a ``oneOf`` arm in isolation."*  The same holds for what a node ADMITS, and
#: it is sharpest under ``if``: ``core/targeting-verified-age-basis-constraint.json#/if``
#: states ``verification_required: {"const": true}``, which is a TRIGGER deciding whether
#: ``then`` applies and not a constraint on any instance.  The document refuses NO value
#: there.  Grading it as unconditional produced 2 ``accepted-set-moved`` rows that are both
#: false, and under ``anyOf`` it over-claimed in the other direction -- a class that accepts
#: what ``anyOf/0`` admits is correct, not wide.
#:
#: So a crossed segment is recorded and the row becomes
#: ``branch-not-gradable-in-isolation``: reported, never graded, and never dropped.
_CONDITIONAL = ("oneOf", "anyOf", "allOf", "then", "else", "not", "if")


def _query() -> Any:
    """``survey.query`` however this interpreter can reach it, so both entry points work.

    ``python -m survey enum_widening`` runs the module by path (``runpy``), where ``query`` is
    a sibling top-level module; an ``import survey.query`` works when the package is on the
    path. Trying both is two lines and removes a class of "works one way only" bug that
    ``survey/__main__.py``'s own header warns about for interpreters.
    """
    try:
        from survey import query as found
    except ImportError:
        import query as found  # type: ignore[no-redef]
    return found


def _record(
    cache: dict[str, Mapping[str, Any]], q: Any, bundle_dir: pathlib.Path, document: str
) -> Mapping[str, Any]:
    """The document's RECORD ROOT, read once per document and cached.

    Read through ``bundle.record`` -- the SAME reading :func:`query.nodes` walks -- so the
    root that resolves references, the node a class is rooted at, and the nodes being graded
    cannot come from three different views of one document.
    """
    if document not in cache:
        from codegen import bundle, patch

        root = patch.for_build(bundle_dir)
        try:
            record = bundle.record(root, document, set(q.documents(bundle_dir)))
        except Exception:  # noqa: BLE001 - a document that will not record answers nothing
            record = {}
        cache[document] = record if isinstance(record, dict) else {}
    return cache[document]


def _definitions(record: Mapping[str, Any]) -> Mapping[str, Any]:
    """The root's ``definitions``, or an empty mapping."""
    held = record.get("definitions")
    return held if isinstance(held, dict) else {}


def subjects(node: dict[str, Any]) -> str | None:
    """Which closed-set question this node poses: ``enum``, ``const``, ``format``, or none."""
    if isinstance(node.get("enum"), list) and node["enum"]:
        return "enum"
    if "const" in node:
        return "const"
    fmt = node.get("format")
    if isinstance(fmt, str) and fmt in _DECIDABLE:
        return "format"
    return None


def _validator(node: dict[str, Any], definitions: Mapping[str, Any]) -> Any:
    """The draft's validator for ONE node, with its document's ``definitions`` in reach.

    **A SUBSCHEMA IS NOT A SCHEMA, and reading it as one raised rather than answered.**  A
    node may state ``{"type": "string", "format": "date-time", "not": {"$ref":
    "#/definitions/Shared557"}}`` -- a local reference that resolves only against its own
    document's root.  Validated standalone, ``jsonschema`` raises ``PointerToNowhere`` and the
    census dies on the first such node instead of reporting it.  So the root's
    ``definitions`` ride along, which makes every ``#/definitions/...`` reference resolve
    without the node being re-walked or re-spelled.

    The node's OWN ``definitions`` win where it states any, because then the reference was
    always local to it.
    """
    #: **MERGED PER KEY, NOT SHADOWED, and the shadowing form raised.**
    #: ``reporting/dataset-share-destination.json``'s inner node carries its OWN
    #: ``definitions`` holding one entry (``ReportingCloud``) while its ``$ref``s still name
    #: ``#/definitions/Shared2`` from the root.  Spreading the node over the root's
    #: definitions replaced the whole mapping with that one entry, so every other reference
    #: became ``PointerToNowhere``.  The node's own entries win per key; the root's survive
    #: alongside them.
    merged = {**dict(definitions), **(node.get("definitions") or {})}
    return jsonschema.Draft7Validator({**node, "definitions": merged}, format_checker=_FORMATS)


def refused_witness(node: dict[str, Any], definitions: Mapping[str, Any] = {}) -> Any:
    """The first candidate THE NODE ITSELF REFUSES, or :data:`_NO_WITNESS`.

    The node is handed to the draft's own validator with the format checker attached, so a
    ``format`` node is actually decided rather than read as the annotation ``jsonschema``
    treats it as by default -- ``codegen.lower.const``'s measurement, for its reason.
    """
    validator = _validator(node, definitions)
    for candidate in CANDIDATES:
        try:
            if not validator.is_valid(candidate):
                return candidate
        except Exception:  # noqa: BLE001 - an unresolvable reference is a row, not a crash
            return _NO_WITNESS
    return _NO_WITNESS


def admitted_control(node: dict[str, Any], definitions: Mapping[str, Any] = {}) -> Any:
    """A value THE NODE ADMITS, or :data:`_NO_WITNESS`.

    **THE CONTROL IS WHAT MAKES A REFUSAL ATTRIBUTABLE, and without it this instrument's
    first run was wrong.**  Handing a class ``{"status": "!!NOT-A-MEMBER!!"}`` when the class
    requires four other properties raises ``ValidationError`` for the MISSING FOUR, which the
    first version recorded as the class refusing the witness -- 5,958 rows of
    ``refused-by-both`` that said nothing about the value at all, and ``closed-by-strict``
    standing at 0 as a result.  So every node is asked TWICE, and a node whose control the
    class also refuses is a row this module CANNOT answer rather than a narrow class.

    An ``enum`` and a ``const`` carry their own control; a ``format`` has none to read, so
    :data:`ADMITTED` is tried and confirmed the same way the refusal is.
    """
    members = node.get("enum")
    if isinstance(members, list) and members:
        return members[0]
    if "const" in node:
        return node["const"]
    validator = _validator(node, definitions)
    for candidate in ADMITTED:
        try:
            if validator.is_valid(candidate):
                return candidate
        except Exception:  # noqa: BLE001 - an unresolvable reference is a row, not a crash
            return _NO_WITNESS
    return _NO_WITNESS


class _NoWitness:
    """The sentinel for a node that admits every candidate, so the row says so."""

    def __repr__(self) -> str:
        return "<no witness>"


_NO_WITNESS = _NoWitness()


def _scalar(node: Mapping[str, Any], definitions: Mapping[str, Any]) -> Any:
    """A value for a LEAF node: its own closed set where it has one, else a typed default."""
    control = admitted_control(dict(node), definitions)
    if not isinstance(control, _NoWitness):
        return control
    word = node.get("type")
    word = word[0] if isinstance(word, list) and word else word
    return {
        "string": "a",
        "integer": 1,
        "number": 1,
        "boolean": True,
        "array": [],
        "object": {},
        "null": None,
    }.get(str(word), "a")


def _built(node: Mapping[str, Any], definitions: Mapping[str, Any], depth: int = 0) -> Any:
    """A MINIMAL instance of ``node``: its required closure and nothing else.

    **Deterministic, bounded, and not a generator.**  ``hypothesis_jsonschema`` is what
    ``codegen/harness.py`` draws with, and ``_Draws``' own header records what that costs at
    this scale -- 1,606 s of wall clock over 52 pairs, with single draws cut off at 600 s and
    900 s on multi-megabyte conjunctions.  A census over 5,296 nodes cannot pay that, and it
    does not have to: what a substitution test needs is ONE accepted instance, not a
    distribution over them, and a document's ``required`` closure spells one directly.

    Only ``required`` keys are filled.  An optional property left out is what makes the
    instance minimal, and the substitution adds back exactly the one key under test.
    """
    if depth > 6 or not isinstance(node, Mapping):
        return {}
    for keyword in ("enum", "const"):
        if keyword in node:
            return _scalar(node, definitions)
    #: An ``allOf`` is a conjunction, so every branch's required keys belong to the one
    #: instance; a ``oneOf``/``anyOf`` is a choice and the FIRST branch that yields an
    #: accepted instance is taken, which is the same "first that works" rule
    #: :func:`admitted_control` uses for a format.
    if isinstance(node.get("allOf"), list):
        merged: dict[str, Any] = {}
        for branch in node["allOf"]:
            built = _built(branch, definitions, depth + 1)
            if isinstance(built, dict):
                merged.update(built)
        own = _object(node, definitions, depth)
        if isinstance(own, dict):
            merged.update(own)
        return merged
    for keyword in ("oneOf", "anyOf"):
        branches = node.get(keyword)
        if isinstance(branches, list) and branches:
            for branch in branches:
                if not isinstance(branch, Mapping):
                    continue
                built = _built(
                    {**{k: v for k, v in node.items() if k != keyword}, **branch},
                    definitions,
                    depth + 1,
                )
                if _validator(dict(node), definitions).is_valid(built):
                    return built
            return _built(dict(branches[0]), definitions, depth + 1)
    word = node.get("type")
    word = word[0] if isinstance(word, list) and word else word
    if word == "array" or "items" in node:
        items = node.get("items")
        least = node.get("minItems") or 0
        if not isinstance(items, Mapping) or not least:
            return []
        return [_built(items, definitions, depth + 1)] * int(least)
    if word == "object" or "properties" in node or "required" in node:
        return _object(node, definitions, depth)
    return _scalar(node, definitions)


def _object(node: Mapping[str, Any], definitions: Mapping[str, Any], depth: int) -> Any:
    """The object's REQUIRED keys, each filled from its own subschema."""
    properties = node.get("properties")
    properties = properties if isinstance(properties, dict) else {}
    out: dict[str, Any] = {}
    for key in node.get("required") or ():
        sub = properties.get(key)
        out[key] = _built(sub, definitions, depth + 1) if isinstance(sub, Mapping) else "a"
    return out


def valid_instance(node: Mapping[str, Any], definitions: Mapping[str, Any]) -> tuple[Any, str]:
    """An instance the NODE ADMITS, with the route that produced it.

    **The document's own ``examples`` first**, through ``codegen.harness.stated_instances``,
    which screens every member against the node's own validator and is the bundle's own
    keyword for "here is a valid instance of this schema". Then the required closure. Either
    way the result is CONFIRMED admitted before it is returned, so a route that silently
    produced a refused instance cannot be mistaken for one that worked.
    """
    from codegen.harness import stated_instances

    merged = {**dict(definitions), **(node.get("definitions") or {})}
    try:
        stated = stated_instances({**node, "definitions": merged})
    except Exception:  # noqa: BLE001 - a node whose validator will not build states none
        stated = []
    if stated:
        return stated[0], "stated-examples"
    try:
        built = _built(node, definitions)
        if _validator(dict(node), definitions).is_valid(built):
            return built, "required-closure"
    except Exception:  # noqa: BLE001 - an unresolvable reference answers nothing
        return _NO_WITNESS, "validator-raised"
    return _NO_WITNESS, "no-instance-derivable"


def substituted(instance: Any, suffix: str, witness: Any) -> Any:
    """``instance`` with ``witness`` placed at ``suffix``, or :data:`_NO_WITNESS`.

    The instance is copied, never mutated: one instance is reused for the control and the
    witness at a node, and a substitution that edited it in place would make the second
    reading depend on the first.
    """
    segments = [s for s in suffix.split("/") if s]
    out = copy.deepcopy(instance)
    held = out
    index = 0
    while index < len(segments):
        segment = segments[index]
        last = index >= len(segments) - 1 or (
            segment == "properties" and index + 2 >= len(segments)
        )
        if segment == "properties" and index + 1 < len(segments):
            key = segments[index + 1]
            if not isinstance(held, dict):
                return _NO_WITNESS
            if last:
                held[key] = witness
                return out
            held.setdefault(key, {})
            held, index = held[key], index + 2
            continue
        if segment == "items":
            if not isinstance(held, list):
                return _NO_WITNESS
            if not held:
                held.append({})
            if last:
                held[0] = witness
                return out
            held, index = held[0], index + 1
            continue
        #: **A COMBINATOR SEGMENT CONTRIBUTES NO NESTING TO AN INSTANCE**, so it is stepped
        #: over rather than refused.  Whether the branch it names is the one this instance
        #: REACHES is a different question and :func:`branch_applies` answers it before any
        #: substitution happens -- the two must stay apart, because stepping over a segment
        #: silently is exactly how a node under `oneOf/3` got graded against an instance
        #: that satisfies `oneOf/0`.
        if segment.isdigit() and index >= 1 and segments[index - 1] in _CONDITIONAL:
            index += 1
            continue
        if segment in _CONDITIONAL:
            index += 1
            if index < len(segments) and segments[index].isdigit():
                index += 1
            continue
        return _NO_WITNESS
    return _NO_WITNESS


#: Keywords that SELECT rather than constrain.  An ``if`` subschema says nothing about what
#: any instance may hold -- it decides whether ``then`` applies -- so a node inside one is a
#: TRIGGER POSITION and is never graded however good the instance is.  This is the mistake
#: that manufactured 18 false rows: ``core/targeting-verified-age-basis-constraint.json#/if``
#: states ``verification_required: {"const": true}``, and the document refuses NO value there.
_SELECTS = ("if",)


def branch_applies(
    anchor: Mapping[str, Any], instance: Any, suffix: str, definitions: Mapping[str, Any]
) -> tuple[str, str]:
    """``(outcome, detail)`` -- whether ``instance`` reaches the node ``suffix`` names.

    **THE FIFTH ERROR OF THE FAMILY IS EXACTLY WHAT THIS EXISTS TO CATCH.**  Every earlier
    error in this module was *a control that is not quite the thing under test*, and a full
    instance opens a new way to make it: the instance may satisfy ``oneOf/0`` while the node
    being substituted at lives under ``oneOf/3``.  The class would then refuse the payload --
    correctly, and for a reason that has nothing to do with the VALUE.  Reading a verdict off
    that is grading branch SELECTION and calling it a widening.

    So the schema and the instance are walked TOGETHER from the anchor, and at each selecting
    combinator the branch the suffix names is put to the document's own validator against the
    value at that depth.  Outcomes:

    ``applies``
        every combinator on the path admits this instance at this branch; the node is
        reachable and a substitution there is about the value.
    ``trigger``
        the path enters an ``if``.  A trigger constrains nothing (:data:`_SELECTS`).
    ``other-branch``
        a ``oneOf``/``anyOf`` on the path admits the instance at a DIFFERENT branch, so this
        node is not reached by it.
    ``rule-inert``
        the path enters ``then`` (or ``else``) whose ``if`` does not match (or does), so the
        region does not apply to this instance and constrains nothing in it.
    ``not-walkable``
        a segment with no instance counterpart (``not``, ``patternProperties``, …).
    """
    segments = [s for s in suffix.split("/") if s]
    schema: Any = anchor
    value: Any = instance
    index = 0
    while index < len(segments):
        segment = segments[index]
        if segment in _SELECTS:
            return "trigger", f"the path enters `{segment}`, which selects and does not constrain"
        if segment in ("then", "else"):
            rule = schema.get("if") if isinstance(schema, Mapping) else None
            if not isinstance(rule, Mapping):
                return "not-walkable", f"`{segment}` with no `if` beside it"
            try:
                matched = _validator(dict(rule), definitions).is_valid(value)
            except Exception:  # noqa: BLE001 - an unresolvable reference answers nothing
                return "not-walkable", "the `if` would not validate"
            wanted = segment == "then"
            if matched is not wanted:
                return (
                    "rule-inert",
                    f"`if` {'does not match' if wanted else 'matches'}, so `{segment}` "
                    "does not apply to this instance",
                )
            schema, index = schema[segment], index + 1
            continue
        if segment in ("oneOf", "anyOf", "allOf") and index + 1 < len(segments):
            which = segments[index + 1]
            branches = schema.get(segment) if isinstance(schema, Mapping) else None
            if not isinstance(branches, list) or not which.isdigit():
                return "not-walkable", f"`{segment}` is not a list of branches here"
            at = int(which)
            if at >= len(branches):
                return "not-walkable", f"`{segment}/{at}` is past the end"
            #: **`allOf` IS A CONJUNCTION AND EVERY CONJUNCT APPLIES**, so there is no
            #: selection to check and no way for the instance to be "in another conjunct".
            #: Only `oneOf`/`anyOf` select.
            if segment != "allOf":
                try:
                    if not _validator(dict(branches[at]), definitions).is_valid(value):
                        reached = [
                            n
                            for n, alt in enumerate(branches)
                            if isinstance(alt, Mapping)
                            and _validator(dict(alt), definitions).is_valid(value)
                        ]
                        return (
                            "other-branch",
                            f"the instance satisfies {segment} {reached or 'no branch'}, not {at}",
                        )
                except Exception:  # noqa: BLE001 - a branch that will not validate
                    return "not-walkable", f"`{segment}/{at}` would not validate"
            schema, index = branches[at], index + 2
            continue
        if segment == "properties" and index + 1 < len(segments):
            key = segments[index + 1]
            holder = schema.get("properties") if isinstance(schema, Mapping) else None
            if not isinstance(holder, Mapping) or key not in holder:
                return "not-walkable", f"`properties/{key}` is not stated here"
            schema = holder[key]
            value = value.get(key) if isinstance(value, Mapping) else None
            index += 2
            continue
        if segment == "items":
            held = schema.get("items") if isinstance(schema, Mapping) else None
            if not isinstance(held, Mapping):
                return "not-walkable", "`items` is not a single subschema here"
            schema = held
            value = value[0] if isinstance(value, list) and value else None
            index += 1
            continue
        return "not-walkable", f"`{segment}` has no instance counterpart"
    return "applies", "every combinator on the path admits this instance at this branch"


def payload_for(suffix: str, witness: Any, crossed: list[str] | None = None) -> Any:
    """``witness`` wrapped to the depth ``suffix`` names, or :data:`_NO_WITNESS`.

    ``suffix`` is the pointer segments BETWEEN the class's node and this one. Built
    outside-in from the innermost value, and refused on any segment that is not a key of an
    object or a member of an array.
    """
    crossed = [] if crossed is None else crossed
    segments = [s for s in suffix.split("/") if s]
    built = witness
    index = len(segments) - 1
    while index >= 0:
        segment = segments[index]
        if segment == "items":
            built, index = [built], index - 1
            continue
        if index >= 1 and segments[index - 1] == "properties":
            built, index = {segment: built}, index - 2
            continue
        #: A combinator branch applies to its parent's own instance, so the segment pair
        #: contributes no nesting (:data:`_TRANSPARENT`).  ``oneOf/0`` is an index under the
        #: keyword; ``then``/``else``/``not`` take none.
        if segment.isdigit() and index >= 1 and segments[index - 1] in _CONDITIONAL:
            crossed.append(segments[index - 1])
            index -= 2
            continue
        if segment in _CONDITIONAL:
            crossed.append(segment)
            index -= 1
            continue
        return _NO_WITNESS
    return built


#: **THE CAUSE TABLE FOR A NARROWING, keyed on pydantic's OWN error ``type``.**  Read from
#: ``ValidationError.errors()`` rather than from the message text, because a message is prose
#: and an error ``type`` is pydantic's own vocabulary.  Each row names the DECISION INDEX row
#: (``docs/plan/rebuild-plan.md`` §2) that already covers it, where one does.
#:
#: **THIS TABLE IS WHY THE PASS MEASURES AND DOES NOT REPAIR.**  ``CLAUDE.md`` records 1,239
#: decisions-already-taken reported as defects in one run -- 1,021 the ``None``-is-absence
#: rule and 218 ``AdCPUrl``'s accepted cap, the cap asserted TWICE to be something the owner
#: never agreed to while §2 said so in bold capitals.  A narrowing a decision covers is not a
#: defect; what is owed there is a ``NARROWED`` DECLARATION.
_CAUSES: tuple[tuple[str, str, str], ...] = (
    ("extra_forbidden", "decision:extra-follows-the-schema", "`extra` follows the schema"),
    ("missing", "requiredness", "the conjunction, or the instance's own gap"),
    ("url_parsing", "decision:the-two-url-types", "the two URL types and the cap"),
    ("url_syntax_violation", "decision:the-two-url-types", "the two URL types and the cap"),
    ("url_too_long", "decision:the-two-url-types", "`AdCPUrl`'s 2,083-character cap"),
    ("url_scheme", "decision:the-two-url-types", "`https`-only for an AdCP address"),
    ("string_too_long", "decision:the-two-url-types", "`AdCPUrl`'s 2,083-character cap"),
    ("none_required", "decision:none-is-absence", "a Python `None` is ABSENCE"),
    ("non_none", "decision:none-is-absence", "a Python `None` is ABSENCE"),
)


def _declares_narrowing(cls: type, pointer: str) -> list[str]:
    """Which keywords the class DECLARES a ``NARROWED`` approximation for at ``pointer``.

    A declared narrowing is the decision index's own answer -- *"A narrowing taken on purpose
    is DECLARED as `NARROWED`"* -- so a row carrying one is not a defect and not a gap.
    """
    held = getattr(cls, "__adcp_approximations__", None) or {}
    out: list[str] = []
    for where, facts in held.items() if isinstance(held, Mapping) else ():
        if str(where) not in (pointer, pointer.lstrip("#")):
            continue
        for fact in facts if isinstance(facts, (list, tuple)) else [facts]:
            kind = getattr(fact, "kind", None) or (
                fact.get("kind") if isinstance(fact, Mapping) else None
            )
            keyword = getattr(fact, "keyword", None) or (
                fact.get("keyword") if isinstance(fact, Mapping) else None
            )
            if str(kind) == "NARROWED":
                out.append(str(keyword))
    return out


def attributed(
    cls: type,
    document: str,
    anchor: str,
    instance: Any,
    refused: Any,
    anchor_node: Mapping[str, Any],
) -> dict[str, Any]:
    """Why the CLASS refuses an instance the ANCHOR NODE admits -- partitioned by cause.

    **``refused`` IS THE PAYLOAD THE ROW WAS MADE BY, AND GRADING ``instance`` INSTEAD WAS
    THE FOURTH SILENT ERROR.**  The row exists because the class refused the instance WITH
    THE CONTROL SUBSTITUTED at the node under test; the bare instance is a different payload
    and the class usually accepts it.  The first version asked about the bare one, so
    ``model_validate`` did not raise, the error list came back EMPTY for 737 of 751 rows, and
    every one of them fell through to ``candidate-defect`` -- 588 rows of "the class refuses
    a value its document admits" supported by no error at all.
    Both are now reported: ``bare_instance`` says whether the instance alone is accepted,
    which is what separates "the substitution is refused" from "the instance is refused".

    **THE FOURTH CONTROL IS THE CONJUNCTION, AND IT IS ASKED FIRST.**
    ``docs/reading-a-document.md``: a property's requiredness is its own node's AND every
    ancestor's that applies to the same instance, and ``CLAUDE.md`` records that rule costing
    twice.  :func:`valid_instance` confirms an instance against the ANCHOR NODE ALONE, so an
    instance that satisfies the anchor and not an ancestor is one the class is RIGHT to
    refuse -- and the row is then this instrument's, not the tree's.

    ``adcp.types._base._refuse_at`` is the oracle rather than a second reading by hand: it
    resolves the conjunction through ``applied_schema`` and gives the same answer
    ``strict_validate`` gives, which is the whole point of asking it instead of walking
    ancestors here.

    Only where the conjunction ACCEPTS the instance does the class's refusal need a cause of
    its own, and then it is read off pydantic's error ``type`` through :data:`_CAUSES`.
    """
    out: dict[str, Any] = {}
    try:
        from adcp.types._base import SchemaRef, _refuse_at

        _refuse_at(
            SchemaRef(document=document, pointer=anchor),
            refused,
            "enum_widening control",
            module=cls.__module__,
        )
        out["conjunction"] = "admits"
    except Exception as why:  # noqa: BLE001 - a refusal IS the answer here
        out["conjunction"] = "refuses"
        out["conjunction_detail"] = f"{type(why).__name__}: {why}"[:300]
        out["cause"] = "the-conjunction-not-the-anchor"
        return out

    try:
        cls.model_validate(instance)  # type: ignore[attr-defined]
        out["bare_instance"] = "accepted"
    except Exception:  # noqa: BLE001 - whether the instance ALONE passes is the split
        out["bare_instance"] = "refused"

    errors: list[Mapping[str, Any]] = []
    try:
        cls.model_validate(refused)  # type: ignore[attr-defined]
        out["cause"] = "not-reproducible-on-re-ask"
        return out
    except Exception as why:  # noqa: BLE001 - the errors ARE the measurement
        held = getattr(why, "errors", None)
        if callable(held):
            try:
                errors = list(held())
            except Exception:  # noqa: BLE001 - an error object that will not enumerate
                errors = []
        if not errors:
            out["cause"] = "class-refused-unenumerable"
            out["detail"] = f"{type(why).__name__}: {why}"[:300]
            return out
    out["errors"] = [
        {"type": str(e.get("type")), "loc": [str(p) for p in (e.get("loc") or ())]}
        for e in errors[:6]
    ]
    kinds = {str(e.get("type")) for e in errors}
    declared = _declares_narrowing(cls, anchor)
    if declared:
        out["cause"], out["declared_narrowed"] = "declared-NARROWED", declared
        return out
    for marker, cause, gloss in _CAUSES:
        if marker in kinds:
            out["cause"], out["cause_gloss"] = cause, gloss
            return out
    #: **THE FIFTH CAUSE, and it is this instrument's too.**  ``_FORMATS`` is
    #: ``Draft7Validator.FORMAT_CHECKER`` and deliberately NOT the global registry, so a
    #: ``format`` draft-07 does not define is a pure ANNOTATION to it -- the document
    #: "admits" any string at such a node only because the check was never made.
    #: ``trusted-match/context-match-request.json#/properties/property_rid`` states
    #: ``format: uuid``, which is outside the 13 decidable formats, so the required-closure
    #: filler put ``"a"`` there and the CLASS -- which honours the format -- refused it
    #: correctly.  A row like this is the filler's gap, never the tree's.
    vacuous = _vacuous_format(anchor_node, out.get("errors") or ())
    if vacuous:
        out["cause"] = "instrument:a-format-the-draft-cannot-decide"
        out["cause_gloss"] = "the document admits the filled value only vacuously"
        out["vacuous_formats"] = vacuous
        return out
    out["cause"] = "candidate-defect"
    out["cause_gloss"] = "the class refuses a value its document admits, undeclared"
    return out


def _vacuous_format(anchor: Mapping[str, Any], errors: Any) -> list[str]:
    """The ``(property, format)`` pairs an error names whose ``format`` the draft cannot decide."""
    properties = anchor.get("properties")
    properties = properties if isinstance(properties, dict) else {}
    out: list[str] = []
    for error in errors:
        loc = error.get("loc") if isinstance(error, Mapping) else None
        if not loc:
            continue
        sub = properties.get(str(loc[0]))
        held = sub.get("format") if isinstance(sub, Mapping) else None
        if isinstance(held, str) and held not in _DECIDABLE:
            out.append(f"{loc[0]}: {held}")
    return sorted(set(out))


def rows(bundle_dir: pathlib.Path | None = None, kinds: tuple[str, ...] = ()) -> list[dict]:
    """Every closed-set node, with the verdict of both authorities over a refused witness."""
    q = _query()
    index = q.class_index()
    out: list[dict] = []
    roots: dict[str, Mapping[str, Any]] = {}
    for document, pointer, node, position in q.nodes(bundle_dir or q.BUNDLE):
        kind = subjects(node)
        if kind is None or (kinds and kind not in kinds):
            continue
        row: dict[str, Any] = {
            "document": document,
            "pointer": pointer,
            "kind": kind,
            "keyword": node.get("format") if kind == "format" else kind,
            "position": getattr(position, "name", str(position)),
        }
        found, up = q._found(index, document, pointer, q.Resolve.ENCLOSING)
        if not found:
            row["verdict"] = "no-class-above" if q.owes_a_class(node, position) else "owes-none"
            out.append(row)
            continue
        if len(found) > 1:
            row["verdict"] = "two-classes-at-one-node"
            row["classes"] = sorted(c.__name__ for c in found)
            out.append(row)
            continue
        cls = found[0]
        row["cls"] = cls.__name__
        row["segments_up"] = up
        defs = _definitions(_record(roots, q, bundle_dir or q.BUNDLE, document))
        witness = refused_witness(node, defs)
        if isinstance(witness, _NoWitness):
            row["verdict"] = "no-witness-derivable"
            out.append(row)
            continue
        control = admitted_control(node, defs)
        if isinstance(control, _NoWitness):
            row["verdict"] = "no-control-derivable"
            out.append(row)
            continue
        row["witness"], row["control"] = witness, control
        suffix = "/".join(pointer.split("/")[len(pointer.split("/")) - up :]) if up else ""
        crossed: list[str] = []
        payload = payload_for(suffix, witness, crossed) if up else witness
        held = payload_for(suffix, control) if up else control
        if isinstance(payload, _NoWitness) or isinstance(held, _NoWitness):
            row["verdict"] = "no-payload-derivable"
            row["suffix"] = suffix
            out.append(row)
            continue
        if crossed:
            #: **THE BRANCH POPULATION, NOW GRADED -- and what makes it gradable is the
            #: INSTANCE, which decides which branch applies.**  The isolated read could not
            #: ask that, and treating a combinator segment as unconditional manufactured 18
            #: false rows.  With an instance in hand the question is well posed: does this
            #: instance REACH the node, and if it does, is a value the node refuses accepted?
            whole = _record(roots, q, bundle_dir or q.BUNDLE, document)
            above = "/".join(pointer.split("/")[: len(pointer.split("/")) - up]) or "#"
            row["crossed"] = sorted(set(crossed))
            try:
                from codegen import bundle as _b

                anchor = _b.node_at(whole, above.lstrip("#"))
            except Exception:  # noqa: BLE001 - a pointer the record cannot walk answers nothing
                anchor = None
            if not isinstance(anchor, Mapping):
                row["verdict"] = "branch-no-anchor-node"
                out.append(row)
                continue
            instance, route = valid_instance(anchor, defs)
            row["instance_route"] = route
            if isinstance(instance, _NoWitness):
                row["verdict"] = "branch-no-instance-derivable"
                out.append(row)
                continue
            #: **THE BRANCH-SELECTION CONTROL, ASKED BEFORE ANY VERDICT.**  The fifth error
            #: of this module's family would be grading a node under `oneOf/3` against an
            #: instance that satisfies `oneOf/0`: the class refuses, correctly, for a reason
            #: that is not about the value.  :func:`branch_applies` is that control, and a
            #: TRIGGER is reported as its own verdict rather than filtered out, so the count
            #: stays visible.
            outcome, detail = branch_applies(anchor, instance, suffix, defs)
            row["branch_outcome"], row["branch_detail"] = outcome, detail
            if outcome != "applies":
                row["verdict"] = {
                    "trigger": "trigger-position-not-a-constraint",
                    "other-branch": "instance-satisfies-another-branch",
                    "rule-inert": "rule-region-does-not-apply-to-this-instance",
                    "not-walkable": "branch-path-not-walkable",
                }[outcome]
                out.append(row)
                continue
            with_control = substituted(instance, suffix, control)
            with_witness = substituted(instance, suffix, witness)
            if isinstance(with_control, _NoWitness) or isinstance(with_witness, _NoWitness):
                row["verdict"] = "branch-substitution-impossible"
                out.append(row)
                continue
            #: The control is KEPT and is what makes the verdict attributable, exactly as in
            #: the non-branch path: the instance carrying an ADMITTED value at this node must
            #: be accepted before the refused one says anything.
            again = q.validation(cls, node, payload=with_control)
            row["instance_control_model_validate"] = again.get("model_validate")
            if again.get("model_validate") != "accepted":
                row["verdict"] = "branch-control-refused"
                row.update(attributed(cls, document, above, instance, with_control, anchor))
                row["verdict"] = "branch-control-refused"
                out.append(row)
                continue
            row["route"], row["payload"] = f"branch-instance:{route}", with_witness
            asked = q.validation(cls, node, payload=with_witness)
            row.update(asked)
            model, strict = asked.get("model_validate"), asked.get("strict_validate")
            if model != "accepted":
                row["verdict"] = "refused-by-both" if strict != "accepted" else "strict-only-admits"
            elif strict == "accepted":
                row["verdict"] = "accepted-set-moved"
            else:
                row["verdict"] = "closed-by-strict"
            out.append(row)
            continue
        row["payload"] = payload
        row["route"] = "minimal"
        #: **THE CONTROL FIRST.**  A class that refuses the value its own node ADMITS is
        #: refusing the payload's SHAPE -- missing required siblings, most often -- and its
        #: answer about the refused witness carries no information.
        on_control = q.validation(cls, node, payload=held)
        row["control_model_validate"] = on_control.get("model_validate")
        if on_control.get("model_validate") != "accepted":
            #: **THE INSTANCE ROUTE, which is what closes this bucket rather than relabelling
            #: it.**  The minimal payload carries only the key under test, so a class with
            #: required siblings refuses it for the siblings.  A FULL instance of the class's
            #: own node supplies them, and the witness is then substituted into it at the one
            #: position -- so the only difference between the control reading and the witness
            #: reading is the value this census is about.
            #:
            #: **THE CONTROL IS KEPT AND GETS STRONGER, not dropped.**  The instance must be
            #: accepted by the class BEFORE any substitution means anything: an instance the
            #: class refuses would make every verdict below a statement about the instance.
            whole = _record(roots, q, bundle_dir or q.BUNDLE, document)
            above = "/".join(pointer.split("/")[: len(pointer.split("/")) - up]) or "#"
            try:
                from codegen import bundle as _b

                anchor = _b.node_at(whole, above.lstrip("#"))
            except Exception:  # noqa: BLE001 - a pointer the record cannot walk answers nothing
                anchor = None
            if not isinstance(anchor, Mapping):
                row["verdict"] = "control-refused-no-anchor-node"
                out.append(row)
                continue
            instance, route = valid_instance(anchor, defs)
            row["instance_route"] = route
            if isinstance(instance, _NoWitness):
                row["verdict"] = "control-refused-no-instance-derivable"
                out.append(row)
                continue
            with_control = substituted(instance, suffix, control)
            with_witness = substituted(instance, suffix, witness)
            if isinstance(with_control, _NoWitness) or isinstance(with_witness, _NoWitness):
                row["verdict"] = "control-refused-substitution-impossible"
                out.append(row)
                continue
            again = q.validation(cls, node, payload=with_control)
            row["instance_control_model_validate"] = again.get("model_validate")
            if again.get("model_validate") != "accepted":
                row["verdict"] = "control-refused-instance-also-refused"
                row.update(attributed(cls, document, above, instance, with_control, anchor))
                out.append(row)
                continue
            row["route"], row["payload"] = f"instance:{route}", with_witness
            payload = with_witness
        asked = q.validation(cls, node, payload=payload)
        row.update(asked)
        model, strict = asked.get("model_validate"), asked.get("strict_validate")
        if model != "accepted":
            row["verdict"] = "refused-by-both" if strict != "accepted" else "strict-only-admits"
        elif strict == "accepted":
            row["verdict"] = "accepted-set-moved"
        else:
            row["verdict"] = "closed-by-strict"
        out.append(row)
    return out


def census(bundle_dir: pathlib.Path | None = None, kinds: tuple[str, ...] = ()) -> dict:
    """The rows, with the verdict tally and the per-keyword split the eight are read from."""
    found = rows(bundle_dir, kinds)
    tally = collections.Counter(str(r["verdict"]) for r in found)
    moved = [r for r in found if r["verdict"] == "accepted-set-moved"]
    return {
        "nodes stating a closed value set or a decidable format": len(found),
        "verdicts": dict(sorted(tally.items(), key=lambda kv: -kv[1])),
        "ACCEPTED SET OVER DOCUMENTS MOVED -- the only defect kind": len(moved),
        "   of those, by keyword": dict(
            sorted(collections.Counter(str(r["keyword"]) for r in moved).items())
        ),
        "   of those, by document": dict(
            sorted(collections.Counter(str(r["document"]) for r in moved).items())
        ),
        #: **THE INSTANCE ROUTE, REPORTED SEPARATELY FOR EACH POPULATION IT TOUCHES**, so a
        #: reader can tell a bucket that was CLOSED from one that was RELABELLED.  The
        #: ``control-refused-*`` rows are the second population; the branch rows are the
        #: third and are not graded at all.
        "instance route, where a node needed one": dict(
            sorted(
                collections.Counter(
                    str(r.get("instance_route"))
                    for r in found
                    if r.get("instance_route") is not None
                ).items()
            )
        ),
        #: **THE NARROWING PARTITION, which is the opposite direction from the rest of this
        #: module.**  Everything above asks whether the class ACCEPTS what the node refuses;
        #: these rows are an instance the DOCUMENT admits that the CLASS refuses.  Reported
        #: per CAUSE because a repair aimed at a population that is mostly
        #: decisions-already-taken is the expensive mistake §2's index exists to prevent.
        "NARROWINGS -- instance admitted by the node, refused by the class": sum(
            1 for r in found if r["verdict"] == "control-refused-instance-also-refused"
        ),
        "   by cause": dict(
            sorted(
                collections.Counter(
                    str(r.get("cause"))
                    for r in found
                    if r["verdict"] == "control-refused-instance-also-refused"
                ).items(),
                key=lambda kv: -kv[1],
            )
        ),
        #: **THE BRANCH POPULATION, now GRADED rather than counted.**  This key replaced
        #: "branch rows with an instance a later change could use", which read 0 the moment
        #: the grading landed because no row carries the old verdict any more -- a census key
        #: that survives its own subject reports a vacuous zero, which is the shape of error
        #: this module has paid for five times.
        #:
        #: ``GRADED`` is the only half that closed; every other row RELABELLED, and the two
        #: look identical in a total and opposite in consequence.
        "BRANCH POPULATION -- graded, by what the instance decided": dict(
            sorted(
                collections.Counter(
                    ("GRADED: " + str(r["verdict"]))
                    if str(r.get("route", "")).startswith("branch-instance")
                    else str(r["verdict"])
                    for r in found
                    if "crossed" in r
                ).items(),
                key=lambda kv: -kv[1],
            )
        ),
        "rows": found,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--kind",
        action="append",
        choices=("enum", "const", "format"),
        help="restrict to one closed-set kind; repeatable (default: all three)",
    )
    parser.add_argument("--verdict", help="print only rows with this verdict")
    parser.add_argument("--report", action="store_true", help="print every selected row")
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    args = parser.parse_args(argv)

    found = census(kinds=tuple(args.kind or ()))
    if not found["nodes stating a closed value set or a decidable format"]:
        raise SystemExit(
            "REFUSED: no node stated an `enum`, a `const` or a decidable `format`, so every "
            "verdict below would hold vacuously -- check that the bundle and the emitted "
            "tree both import"
        )
    for key, value in found.items():
        if key != "rows":
            print(f"{key:58s} {value}")

    if args.report or args.verdict:
        wanted = args.verdict or "accepted-set-moved"
        picked = [r for r in found["rows"] if r["verdict"] == wanted]
        print(f"\n--- {wanted}: {len(picked)}")
        for row in picked:
            print(f"   {row['document']}{row['pointer']}")
            print(
                f"      {row['kind']}/{row['keyword']}  ->  {row.get('cls')}"
                f"  (up {row.get('segments_up')})"
            )
            print(
                f"      witness {row.get('witness')!r}  model={row.get('model_validate')}"
                f"  strict={row.get('strict_validate')}"
            )

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "widening.json").write_text(json.dumps(found, indent=1, default=repr) + "\n")
    print(f"\nwritten: {args.out / 'widening.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
