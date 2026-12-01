"""WHAT A DECIDED KEY DECIDES: the digest BYTES, and the GROUPS -- so an edit can be diffed.

::

    PYTHONPATH=.:src ./.venv/bin/python -m survey decided_key --label trunk
    PYTHONPATH=.:src ./.venv/bin/python -m survey decided_key --label mine
    PYTHONPATH=.:src ./.venv/bin/python -m survey decided_key --against trunk mine

Writes ``test-results/decided-key/<label>.json``, never a scratch directory.

**WHY THIS EXISTS.**  ``catalogue.Admitted.of`` is read by two populations that fail in
opposite ways and no instrument ranged over either:

* its **BYTES** -- ``Admitted.key`` is ``repr`` of the structure, ``admitted_identities``
  hands those bytes to ``sha256``, and those digests NAME the committed accepts corpus
  (``codegen/held.py``: read "by DEFAULT, with no environment variable and no flag").
  ``tests_emit/judgment.py``'s ``digest`` hashes the same bytes to name the 353 checked-in
  verdict rows of ``patches/8735/judgment.json`` (its own docstring says 109 and is stale).
  So a changed rendering silently renames committed artifacts;
* its **EQUALITY CLASSES** -- every structural layer groups positions on the key, and §4's
  content dedup turns a group into one class under several names.  A key that merges two
  groups collapses two classes; one that splits a group duplicates a class.  Neither shows
  up in a count: ``./check``'s ``emitted 1059 / refused 0`` is blind to both.

The two are INDEPENDENT.  A change can preserve the groups and move the bytes (every
corpus entry renamed, every verdict row renamed, not one class different), or preserve the
bytes and move the groups (impossible here, which is the point: ``repr`` is injective over
the key's own types, so byte-equality over every document PROVES group-equality and this
instrument reports both rather than inferring one from the other).

**WHAT IT MEASURES, and each figure is one of those two populations:**

``identities``
    ``catalogue.admitted_identities`` -- per portable document, ``sha256`` over
    ``Resolved.key``'s bytes and over the instances the document STATES.  This is the
    corpus's own key, measured the way ``codegen/__main__.py`` measures it.

``roots``
    per portable document, ``sha256`` over ``Admitted.key(document, root)``.  The BASE
    class, which ``Resolved`` splices a reference out of -- so the two rows cover both
    renderings rather than one twice.  ``judgment``'s verdict rows hash these bytes.

``layers``
    per structural layer (``L2C``, ``L2``, ``L3``), the PARTITION of stating positions into
    groups, digested as sorted position lists and never as keys, plus a digest over each
    entry's derived name, step, title and home -- "every entry, every group and every home
    is identical" (``Shaped.key``'s own docstring) as a figure rather than a claim.

``bytes``
    the total length of the rendered root keys.  Not a correctness figure: it is what the
    compounding COSTS, and ``docs/plan/catalogue-1068.md`` is about where those bytes are
    retained.  ``seconds`` beside it is the wall clock of each pass.

**IT RANGES OVER THE BUNDLE A RUN READS** (``fresh.BUNDLE``, i.e. ``patch.for_build``), not
over ``schemas/cache/3.2``, because that is the bundle whose digests name the corpus.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
#: ``tests_emit`` and not ``tests``: ``fresh``, ``judgment`` and the populations moved with
#: the suite split, and an instrument that names the old directory raises on import --
#: which ``survey/duplicates.py``'s own header records as the third one broken that week.
sys.path.insert(0, str(REPO / "tests_emit"))

from fresh import BUNDLE  # noqa: E402  -- the sys.path line above is what resolves this

from codegen import catalogue, emit, harness  # noqa: E402

OUT = REPO / "test-results" / "decided-key"

#: The structural layers, in the order ``collect_shapes`` admits them.  ``L2`` derives its
#: own screen from ``L2C`` and records it on the ``Admitted`` object, so one object walked
#: in this order collects what a run collects (:func:`catalogue.collect_shapes`).
LAYERS = ("L2C", "L2", "L3")


def _digest(payload: object) -> str:
    """``sha256`` of a canonical JSON rendering, short enough for a reader to compare."""
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()[:16]


def _at(position: catalogue.Shaped) -> str:
    """A position as a reader spells it, and never as its key."""
    return f"{position.document}#{position.pointer or '/'}"


def _partition(shapes: catalogue.Shapes) -> list[list[str]]:
    """Every stating position, grouped by DECIDED KEY and spelled as positions.

    The key itself is not in the artifact and must not be: a partition is a fact about
    which positions share an identity, and rendering the identity to say so is the
    serialisation this whole file is about.  Sorted at both levels so two runs of the same
    reading produce byte-identical JSON.
    """
    grouped: dict[object, list[str]] = {}
    for position in shapes.positions:
        grouped.setdefault(position.key, []).append(_at(position))
    return sorted(sorted(group) for group in grouped.values())


def _entries(shapes: catalogue.Shapes) -> list[dict]:
    """Each collected entry's derived answer: its name, which step derived it, its home."""
    return sorted(
        (
            {
                "positions": sorted(_at(p) for p in entry.positions),
                "title": entry.title,
                "name": entry.name,
                "step": entry.step,
                "home": _at(entry.at),
            }
            for entry in shapes.entries.values()
        ),
        key=lambda row: row["positions"],
    )


