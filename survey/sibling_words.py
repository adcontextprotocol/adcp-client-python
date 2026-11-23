"""For each sibling ``test_two_words_two_subjects`` calls unreachable: does UPSTREAM name it?

    PYTHONPATH=.:src python -m survey sibling_words --report

**THE CLAUSE'S SECOND CONDITION IS THE SUBJECT, NOT THE THIRTEEN GROUPS.**
``tests/test_two_words_two_subjects.py`` fails a group when (1) a module that restates
upstream's words binds several words to ONE class of ours and (2) the same document states a
PROPERTY SIBLING of that class's node whose own class no word of that module names. Condition
1 is the defect it was written for. Condition 2 asks whether ``_adapter`` or ``aliases``
names a subject -- and **those modules exist to serve upstream's spellings**, so a subject
upstream never published a word for owes them nothing. If that is true of every sibling the
clause names, the condition is asking the wrong module for a word that does not exist, and
the repair is one change to the clause rather than thirteen allowlist rows.

**THIS IS THE READING THAT SETTLES IT, AND NO INSTRUMENT MADE IT.**
``survey/published_name_gap.py`` answers the inverse -- which of upstream's published names
the table answers for -- and ``survey/collapse.py`` compares field sets. Neither takes a NODE
of ours and asks "which word, if any, does upstream publish for this". That is a join the
adapter table already holds: ``survey/adapter-surface-9.6.1.tsv`` is keyed ``name``
(upstream's) -> ``target`` (ours), so a node of ours is named by upstream exactly when some
row's target is the class at that node.

**AND THE THIRTEEN ARE NOT A STATIC SET**, which is why this is an instrument and not a
finding written down. ``aliases: AuthorizedAgent, AuthorizedAgents -> AuthorizedAgentsItem``
joined the list with the leaf-scoped rename of 2026-11-23, so whatever is concluded has to
survive the next re-emission -- and re-running this is how that is checked.

Two numbers decide the question and they print FIRST:

* **siblings the clause calls unreachable**, and
* **how many of them upstream publishes a word for.**

Zero of the second means condition 2 never fires on a real obligation. Any non-zero means
that many groups are real one-to-many defects and get rows, and the rest still answer the
first question.

Writes ``test-results/sibling-words/``.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]

#: The join between upstream's published words and the classes this tree emits.
TABLE = REPO / "survey" / "adapter-surface-9.6.1.tsv"

OUT = pathlib.Path("test-results/sibling-words")


def _clause() -> object:
    """The test module itself, so its reading of the findings is not re-derived here.

    ``CLAUDE.md``'s instrument rule from the other side: the question "which groups does the
    clause fail on" has exactly one correct answer and it is the clause's own. A second
    implementation here could disagree with the gate, and then the two numbers would be about
    different populations -- which is the mistake this file exists to stop being made about
    the siblings.
    """
    for path in (str(REPO), str(REPO / "tests"), str(REPO / "src")):
        if path not in sys.path:
            sys.path.insert(0, path)
    import test_two_words_two_subjects as clause

    return clause


def rows() -> list[dict[str, object]]:
    """One row per (group, unreachable sibling), with the upstream words that name it."""
    clause = _clause()
    emitted = clause._emitted_by_pointer()  # type: ignore[attr-defined]
    by_target: dict[str, list[str]] = collections.defaultdict(list)
    with TABLE.open() as handle:
        lines = [line for line in handle if not line.startswith("#")]
    for row in csv.DictReader(lines, delimiter="\t"):
        if row["verdict"] != "BOUND":
            continue
        # ``target`` is a list literal of dotted paths -- one subject may be reached by
        # several, which is the one-to-many the table is built to carry.
        for dotted in json.loads((row["target"] or "[]").replace("'", '"')):
            by_target[dotted].append(f"{row['module']}:{row['name']}")

    out: list[dict[str, object]] = []
    for module in clause._adapter_modules():  # type: ignore[attr-defined]
        words = list(getattr(module, "__all__", ()) or ())
        bound = {word: getattr(module, word) for word in words}
        named = {id(value) for value in bound.values()}
        groups: dict[int, list[str]] = collections.defaultdict(list)
        for word, value in bound.items():
            groups[id(value)].append(word)
        for group in groups.values():
            if len(group) < 2:
                continue
            held = bound[group[0]]
            ref = getattr(held, "__adcp_schema__", None)
            if ref is None:
                continue
            siblings = clause._property_siblings(  # type: ignore[attr-defined]
                emitted, ref.document, ref.pointer
            )
            for pointer, value in siblings:
                if id(value) in named:
                    continue
                dotted = f"{value.__module__}.{value.__name__}"
                upstream = sorted(set(by_target.get(dotted, ())))
                flat = [where for where in upstream if not _is_domain_path(where)]
                out.append(
                    {
                        "module": module.__name__,
                        "words": sorted(group),
                        "our_class": held.__name__,
                        "our_node": f"{ref.document}{ref.pointer}",
                        "sibling": value.__name__,
                        "sibling_node": f"{ref.document}{pointer}",
                        "sibling_target": dotted,
                        "upstream_words_for_the_sibling": upstream,
                        "upstream_words_on_a_flat_surface": flat,
                        "band": (
                            "UPSTREAM NAMES IT ON A FLAT SURFACE"
                            if flat
                            else "upstream names it only at a domains.* path"
                            if upstream
                            else "upstream publishes no word for it"
                        ),
                    }
                )
    return out


def _is_domain_path(where: str) -> bool:
    """Is this row's module one of upstream's per-DOCUMENT domain paths?

    **THE DISTINCTION THE WHOLE QUESTION TURNS ON, and the first version of this instrument
    did not make it** -- it counted any ``BOUND`` row and reported "31 of 36 siblings are
    named by upstream", which reads as "condition 2 is a real obligation in 11 of the 13
    groups" and is wrong. 29 of those 31 are named only at ``adcp.types.domains.<domain>``
    or ``adcp.types.domains.<domain>.<schema>``: the per-document MIRROR of
    ``adcp.types._schemas``, which ``CLAUDE.md`` names a supported import and which answers
    for the class directly, with no row in ``_adapter`` or ``aliases`` involved.

    So a word at a domain path is not a word those modules owe. The obligation exists only
    where upstream publishes the sibling on a FLAT surface -- ``adcp``, ``adcp.types`` or one
    of the disambiguating modules -- because that is the surface those modules are generated
    to serve.
    """
    return where.split(":", 1)[0].startswith("adcp.types.domains")


def shape(found: list[dict[str, object]]) -> dict[str, object]:
    """The numbers that decide whether condition 2 ever fires on a real obligation."""
    bands = collections.Counter(str(row["band"]) for row in found)
    groups = {(row["module"], tuple(row["words"])) for row in found}  # type: ignore[index]
    owed = {
        (row["module"], tuple(row["words"]))  # type: ignore[index]
        for row in found
        if row["upstream_words_on_a_flat_surface"]
    }
    return {
        "groups the clause fails on": len(groups),
        "siblings it calls unreachable": len(found),
        **{f"  {band}": n for band, n in bands.most_common()},
        "groups whose sibling upstream names ON A FLAT SURFACE": len(owed),
        "the groups owed a row": sorted(f"{m}: {', '.join(w)}" for m, w in owed),
    }


def _main() -> int:
    ap = argparse.ArgumentParser(prog="sibling_words", description=__doc__)
    ap.add_argument("--report", action="store_true", help="print every sibling row")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    found = rows()
    if not found:
        raise SystemExit(
            "REFUSED: the clause reports no unreachable sibling at all, so every figure "
            "below would hold vacuously -- which is also the answer if the gate is green, "
            "and in that case there is nothing for this instrument to measure"
        )
    counts = shape(found)
    for key, value in counts.items():
        if key != "the groups owed a row":
            print(f"{key:52s} {value}")
    for row in counts["the groups owed a row"]:  # type: ignore[union-attr]
        print(f"    OWED A ROW  {row}")

    if ns.report:
        print(f"\n--- {len(found)} sibling row(s)")
        for row in found:
            upstream = row["upstream_words_for_the_sibling"]
            verdict = (
                f"UPSTREAM NAMES IT: {', '.join(upstream)}"  # type: ignore[arg-type]
                if upstream
                else "upstream publishes NO word for it"
            )
            print(f"\n  {row['module']}: {', '.join(row['words'])}")  # type: ignore[arg-type]
            print(f"      all name {row['our_class']} at {row['our_node']}")
            print(f"      sibling  {row['sibling']} at {row['sibling_node']}")
            print(f"      {verdict}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "siblings.json").write_text(json.dumps(found, indent=1) + "\n")
    (ns.out / "shape.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(f"\nwritten: {ns.out / 'siblings.json'}, {ns.out / 'shape.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
