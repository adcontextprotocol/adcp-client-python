"""Upstream's published surface against ours: every name declared in each tree.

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

**THE TWO SIDES ARE TWO TREES, AND BOTH ARE NOW ARGUMENTS** (``adcp-client-python-d5yd``,
2026-11-20).  This script read upstream from ``/srv/ws/wt-upbase``, a sibling worktree that
no longer exists, and ours from ``/srv/ws/adcp-client-python``, the SHARED checkout rather
than the lane's own.  With the first path gone it reported **upstream modules 0,
class-shaped names 0** and wrote an EMPTY missing set -- and then
:mod:`survey.blocking_names`, which read that file, reported 0 missing and 0 blocked.  So
the figure ``fwvm`` and ``qv1a`` are recorded under was unobtainable by either script,
however they were invoked: a hard-coded absolute path is not a side.

``survey/structural_signature.py``'s docstring carries the recipe this takes, and the one
thing it says about the upstream side is the one thing that was missing here::

    git archive 4ed0bce87 src/adcp | tar -x -C $SCRATCH

-- "upstream 9.6.1 IS in this repository", so the side is an EXTRACTION and never an
install.  ``--upstream`` is where it was extracted; ``--ours`` defaults to the tree this
file lives in, so a lane measures its OWN checkout unless it says otherwise.

Usage::

    git archive 4ed0bce87 src/adcp tests | tar -x -C test-results/upstream-4ed0bce87
    ./.venv/bin/python survey/name_census.py \\
        --upstream test-results/upstream-4ed0bce87/src/adcp \\
        --missing test-results/missing.json --extra test-results/extra.json
"""

from __future__ import annotations

import argparse
import ast
import json
import pathlib

#: This file's own repository root, which is what makes ``--ours`` a default rather than a
#: hard-coded path.  ``survey/`` is a top-level directory of the checkout, so the parent of
#: this file's parent is the root of whatever worktree the script was run from -- the one
#: the lane is measuring.  The old spelling named ``/srv/ws/adcp-client-python`` outright
#: and so measured the SHARED checkout from every worktree, which is the same hazard the
#: editable ``.pth`` has and which ``CLAUDE.md`` records twice.
ROOT = pathlib.Path(__file__).resolve().parent.parent


def declared(root: pathlib.Path, label: str) -> dict[str, set[str]]:
    """Every class and module-scope binding, per module, by AST. No import, so a
    recursion or a missing module cannot hide a name."""
    out: dict[str, set[str]] = {}
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root).as_posix()
        mod = rel.removesuffix(".py").removesuffix("/__init__").replace("/", ".")
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except Exception:
            out.setdefault(mod, set())
            continue
        names = set()
        for n in tree.body:
            if isinstance(n, ast.ClassDef):
                names.add(n.name)
            elif isinstance(n, ast.Assign):
                names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
            elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                names.add(n.target.id)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    if a.asname:  # `X as X` is PEP 484 re-export
                        names.add(a.asname)
        out[mod] = names
    return out


def flat(d: dict[str, set[str]]) -> set[str]:
    s: set[str] = set()
    for names in d.values():
        s |= names
    return {n for n in s if not n.startswith("_") and n[:1].isupper()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="name_census", description=__doc__)
    ap.add_argument(
        "--upstream",
        type=pathlib.Path,
        required=True,
        help="upstream's extracted adcp package -- `git archive 4ed0bce87 src/adcp`",
    )
    ap.add_argument(
        "--ours",
        type=pathlib.Path,
        default=ROOT / "src" / "adcp",
        help="our adcp package; defaults to the checkout this script lives in",
    )
    ap.add_argument("--missing", type=pathlib.Path, help="where to write the missing names")
    ap.add_argument("--extra", type=pathlib.Path, help="where to write the names only we have")
    ns = ap.parse_args(argv)

    #: **A SIDE THAT IS NOT THERE IS A REFUSAL AND NEVER A ZERO**, which is the whole of
    #: what made this instrument unable to answer: an absent tree read as "no names" is a
    #: figure, and a wrong one, where an absent tree is the absence of a measurement.
    for label, side in (("upstream", ns.upstream), ("ours", ns.ours)):
        if not side.is_dir():
            raise SystemExit(
                f"the {label} side is not a directory: {side}\n"
                "upstream 9.6.1 is in this repository and is extracted, not installed:\n"
                "  git archive 4ed0bce87 src/adcp | tar -x -C <scratch>"
            )

    up, ours = declared(ns.upstream, "upstream"), declared(ns.ours, "ours")
    upn, ourn = flat(up), flat(ours)
    print(f"upstream {ns.upstream}")
    print(f"ours     {ns.ours}")
    print()
    print(f"upstream modules {len(up):5d}   class-shaped names {len(upn):6d}")
    print(f"ours     modules {len(ours):5d}   class-shaped names {len(ourn):6d}")
    print()
    missing = sorted(upn - ourn)
    extra = sorted(ourn - upn)
    print(f"upstream declares, we do NOT  : {len(missing)}")
    print(f"we declare, upstream does not : {len(extra)}")
    print(f"both                          : {len(upn & ourn)}")
    if ns.missing:
        ns.missing.parent.mkdir(parents=True, exist_ok=True)
        ns.missing.write_text(json.dumps(missing, indent=0))
    if ns.extra:
        ns.extra.parent.mkdir(parents=True, exist_ok=True)
        ns.extra.write_text(json.dumps(extra, indent=0))
    print()
    print("first 30 of the missing:")
    for n in missing[:30]:
        print("   ", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
