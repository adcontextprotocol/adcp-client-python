"""Every ``(module, name)`` any upstream file asks of an ``adcp.types*`` path, resolved live.

**THE UNIT IS A PAIR AND THE RESOLUTION IS ``ImportFrom``'s REAL THREE STEPS**, which is
``adcp-client-python-qv1a``'s census and is a third question again -- neither
:mod:`survey.name_census`'s "which names does upstream declare that we do not" nor
:mod:`survey.machinery_demand`'s "which pairs does their MACHINERY ask of their GENERATED
tree".  The three populations give three different numbers and reading one as another is the
mistake ``survey/structural_signature.py``'s docstring records as "findings in one session,
all of them a name count read as an object count".

    every (module, name) any upstream file under src/adcp/ or tests/ asks of any
    adcp.types* path, resolved live through ImportFrom's real three-step semantics

``from M import N`` is three steps and not one: import ``M``, take ``N`` as an ATTRIBUTE of
it, and failing that import the SUBMODULE ``M.N``.  A census asking only the second step
undercounts what resolves -- which matters here more than anywhere, because ``adcp.types``
is a PEP 562 facade whose ``__getattr__`` answers the second step for thousands of names and
whose last clause performs the third itself (``adcp/types/__init__.py``: "A SUBMODULE OF
OURS IS THE IMPORT SYSTEM'S OWN THIRD STEP").

**WHY IT NEEDED WRITING** (``adcp-client-python-d5yd``).  ``qv1a`` is recorded as measured
by ``survey/name_census.py``, which reads SOURCE declarations by AST and resolves nothing:
it cannot produce a pair count, a live resolution or a blocked-file count, and with its
upstream path pointing at a deleted worktree it reported ``upstream modules 0,
class-shaped names 0``.  An UNWIRED GATE, not an unmeasurable row.

**ONE INTERPRETER PER TREE, with the upstream tree needing none.**  Their side is read as
SOURCE by AST, so their 177 collection errors cannot hide a demand; ours is the live
package, because "resolved live" is the row's own wording and a facade is the one thing a
static reading cannot answer for.

Usage::

    git archive 4ed0bce87 src/adcp tests | tar -x -C test-results/upstream-4ed0bce87
    ./.venv/bin/python survey/import_demand.py \\
        --upstream test-results/upstream-4ed0bce87 \\
        --report test-results/import-demand.json
"""

from __future__ import annotations

import argparse
import ast
import collections
import importlib
import json
import pathlib

#: The import prefix the row's question is about: ANY ``adcp.types`` path, which is what
#: makes this population wider than :mod:`survey.machinery_demand`'s.
TYPES = "adcp.types"

MISS = object()