def _parts(shapes: catalogue.Shapes) -> dict[str, list]:
    """``Shapes``' own partition of the groups the key does not settle, as positions.

    Read off the dataclass's fields rather than listed, so a part a later lane adds joins
    this reading by arriving rather than by a second declaration here.
    """
    return {
        "untitled": sorted(sorted(_at(p) for p in group) for group in shapes.untitled),
        "conflicting": sorted(
            sorted(_at(p) for p in conflict.positions) for conflict in shapes.conflicting
        ),
        "restated": sorted(sorted(_at(p) for p in group) for group in shapes.restated),
        "duplicated": sorted(sorted(_at(p) for p in group) for group in shapes.duplicated),
        "declaring_nothing": sorted(
            sorted(_at(p) for p in group) for group in shapes.declaring_nothing
        ),
        "withheld": sorted([spelled, _at(p)] for spelled, p in shapes.withheld),
        "undeclared": sorted([spelled, _at(p)] for spelled, p in shapes.undeclared),
    }


def reading(bundle_dir: Path) -> dict:
    """The whole reading, as the artifact a later run is diffed against."""
    out: dict = {"bundle": str(bundle_dir), "seconds": {}}

    start = time.monotonic()
    out["identities"] = catalogue.admitted_identities(bundle_dir, stated=harness.stated_instances)
    out["seconds"]["identities"] = round(time.monotonic() - start, 2)

    start = time.monotonic()
    admitted = catalogue.Admitted(bundle_dir)
    roots: dict[str, str] = {}
    rendered = 0
    for document in sorted(admitted.documents):
        text = admitted.key(document, admitted.document(document))
        rendered += len(text)
        roots[document] = hashlib.sha256(text.encode()).hexdigest()
    out["roots"] = roots
    out["bytes"] = {"rendered_root_keys": rendered}
    out["seconds"]["roots"] = round(time.monotonic() - start, 2)

    standing = emit.standing_order(bundle_dir)
    out["layers"] = {}
    for layer in LAYERS:
        start = time.monotonic()
        shapes = catalogue.collect_shapes(admitted, layer, standing)
        partition = _partition(shapes)
        entries = _entries(shapes)
        parts = _parts(shapes)
        out["layers"][layer] = {
            "positions": len(shapes.positions),
            "groups": len(partition),
            "collected": len(entries),
            "partition": _digest(partition),
            "entries": _digest(entries),
            "parts": {name: [len(rows), _digest(rows)] for name, rows in parts.items()},
            #: Kept in full, not only digested: a digest says THAT the grouping moved and
            #: ``--against`` has to say WHICH group -- CLAUDE.md's "diff transitions, not
            #: totals", which a total cannot do.
            "groups_in_full": partition,
            "entries_in_full": entries,
        }
        out["seconds"][layer] = round(time.monotonic() - start, 2)
    return out


