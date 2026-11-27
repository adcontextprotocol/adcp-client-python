"""WHY does each approximation say it happened, and how many DISTINCT answers are there?

**THE QUESTION NO INSTRUMENT ANSWERED, AND THE ONE THAT DECIDES WHETHER A TYPED REASON
EARNS ITS PLACE.**  ``Approximation`` carries WHERE (``document``, ``pointer``), WHICH
KEYWORD, WHICH DIRECTION (``kind``), HOW FAR (``rung``) and WHAT WAS DROPPED (``fact``).
The one thing left is WHY, and the question a measurement has to settle before a field is
designed for it is not "how many approximations are there" -- it is **how many distinct
answers the WHY column holds, and whether that column is a function of a column already
present**.  A WHY that is derivable from ``keyword`` adds nothing a consumer can act on;
a WHY that SPLITS one keyword into two answers, or MERGES two keywords into one, is
carrying information no other field holds.

So this groups the population both ways and prints both:

* **by ``keyword`` x WHY** -- a keyword reaching more than one WHY is a split the keyword
  column cannot express, and a WHY reached by more than one keyword is a merge;
* **by WHY alone** -- the distinct-answer count, which is the figure a reason enum's
  member list has to match.

**THE POPULATION IS THE COMMITTED TREE, read with ``ast`` and not by import.**  Every
``Approximation(...)`` call in ``src/adcp/types/_schemas/**/*.py``, which is where
``render.py`` writes the declaration -- onto a class, onto a root model, and beside the
module for an alias or an enumeration.  All three shapes are plain calls, so one walk
reaches them and no shape is special-cased.

``ast`` and not ``import`` for two reasons, and the second is a measured hazard:

* importing the tree builds the pydantic graph, which costs hundreds of MiB and seconds
  (``tests/test_import_memory.py`` is the budget), and this question needs none of it;
* ``emit.emit(...).emitted`` is keyed by DOCUMENT and its values are the JSON SIDECARS,
  not module source, so counting ``class `` or ``Approximation(`` in it answers **0** for
  every document and reads as "the tree is empty".  CLAUDE.md records that trap costing
  three wrong readings in one session.  Reading ``_schemas/<module>.py`` off disk is what
  the emission suite's own round-trip test does and it is what this does.

**``--compile`` MEASURES A FRESH RUN INSTEAD**, which is what makes a before/after pair
takeable without regenerating the committed tree: the compiler's own
``Emitted.approximations`` is the same population one step earlier, so a change to the
minting site can be graded before the tree is rewritten.  The two modes answer the same
question over the same subjects and are reported identically; where they disagree, the
tree is older than the compiler.

Writes ``test-results/approximation-reasons/``.  Never ``/tmp``: a figure with no artifact
is not a measurement, and the whole reason this file exists rather than a heredoc is that
nine of CLAUDE.md's wrong figures were produced in shells that left nothing behind.
"""

from __future__ import annotations

import argparse
import ast
import collections
import csv
import pathlib
import sys

#: Where this writes, beside every other instrument's artifacts.
OUT = pathlib.Path("test-results/approximation-reasons")

#: The emitted tree.  ``_schemas`` and not ``domains``: this is the compiler's own
#: output, and ``domains/`` is the generator's separate tree.
TREE = pathlib.Path("src/adcp/types/_schemas")

#: The fields a row carries.  ``fact`` is DELIBERATELY ABSENT: it is the dropped fact in
#: the document's own spelling and runs to thousands of characters for a union's
#: ``branch_raw``, so carrying it would make the artifact unreadable and answers no part
#: of this question.  ``document`` and ``pointer`` are kept because a WHY with one site is
#: a different finding from a WHY with four hundred, and a reader needs to reach the site.
FIELDS = ("document", "pointer", "keyword", "kind", "rung", "why")

#: The field holding the WHY, in the order they are looked for.  ``reason`` is the typed
#: one and ``attribution`` the free-text one it replaces, so an artifact from either side
#: of that change is readable by this instrument and the two are directly diffable.
#: Looked up rather than assumed, so this does not have to be edited in the same change
#: that moves the field -- which is how an instrument comes to measure the wrong column.
WHY_FIELDS = ("reason", "attribution")


