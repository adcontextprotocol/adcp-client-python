"""DOES A PATCH THAT MOVES A STATEMENT PRESERVE THE DOCUMENT'S ACCEPTED SET?

    PYTHONPATH=.:src ./.venv/bin/python -m survey patch_acceptance --set patches/9267
    PYTHONPATH=.:src ./.venv/bin/python -m survey patch_acceptance --set patches/9267 --record

**WHY ``codegen.patch.differing`` CANNOT ANSWER THIS, which is the first thing to report.**
That check is the admissibility evidence for an EXTRACTION: it asks whether the patched
bundle's RECORD is byte-identical to the published one at every pointer, which is the right
question for a rewrite that replaces a subschema with a ``$ref`` to the same subschema --
resolve the reference and the published document comes back.  ``patches/8525``'s manifest
cites it for exactly that.  A patch that MOVES a statement from one node to another cannot
have that evidence and must not be graded by it: the record differs at both pointers **by
construction**, and :func:`codegen.patch.seen_by_a_validator` is non-empty because
``properties`` is not an annotation.  A green ``differing`` would mean the patch changed
nothing at all.

So ``differing`` is reported here as context and **the gate is this module's own**: the two
texts must accept and refuse the same instances.

**THE POPULATION IS THE HARNESS'S OWN DRAW, AND THE NODES IT IS DRAWN AT ARE DERIVED.**
Hand-written payloads are what this instrument exists to replace -- a probe set of eight
established nothing because four of them refused for unrelated reasons, so the success path,
which is the whole subject of the patch, went untested.  Instead:

* **the subject nodes are every node of the document that constrains the WHOLE INSTANCE**
  (:func:`whole_instance_nodes`).  draft-07 applies ``allOf``, ``oneOf``, ``anyOf``, ``if``,
  ``then`` and ``else`` to the same instance the node holding them applies to, so a value
  drawn at ``#/oneOf/0/oneOf/1`` is a candidate payload for ``#`` and needs no lifting.
  That is also exactly where this patch moves statements to, so the draw is dense where the
  change is;
* at each one, **both halves of section 8's draw**:
  :meth:`codegen.verify.witness.Construction.admits` for the values the node ADMITS and
  :meth:`~codegen.verify.witness.Construction.mutations` for the values it REFUSES, which
  is the half that catches a widening.

  **NOT :func:`codegen.harness.stated_instances`, and the first run of this instrument is
  why that sentence is here.** That function reads the node's own ``examples`` keyword and
  nothing else -- its own docstring says so -- and this document states ``examples``
  nowhere, so the first run drew **0 instances and reported 0 verdict changes**, which is
  the "absence reads as a pass" failure with the patch's whole evidence resting on it.
  :class:`~codegen.verify.witness.Construction` is the CONSTRUCTIVE builder the accepts
  check actually uses (``codegen/held.py``: *"its witness set is
  ``codegen.verify.witness.Construction.admits`` -- a function of ``(document,
  pointer)``"*), and it builds from the node's keywords rather than from a keyword the
  document has to have remembered to state;
* **drawn from BOTH TEXTS and pooled**, because a witness derivable only from the patched
  text is precisely where a widening would hide from a published-only draw.

Every pooled instance is then put to the published ROOT and the patched ROOT -- the pointer
a payload is actually validated at -- through
:meth:`~codegen.verify.witness.Construction.document_admits`, which answers with the
keywords the WHOLE document refuses it on.  An instance the two disagree about is a VERDICT
CHANGE.  Zero is the answer that lets a patch land, **and zero over an empty draw is not an
answer at all**: :func:`report` states the drawn count beside the changed one for exactly
that reason.

**AND THE RECORD IS WHAT IS COMPARED, not the raw file**, so every cross-document ``$ref``
is already resolved on both sides (:func:`codegen.bundle.record`).  Comparing raw texts
would ask ``jsonschema`` to resolve references against two bundle directories and would
grade the resolver rather than the patch.

Writes ``test-results/patch-acceptance/``.
"""

from __future__ import annotations

import argparse
import json
import pathlib
from collections.abc import Mapping
from typing import Any

from codegen import bundle, patch
from codegen.verify import witness

OUT = pathlib.Path("test-results/patch-acceptance")

#: The keywords whose subschemas constrain THE SAME INSTANCE as the node holding them.
#: draft-07's own list, and the reason the draw needs no lifting: a value drawn at one of
#: these is a candidate payload for the node above it, all the way to the root.
#:
#: ``properties``, ``items``, ``additionalProperties`` and ``definitions`` are deliberately
#: absent -- a value drawn under one of those is a PROPERTY's value or an ELEMENT, not an
#: instance of the document, and placing it would be inventing a payload shape.
SAME_INSTANCE = ("allOf", "anyOf", "oneOf", "if", "then", "else", "not")


