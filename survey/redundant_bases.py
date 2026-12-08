"""WHICH EMITTED CLASS NAMES A BASE THAT ANOTHER OF ITS OWN BASES ALREADY INHERITS?

    PYTHONPATH=.:src python -m survey redundant_bases
    PYTHONPATH=.:src python -m survey redundant_bases --report

Writes ``test-results/redundant-bases/``.

**THE QUESTION IS AN MRO ONE AND IT HAS TWO OUTCOMES, WHICH IS WHY A COUNT OF ONE OF THEM
IS NOT THE ANSWER.**  A class whose base list names both ``B`` and a subclass of ``B`` is
redundant either way, and Python's verdict on it depends on the ORDER alone:

    class X(Sub, Base): ...   # accepted -- the linearisation exists
    class X(Base, Sub): ...   # TypeError: Cannot create a consistent method
                              #            resolution order

So the accepted arm is a latent defect that imports cleanly, and the refused arm is a
module that cannot be imported at all.  **An instrument that only imports can only see the
first**, so this one reports both: the redundant pairs of every class it can build, and
every module whose import raised, with the message.

**WHY IT EXISTS.**  Bundle 3.3 makes ``core/protocol-envelope.json`` compose
``core/version-envelope.json``, where 3.2 stated the two as unrelated documents.  Eleven
documents name both at their root ``allOf``, in the document's own order -- version
envelope first -- so the emitted base list went from two siblings to a superclass named
BEFORE its own subclass, and those modules stopped importing.  The compiler assembles a
base list by appending one slot per class-kind conjunct and never asks how the slots are
related to each other, so the relation is whatever the document's ``allOf`` order happens
to be.  ``lower.composition.dispatching_bases`` is the one place that asks the question
at all, and it asks it of ONE symbol (``BranchDispatchMixin``) and only of declarations in
the module being written -- its own docstring says so: *"A base another MODULE declares is
not followed."*

**NO EXISTING INSTRUMENT ANSWERS IT**, checked against CLAUDE.md's map first:
``arch_audit`` derives the audit's facts from the AST and reads a lineage only where the
audit grades one; ``class_signatures`` reports every published BINDING and what it points
at, not what it inherits; ``duplicates`` ranges over decided keys; ``lookup_chain`` over
the facade's modules.  The closest fact any of them carries is ``arch_audit``'s reading of
``AdCPBaseModel``'s lineage, which is one lineage and not a census over base LISTS.

**THE POPULATION IS EVERY CLASS AN EMITTED MODULE DECLARES**, and declares rather than
binds: a class a module imported is counted where it is declared, so a redundant pair is
reported once and against the module that wrote it.
"""

from __future__ import annotations

import argparse
import importlib
import json
import pathlib
import pkgutil
import sys
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "redundant-bases"
SCHEMAS = "adcp.types._schemas"


def _redundant(cls: type) -> list[dict[str, Any]]:
    """Every pair of ``cls.__bases__`` where one base is a PROPER superclass of another.

    ``__bases__`` and not ``__mro__``: the question is what the emitter WROTE, and the
    linearisation has already resolved away the redundancy by the time it is an MRO.

    ``accepted`` is the half that says which of the two outcomes this pair is -- the
    superclass named after its subclass linearises, named before it does not -- and it is
    read off the two bases' POSITIONS in the list rather than from Python's verdict,
    because a class this instrument can reach was accepted by construction.
    """
    bases = cls.__bases__
    found: list[dict[str, Any]] = []
    for i, one in enumerate(bases):
        for j, other in enumerate(bases):
            if i == j or one is other:
                continue
            if not (issubclass(other, one) and one is not other):
                continue
            found.append(
                {
                    "subsumed": f"{one.__module__}.{one.__qualname__}",
                    "subsumed_at": i,
                    "by": f"{other.__module__}.{other.__qualname__}",
                    "by_at": j,
                    "accepted": j < i,
                }
            )
    return found


def _walk(root: str) -> tuple[list[dict[str, Any]], list[dict[str, str]], int, int]:
    """Every class the tree under ``root`` declares, graded; and every module that raised."""
    package = importlib.import_module(root)
    rows: list[dict[str, Any]] = []
    unimportable: list[dict[str, str]] = []
    classes = 0
    modules = 0
    for found in pkgutil.walk_packages(package.__path__, root + "."):
        modules += 1
        try:
            module = importlib.import_module(found.name)
        except Exception as raised:  # noqa: BLE001 -- the message IS the finding
            unimportable.append(
                {
                    "module": found.name,
                    "raised": type(raised).__name__,
                    "message": str(raised).strip().splitlines()[0][:300],
                }
            )
            continue
        for word, held in vars(module).items():
            if not isinstance(held, type) or held.__module__ != found.name:
                continue
            if word != held.__name__:
                continue
            classes += 1
            pairs = _redundant(held)
            if not pairs:
                continue
            ref = getattr(held, "__adcp_schema__", None)
            rows.append(
                {
                    "module": found.name,
                    "name": word,
                    "document": getattr(ref, "document", ""),
                    "pointer": getattr(ref, "pointer", ""),
                    "bases": [f"{b.__module__}.{b.__qualname__}" for b in held.__bases__],
                    "pairs": pairs,
                }
            )
    return rows, unimportable, classes, modules


def _main() -> int:
    parse = argparse.ArgumentParser(description=__doc__)
    parse.add_argument("--tree", default=SCHEMAS, help="the emitted package to range over")
    parse.add_argument("--out", type=pathlib.Path, default=OUT)
    parse.add_argument("--report", action="store_true", help="print every row, not a summary")
    ns = parse.parse_args()

    rows, unimportable, classes, modules = _walk(ns.tree)
    pairs = [p for row in rows for p in row["pairs"]]
    refused = [p for p in pairs if not p["accepted"]]

    print(f"tree                                 {ns.tree}")
    print(f"modules walked                       {modules:5d}")
    print(f"  ... unimportable                   {len(unimportable):5d}")
    print(f"classes declared                     {classes:5d}")
    print(f"  ... naming a base another base inherits {len(rows):5d}")
    print(f"redundant base pairs                 {len(pairs):5d}")
    print(f"  ... superclass named AFTER its subclass (accepted, latent) {len(pairs) - len(refused):5d}")
    print(f"  ... superclass named BEFORE it          (would refuse)     {len(refused):5d}")

    for one in unimportable[:20]:
        print(f"  UNIMPORTABLE {one['module']}: {one['raised']}: {one['message']}")
    if len(unimportable) > 20:
        print(f"  ... and {len(unimportable) - 20} more")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "bases.json").write_text(
        json.dumps(
            {
                "tree": ns.tree,
                "modules": modules,
                "unimportable": unimportable,
                "classes": classes,
                "classes_with_a_redundant_base": len(rows),
                "pairs": len(pairs),
                "pairs_accepted": len(pairs) - len(refused),
                "pairs_that_would_refuse": len(refused),
                "rows": rows,
            },
            indent=1,
            default=str,
        ),
        encoding="utf-8",
    )
    print(f"\nwritten: {(ns.out / 'bases.json').relative_to(REPO)}")

    if ns.report:
        for row in rows:
            print(f"\n{row['module']}.{row['name']}  {row['document']}{row['pointer']}")
            print(f"  bases: {', '.join(row['bases'])}")
            for pair in row["pairs"]:
                order = "accepted" if pair["accepted"] else "WOULD REFUSE"
                print(f"  {pair['subsumed']} is already inherited by {pair['by']}  [{order}]")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
