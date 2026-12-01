"""Which of upstream's PUBLISHED names the mapping table answers for, and which it does not.

**THE POPULATION IS WHAT UPSTREAM PUBLISHES, AND NOTHING ELSE.** Measured on
2026-11-22: upstream declares ``__all__`` in 258 modules naming **5,312 distinct
words**, while a walk of every declaration in its tree reaches **11,710**. The
difference is upstream's own internals -- private modules, inner nodes, ``bundled/``
inlined copies, generator ordinals -- and asking "where is our version of this" about
a word nobody publishes produces a backlog that was never work. That mistake was made
here: 3,775 names were reported as unresolved against a population twelve times too
large, and the figure reached the owner four times before anyone asked what it was
over.

So this module answers one question over one population, and writes the answer where
the rest of the machinery writes: ``test-results/published-gap/``.

**A ROW IS ONE (MODULE, NAME) PAIR AND A SUBJECT IS NOT A ROW.** ``CreditLimit`` is
published at seven upstream addresses -- ``adcp.types``, ``adcp.types.aliases``,
``adcp.types.domains.account``, ``…account.sync_accounts_response``,
``adcp.types.domains.core``, ``…core.account`` and ``adcp.types.seller`` -- for ONE
class of ours, ``_schemas.core.account.CreditLimit``. Three of those rows carry the
target, four carry none, and the verdict column disagrees with itself across them
because it is computed per address. Counting rows therefore over-counts the work by
however many addresses upstream re-exports each subject from, which is why
:func:`gap` reports subjects beside names and never names alone.

**AND A STEM IS THE UNIT OF WORK.** Upstream keeps a semantic name and one or more
ordinal names for one class -- ``SyncCatalogsResponse1`` and
``SyncCatalogsSuccessResponse`` both mean our ``SyncCatalogsSuccess`` -- so
``AcceptProposalResponse`` plus its six ordinals is one decision, not seven.
:func:`clusters` groups on the stem for that reason, and the 2026-11-22 run put 689
unmapped names into 366 stems, of which 53 carry more than one name.
"""

from __future__ import annotations

import argparse
import ast
import collections
import csv
import json
import pathlib
import re
import subprocess
import sys

#: Where this writes, beside every other instrument's artifacts.  Never ``/tmp``: a
#: measurement that lives in a scratch directory cannot be re-read by the next reader
#: and cannot be diffed against the last run.
OUT = pathlib.Path("test-results/published-gap")

#: Upstream 9.6.1 in this repository's own history, so phase 1 needs no wheel and no
#: network.  ``git archive`` into a scratch tree is 2.5 minutes and is the whole setup.
UPSTREAM_REV = "4ed0bce87"

#: ``bundled/`` holds inlined copies of documents the bundle already states elsewhere,
#: so a name reached through it is the same subject twice and would double every count.
SKIP = "/bundled/"


def published(src: pathlib.Path) -> dict[str, list[str]]:
    """Every word upstream declares in an ``__all__``, to the modules declaring it.

    Read by ``ast`` rather than by import: importing upstream's tree requires upstream
    on the path and gives one answer per interpreter, while the declaration is a fact
    about the file and is the same answer every time.  A module with no ``__all__``
    publishes nothing by this reading, which is the correct reading -- deriving the
    list from whatever a module happens to bind would advertise every helper and every
    imported symbol, and ``constraints.py`` alone binds 238 public names that were
    never on the flat surface.
    """
    out: dict[str, list[str]] = collections.defaultdict(list)
    for path in sorted(src.rglob("*.py")):
        if SKIP in str(path):
            continue
        try:
            tree = ast.parse(path.read_text())
        except (SyntaxError, UnicodeDecodeError):
            continue
        module = str(path.relative_to(src)).removesuffix(".py").replace("/", ".")
        module = module.removesuffix(".__init__")
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            if not any(getattr(t, "id", "") == "__all__" for t in node.targets):
                continue
            for element in getattr(node.value, "elts", ()):
                if isinstance(element, ast.Constant) and isinstance(element.value, str):
                    out[element.value].append(module)
    return dict(out)


def table(path: pathlib.Path) -> list[dict[str, str]]:
    """The mapping table's rows, comments dropped."""
    lines = (line for line in path.read_text().splitlines() if not line.startswith("#"))
    return list(csv.DictReader(lines, delimiter="\t"))