def _literal(node: ast.expr) -> object:
    """The node's value where it is a literal, and a marker where it is not.

    A ``fact`` can be any JSON value and a ``reason`` may be rendered as an enum member
    rather than a bare string once it is typed, so this must not raise on either.
    """
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return ast.unparse(node)


def declarations(tree: pathlib.Path) -> list[dict[str, object]]:
    """Every ``Approximation(...)`` the tree states, as one row each.

    Matched on the CALLED NAME and not on the module it is imported from: ``render.py``
    writes the ``NamedTuple``'s own ``repr``, which names the type and nothing else, so
    the call is always spelled ``Approximation(...)`` with keyword arguments.  A
    positional argument would be missed and SAYS SO rather than being counted as absent
    -- the row carries ``?`` for a field no keyword supplied, which reads as a defect in
    this instrument rather than as a declaration with no WHY.
    """
    rows: list[dict[str, object]] = []
    for path in sorted(tree.rglob("*.py")):
        try:
            parsed = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError) as why:
            print(f"{path}: does not parse ({why})", file=sys.stderr)
            continue
        for node in ast.walk(parsed):
            if not isinstance(node, ast.Call):
                continue
            named = node.func
            if not isinstance(named, ast.Name) or named.id != "Approximation":
                continue
            given = {kw.arg: _literal(kw.value) for kw in node.keywords if kw.arg}
            why = next((given[f] for f in WHY_FIELDS if f in given), "?")
            rows.append(
                {
                    "module": str(path.relative_to(tree)),
                    "document": given.get("document", "?"),
                    "pointer": given.get("pointer", "?"),
                    "keyword": given.get("keyword", "?"),
                    "kind": given.get("kind", "?"),
                    "rung": given.get("rung", "?"),
                    "why": why,
                }
            )
    return rows


def compiled(bundle_dir: pathlib.Path) -> list[dict[str, object]]:
    """The same population one step earlier: a fresh compile's own declarations.

    Imported inside the function so the default (tree) mode needs no compiler import and
    no bundle, which is what keeps this instrument runnable in a second.
    """
    from codegen import bundle as bundle_mod
    from codegen import emit as emit_mod
    from codegen import patch

    built = patch.for_build(bundle_dir)
    out = emit_mod.emit(built, sorted(bundle_mod.portable(built)))
    rows: list[dict[str, object]] = []
    for document, declared in sorted(out.approximations.items()):
        for one in declared:
            held = one._asdict()
            why = next((held[f] for f in WHY_FIELDS if f in held), "?")
            rows.append(
                {
                    "module": document,
                    "document": one.document,
                    "pointer": one.pointer,
                    "keyword": one.keyword,
                    "kind": one.kind,
                    "rung": one.rung,
                    "why": why,
                }
            )
    return rows


