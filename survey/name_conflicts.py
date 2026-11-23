"""The owner's three steps, as a measurement: emitted names, owed aliases, and the conflicts.

    PYTHONPATH=.:src python -m survey name_conflicts --report

**THE ALGORITHM IS THE OWNER'S, 2026-11-23, and it fixes an ORDER OF PRIORITY that was
previously argued case by case:**

    1. you emit all the names like they are now
    2. you find all the aliases we need to emit
    3. you check conflicts and rename the originals so that there is no overlap

So **an alias we must emit wins the word and an EMITTED name yields.** That is the right way
round: an alias serves a word someone else published and we cannot change it, while an
emitted name is ours to choose.

**AND STEP 2'S TEST IS "UPSTREAM PUBLISHES THE WORD", which is what makes step 3 cheap.** A
word our own facade folded out of a path is not an obligation to anybody --
``TargetingOverlayGeoProximityItemGeometry`` appears **0 times** in upstream 9.6.1's tree, so
nothing is owed it and a conflict over it dissolves by not emitting it. A word upstream
publishes -- ``Origin``, 38 occurrences -- is owed and cannot move. The two are opposite
obligations and the surface currently treats them alike.

**THE THREE BUCKETS, which is the whole output:**

* **(i) an upstream alias collides with an emitted name** -- the emitted one RENAMES. The
  owner's rule, and the only bucket that costs a subject a word.
* **(ii) two emitted names collide** -- one takes the document's next-nearest word. This is
  ``_lengthened`` earning a segment on a real collision, which is what it is for, and it is
  not an ordinal.
* **(iii) a minted alias collides with anything** -- DROP THE ALIAS. Nobody published the
  word, so nothing is owed and the cheapest repair is to stop emitting it. **This bucket
  deletes words rather than renaming subjects.**

Reported in that order because the cost rises in that order, and a reader deciding what to do
first wants the free bucket named first.

**PER CLASS AND NOT PER BINDING** (``CLAUDE.md``): a class bound under several words is ONE
subject, and counting bindings inflated an earlier reading of this surface by about 40 %. The
emitted population here is keyed on class identity and the words it answers to are a list on
it.

Writes ``test-results/name-conflicts/``.
"""

from __future__ import annotations

import argparse
import collections
import csv
import importlib
import json
import pathlib
import pkgutil
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]

#: Upstream's published words, read off the adapter table's own key column. That table IS the
#: join between what upstream published and what this tree emits, so a word in it is a word
#: upstream published -- no second census and no wheel needed.
TABLE = REPO / "survey" / "adapter-surface-9.6.1.tsv"

OUT = pathlib.Path("test-results/name-conflicts")

#: The surfaces a consumer is told to import from, in the order the facade consults them.
#: ``_surface`` modules are included because that is where the per-domain words are bound.
FLAT = ("adcp.types", "adcp")


#: Verdicts meaning **upstream's own dump holds no declaration under this word**, so the
#: word is not a type of theirs.  ``_by_dump``'s own clause: "none means the name is not a
#: type of theirs and was never measured."
_NOT_A_TYPE_OF_THEIRS = frozenset(
    {"UNRESOLVABLE-UPSTREAM", "UPSTREAM-PRIVATE-MODULE-NOT-A-TYPE", "NOT-A-TYPE"}
)


def upstream_words() -> frozenset[str]:
    """Every word upstream published AS A TYPE, from the table.

    **PRESENCE IN THE ``name`` COLUMN IS NOT PUBLICATION, and reading it that way cost a
    wrong declaration.** The column holds a row for every word the join was asked about, and
    a row can say that upstream's structural dump holds NO declaration under that word --
    ``UNRESOLVABLE-UPSTREAM``, whose clause is "none means the name is not a type of theirs
    and was never measured". A word like that is one of OURS carrying a table row, not an
    obligation.

    **MEASURED on 2026-11-24: 5 of the table's 3,771 distinct words are in that state at
    EVERY row, and four of the five are exactly the old spellings the seven broken `tests/`
    modules imported** -- `AccountsItem`, `PricingOptionFlatRate`,
    `RegistryEventAgentVerificationEarnedAgentPayload` and
    `AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItemPropertyIds`. On the
    loose reading two of them were declared an OPEN HOLE owed an alias; on this one they are
    ours and nothing is owed. So the step-2 figures move by at most four words, and the
    difference decides whether a name is an obligation or a free choice.
    """
    with TABLE.open() as handle:
        lines = [line for line in handle if not line.startswith("#")]
    rows = list(csv.DictReader(lines, delimiter="\t"))
    verdicts: dict[str, set[str]] = {}
    for row in rows:
        verdicts.setdefault(row["name"], set()).add(row["verdict"])
    return frozenset(
        name for name, seen in verdicts.items() if not seen <= _NOT_A_TYPE_OF_THEIRS
    )