def whole_instance_nodes(root: Any, at: str = "") -> list[tuple[str, Mapping[str, Any]]]:
    """``(pointer, node)`` for every node of ``root`` that constrains the whole instance.

    The root itself, then each subschema under one of :data:`SAME_INSTANCE`, recursively.
    Derived from the keyword and never from a written list of pointers, so a document that
    grows an arm contributes it without this module being edited.
    """
    out: list[tuple[str, Mapping[str, Any]]] = []
    if not isinstance(root, Mapping):
        return out
    out.append((at, root))
    for keyword in SAME_INSTANCE:
        held = root.get(keyword)
        if isinstance(held, Mapping):
            out.extend(whole_instance_nodes(held, f"{at}/{keyword}"))
        elif isinstance(held, list):
            for i, arm in enumerate(held):
                out.extend(whole_instance_nodes(arm, f"{at}/{keyword}/{i}"))
    return out


def drawn(built: Any, document: str, root: Any) -> tuple[list[tuple[str, str, Any]], int]:
    """``(pointer, how, instance)`` for every value the construction draws, and the node
    count it was drawn over.

    ``how`` is ``admits`` or ``refuses`` -- the two halves of section 8's draw -- and the
    pointer is the node whose keywords produced the value, kept so a verdict change can be
    attributed rather than only counted.

    A node the builder reaches nothing at contributes nothing and is NOT an error: an open
    typeless node admits every instance and refuses none, so it has no witness to put to the
    other text.  What matters is that the TOTAL is non-zero, which :func:`report` states.
    """
    out: list[tuple[str, str, Any]] = []
    nodes = whole_instance_nodes(root)
    for pointer, _node in nodes:
        for kind, call in (("admits", built.admits), ("refuses", built.mutations)):
            try:
                for drew in call(document, pointer):
                    out.append((pointer, kind, drew.value))
            except Exception:  # noqa: BLE001 -- a node the builder cannot reach has no witness
                continue
    return out, len(nodes)


def verdicts(
    before: Any, after: Any, document: str, instances: list[tuple[str, str, Any]]
) -> dict[str, Any]:
    """Every pooled instance put to BOTH documents, and the ones the two disagree about.

    :meth:`~codegen.verify.witness.Construction.document_admits` answers with the keywords
    the WHOLE document refuses the value on, so an empty answer is admission -- which is the
    reading a payload gets on the wire and the only one that matters here.  **The keywords
    are kept and not only the boolean**: two texts can agree that a value is refused and
    refuse it on different grounds, and a transposition that moved a refusal from
    ``properties`` to ``oneOf`` would be invisible to a boolean while being exactly the kind
    of change a reader needs to see.
    """
    moved: list[dict[str, Any]] = []
    agreed = 0
    regrounded: list[dict[str, Any]] = []
    for pointer, how, instance in instances:
        was = tuple(before.document_admits(document, instance))
        now = tuple(after.document_admits(document, instance))
        if bool(was) != bool(now):
            moved.append(
                {
                    "drawn_at": pointer,
                    "drawn_as": how,
                    "published": "admitted" if not was else f"refused on {', '.join(was)}",
                    "patched": "admitted" if not now else f"refused on {', '.join(now)}",
                    "instance": json.dumps(instance, sort_keys=True, default=str)[:600],
                }
            )
            continue
        agreed += 1
        if was != now:
            regrounded.append(
                {
                    "drawn_at": pointer,
                    "drawn_as": how,
                    "published": ", ".join(was),
                    "patched": ", ".join(now),
                    "instance": json.dumps(instance, sort_keys=True, default=str)[:300],
                }
            )
    return {
        "put": len(instances),
        "agreed": agreed,
        "changed": len(moved),
        "changes": moved,
        "same_verdict_other_keywords": len(regrounded),
        "regrounded": regrounded[:40],
    }