def gap(pub: dict[str, list[str]], rows: list[dict[str, str]]) -> dict:
    """The three populations, by name AND by subject.

    ``mapped`` is a name some row carries a target for.  ``unmapped`` is a name the
    table holds and no row carries a target for -- the real residue.  ``absent`` is a
    name the table never saw, and on the 2026-11-22 run those were upstream's RUNTIME
    surface, not its schema surface: ``ADCPClient``, ``A2AAdapter``,
    ``ADCPAuthenticationError``, ``ADCPHandler`` and their kin. None is emitted from any
    document and none was ever a candidate for a type mapping, which is why they are
    reported separately rather than counted as missing.
    """
    targets: dict[str, set[str]] = collections.defaultdict(set)
    seen: set[str] = set()
    for row in rows:
        name = row["name"]
        if name not in pub:
            continue
        seen.add(name)
        if row.get("target"):
            targets[name].add(row["target"])

    mapped = {n for n in pub if targets.get(n)}
    unmapped = {n for n in pub if n in seen and not targets.get(n)}
    absent = set(pub) - seen

    reverse: dict[str, set[str]] = collections.defaultdict(set)
    for name, group in targets.items():
        for target in group:
            reverse[target].add(name)

    return {
        "published_names": len(pub),
        "published_modules": len({m for ms in pub.values() for m in ms}),
        "mapped": sorted(mapped),
        "unmapped": sorted(unmapped),
        "absent": sorted(absent),
        "our_targets": len(reverse),
        "one_to_many_targets": sorted(t for t, names in reverse.items() if len(names) > 1),
    }


def clusters(names: list[str]) -> list[dict]:
    """``names`` grouped by stem, longest group first.

    The stem is the name with a trailing ordinal removed, because that ordinal is
    upstream's generator position and carries no meaning our tree can match -- their
    ``BuildCreativeResponse2`` leads with ``errors`` and is the error branch while our
    branch at position 2 is ``BuildCreativeMultiSuccess``, so a positional match binds
    the error word to the success class.  Grouping on the stem makes one decision per
    subject; deciding it still needs the BODY read, never the number.
    """
    grouped: dict[str, list[str]] = collections.defaultdict(list)
    for name in names:
        grouped[re.sub(r"\d+$", "", name)].append(name)
    return [
        {"stem": stem, "names": sorted(group)}
        for stem, group in sorted(grouped.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]


def _upstream(rev: str) -> pathlib.Path:
    """Upstream's ``src/adcp`` at ``rev``, extracted under :data:`OUT`.

    Under ``test-results/`` and not a ``mktemp`` directory, so a reader can see which
    revision a run measured and a second run can be diffed against the first.
    """
    dest = OUT / f"upstream-{rev}"
    if not (dest / "src" / "adcp").is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        archive = subprocess.run(
            ["git", "archive", rev, "src/adcp"], capture_output=True, check=True
        )
        subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout, check=True)
    return dest / "src" / "adcp"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", type=pathlib.Path, default=pathlib.Path("survey/adapter-surface-9.6.1.tsv"))
    parser.add_argument("--rev", default=UPSTREAM_REV)
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    args = parser.parse_args(argv)

    src = _upstream(args.rev)
    pub = published(src)
    rows = table(args.table)
    answer = gap(pub, rows)
    answer["unmapped_clusters"] = clusters(answer["unmapped"])
    answer["rev"] = args.rev
    answer["table"] = str(args.table)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "gap.json").write_text(json.dumps(answer, indent=1))
    (args.out / "clusters.json").write_text(json.dumps(answer["unmapped_clusters"], indent=1))

    multi = [c for c in answer["unmapped_clusters"] if len(c["names"]) > 1]
    print(f"upstream {args.rev}: {answer['published_names']} published names "
          f"in {answer['published_modules']} modules")
    print(f"  mapped                  {len(answer['mapped']):>5}")
    print(f"  in table, no target     {len(answer['unmapped']):>5}  "
          f"in {len(answer['unmapped_clusters'])} stems, {len(multi)} of them multi-name")
    print(f"  not in the table        {len(answer['absent']):>5}  "
          f"(upstream's runtime surface, not its schema surface)")
    print(f"  our targets reached     {answer['our_targets']:>5}")
    print(f"  targets with >1 name    {len(answer['one_to_many_targets']):>5}  "
          f"<- the 1:N the aliasing layer consumes")
    print(f"written: {args.out}/gap.json, {args.out}/clusters.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
