"""Every CLOSED field-selection list the bundle states, against the properties it selects from.

    PYTHONPATH=.:src ./.venv/bin/python -m survey closed_field_lists --bundle schemas/cache/3.2

**THIS EXISTS BECAUSE A BRIEF ASKED A QUESTION NO PREDICATE ANSWERED, AND THE ANSWER WAS A
THIRD OUTCOME.**  On 2026-11-23 the direction of ``patches/9200`` turned on one testable
sentence of the ``brand.json`` specification:

> *"It is not yet returned by ``get_brand_identity``, whose ``fields`` list is closed; read
> it from ``brand.json``."*

The instruction was to confirm ``tone`` is absent from that closed list before removing the
property, and to stop if it was present.  Walking
``brand/get-brand-identity-response.json`` for a node stating a ``fields`` property returned
**0** -- so the premise was neither confirmed nor refuted, because **the closed list is not
in the response document at all.**  It is in the REQUEST, as
``#/properties/fields/items/enum``, and the response states its own second copy under a
different word, ``available_fields``.  A question asked of one document when the subject
spans two is the shape of error this tree has paid for repeatedly, and a census over the
whole bundle is the fix, so this module is that census rather than a heredoc that answered
once.

**WHAT A CLOSED FIELD LIST IS, structurally and not by spelling.**  A property whose node is
an array of a string ``enum`` whose members NAME THE PROPERTIES of the task's own response.
The naming is what makes it a field list, and no keyword says "this enumerates my own
sibling property names" -- so the test is the overlap:

* a candidate is any array-of-string-``enum`` property node in a task's request or response;
* it QUALIFIES as a field list when at least :data:`OVERLAP` of its members are property
  names of the response's root surface.

The overlap threshold is structural and finds the list under any spelling -- ``fields``,
``available_fields``, and anything a later document invents -- which is the point.  Candidates
that fail it are reported too, under ``not_a_field_list``, because an instrument that silently
drops a near-miss is one whose zero cannot be read.

**THE RESPONSE'S ROOT SURFACE, and why it is not every property in the document.**  A
response's sections are its TOP-LEVEL properties; the properties nested inside a section
belong to the section and a field list does not name them.  So :func:`root_surface` descends
from ``#`` through COMBINATORS only -- ``oneOf``, ``anyOf``, ``allOf``, ``if``/``then``/``else``
-- collecting ``properties`` keys at each node it reaches, and never into a ``properties``
subtree.  Comparing against every property at every depth would report the whole of a
response's interior as unlisted and say nothing.

**THE TWO ASYMMETRIES, which are the output:**

* ``offered_but_absent`` -- the list names a section the response states no property for.  A
  caller may request it and nothing can come back.
* ``stated_but_unlisted`` -- the response states a property the closed list does not name.
  **This is the ``tone`` shape**: the documentation calls the list closed, and a property
  stands outside it.

**AND THERE IS NO VERDICT HERE**, for ``survey/format_shapes.py``'s reason, which it learned
twice.  Either asymmetry can be correct by design: a response's envelope fields
(``adcp_version``, ``message``, ``context_id``) are not selectable sections and are expected
to be unlisted, and ``get-brand-identity-request.json``'s own description says *"Core fields
(brand_id, house, names) are always returned and do not need to be requested"* -- three more
properties that are unlisted on purpose.  Whether a row is a bundle defect is read in the
document's own prose, which a census cannot see.  So the rows are the output and the reader
decides; a declared verdict here would cry wolf on the envelope at every task.

**IT READS AND IT DOES NOT RUN.**  The bundle is the input, no class is emitted, nothing is
compiled or validated.  Writes ``test-results/closed-field-lists/``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from codegen import bundle, catalogue

OUT = Path("test-results/closed-field-lists")

#: How many of a candidate enum's members must name a response property before the candidate
#: is read as a FIELD LIST.  Two, because one is a coincidence between any enum and any
#: response (``status``, ``type`` and ``id`` are both enum members and property names
#: somewhere in the bundle) and three would miss a short list.  Reported in the output so a
#: reader can see what the figure is a function of.
OVERLAP = 2

#: The keywords a response's ROOT SURFACE extends through.  A top-level property of any
#: alternative is a top-level property of the response; a property inside ``properties`` is
#: not.  ``$ref`` is excluded deliberately: it leaves the document, and a section pulled in
#: by reference is still one section at this node.
_COMBINATORS = ("oneOf", "anyOf", "allOf", "then", "else", "if")


def tasks(bundle_dir: Path) -> dict[str, dict[str, str]]:
    """``task -> {"request": document, "response": document}`` over the stating documents.

    The task is the document path with its ``-request``/``-response`` suffix removed, which
    is the bundle's own convention and needs no table.  A task with no response document is
    kept and reported with an empty surface rather than dropped, so the population below is
    the bundle's and not a filtered one.
    """
    found: dict[str, dict[str, str]] = {}
    for document in catalogue.stating(bundle_dir):
        for suffix, role in (("-request.json", "request"), ("-response.json", "response")):
            if document.endswith(suffix):
                found.setdefault(document[: -len(suffix)], {})[role] = document
    return found


def root_surface(doc: Any) -> frozenset[str]:
    """The response's TOP-LEVEL property names, through combinators and no further."""
    names: set[str] = set()
    stack: list[Any] = [doc]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
            continue
        if not isinstance(node, dict):
            continue
        properties = node.get("properties")
        if isinstance(properties, dict):
            names.update(properties)
        for keyword in _COMBINATORS:
            if keyword in node:
                stack.append(node[keyword])
    return frozenset(names)


