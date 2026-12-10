"""WHICH PROPERTY POSITIONS STATE A ``title``, and what §4 would rename if it read them.

    PYTHONPATH=.:src ./.venv/bin/python -m survey titled_properties

**THE QUESTION THIS DECIDES.**  ``codegen/lower/names.py::segments`` names a ``Property``
hop ``(*parent, class_name(hop.key))`` and reads ``hop.title`` in the ``Root`` arm ONLY --
indeed :class:`codegen.lower.names.Property` carries ``parent`` and ``key`` and no ``title``
field at all, so the parser does not collect one.  A ``title`` added at
``<doc>#/properties/<key>`` is therefore read by nothing: measured on
``protocol/get-adcp-capabilities-response.json#/properties/account``, the addition moved one
line of one JSON sidecar and ZERO Python.

So "give the node a title" and "extract the node into its own document" are not two
spellings of one repair.  The first needs §4 to gain a candidate at a property position, and
the only honest way to price that change is to count the positions it would move -- which is
what this instrument is for.  **A rule change costs what it RENAMES, and nothing else about
it is cheap or expensive.**

**THE POPULATION IS "A PROPERTY POSITION THAT DECLARES A CLASS", and both halves narrow it.**
``bundle.nodes_at`` carries the POSITION as the descent column's own answer rather than
recovering it from the pointer string (§6), so ``Position.PROP`` is asked and not inferred --
a ``title`` under ``properties`` of a node that is itself under ``allOf`` is at a CONJ
position and is not this subject.  And a property that lowers to a scalar or to a bare
``$ref`` declares nothing to rename, so the row set is joined against the index of classes
the TREE declares, keyed ``(document, pointer)`` off ``__adcp_schema__`` -- the same key
``survey/union_aliases.py`` and ``survey/discriminated_without_base.py`` join on, so three
instruments cannot come apart about what "a class at the node" means.

**WHAT A ROW SAYS.**  The name the tree gives the node today, the name ``class_name(title)``
would give it, and whether that word is ALREADY TAKEN in the module -- because a candidate
that collides does not rename, it lengthens, and a count that ignored this would overstate
what reading the title buys.

Writes ``test-results/titled-properties/rows.json`` and ``report.txt``, never a scratch
directory, so two runs can be diffed and a figure quoted from it can be re-read.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

#: Where this writes, beside every other instrument's artifacts.
OUT = pathlib.Path("test-results/titled-properties")


def index(tree: str = "adcp.types._schemas") -> dict[tuple[str, str], list[str]]:
    """``(document, pointer)`` -> every class the TREE declares there, off ``__adcp_schema__``.

    The emitted tree is the oracle for what a node is CALLED, because the name is the
    emitter's answer and a second derivation of §4 here is exactly the ad-hoc census
    ``CLAUDE.md`` forbids.
    """
    import importlib
    import pkgutil

    found: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    root = importlib.import_module(tree)
    for info in pkgutil.walk_packages(root.__path__, root.__name__ + "."):
        try:
            mod = importlib.import_module(info.name)
        except Exception:  # noqa: BLE001 -- a module that will not import cannot be asked
            continue
        for word, obj in vars(mod).items():
            ref = getattr(obj, "__adcp_schema__", None)
            if ref is None or getattr(obj, "__module__", None) != info.name:
                continue
            key = (ref.document, ref.pointer)
            if word not in found[key]:
                found[key].append(word)
    return found


def rows(bundle_dir: pathlib.Path) -> list[dict]:
    """Every ``Position.PROP`` node of the bundle that states a ``title``, with the join."""
    from codegen import bundle as _bundle
    from codegen import keywords
    from codegen.lower import names as _names

    at = index()
    out = []
    for document in sorted(_bundle.portable(bundle_dir)):
        doc = _bundle.read(bundle_dir, document)
        for pointer, node, position in _bundle.nodes_at(doc):
            if position is not keywords.Position.PROP:
                continue
            title = node.get("title")
            if not isinstance(title, str) or not title.strip():
                continue
            here = at.get((document, "#" + pointer)) or at.get((document, pointer)) or []
            out.append(
                {
                    "document": document,
                    "pointer": "#" + pointer,
                    "title": title,
                    "declares": here,
                    "would_be": _names.class_name(title),
                    "declares_a_class": bool(here),
                    "already_that_word": any(w == _names.class_name(title) for w in here),
                }
            )
    return out


def taken(found: list[dict]) -> None:
    """Mark each row with whether ``would_be`` is ALREADY a word of the same module.

    A candidate that collides lengthens instead of renaming, so these rows are counted
    apart: they are what reading the title would NOT buy.
    """
    by_doc: dict[str, set[str]] = collections.defaultdict(set)
    for row in found:
        by_doc[row["document"]].update(row["declares"])
    for row in found:
        others = by_doc[row["document"]] - set(row["declares"])
        row["word_is_taken_in_module"] = row["would_be"] in others


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bundle",
        default=None,
        help="the bundle to read; the BUILD-patched bundle this tree emits by default",
    )
    args = parser.parse_args(argv)

    if args.bundle is None:
        from codegen import patch

        bundle_dir = patch.for_build(pathlib.Path("schemas/cache/3.3"))
    else:
        bundle_dir = pathlib.Path(args.bundle)

    found = rows(bundle_dir)
    taken(found)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rows.json").write_text(json.dumps({"bundle": str(bundle_dir), "rows": found}, indent=1))

    declaring = [r for r in found if r["declares_a_class"]]
    would_move = [
        r for r in declaring if not r["already_that_word"] and not r["word_is_taken_in_module"]
    ]
    blocked = [r for r in declaring if not r["already_that_word"] and r["word_is_taken_in_module"]]
    agree = [r for r in declaring if r["already_that_word"]]

    lines = [
        f"bundle {bundle_dir}",
        f"property positions stating a title          {len(found)}",
        f"  of them, DECLARING a class to rename      {len(declaring)}",
        f"    already named that word (no change)     {len(agree)}",
        f"    the word is taken in the module         {len(blocked)}",
        f"    WOULD BE RENAMED by reading the title   {len(would_move)}",
        f"  declaring nothing (a scalar or a $ref)    {len(found) - len(declaring)}",
        "",
        "the renames, document by document:",
    ]
    by_doc = collections.Counter(r["document"] for r in would_move)
    for document, count in by_doc.most_common():
        lines.append(f"  {count:4}  {document}")
        for row in [r for r in would_move if r["document"] == document][:4]:
            lines.append(f"          {', '.join(row['declares'])} -> {row['would_be']}")
    report = "\n".join(lines)
    (OUT / "report.txt").write_text(report + "\n")
    print(report)
    print(f"\nwrote {OUT}/rows.json and {OUT}/report.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