def report(rows: list[dict[str, object]], where: str) -> str:
    """The two groupings, as the text an owner reads, and the figure a gate compares.

    Both groupings are printed WHATEVER they are, including a keyword with one WHY and a
    WHY with one keyword, because the finding this instrument exists for is the SHAPE of
    the mapping and a reader cannot see a shape from the interesting half alone.
    """
    by_why = collections.Counter(str(r["why"]) for r in rows)
    pairs = collections.Counter((str(r["keyword"]), str(r["why"])) for r in rows)
    whys_of: dict[str, set[str]] = collections.defaultdict(set)
    keywords_of: dict[str, set[str]] = collections.defaultdict(set)
    for keyword, why in pairs:
        whys_of[keyword].add(why)
        keywords_of[why].add(keyword)

    #: **THE TWO DENOMINATORS, BOTH PRINTED, BECAUSE THEY DIFFER AND THE DIFFERENCE READS
    #: AS A REGRESSION.**  A declaration is rendered onto EVERY class that contains its
    #: node -- ``render.declared_at`` is "every approximation at or INSIDE the node ``ref``
    #: names" -- so a declaration inside a nested class appears on that class and on each
    #: enclosing one.  The compiler's own ``Emitted.approximations`` is one entry per
    #: declaration; the TREE therefore carries more ROWS than there are declarations, and
    #: the ratio is a property of how deeply the bundle nests rather than of anything a
    #: change did.
    #:
    #: Counting rows against declarations is CLAUDE.md's "3,145 emitted names" mistake in
    #: another costume -- bindings counted as classes -- so both figures are stated and the
    #: SITE count is the one two runs are compared on.  Identity is
    #: ``(document, pointer, keyword)``, which is section 8's own identity for a
    #: declaration and the key ``harness.site_of`` yields.
    sites = {(str(r["document"]), str(r["pointer"]), str(r["keyword"])) for r in rows}
    lines = [
        f"{len(rows)} rendered rows over {len(sites)} DISTINCT SITES in {where}, "
        f"{len(by_why)} distinct WHY, {len(whys_of)} distinct keyword",
        "",
        "# a SITE is (document, pointer, keyword).  Compare two runs on the site count:",
        "# the row count also moves with how many classes enclose a declaration.",
        "",
        "# by WHY -- the distinct-answer count a reason enum's members must match",
    ]
    for why, count in by_why.most_common():
        shared = sorted(keywords_of[why])
        lines.append(f"{count:>6}  {why}   [{', '.join(shared)}]")
    lines += [
        "",
        "# by keyword x WHY -- a keyword with >1 WHY is a SPLIT the keyword cannot express",
    ]
    for (keyword, why), count in sorted(pairs.items()):
        lines.append(f"{count:>6}  {keyword} -> {why}")
    lines += [
        "",
        "# the shape of the mapping",
        f"keywords reaching more than one WHY (SPLIT): "
        f"{sorted(k for k, v in whys_of.items() if len(v) > 1)}",
        f"WHYs reached by more than one keyword (MERGE): "
        f"{sorted(w for w, v in keywords_of.items() if len(v) > 1)}",
        "",
        "# by keyword, over SITES -- the one grouping that is comparable ACROSS a change to",
        "# the WHY column, because the keyword does not move when the reason is respelled.",
        "# This is the before/after pair: a keyword whose site count moves is a change to",
        "# what the compiler declares, not to how it spells why.",
    ]
    one_per_site = {(r["document"], r["pointer"], r["keyword"]): r for r in rows}
    per_keyword = collections.Counter(str(r["keyword"]) for r in one_per_site.values())
    for keyword, count in sorted(per_keyword.items()):
        lines.append(f"{count:>6}  {keyword}")
    lines.append(f"{sum(per_keyword.values()):>6}  TOTAL SITES")
    lines += [
        "",
        "# by keyword x KIND -- where the WHY column is a BIJECTION with the keyword, this",
        "# is what shows a split the WHY column failed to record: one keyword that both",
        "# widens and narrows is two obstructions wearing one address.",
    ]
    directions = collections.Counter((str(r["keyword"]), str(r["kind"])) for r in rows)
    kinds_of: dict[str, set[str]] = collections.defaultdict(set)
    for keyword, kind in directions:
        kinds_of[keyword].add(kind)
    for (keyword, kind), count in sorted(directions.items()):
        lines.append(f"{count:>6}  {keyword} ({kind})")
    lines.append(
        f"keywords taking BOTH directions: "
        f"{sorted(k for k, v in kinds_of.items() if len(v) > 1)}"
    )
    lines += [
        "",
        "# by kind -- never summed",
    ]
    for kind, count in sorted(collections.Counter(str(r["kind"]) for r in rows).items()):
        lines.append(f"{count:>6}  {kind}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tree", type=pathlib.Path, default=TREE, help="the emitted tree")
    ap.add_argument(
        "--bundle",
        type=pathlib.Path,
        default=None,
        help="measure a FRESH COMPILE of this bundle instead of the committed tree",
    )
    ns = ap.parse_args(argv)

    if ns.bundle is not None:
        rows, where = compiled(ns.bundle), f"a fresh compile of {ns.bundle}"
    else:
        rows, where = declarations(ns.tree), str(ns.tree)

    OUT.mkdir(parents=True, exist_ok=True)
    text = report(rows, where)
    (OUT / "summary.txt").write_text(text + "\n", encoding="utf-8")
    with (OUT / "rows.tsv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=("module", *FIELDS), delimiter="\t", extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: tuple(str(r[f]) for f in FIELDS)))
    print(text)
    print(f"\nwrote {OUT}/summary.txt and {OUT}/rows.tsv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
