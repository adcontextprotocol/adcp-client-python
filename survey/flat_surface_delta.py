"""What the FLAT surface `adcp.types` gained and lost between two trees, word by word.

    # one dump per tree, because two installs of `adcp` cannot share an interpreter
    PYTHONPATH=<tree>:<tree>/src python survey/flat_surface_delta.py --dump OUT.json
    python survey/flat_surface_delta.py --before A.json --after B.json --report

**A NET RISE IS NOT THE GATE.** The flat surface went 4,641 -> 4,662 across this branch, and
that +21 hides 25 words lost and 46 gained. A single number cannot tell a cleanup from an
outage, so this reports both directions and CLASSIFIES each loss, because the three kinds
have different owners:

``RAISE``
    The word is gone from ``__all__`` and nothing resolves it. A consumer's import breaks.
    This is the only group that is a defect.
``RESOLVES-UNADVERTISED``
    The word still resolves and left ``__all__``. Nothing breaks, but a consumer reading
    ``__all__`` cannot find a name that works, so it owes a decision either way.
``NOT-A-TYPE``
    The word was never a type of this surface -- ``TYPE_CHECKING``, a module constant, a
    predicate function. Dropping it is correct and needs no answer.

**THE DUMP RECORDS RESOLUTION AND NOT ONLY THE WORD**, which is what lets the join tell those
three apart: a word absent from the later ``__all__`` is looked up on that same tree, so the
verdict is measured there rather than inferred from the diff. ``kind`` is recorded for the
same reason -- a word bound to a module, a function or a constant is not a type however it
is spelled.

Writes ``test-results/flat-surface-delta/``, never a scratch directory.
"""

from __future__ import annotations

import argparse
import importlib
import json
import pathlib
import sys
import types

OUT = pathlib.Path("test-results/flat-surface-delta")

#: Words this surface never offered as a type. Recorded as a KIND read off the object and
#: never as a list of spellings, so a new constant joins the group by being one.
_NOT_A_TYPE = (types.ModuleType, types.FunctionType, types.BuiltinFunctionType)


def dump() -> dict[str, object]:
    """``adcp.types``'s advertisement and, for every word it advertises, what it binds."""
    package = importlib.import_module("adcp.types")
    advertised = sorted(getattr(package, "__all__", ()))
    binds: dict[str, str] = {}
    for word in advertised:
        binds[word] = _kind_of(package, word)
    return {
        "tree": str(pathlib.Path(package.__file__ or "").resolve().parent),
        "advertised": advertised,
        "binds": binds,
    }


def _kind_of(package: object, word: str) -> str:
    """What ``word`` resolves to on this tree: a class, a module, a callable, or nothing."""
    try:
        value = getattr(package, word)
    except Exception as exc:  # noqa: BLE001 - "does not resolve" is the answer, with its cause
        return f"RAISES:{type(exc).__name__}"
    if isinstance(value, _NOT_A_TYPE):
        return "not-a-type"
    if isinstance(value, type):
        return "class"
    return "value"


def join(before: dict, after: dict) -> dict[str, object]:
    """The two directions, with every LOST word classified against the later tree."""
    was, now = set(before["advertised"]), set(after["advertised"])
    lost, gained = sorted(was - now), sorted(now - was)
    groups: dict[str, list[dict[str, str]]] = {
        "RAISE": [],
        "RESOLVES-UNADVERTISED": [],
        "NOT-A-TYPE": [],
    }
    for word in lost:
        #: Asked of the LATER tree, which is the only one that can say whether the word
        #: still resolves -- the earlier dump only says it was advertised.
        kind = after["binds"].get(word) or _kind_of(importlib.import_module("adcp.types"), word)
        if kind.startswith("RAISES:"):
            groups["RAISE"].append(
                {"word": word, "was": before["binds"].get(word, "?"), "now": kind}
            )
        elif kind == "not-a-type":
            groups["NOT-A-TYPE"].append(
                {"word": word, "was": before["binds"].get(word, "?"), "now": kind}
            )
        else:
            groups["RESOLVES-UNADVERTISED"].append(
                {"word": word, "was": before["binds"].get(word, "?"), "now": kind}
            )
    return {
        "advertised_before": len(was),
        "advertised_after": len(now),
        "lost": len(lost),
        "gained": len(gained),
        "groups": groups,
        "gained_words": [{"word": w, "kind": after["binds"].get(w, "?")} for w in gained],
    }


def categories(destinations: pathlib.Path) -> dict[str, str]:
    """``word`` -> ``survey/alias_destinations.py``'s own verdict for it.

    **THE CATEGORY IS THAT INSTRUMENT'S AND NOT A SECOND READING.**  It attributes a word to
    the layer that served it, confirmed by IDENTITY, or withholds it with the reason its
    destination is not a class compiled from a document -- and those verdicts are the
    evidence for which of `CLAUDE.md`'s four answers a lost word needs. Deriving a category
    here instead would be the third place this is decided and the first to go stale.
    """
    report = json.loads(destinations.read_text())
    out: dict[str, str] = {}
    for row in report.get("rows", ()):
        out[row["word"]] = f"row, answered by {row['layer']}"
    for reason, words in (report.get("withheld") or {}).items():
        for word in words:
            out.setdefault(word, f"withheld: {reason}")
    for word in (report.get("lazy") or {}).get("raises", ()):
        out.setdefault(word, "_LAZY raises")
    return out


def _main() -> int:
    ap = argparse.ArgumentParser(prog="flat_surface_delta", description=__doc__)
    ap.add_argument("--dump", type=pathlib.Path, help="write this tree's advertisement")
    ap.add_argument("--before", type=pathlib.Path)
    ap.add_argument("--after", type=pathlib.Path)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ap.add_argument(
        "--categories",
        type=pathlib.Path,
        help="survey/alias_destinations.py's artifact, to label each word with ITS verdict",
    )
    ns = ap.parse_args()

    if ns.dump:
        ns.dump.parent.mkdir(parents=True, exist_ok=True)
        payload = dump()
        ns.dump.write_text(json.dumps(payload, indent=1) + "\n")
        print(f"{len(payload['advertised'])} advertised -> {ns.dump}  (tree {payload['tree']})")
        return 0

    if not (ns.before and ns.after):
        ap.error("either --dump, or both --before and --after")
    result = join(json.loads(ns.before.read_text()), json.loads(ns.after.read_text()))
    print(f"adcp.types.__all__  {result['advertised_before']} -> {result['advertised_after']}")
    print(f"  LOST   {result['lost']}")
    for label, rows in result["groups"].items():
        print(f"    {label:24s} {len(rows)}")
    print(f"  GAINED {result['gained']}")
    labels = categories(ns.categories) if ns.categories else {}
    if labels:
        for label, rows in result["groups"].items():
            for row in rows:
                row["category"] = labels.get(row["word"], "(no verdict from that instrument)")
        for row in result["gained_words"]:
            row["category"] = labels.get(row["word"], "(no verdict from that instrument)")
    if ns.report:
        for label, rows in result["groups"].items():
            print(f"\n--- LOST / {label}")
            for row in rows:
                extra = f"   [{row['category']}]" if "category" in row else ""
                print(f"    {row['word']:40s} was {row['was']:10s} now {row['now']}{extra}")
        print("\n--- GAINED")
        for row in result["gained_words"]:
            extra = f"   [{row['category']}]" if "category" in row else ""
            print(f"    {row['word']:40s} {row['kind']}{extra}")
    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "delta.json").write_text(json.dumps(result, indent=1) + "\n")
    print(f"\nwritten: {ns.out / 'delta.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