def _summarise(found: dict, label: str) -> None:
    """The reading, as the lines a reader compares between two labels."""
    print(f"{label}   over {found['bundle']}")
    print(f"  documents                  {len(found['identities'])}")
    print(f"  identities (Resolved.key)  {_digest(found['identities'])}")
    print(f"  roots      (Admitted.key)  {_digest(found['roots'])}")
    print(
        f"  rendered root-key bytes    {found['bytes']['rendered_root_keys']:,}"
        f"   ({found['seconds']['roots']} s)"
    )
    for layer, held in found["layers"].items():
        print(
            f"  {layer:4} {held['positions']:6d} positions  {held['groups']:5d} groups  "
            f"{held['collected']:4d} collected   partition {held['partition']}  "
            f"entries {held['entries']}   ({found['seconds'][layer]} s)"
        )


def _against(was: dict, now: dict, examples: int) -> int:
    """Every TRANSITION between two readings, which is what a total cannot report."""
    moved = 0
    for row in ("identities", "roots"):
        before, after = was[row], now[row]
        changed = sorted(
            document
            for document in set(before) | set(after)
            if before.get(document) != after.get(document)
        )
        print(f"{row:12} {len(changed)} of {len(set(before) | set(after))} documents moved")
        for document in changed[:examples]:
            print(f"             {document}  {before.get(document)} -> {after.get(document)}")
        moved += len(changed)
    for layer in sorted(set(was["layers"]) | set(now["layers"])):
        before = was["layers"].get(layer, {})
        after = now["layers"].get(layer, {})
        for field in ("positions", "groups", "collected", "partition", "entries"):
            if before.get(field) != after.get(field):
                print(f"{layer:12} {field}: {before.get(field)} -> {after.get(field)}")
                moved += 1
        gone = {tuple(g) for g in before.get("groups_in_full", ())}
        arrived = {tuple(g) for g in after.get("groups_in_full", ())}
        for group in sorted(gone - arrived)[:examples]:
            print(f"{layer:12} group gone:    {list(group)}")
        for group in sorted(arrived - gone)[:examples]:
            print(f"{layer:12} group arrived: {list(group)}")
        was_entries = {json.dumps(row, sort_keys=True) for row in before.get("entries_in_full", ())}
        now_entries = {json.dumps(row, sort_keys=True) for row in after.get("entries_in_full", ())}
        for row in sorted(was_entries - now_entries)[:examples]:
            print(f"{layer:12} entry gone:    {row}")
        for row in sorted(now_entries - was_entries)[:examples]:
            print(f"{layer:12} entry arrived: {row}")
    print(
        f"\n{'NOTHING MOVED' if moved == 0 else f'{moved} READINGS MOVED'}"
        "   -- bytes and groups are the two populations; both are above."
    )
    return 0 if moved == 0 else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--label", default="now", help="name of the artifact to write")
    parser.add_argument(
        "--against",
        nargs=2,
        metavar=("WAS", "NOW"),
        help="diff two labels already written, and exit non-zero if any reading moved",
    )
    parser.add_argument("--examples", type=int, default=5)
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    args = parser.parse_args(argv)

    OUT.mkdir(parents=True, exist_ok=True)
    if args.against:
        was, now = (json.loads((OUT / f"{name}.json").read_text()) for name in args.against)
        _summarise(was, args.against[0])
        _summarise(now, args.against[1])
        print()
        return _against(was, now, args.examples)

    found = reading(args.bundle)
    written = OUT / f"{args.label}.json"
    written.write_text(json.dumps(found, indent=1, sort_keys=True), encoding="utf-8")
    _summarise(found, args.label)
    print(f"\nwrote {written.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
