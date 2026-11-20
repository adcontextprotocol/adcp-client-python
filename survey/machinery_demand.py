"""What upstream's KEPT MACHINERY imports from their generated tree, and what we resolve.

**THE UNIT IS A (module, name) PAIR AT MODULE SCOPE**, which is the whole reason this
instrument exists beside :mod:`survey.blocking_names`.  That one asks "which names does
upstream declare that we do not", over their whole package and their tests.  This one asks
``adcp-client-python-fwvm``'s question, which is narrower and differently shaped:

    the 41 kept machinery modules import N (module, name) pairs from
    ``adcp.types.domains.**`` AT MODULE SCOPE; how many of those names does OUR surface
    resolve?

The two numbers are not interchangeable and reading one as the other is the mistake
``survey/structural_signature.py``'s docstring records costing "findings in one session,
all of them a name count read as an object count".  A pair is a DEMAND SITE: because the
import is at module scope, one absent name takes the whole module and every flat name it
carried, which is why the row counts sites rather than names.

**WHY IT NEEDED WRITING AT ALL** (``adcp-client-python-d5yd``).  ``fwvm`` records its
census as "by AST over the 41 kept machinery modules plus live resolution" and no file in
``survey/`` does that: :mod:`survey.blocking_names` reads names rather than pairs, scans
``tests/`` and the whole package rather than the machinery, and -- until it was rewired --
read both of its sides from absolute paths into a worktree that no longer exists.  So the
row's figure had no instrument, which is an UNWIRED GATE and not an unmeasurable row.

**THE TWO SIDES ARE TWO TREES, and only one of them is imported.**  Upstream's side is read
as SOURCE by AST, so their 177 collection errors cannot hide a demand site and no second
interpreter is needed; ours is read by ``getattr`` on the live surface, because what the row
asks is whether a CONSUMER can import the name and ``adcp.types`` is a PEP 562 facade whose
``__getattr__`` answers names no AST shows.  That is "one interpreter per tree" with the
upstream tree needing none.

Usage::

    git archive 4ed0bce87 src/adcp | tar -x -C test-results/upstream-4ed0bce87
    ./.venv/bin/python survey/machinery_demand.py \\
        --upstream test-results/upstream-4ed0bce87/src/adcp \\
        --report test-results/machinery-demand.json
"""

from __future__ import annotations

import argparse
import ast
import collections
import json
import pathlib

#: The import prefix the row's question is about: upstream's own GENERATED tree.  A pair
#: whose module is anything else is not a demand on the surface this project emits.
GENERATED = "adcp.types.domains"

#: Upstream's eager restatement of their whole generated tree.  ``fwvm`` excludes it from
#: the BLOCKING number and says why -- it "is needed by nothing else" -- so the figure is
#: reported both ways rather than one way with a footnote.
RESTATEMENT = "types/_generated.py"


def demands(root: pathlib.Path) -> dict[tuple[str, str], set[str]]:
    """``(module, name) -> the machinery files that import it at MODULE SCOPE``.

    ``tree.body`` and not ``ast.walk``: a function-scope import fails when it is CALLED and
    a module-scope one fails at IMPORT, taking the module and everything it published with
    it.  That difference is the row's whole subject, so the reading has to keep it.

    Upstream's own generated tree is not machinery and is excluded: a reference from
    ``types/domains/`` into ``types/domains/`` is their generator talking to itself.
    """
    out: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for p in sorted((root / "types").rglob("*.py")):
        rel = p.relative_to(root).as_posix()
        if rel.startswith("types/domains/"):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module:
                if not node.module.startswith(GENERATED):
                    continue
                for alias in node.names:
                    out[(node.module, alias.name)].add(rel)
    return out


def resolved(names: set[str]) -> set[str]:
    """The names OUR flat surface resolves, by ``getattr`` on the live package.

    The flat surface and not the domain path, because the row's own sentence is "resolve
    through our surface" and the module side of the pair is UPSTREAM's path -- a path this
    project does not have and is not claiming to: ``docs/plan/rebuild-plan.md`` §1 puts a
    document's class at ``adcp.types.<domain>`` and reading 10 puts every upstream spelling
    on the flat namespace.  So the question a pair asks us is whether the NAME is reachable,
    and ``adcp.types`` is where this project answers it.
    """
    import adcp.types

    out = set()
    for name in sorted(names):
        try:
            getattr(adcp.types, name)
        except AttributeError:
            continue
        except Exception:
            #: A name that raises something else RESOLVES to a defect of ours rather than
            #: to nothing; counted present, with the raise left to its own row.
            pass
        out.add(name)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="machinery_demand", description=__doc__)
    ap.add_argument(
        "--upstream",
        type=pathlib.Path,
        required=True,
        help="upstream's extracted adcp package -- `git archive 4ed0bce87 src/adcp`",
    )
    ap.add_argument("--report", type=pathlib.Path, help="where to write the figures as JSON")
    ns = ap.parse_args(argv)
    if not (ns.upstream / "types").is_dir():
        raise SystemExit(
            f"the upstream side holds no types/: {ns.upstream}\n"
            "upstream 9.6.1 is in this repository and is extracted, not installed:\n"
            "  git archive 4ed0bce87 src/adcp | tar -x -C <scratch>"
        )

    sites = demands(ns.upstream)
    wanted = {name for _module, name in sites}
    carried = resolved(wanted)
    absent_pairs = {pair for pair in sites if pair[1] not in carried}

    #: The blocking figure the row names: every machinery module EXCEPT upstream's own
    #: restatement of their generated tree.
    blocking_pairs = {
        pair for pair in absent_pairs if sites[pair] - {RESTATEMENT}
    }
    blocking_names = {name for _m, name in blocking_pairs}
    by_file: collections.Counter[str] = collections.Counter()
    for pair in absent_pairs:
        for f in sites[pair]:
            by_file[f] += 1

    print(f"upstream {ns.upstream}")
    print()
    print(
        f"(module, name) pairs the kept machinery imports from {GENERATED}.**: {len(sites)}"
    )
    print(f"  distinct names                                                  : {len(wanted)}")
    print(f"  ...our surface RESOLVES                                         : {len(carried)}")
    print(f"  ...ABSENT, as pairs                                             : "
          f"{len(absent_pairs)}")
    print(f"  ...ABSENT, as distinct names                                    : "
          f"{len(wanted - carried)}")
    print()
    print(f"excluding {RESTATEMENT} (upstream's own restatement):")
    print(f"  absent pairs                                                    : "
          f"{len(blocking_pairs)}")
    print(f"  over DISTINCT names                                             : "
          f"{len(blocking_names)}")
    print()
    print("machinery modules by absent pairs:")
    for f, c in by_file.most_common(15):
        print(f"  {c:6}  {f}")

    if ns.report:
        ns.report.parent.mkdir(parents=True, exist_ok=True)
        ns.report.write_text(
            json.dumps(
                {
                    "upstream": str(ns.upstream),
                    "pairs": len(sites),
                    "distinct_names": len(wanted),
                    "resolved_by_our_surface": len(carried),
                    "absent_pairs": len(absent_pairs),
                    "absent_names": len(wanted - carried),
                    "blocking_pairs_excluding_restatement": len(blocking_pairs),
                    "blocking_names_excluding_restatement": sorted(blocking_names),
                    "absent_pairs_by_machinery_file": dict(by_file.most_common()),
                },
                indent=1,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