def asked(
    root: pathlib.Path, subdirs: tuple[str, ...], their_types: bool = False
) -> dict[tuple[str, str], set[str]]:
    """``(module, name) -> the upstream files that ask for it``, over ``subdirs``.

    Every ``ImportFrom`` and not only the module-scope ones, because the row's word is
    "asks": a function-scope import is a demand on us that fails when it is CALLED, which is
    the shape ``adcp/types/__init__.py`` records as the one no collection error can show you
    ("a FUNCTION-scope ``from adcp.types import SyncCreativeResult`` ... which no import and
    no collection error can show you because it waits for a caller").

    **AND UPSTREAM'S OWN ``types/`` TREE IS EXCLUDED BY DEFAULT, WHICH IS WHAT MAKES THIS
    THE ROW'S POPULATION AND NOT A WIDER ONE.**  A line in ``src/adcp/types/`` importing
    from ``adcp.types.*`` is their generator and their aggregators talking to themselves,
    not a demand on this project's surface -- the same exclusion
    :mod:`survey.machinery_demand` makes for the same reason.  The two readings were
    measured side by side and the default is the one that reproduces ``qv1a``'s stated
    population TO THE DIGIT:

    =========================  ======  ============  =============
    population                  asked   unresolved    files blocked
    =========================  ======  ============  =============
    excluding their ``types/``  1,211            151             75
    including it                6,195          2,372            121
    =========================  ======  ============  =============

    1,211 is the row's own figure, and 963 of the difference is
    ``adcp.types._eager`` -- upstream's eager aggregator, which this project deliberately
    does not have.  So the wider reading is available behind ``--their-types`` and is a
    DIFFERENT question, not a better answer to this one.
    """
    out: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for subdir in subdirs:
        base = root / subdir
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.py")):
            rel = p.relative_to(root).as_posix()
            if not their_types and "/types/" in f"/{rel}":
                continue
            try:
                tree = ast.parse(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    if node.module != TYPES and not node.module.startswith(f"{TYPES}."):
                        continue
                    for alias in node.names:
                        if alias.name == "*":
                            continue
                        out[(node.module, alias.name)].add(rel)
    return out


def resolves(module: str, name: str) -> bool:
    """``from module import name`` against OUR tree, by the import system's three steps.

    Step 1 imports the module, step 2 takes the attribute, step 3 imports the submodule.
    An ``ImportError`` at step 1 is a pair whose MODULE we do not carry, which is as much a
    failure of the pair as a missing attribute -- and is reported in the same column,
    because what the row counts is whether upstream's own line would run.
    """
    try:
        held = importlib.import_module(module)
    except Exception:
        return False
    if getattr(held, name, MISS) is not MISS:
        return True
    try:
        importlib.import_module(f"{module}.{name}")
    except Exception:
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="import_demand", description=__doc__)
    ap.add_argument(
        "--upstream",
        type=pathlib.Path,
        required=True,
        help="upstream's extracted ROOT (holding src/adcp and tests) -- "
        "`git archive 4ed0bce87 src/adcp tests`",
    )
    ap.add_argument("--report", type=pathlib.Path, help="where to write the figures as JSON")
    ap.add_argument(
        "--their-types",
        action="store_true",
        help="also count lines inside upstream's own types/ tree -- a WIDER question than "
        "the row's, and :func:`asked` carries both readings' figures",
    )
    ns = ap.parse_args(argv)
    for subdir in ("src/adcp", "tests"):
        if not (ns.upstream / subdir).is_dir():
            raise SystemExit(
                f"the upstream side holds no {subdir}/: {ns.upstream}\n"
                "upstream 9.6.1 is in this repository and is extracted, not installed:\n"
                "  git archive 4ed0bce87 src/adcp tests | tar -x -C <scratch>"
            )

    sites = asked(ns.upstream, ("src/adcp", "tests"), their_types=ns.their_types)
    unresolved = {pair for pair in sites if not resolves(*pair)}
    blocked: set[str] = set()
    for pair in unresolved:
        blocked |= sites[pair]
    by_module: collections.Counter[str] = collections.Counter(
        module for module, _name in unresolved
    )

    print(f"upstream {ns.upstream}")
    print()
    print(
        f"distinct (module, name) pairs asked of {TYPES}* : {len(sites)}"
        + ("  (including their own types/ tree)" if ns.their_types else "")
    )
    print(f"  ...do NOT resolve through our tree            : {len(unresolved)}")
    print(f"  ...upstream FILES blocked by at least one     : {len(blocked)}")
    print()
    print("the upstream module paths the unresolved pairs name:")
    for module, count in by_module.most_common(15):
        print(f"  {count:5}  {module}")

    if ns.report:
        ns.report.parent.mkdir(parents=True, exist_ok=True)
        ns.report.write_text(
            json.dumps(
                {
                    "upstream": str(ns.upstream),
                    "their_types_included": ns.their_types,
                    "pairs_asked": len(sites),
                    "unresolved_pairs": sorted(f"{m}:{n}" for m, n in unresolved),
                    "blocked_files": sorted(blocked),
                    "unresolved_by_module": dict(by_module.most_common()),
                },
                indent=1,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
