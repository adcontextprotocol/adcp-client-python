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


#: **VERDICTS THAT MEAN THE WORD IS NOT A TYPE OBLIGATION**, so a word carrying only these is
#: not OWED however loudly the table names it.
#:
#: Step 2 asks "which aliases do we NEED to emit", and an alias is a word standing in front of
#: a CLASS.  A word upstream binds to a function, a constant or a module is not a type anybody
#: can alias, and a word that does not resolve in upstream's own tree is not published at all.
#: Counting them as owed overstates the obligation, which the other lane proved the hard way by
#: watching two supposedly-owed words refuse to bind.
#:
#: **MEASURED over the 9.6.1 join: 20 of 3,771 names carry ONLY these verdicts** --
#: ``NOT-A-TYPE`` at 15 rows and ``UNRESOLVABLE-UPSTREAM`` at 5 -- and they are mostly module
#: names (``buyer``, ``creative``, ``protocol``, ``signals``), dunder-ish exports (``DOMAINS``,
#: ``PRIMARY_CANONICAL_MODELS``) and two functions (``make_versioned_base``,
#: ``schema_model_for_version``).
#:
#: ``UPSTREAM-PRIVATE-MODULE-NOT-A-TYPE`` is named here and **matches 0 rows of this table**.
#: It is the other lane's spelling for the same subject; listed so that a regeneration which
#: starts emitting it is covered on arrival rather than silently re-admitting those words.
NOT_AN_OBLIGATION = frozenset(
    {"NOT-A-TYPE", "UNRESOLVABLE-UPSTREAM", "UPSTREAM-PRIVATE-MODULE-NOT-A-TYPE"}
)


def upstream_words() -> frozenset[str]:
    """Every word upstream published AS A TYPE, from the table's own verdict column.

    **A NAME IS JUDGED OVER ALL ITS ROWS AND NOT ONE OF THEM**: the table is keyed per module,
    so one word can be ``BOUND`` in one module and ``NOT-A-TYPE`` in another -- 488 of the
    3,771 names carry mixed verdicts.  A word is owed if ANY row gives it a type verdict,
    because upstream publishing a type under it anywhere is what creates the obligation.  Over
    this table the ANY and ALL readings agree on every excluded word, since all 20 carry
    nothing but :data:`NOT_AN_OBLIGATION` verdicts -- so the choice is stated rather than
    load-bearing, and it will matter the first time a mixed name appears.
    """
    with TABLE.open() as handle:
        lines = [line for line in handle if not line.startswith("#")]
    verdicts: dict[str, set[str]] = {}
    for row in csv.DictReader(lines, delimiter="\t"):
        verdicts.setdefault(row["name"], set()).add(row["verdict"])
    return frozenset(name for name, held in verdicts.items() if held - NOT_AN_OBLIGATION)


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


def partition_the_surface() -> dict[str, dict[str, object]]:
    """**WHAT THE FLAT SURFACE IS MADE OF, before anything is asked about upstream.**

    One row per surface, and the four counts ADD UP to ``len(__all__)`` so a reader can see
    there is no residue.  The test is stated per column rather than implied:

    * ``emitted`` -- the binding is a CLASS and the word IS its own ``__name__``.  **This is
      the emission surface, which step 1 of the owner's algorithm says it is**, and it is
      not an alias of anything;
    * ``alias`` -- the binding is a CLASS and the word is NOT its ``__name__``.  Only these
      can be OWED or MINTED, because only these are a word standing in front of a class
      that answers to something else;
    * ``annotated`` -- the binding is not a class but carries a ``__name__`` anyway: a
      ``NewType`` or an ``Annotated`` scalar alias.  **168 of them on this surface, and
      they are the whole of a 152-name discrepancy between two readings of it** -- a split
      that classifies on ``__name__`` alone puts 152 of these in ``alias`` and 16 in
      ``emitted``, giving 2,544 / 2,036 where the class test gives 2,392 / 2,020. Neither
      is wrong; they are different populations, and the only error is quoting one as the
      other;
    * ``opaque`` -- not a class and no ``__name__``: a union, a ``Literal``, a constant.

    **WHY THIS IS REPORTED AT ALL.**  This instrument has always applied the ``__name__``
    test before splitting by upstream, so its alias population was right -- but it printed
    only that population, so a reader could not tell the emission surface from the aliases
    and had no way to notice the 2,392 was a subset rather than the whole surface.  A count
    whose complement is unprintable is a count that gets read as everything.
    """
    out: dict[str, dict[str, object]] = {}
    for name in FLAT:
        try:
            module = importlib.import_module(name)
        except Exception:  # noqa: BLE001 - reported by the caller's own counts
            continue
        counts = collections.Counter()
        for word in getattr(module, "__all__", ()) or ():
            try:
                held = getattr(module, word)
            except Exception:  # noqa: BLE001 - a raising word is the other gate's subject
                counts["raises"] += 1
                continue
            if isinstance(held, type):
                counts["emitted" if held.__name__ == word else "alias"] += 1
            elif getattr(held, "__name__", None) is not None:
                counts["annotated"] += 1
            else:
                counts["opaque"] += 1
        total = len(getattr(module, "__all__", ()) or ())
        out[name] = {
            **counts,
            "__all__": total,
            "accounted": sum(counts.values()),
        }
    return out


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
    #: **IS A MINTED WORD ONE OUR OWN EMITTER ALSO DECLARES?**  The question that decides
    #: whether the MINTED column is "words nobody published" or "our own emission surface
    #: mislabelled", and it is asked against every class's own ``__name__`` ANYWHERE in the
    #: tree rather than against the binding in front of it.
    #:
    #: **MEASURED: 6 of 1,334.**  The other 1,328 are words no emitted class declares as
    #: its own name under any module, so the column is what it says it is.  The 6 are the
    #: population bucket (iii) is drawn from -- a word our emitter already answers to,
    #: standing in front of a different class.
    minted_that_we_declare = sorted(set(minted) & set(by_emitted_name))
    return {
        "step 1 -- emitted classes (per CLASS)": len(classes),
        "step 1 -- distinct emitted names": len(by_emitted_name),
        "step 2 -- aliases the flat surface binds": len(alias_rows),
        "step 2 --   OWED, upstream publishes the word": len(owed),
        "step 2 --   MINTED by us, nobody published it": len(minted),
        "step 2 --     ... of the MINTED, words our own emitter declares": len(
            minted_that_we_declare
        ),
        "the flat surface, partitioned": partition_the_surface(),
        "minted_that_we_declare": minted_that_we_declare,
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
    partition = found.pop("the flat surface, partitioned")
    print("THE FLAT SURFACE, PARTITIONED -- the counts ADD UP to __all__, so there is no residue")
    for surface, counts in partition.items():  # type: ignore[union-attr]
        print(
            f"  {surface:12s} __all__ {counts['__all__']:5d} = "
            f"EMITTED {counts.get('emitted', 0):5d} + ALIAS {counts.get('alias', 0):5d} + "
            f"annotated {counts.get('annotated', 0):4d} + opaque {counts.get('opaque', 0):4d}"
            f"   (accounted {counts['accounted']})"
        )
    print()
    for key, value in found.items():
        if key not in ("i", "ii", "iii", "minted_that_we_declare"):
            print(f"{key:62s} {value}")
    print(
        "\nEMITTED is the emission surface and is NOT an alias of anything, which is why only "
        "the ALIAS column is split by upstream below. `annotated` is a NewType or an Annotated "
        "scalar: a split keyed on __name__ alone puts 152 of those in ALIAS and 16 in EMITTED, "
        "which is the whole of the 2,544/2,036 reading of this same surface."
    )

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
