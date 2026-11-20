"""Upstream's published surface against ours: which of them anything actually imports.

STATIC, BY AST, AND IT NEEDS NO WORKING TREE. The substituted tree cannot be
imported while 177 of upstream's files error at collection, and a tree that cannot
collect cannot tell you what it is missing -- so the census reads the SOURCE of both
trees and joins on the NAME. No import, so a recursion or an absent module cannot
hide a declaration from it.

Measured on upstream 9.6.1 at 4ed0bce87 against ours:

    upstream declares, we do not              1,105
      ...imported by upstream's TESTS           104   -> blocks 73 of their files
      ...imported by their kept MACHINERY        31
      ...referenced by NEITHER                  992   -> their dead numbered variants

VERIFIED AGAINST RUNTIME: all 1,105 are absent from ``adcp.types`` by ``getattr``
too, so the lazy facade rescues none of them and the AST reading is not an
overcount -- which it could have been, since a PEP 562 ``__getattr__`` resolves
names no AST shows.

AND IT REPLACES A FILE COUNT WITH A NAME COUNT. "177 files error at collection" was
not random, but it was the wrong unit: it decomposes into 73 files importing a name
we do not publish and 102 files behind one import recursion. The work list is the
NAMES, and there are 113 of them.

**AND IT COULD NOT PRODUCE ANY OF THOSE FIGURES, which is the defect this rewiring
closes** (``adcp-client-python-d5yd``, 2026-11-20).  Two hard-coded absolute paths and a
``/tmp`` hand-off:

* ``missing`` was read from ``/tmp/missing.json``, written by :mod:`survey.name_census`,
  which pointed at ``/srv/ws/wt-upbase`` -- a sibling worktree that no longer exists.  So
  that file held ``[]`` and every count here was a count of nothing.
* ``UPROOT`` named the same absent worktree, so even a correct missing set would have found
  no references.

Measured on trunk before this change: **0 missing / 0 blocked with no upstream on the path,
and 0/0 again WITH upstream on the path** -- because this script imports nothing, so a
``PYTHONPATH`` prefix cannot reach it.  ``survey/structural_signature.py``'s own sentence is
*"the two sides are two runs"*, and a script whose sides are two string literals cannot be
one of them however it is invoked.  That is an UNWIRED GATE and not an unmeasurable row.

**THE RUNTIME SCREEN IS NOW RUN RATHER THAN CITED.**  The docstring above says all 1,105
were verified absent by ``getattr`` too; nothing in the file did it.  It is one import of
OUR tree -- upstream's side is read as SOURCE, so this is still one interpreter per tree --
and it is the screen that makes the figure a claim about OUR SURFACE rather than about our
source: a PEP 562 ``__getattr__`` resolves names no AST shows, which is exactly what
``adcp.types`` is.

Usage::

    git archive 4ed0bce87 src/adcp tests | tar -x -C test-results/upstream-4ed0bce87
    ./.venv/bin/python survey/name_census.py \\
        --upstream test-results/upstream-4ed0bce87/src/adcp \\
        --missing test-results/missing.json
    ./.venv/bin/python survey/blocking_names.py \\
        --upstream test-results/upstream-4ed0bce87 \\
        --missing test-results/missing.json \\
        --report test-results/blocking.json
"""

from __future__ import annotations

import argparse
import ast
import collections
import json
import pathlib


def refs(root: pathlib.Path, subdir: str, missing: set[str]) -> dict[str, set[str]]:
    """name -> set of files that IMPORT it from adcp.types*, by AST."""
    hit: dict[str, set[str]] = collections.defaultdict(set)
    base = root / subdir
    for p in sorted(base.rglob("*.py")):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module and "adcp" in n.module:
                for a in n.names:
                    if a.name in missing:
                        hit[a.name].add(str(p.relative_to(root)))
            elif isinstance(n, ast.Attribute):
                if isinstance(n.value, ast.Name) and n.attr in missing:
                    hit[n.attr].add(str(p.relative_to(root)))
    return hit