def emitted() -> dict[int, dict[str, object]]:
    """Every class the compiler declared, by identity, with the node it carries.

    Keyed on ``id`` so a class re-exported at several paths is ONE row, which is the
    per-CLASS rule. The class's own ``__name__`` is the EMITTED name -- the thing step 3 may
    rename -- and is kept apart from the words the surface binds it under.
    """
    import pydantic

    import adcp.types._schemas as schemas

    found: dict[int, dict[str, object]] = {}
    for module_found in pkgutil.walk_packages(schemas.__path__, schemas.__name__ + "."):
        try:
            module = importlib.import_module(module_found.name)
        except Exception:  # noqa: BLE001 - an unimportable module declares nothing here
            continue
        for word, obj in vars(module).items():
            if not (isinstance(obj, type) and issubclass(obj, pydantic.BaseModel)):
                continue
            ref = getattr(obj, "__adcp_schema__", None)
            if ref is None or obj.__module__ != module_found.name or word != obj.__name__:
                continue
            found[id(obj)] = {
                "emitted_name": obj.__name__,
                "module": module_found.name,
                "node": f"{ref.document}{ref.pointer}",
            }
    return found


def surface_words() -> dict[str, list[tuple[str, object]]]:
    """``word -> [(surface, object)]`` for every word the flat surface binds."""
    out: dict[str, list[tuple[str, object]]] = collections.defaultdict(list)
    for name in FLAT:
        try:
            module = importlib.import_module(name)
        except Exception:  # noqa: BLE001 - reported by the caller's own counts
            continue
        for word in getattr(module, "__all__", ()) or ():
            try:
                out[word].append((name, getattr(module, word)))
            except Exception:  # noqa: BLE001 - a raising word is the other gate's subject
                continue
    return out


def buckets() -> dict[str, object]:
    """The three steps, measured, with every conflict in its bucket."""
    published = upstream_words()
    classes = emitted()
    by_emitted_name: dict[str, list[dict[str, object]]] = collections.defaultdict(list)
    for row in classes.values():
        by_emitted_name[str(row["emitted_name"])].append(row)

    words = surface_words()
    owed: list[str] = []
    minted: list[str] = []
    alias_rows: list[dict[str, object]] = []
    for word, bindings in words.items():
        target = bindings[0][1]
        if not isinstance(target, type):
            continue
        is_alias = getattr(target, "__name__", None) != word
        if not is_alias:
            continue
        (owed if word in published else minted).append(word)
        alias_rows.append(
            {
                "word": word,
                "resolves_to": f"{target.__module__}.{target.__name__}",
                "owed": word in published,
            }
        )

    # (iii) FIRST, because it is the free one: a word nobody published, standing where an
    # emitted class already answers to that exact name.
    minted_conflicts = [
        {**row, "collides_with_emitted": [r["node"] for r in by_emitted_name[str(row["word"])]]}
        for row in alias_rows
        if not row["owed"] and by_emitted_name.get(str(row["word"]))
    ]
    # (i) an OWED word standing on an emitted name: the emitted one must move.
    owed_conflicts = [
        {**row, "collides_with_emitted": [r["node"] for r in by_emitted_name[str(row["word"])]]}
        for row in alias_rows
        if row["owed"] and by_emitted_name.get(str(row["word"]))
    ]
    # (ii) two emitted classes deriving one name, before any alias is considered.
    emitted_conflicts = [
        {"emitted_name": name, "nodes": [r["node"] for r in rows]}
        for name, rows in sorted(by_emitted_name.items())
        if len(rows) > 1
    ]
    return {
        "step 1 -- emitted classes (per CLASS)": len(classes),
        "step 1 -- distinct emitted names": len(by_emitted_name),
        "step 2 -- aliases the flat surface binds": len(alias_rows),
        "step 2 --   OWED, upstream publishes the word": len(owed),
        "step 2 --   MINTED by us, nobody published it": len(minted),
        "step 3 (iii) MINTED alias on an emitted name -- DROP THE ALIAS": len(minted_conflicts),
        "step 3 (i)  OWED alias on an emitted name -- RENAME THE EMITTED": len(owed_conflicts),
        "step 3 (ii) two emitted names collide -- next-nearest word": len(emitted_conflicts),
        "iii": minted_conflicts,
        "i": owed_conflicts,
        "ii": emitted_conflicts,
    }


def _main() -> int:
    ap = argparse.ArgumentParser(prog="name_conflicts", description=__doc__)
    ap.add_argument("--report", action="store_true", help="print every conflict")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ns = ap.parse_args()

    found = buckets()
    if not found["step 1 -- emitted classes (per CLASS)"]:
        raise SystemExit(
            "REFUSED: no emitted class carried a schema reference, so every figure below "
            "would hold vacuously -- check that the tree imports"
        )
    for key, value in found.items():
        if key not in ("i", "ii", "iii"):
            print(f"{key:62s} {value}")

    if ns.report:
        for bucket, title in (
            ("iii", "(iii) DROP THE ALIAS -- nobody published the word"),
            ("i", "(i) RENAME THE EMITTED -- upstream owns the word"),
            ("ii", "(ii) TWO EMITTED NAMES -- one takes the next-nearest word"),
        ):
            rows = found[bucket]
            print(f"\n--- {title}: {len(rows)}")  # type: ignore[arg-type]
            for row in rows[:25]:  # type: ignore[index]
                print(f"   {row}")

    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "conflicts.json").write_text(json.dumps(found, indent=1) + "\n")
    print(f"\nwritten: {ns.out / 'conflicts.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