def _members(node: Any) -> list[str] | None:
    """The string ``enum`` an array-of-enum node admits, or ``None`` where it is not one."""
    if not isinstance(node, dict):
        return None
    for holder in (node.get("items"), node):
        if not isinstance(holder, dict):
            continue
        values = holder.get("enum")
        if isinstance(values, list) and values and all(isinstance(v, str) for v in values):
            if holder is node and node.get("type") == "array":
                continue  # an array stating its own enum enumerates ARRAYS, not members
            return list(values)
    return None


def candidates(bundle_dir: Path, document: str) -> list[dict[str, Any]]:
    """Every ``(pointer, property, members)`` in a document that COULD be a field list.

    Walks ``bundle.nodes_at`` -- the one walk, which does not descend into ``examples`` or
    ``default`` where a key named like a keyword holds instance data.
    """
    doc = bundle.read(bundle_dir, document)
    out: list[dict[str, Any]] = []
    for pointer, node, _ in bundle.nodes_at(doc):
        properties = node.get("properties")
        if not isinstance(properties, dict):
            continue
        for word, child in properties.items():
            members = _members(child)
            if members is None:
                continue
            out.append(
                {
                    "document": document,
                    "pointer": f"#{pointer}/properties/{bundle.escape_key(word)}",
                    "property": word,
                    "members": members,
                }
            )
    return out


def census(bundle_dir: Path) -> dict[str, Any]:
    """Every qualifying field list, with both asymmetries, and every near-miss named."""
    lists: list[dict[str, Any]] = []
    near: list[dict[str, Any]] = []
    for task, documents in sorted(tasks(bundle_dir).items()):
        response = documents.get("response")
        surface = root_surface(bundle.read(bundle_dir, response)) if response else frozenset()
        for role in ("request", "response"):
            document = documents.get(role)
            if document is None:
                continue
            for found in candidates(bundle_dir, document):
                members = found["members"]
                naming = sorted(set(members) & surface)
                row = {
                    "task": task,
                    "role": role,
                    "response": response,
                    "names_properties": len(naming),
                    **found,
                }
                if len(naming) < OVERLAP:
                    near.append(row)
                    continue
                lists.append(
                    {
                        **row,
                        "offered_but_absent": sorted(set(members) - surface),
                        "stated_but_unlisted": sorted(surface - set(members)),
                    }
                )
    return {
        "overlap threshold": OVERLAP,
        "tasks with a request or a response": len(tasks(bundle_dir)),
        "closed field lists": len(lists),
        "   of them naming a section the response has no property for": sum(
            1 for row in lists if row["offered_but_absent"]
        ),
        "   of them with a response property the list does not name": sum(
            1 for row in lists if row["stated_but_unlisted"]
        ),
        "candidates failing the overlap test": len(near),
        "lists": lists,
        "not_a_field_list": near,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True, help="the bundle directory")
    parser.add_argument("--task", help="print only the lists of tasks whose path contains this")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    found = census(args.bundle)
    if not found["closed field lists"]:
        raise SystemExit(
            "REFUSED: no node qualified as a closed field list, so both asymmetries below "
            f"would read zero vacuously -- {found['candidates failing the overlap test']} "
            "candidates were found and every one failed the overlap test, which is a "
            "finding about THIS MODULE and not about the bundle"
        )
    for key, value in found.items():
        if key not in ("lists", "not_a_field_list"):
            print(f"{key:62s} {value}")

    #: Most-naming first, because the RATIO is what separates a field list from a near-miss
    #: that cleared the threshold: ``get-brand-identity``'s ``fields`` names 12 of 12 and
    #: ``get-products``'s ``scope`` names 2 of 5, and a reader scanning the table wants the
    #: 12-of-12 rows before the coincidences.  The threshold stays where it is -- raising it
    #: to hide the coincidences would also hide a short list that is real.
    print()
    for row in sorted(
        found["lists"], key=lambda r: (-r["names_properties"] / len(r["members"]), r["task"])
    ):
        if args.task and args.task not in row["task"]:
            continue
        print(f"{row['task']}  —  {row['role']} states {row['property']}")
        print(f"    {row['document']}{row['pointer']}")
        print(f"    {len(row['members'])} members, {row['names_properties']} naming a property")
        for key, gloss in (
            ("offered_but_absent", "OFFERED, no property in the response"),
            ("stated_but_unlisted", "STATED by the response, not in the list"),
        ):
            if row[key]:
                print(f"    {gloss}: {', '.join(row[key])}")
        print()

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "field-lists.json").write_text(json.dumps(found, indent=1) + "\n")
    print(f"written: {args.out / 'field-lists.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