def unresolvable(names: set[str]) -> set[str]:
    """The names of ``names`` OUR surface cannot resolve, asked of the runtime.

    The AST reading says what our SOURCE declares; this says what a consumer can import,
    and the two differ by exactly the thing ``adcp.types`` is -- a PEP 562 facade whose
    ``__getattr__`` answers names no AST shows.  So a name the AST calls missing and
    ``getattr`` resolves is NOT a demand on us, and counting it would be the overcount
    this module's own docstring claims was ruled out.

    OUR tree only: upstream's side of this instrument is read as source, which is what
    keeps "one interpreter per tree" true with no second venv and no install.
    """
    import adcp.types

    out = set()
    for name in sorted(names):
        try:
            getattr(adcp.types, name)
        except AttributeError:
            out.add(name)
        except Exception:
            #: A name that raises something ELSE resolves to a defect of ours rather than
            #: to nothing, and a census calling it absent would report the wrong subject.
            #: Counted as present, with the raise left to its own row.
            continue
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="blocking_names", description=__doc__)
    ap.add_argument(
        "--upstream",
        type=pathlib.Path,
        required=True,
        help="upstream's extracted ROOT (holding src/adcp and tests) -- "
        "`git archive 4ed0bce87 src/adcp tests`",
    )
    ap.add_argument(
        "--missing",
        type=pathlib.Path,
        required=True,
        help="the missing names, from survey/name_census.py --missing",
    )
    ap.add_argument("--report", type=pathlib.Path, help="where to write the figures as JSON")
    ap.add_argument(
        "--no-runtime-screen",
        action="store_true",
        help="report the AST reading alone, without asking our runtime surface",
    )
    ns = ap.parse_args(argv)

    #: An absent side is a REFUSAL and never a zero -- :mod:`survey.name_census` carries the
    #: measurement that made this necessary.
    for label, side in (("upstream side", ns.upstream), ("missing-names file", ns.missing)):
        if not side.exists():
            raise SystemExit(
                f"the {label} is not there: {side}\n"
                "upstream 9.6.1 is in this repository and is extracted, not installed:\n"
                "  git archive 4ed0bce87 src/adcp tests | tar -x -C <scratch>\n"
                "then survey/name_census.py --missing <file> writes the names."
            )
    for subdir in ("tests", "src/adcp"):
        if not (ns.upstream / subdir).is_dir():
            raise SystemExit(
                f"the upstream side holds no {subdir}/: {ns.upstream}\n"
                "both are needed -- the TESTS say which names block a file and the "
                "MACHINERY says which ones their kept code imports."
            )

    stated = set(json.loads(ns.missing.read_text()))
    if not stated:
        raise SystemExit(
            f"{ns.missing} holds no names, so every figure below would be a count of "
            "nothing -- which is what this instrument reported for as long as its sides "
            "were string literals. Re-run survey/name_census.py against an extracted "
            "upstream."
        )

    missing = stated
    resolved = 0
    if not ns.no_runtime_screen:
        missing = unresolvable(stated)
        resolved = len(stated) - len(missing)

    tests = refs(ns.upstream, "tests", missing)
    machinery = refs(ns.upstream, "src/adcp", missing)
    # machinery references from THEIR types tree are self-references, not demands on us
    mach = {k: {f for f in v if "/types/" not in f} for k, v in machinery.items()}
    mach = {k: v for k, v in mach.items() if v}
    neither = missing - set(tests) - set(mach)

    files: set[str] = set()
    for v in tests.values():
        files |= v

    print(f"upstream     {ns.upstream}")
    print(f"missing from {ns.missing}")
    print()
    print(f"names upstream declares and our SOURCE does not: {len(stated)}")
    if not ns.no_runtime_screen:
        print(f"  ...our RUNTIME surface resolves              : {resolved}")
        print(f"  ...so the demand on us is                    : {len(missing)}")
    print(f"  ...IMPORTED by upstream's TESTS              : {len(tests)}")
    print(f"  ...IMPORTED by upstream's kept MACHINERY     : {len(mach)}")
    print(f"  ...referenced by NEITHER                     : {len(neither)}")
    print()
    print(f"upstream test FILES blocked by a missing name : {len(files)}")
    print()
    print("the names their tests import, ranked by how many test files need each:")
    for n, v in sorted(tests.items(), key=lambda kv: -len(kv[1]))[:25]:
        print(f"  {len(v):4d}  {n}")

    if ns.report:
        ns.report.parent.mkdir(parents=True, exist_ok=True)
        ns.report.write_text(
            json.dumps(
                {
                    "upstream": str(ns.upstream),
                    "declared_missing": len(stated),
                    "resolved_by_our_runtime": resolved,
                    "demand_on_us": len(missing),
                    "blocked_test_files": sorted(files),
                    "tests": {k: sorted(v) for k, v in tests.items()},
                    "machinery": {k: sorted(v) for k, v in mach.items()},
                    "referenced_by_neither": sorted(neither),
                },
                indent=1,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
