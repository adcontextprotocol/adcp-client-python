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


def _definitions(
    cache: dict[str, Mapping[str, Any]], q: Any, bundle_dir: pathlib.Path, document: str
) -> Mapping[str, Any]:
    """The document root's ``definitions``, read once per document and cached.

    Read through ``bundle.record`` -- the SAME reading :func:`query.nodes` walks -- so the
    root this resolves references against and the nodes being graded cannot come from two
    different views of the document.
    """
    if document not in cache:
        from codegen import bundle, patch

        root = patch.for_build(bundle_dir)
        try:
            record = bundle.record(root, document, set(q.documents(bundle_dir)))
        except Exception:  # noqa: BLE001 - a document that will not record has no definitions
            record = {}
        held = record.get("definitions") if isinstance(record, dict) else None
        cache[document] = held if isinstance(held, dict) else {}
    return cache[document]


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
    return jsonschema.Draft7Validator(
        {"definitions": dict(definitions), **node}, format_checker=_FORMATS
    )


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
        defs = _definitions(roots, q, bundle_dir or q.BUNDLE, document)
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
            #: The node is a BRANCH or a rule TRIGGER; what the document admits here is its
            #: parent's conjunction and not this node's own keywords.  See :data:`_CONDITIONAL`.
            row["verdict"] = "branch-not-gradable-in-isolation"
            row["crossed"] = sorted(set(crossed))
            out.append(row)
            continue
        row["payload"] = payload
        #: **THE CONTROL FIRST.**  A class that refuses the value its own node ADMITS is
        #: refusing the payload's SHAPE -- missing required siblings, most often -- and its
        #: answer about the refused witness carries no information. Such a node is reported
        #: as unanswerable here rather than counted as a narrow class.
        on_control = q.validation(cls, node, payload=held)
        row["control_model_validate"] = on_control.get("model_validate")
        if on_control.get("model_validate") != "accepted":
            row["verdict"] = "control-refused-cannot-answer"
            out.append(row)
            continue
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