def measure(patch_set: str, published: pathlib.Path, *, record: bool = False) -> dict[str, Any]:
    """The whole reading: the two bundles, the documents the patch replaces, and the draw.

    ``record`` also runs :func:`codegen.patch.differing` over the two bundles, which is
    minutes rather than seconds and whose answer is CONTEXT rather than the gate -- see the
    module docstring for why a moving patch cannot be graded by it.
    """
    # **THE TWO BUNDLES ARE DERIVED FROM ``BUILD`` AND NOT COMPOSED ONTO IT**, which this
    # got wrong once and ``for_build`` caught: ``(*patch.BUILD, patch_set)`` applies the set
    # TWICE the moment it lands in the table, and the refusal that names is the double
    # application.  So ``after`` is the table as it stands -- with the set appended only
    # while it is not yet in it -- and ``before`` is the table WITHOUT it, in the table's own
    # order.  The instrument then answers the same question before and after the set is
    # adopted, which is the only way its artifact stays comparable across that commit.
    after = patch.BUILD if patch_set in patch.BUILD else (*patch.BUILD, patch_set)
    before = tuple(name for name in after if name != patch_set)
    before_dir = patch.for_build(published, before)
    after_dir = patch.for_build(published, after)
    replaced = sorted(
        p.relative_to(pathlib.Path(patch_set) / patch.DOCUMENTS).as_posix()
        for p in (pathlib.Path(patch_set) / patch.DOCUMENTS).rglob("*.json")
    )
    in_before = set(bundle.portable(before_dir))
    in_after = set(bundle.portable(after_dir))
    out: dict[str, Any] = {
        "patch_set": patch_set,
        "published": str(published),
        "sets_before": list(before),
        "sets_after": list(after),
        "before": str(before_dir),
        "after": str(after_dir),
        "replaced": replaced,
        "documents": {},
    }
    for document in replaced:
        before = bundle.record(before_dir, document, in_before)
        after = bundle.record(after_dir, document, in_after)
        if not isinstance(before, Mapping) or not isinstance(after, Mapping):
            out["documents"][document] = {"error": "the record did not resolve on one side"}
            continue
        before = bundle.expanded(before, before)
        after = bundle.expanded(after, after)
        # ONE construction per text, built over the RECORD, which is §9's own arrangement:
        # the validator, the registry and the resolver are properties of the DOCUMENT and
        # outlive every node, so two constructions here and not two per node.
        built_before = witness.Construction({document: before})
        built_after = witness.Construction({document: after})
        from_before, nodes_before = drawn(built_before, document, before)
        from_after, nodes_after = drawn(built_after, document, after)
        # POOLED, and from both texts: a witness derivable only from the patched text is
        # where a widening would hide from a published-only draw.
        pooled = [
            *(("published:" + p, h, i) for p, h, i in from_before),
            *(("patched:" + p, h, i) for p, h, i in from_after),
        ]
        out["documents"][document] = {
            "whole_instance_nodes": {"published": nodes_before, "patched": nodes_after},
            "drawn": {"published": len(from_before), "patched": len(from_after)},
            **verdicts(built_before, built_after, document, pooled),
        }
    if record:
        found = list(patch.differing(before_dir, after_dir))
        acts = patch.seen_by_a_validator(found)
        out["record_check"] = {
            "differing": len(found),
            "seen_by_a_validator": len(acts),
            "note": (
                "CONTEXT AND NOT THE GATE: a patch that MOVES a statement differs in the "
                "record at both pointers by construction, and `properties` is not an "
                "annotation, so a non-zero figure here is expected and a zero one would "
                "mean the patch changed nothing"
            ),
            "first": [str(d) for d in found[:20]],
        }
    return out


def report(found: dict[str, Any]) -> str:
    lines = [
        f"patch set            {found['patch_set']}",
        f"published bundle     {found['published']}",
        f"replaced documents   {len(found['replaced'])}",
    ]
    total = 0
    changed = 0
    for document, got in sorted(found["documents"].items()):
        lines.append("")
        lines.append(document)
        if "error" in got:
            lines.append(f"  ERROR {got['error']}")
            continue
        lines.append(
            f"  whole-instance nodes  {got['whole_instance_nodes']['published']} published / "
            f"{got['whole_instance_nodes']['patched']} patched"
        )
        lines.append(
            f"  instances drawn       {got['drawn']['published']} from published / "
            f"{got['drawn']['patched']} from patched"
        )
        lines.append(f"  put to both roots     {got['put']}  (agreed {got['agreed']})")
        lines.append(f"  VERDICT CHANGED       {got['changed']}")
        lines.append(
            f"  same verdict, other keywords  {got['same_verdict_other_keywords']}"
        )
        total += got["put"]
        changed += got["changed"]
        for change in got["changes"][:20]:
            lines.append(
                f"    {change['drawn_at']} ({change['drawn_as']}): "
                f"published={change['published']} patched={change['patched']}"
            )
            lines.append(f"      {change['instance'][:300]}")
    if "record_check" in found:
        lines.append("")
        lines.append(
            f"codegen.patch.differing  {found['record_check']['differing']} differences, "
            f"{found['record_check']['seen_by_a_validator']} seen by a validator "
            "-- CONTEXT, not the gate; see the module docstring"
        )
    lines.append("")
    lines.append(
        f"TOTAL {total} instances put to both texts, {changed} changed verdict"
        + ("  -- ACCEPTANCE-PRESERVING" if not changed and total else "")
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", dest="patch_set", required=True, help="the patch set directory")
    parser.add_argument(
        "--published",
        default="schemas/cache/3.3",
        help="the published bundle the BUILD sets are applied to -- ``fresh.PUBLISHED``",
    )
    parser.add_argument(
        "--record",
        action="store_true",
        help="also run codegen.patch.differing over the two bundles (minutes)",
    )
    args = parser.parse_args(argv)
    found = measure(args.patch_set, pathlib.Path(args.published), record=args.record)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "acceptance.json").write_text(
        json.dumps(found, indent=2, sort_keys=True), encoding="utf-8"
    )
    text = report(found)
    (OUT / "report.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"\nwrote {OUT}/acceptance.json and {OUT}/report.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
