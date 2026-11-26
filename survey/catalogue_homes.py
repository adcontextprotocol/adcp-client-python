"""WHICH NAMESPACE DOES EACH CATALOGUE ENTRY LIVE IN, at every layer that has entries?

    PYTHONPATH=.:src ./.venv/bin/python -m survey catalogue_homes --bundle schemas/cache/3.2

**IT EXISTS BECAUSE THE RULING OF 2026-11-26 RANGES OVER FOUR LAYERS AND THE FIGURE THAT
REACHED THE OWNER RANGED OVER ONE.**  ``docs/plan/rebuild-plan.md`` §2's decision index
records *"A CROSS-DOMAIN ENTRY IS PROMOTED TO ``adcp.types.common``, AND A ROOT IS NOT AN
EXCEPTION"*, measured as **104 L0 entries, 37 cross-domain, 13 of them rooted** -- and says
in the same row that **L0 is a FLOOR and not the population**: *"the shape layers (L2/L2A)
were not measured."*  A ruling applied at a population nobody has counted is the shape of
error ``CLAUDE.md`` records eight times over, so this is the count, with an artifact.

**IT ASKS ``catalogue.namespace`` AND DERIVES NOTHING.**  §3a states the rule once -- *"an
entry lives in the NARROWEST namespace that contains every position referencing it ...
referenced from one document → that document's module; from one domain → that domain; from
more than one domain → the shared namespace"* -- and ``codegen.catalogue.namespace`` is
that sentence.  ``catalogue.home`` is the same call for an L0 :class:`~codegen.catalogue.Entry`;
the shape layers carry no ``home`` property, so this module asks ``namespace`` of
:attr:`~codegen.catalogue.ShapeEntry.documents` directly rather than restating the
three-way test.  **A second reading of the rule here would be a second rule**, which is the
whole reason the ad-hoc-script row of ``CLAUDE.md`` is eight rows long.

**THE FOUR LAYERS, and why L1 and L3 are not among them.**

* **L0** -- value sets (``catalogue.collect``).  An entry is one enum vocabulary.
* **L2C** -- composed structures (``collect_shapes(admitted, "L2C", …)``).
* **L2A** -- the positions a document APPLIES an already-collected L2C entry at
  (``collect_applied``), whose entries are L2C's EXTENDED with those positions and the
  home re-decided over the union.  So an L2A entry and its L2C counterpart are **the same
  subject under two readings**, and the two columns may not be added: :func:`census`
  reports both and :func:`promoted` names the union, keyed by the entry's decided key.
* **L2** -- object structures read off a node's own ``properties``.

**L1 has no namespace to ask about**: a constrained scalar is declared in
``adcp.types.constraints``, a module with no document, and ``catalogue._home_name`` writes
the document into the NAME instead -- which is why :attr:`ScalarEntry.name` is never
``None`` where :attr:`ShapeEntry.name` is.  There is no per-domain constraints module for
an entry to be promoted out of, so the ruling does not reach that layer.  **L3 collects
nothing by derivation**: an array type renders as ``list[X]``, which Python writes once, so
``collect_shapes(…, "L3", …)`` has an empty ``entries`` by construction
(:class:`catalogue.Shapes`) and a cross-domain count over it could only ever be 0.  Both
are reported as their own rows with that reason, so the zero can be read.

**WHAT MOVES IS A DECLARATION, AND THE PUBLIC SPELLING IS THE CONSEQUENCE.**  A declaration
is written in the module of its home DOCUMENT (``emit.module_path``), and §1's domain
surface re-exports it from ``adcp.types.<domain>``.  So a promoted entry's class moves from
``_schemas/<home document>`` to the shared namespace, and the word
``adcp.types.<domain>`` publishes today moves to ``adcp.types.common``.  This module reports
the home document and its domain per entry; **it does not resolve the public SPELLING**,
because §4's speller runs inside the emission and a spelling derived here would be a second
derivation of it -- ``survey/adapter_surface.py``'s join is what answers for the words.

**NO VERDICT, AND THE ROOTED COLUMN IS A FACT AND NOT A FLAG.**  Before the ruling, an
entry stated at a document ROOT had two decided rules pointing at two homes and the column
was the contested set.  The ruling settles it -- a root moves like any other entry -- so the
column stays because it is the evidence the question existed, and no row here is a defect.

**BOTH BUNDLES, BECAUSE TWO OF THE FOUR LAYERS ARE EMPTY ON ONE OF THEM.**  The published
3.2 bundle is the pinned input and ``patch.for_build``'s is what every run reads
(``codegen.patch.for_build``: *"there is one patched bundle and not one per reader"*).
Measured 2026-11-26, the difference is not cosmetic: **L2C collects 0 entries on the
published bundle and 4 on the patched one, and L2A 0 against 1.**  A census over the
published bundle alone would have reported those two layers as structurally empty and the
reading *"L2C and L2A have no entries"* would have been an artifact of the input, which is
the ``name_length`` residue-column mistake ``CLAUDE.md`` records.  So both are measured and
the default reports both, which is ``tests_emit/test_catalogue_homes.py``'s own rule for a
property about the home rule.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from pathlib import Path

from codegen import catalogue, emit, patch

#: The published bundle, which is the pinned input.  :func:`bundles` is what pairs it with
#: the one a run actually reads.
PUBLISHED = Path("schemas/cache/3.2")

#: Where the artifacts go.  ``test-results/`` and never ``/tmp``: ``CLAUDE.md``'s *"a figure
#: with no artifact is not a measurement"*, and the nine rows behind it.
OUT = Path("test-results/catalogue-homes")

#: The layers that HAVE entries a namespace can be asked of, with the call that collects
#: each.  L1 and L3 are named in :data:`NO_ENTRIES` with the reason, so the instrument
#: reports why they are absent rather than being silently narrower than the ruling.
LAYERS = ("L0", "L2", "L2C", "L2A")

#: layer -> why it states no cross-domain population, for a layer the ruling's own words
#: reach and this census does not count.  Printed, so a reader does not have to infer that
#: four layers were a choice.
NO_ENTRIES = {
    "L1": (
        "a constrained scalar is declared in adcp.types.constraints, a module with no "
        "document and no per-domain counterpart -- catalogue._home_name writes the "
        "document into the NAME instead, so there is no namespace to promote out of"
    ),
    "L3": (
        "the array layer collects nothing by derivation (catalogue.Shapes): an array type "
        "renders as list[X], which Python writes once, so entries is empty by "
        "construction and a cross-domain count over it could only ever be 0"
    ),
}


def rows(bundle_dir: Path) -> list[dict[str, object]]:
    """One row per entry of every layer in :data:`LAYERS`, with the namespace §3a gives it.

    **The collections are the EMITTER'S OWN, assembled the way ``emit.emit`` assembles
    them** -- ``standing_order`` for the home rule's input, ``collect`` for L0, two
    ``collect_shapes`` calls, and ``collect_applied`` after L2C because it reads L2C's
    entries.  ``tests_emit/test_catalogue_homes.py`` assembles the same four for its own
    graph, and that is the point: a layer that stops collecting this way reddens there and
    is reported here, rather than this module reading a layer no run collects.
    """
    standing = emit.standing_order(bundle_dir)
    admitted = catalogue.Admitted(bundle_dir)
    l0 = catalogue.collect(bundle_dir, standing)
    l2c = catalogue.collect_shapes(admitted, "L2C", standing)
    l2a = catalogue.collect_applied(admitted, l2c, standing)
    l2 = catalogue.collect_shapes(admitted, "L2", standing)

    out: list[dict[str, object]] = []
    for entry in l0.entries.values():
        out.append(
            _row(
                layer="L0",
                key=repr(catalogue.value_list(entry.naming)),
                spelled=(
                    entry.title
                    or entry.name
                    or f"{entry.naming.document}{entry.naming.pointer or ' /'}"
                ),
                documents=entry.documents,
                at_document=entry.naming.document,
                at_pointer=entry.naming.pointer,
                rooted=bool(entry.rooted),
                restating=len(entry.restating),
            )
        )
    # ``shaped`` and not ``entry`` again: an L0 :class:`catalogue.Entry` and a
    # :class:`catalogue.ShapeEntry` are different types with differently-typed homes
    # (``naming`` against ``at``), and reusing the name narrows both to the first.
    for layer, shapes in (("L2", l2), ("L2C", l2c), ("L2A", l2a)):
        for shaped in shapes.entries.values():
            out.append(
                _row(
                    layer=layer,
                    key=repr(shaped.key),
                    spelled=shaped.spelled,
                    documents=shaped.documents,
                    at_document=shaped.at.document,
                    at_pointer=shaped.at.pointer,
                    rooted=any(p.is_a_root for p in shaped.positions),
                    restating=len(shaped.restating),
                )
            )
    return out


def _row(
    *,
    layer: str,
    key: str,
    spelled: str,
    documents: Collection[str],
    at_document: str,
    at_pointer: str,
    rooted: bool,
    restating: int,
) -> dict[str, object]:
    """One entry's row: where it lives, where it is declared today, and what moves.

    ``namespace`` is ``catalogue.namespace``'s answer and never a test restated here; the
    domain of the home document is ``emit.domain``'s, which is the derivation §1's surface
    re-exports by.  ``promoted`` is the two read together -- an entry whose namespace is
    the SHARED one and whose declaration sits in a domain module today.
    """
    where = catalogue.namespace(documents)
    domains = sorted({catalogue.domain(d) for d in documents})
    return {
        "layer": layer,
        "key": key,
        "spelled": spelled,
        "namespace": where,
        "promoted": where == catalogue.SHARED,
        "domains": domains,
        "documents": sorted(documents),
        "declared_in_document": at_document,
        "declared_in_domain": emit.domain(at_document),
        "declared_at_pointer": at_pointer,
        "rooted": rooted,
        "restating_positions": restating,
    }


def promoted(found: Iterable[Mapping[str, object]]) -> dict[str, list[Mapping[str, object]]]:
    """The promoted entries, and the UNION of L2C's and L2A's keyed by the decided key.

    L2A's entries are L2C's extended with the applied positions, so the same subject is in
    both and the two columns may not be added.  The union is keyed on
    ``(layer-pair, key)``: an entry promoted at L2C and again at L2A is ONE declaration
    that moves, and a sum over the layers would double it.  **This is the figure the ruling
    needs** -- how many declarations move -- and the per-layer counts beside it are what
    each layer sees.
    """
    chosen = [row for row in found if row["promoted"]]
    composed: dict[object, Mapping[str, object]] = {}
    for row in chosen:
        if row["layer"] in ("L2C", "L2A"):
            # L2A's reading wins where both hold the key, because its ``documents`` is the
            # union and its home is re-decided over it -- so it is the wider statement of
            # the same subject and the narrower one cannot contradict it.
            if row["layer"] == "L2A" or row["key"] not in composed:
                composed[row["key"]] = row
    return {
        "L0": [row for row in chosen if row["layer"] == "L0"],
        "L2": [row for row in chosen if row["layer"] == "L2"],
        "L2C|L2A": sorted(composed.values(), key=lambda r: (r["spelled"], r["key"])),
    }


def _surfaced(bundle_dir: Path) -> dict[tuple[str, str], tuple[str, str]] | None:
    """``(module, symbol)`` -> the ``(domain, word)`` §1's surface publishes it at.

    **THE JOIN THAT SAYS WHETHER A PROMOTION HAS ANYTHING TO MOVE.**  A cross-domain
    namespace is a reading of the catalogue; what a consumer meets is the DOMAIN SURFACE,
    and an entry whose class §1 exports under no word has no public spelling to relocate.
    Counting the entries without asking this is the shape of error ``CLAUDE.md`` records
    as *"0 classes sit at a composed address"* -- a column summarised into a claim the
    artifact could not support.

    Read off ``Emitted.surface`` and ``Emitted.published`` -- the run's own record of §1's
    export set and of reading 6's inner word -- through ``tests_emit/compiled.py``'s store,
    so this is the compile the suite already made and not a second one.  ``None`` where the
    store cannot be reached, which is reported rather than silently read as an empty join.
    """
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests_emit"))
    try:
        import compiled as store
        import fresh
    except ImportError:
        return None
    if bundle_dir != fresh.BUNDLE:
        # The record is a function of the bundle the run read, and the published bundle is
        # not that bundle: a join against the wrong one would answer about documents the
        # other does not hold.  Reported as absent rather than approximated.
        return None
    held = store.compiled(bundle_dir, fresh.population())
    surfaced: dict[tuple[str, str], tuple[str, str]] = {}
    for module, exports in held.surface.items():
        renamed = held.published.get(module, {})
        for symbol in exports:
            surfaced[(module, symbol)] = (
                emit.module_domain(module),
                renamed.get(symbol, symbol),
            )
    out: dict[tuple[str, str], tuple[str, str]] = {}
    #: The SYMBOL at each home is the run's own (``Emitted.declared``: document -> pointer
    #: -> the symbol declared there), so the join is keyed on the thing the walk decided
    #: and never on a name re-derived here.
    for document, by_pointer in held.declared.items():
        for pointer, symbol in by_pointer.items():
            word = surfaced.get((emit.module_path(document), symbol))
            if word is not None:
                out[(document, pointer)] = word
    return out


def census(bundle_dir: Path) -> dict[str, object]:
    """The whole measurement: per-layer counts, the union, and every row."""
    found = rows(bundle_dir)
    per_layer: dict[str, object] = {}
    for layer in LAYERS:
        mine = [row for row in found if row["layer"] == layer]
        chosen = [row for row in mine if row["promoted"]]
        spans = Counter(len(row["domains"]) for row in chosen)
        per_layer[layer] = {
            "entries": len(mine),
            "cross-domain (namespace == common)": len(chosen),
            "spanning two domains": spans.get(2, 0),
            "spanning three or more": sum(v for k, v in spans.items() if k >= 3),
            "stated at a ROOT": sum(1 for row in chosen if row["rooted"]),
            "not rooted": sum(1 for row in chosen if not row["rooted"]),
            "namespaces": dict(sorted(Counter(row["namespace"] for row in mine).items())),
            "declared in domain today": dict(
                sorted(Counter(row["declared_in_domain"] for row in chosen).items())
            ),
        }
    union = promoted(found)
    #: **THE PUBLIC WORD EACH PROMOTED ENTRY HAS TODAY**, joined onto the surface record.
    #: An entry with no word has no public spelling to relocate, so the ruling moves its
    #: declaration's namespace and nothing a consumer writes -- which is a different
    #: quantity from the entry count and is reported as its own.
    words = _surfaced(bundle_dir)
    moving_words: list[dict[str, object]] = []
    wordless = 0
    for layer in ("L0", "L2", "L2C|L2A"):
        for row in union[layer]:
            at = (row["declared_in_document"], row["declared_at_pointer"])
            found_word = None if words is None else words.get(at)
            if found_word is None:
                wordless += 1
                continue
            domain_now, word = found_word
            moving_words.append(
                {
                    "layer": row["layer"],
                    "spelled": row["spelled"],
                    "word": word,
                    "from": f"adcp.types.{domain_now}.{word}",
                    "to": f"adcp.types.{catalogue.SHARED}.{word}",
                    "declared_in": row["declared_in_document"],
                    "rooted": row["rooted"],
                }
            )
    return {
        "bundle": str(bundle_dir),
        "per_layer": per_layer,
        "layers with no entries to ask": NO_ENTRIES,
        "declarations that MOVE": {
            "L0": len(union["L0"]),
            "L2": len(union["L2"]),
            "L2C|L2A (one subject, two readings -- deduplicated by decided key)": len(
                union["L2C|L2A"]
            ),
            "total": len(union["L0"]) + len(union["L2"]) + len(union["L2C|L2A"]),
        },
        "public words that move": (
            "the surface record is not readable for this bundle"
            if words is None
            else {
                "words": len(moving_words),
                "entries with no public word (declaration moves, no consumer spelling does)": (
                    wordless
                ),
            }
        ),
        "moving_words": moving_words,
        "promoted": union,
        "rows": found,
    }


def bundles(published: Path) -> dict[str, Path]:
    """The two readings of this version a home census has to range over.

    Named rather than discovered, which is ``tests_emit/test_catalogue_homes.py``'s own
    rule: there are exactly two -- the published bundle and the one ``patch.for_build``
    hands every run -- and an instrument that globbed for them would be making a different
    claim.
    """
    return {"published": published, "patched (patch.for_build)": patch.for_build(published)}


def _report(named: str, found: Mapping[str, object]) -> None:
    """One bundle's table, printed.  The JSON artifact carries the rows."""
    per_layer = found["per_layer"]
    print(f"\n{named}: {found['bundle']}\n")
    head = (
        f"{'layer':6s} {'entries':>8s} {'cross-domain':>13s} {'2 dom':>6s} "
        f"{'3+ dom':>7s} {'ROOTED':>7s} {'not':>5s}"
    )
    print(head)
    print("-" * len(head))
    for layer in LAYERS:
        mine = per_layer[layer]
        print(
            f"{layer:6s} {mine['entries']:8d} "
            f"{mine['cross-domain (namespace == common)']:13d} "
            f"{mine['spanning two domains']:6d} {mine['spanning three or more']:7d} "
            f"{mine['stated at a ROOT']:7d} {mine['not rooted']:5d}"
        )
    print("\nDECLARATIONS THAT MOVE (L2A extends L2C, so the two are one subject):")
    for key, value in found["declarations that MOVE"].items():
        print(f"  {key:62s} {value}")
    print("WHERE THEY ARE DECLARED TODAY, per layer:")
    for layer in LAYERS:
        held = per_layer[layer]["declared in domain today"]
        if held:
            print(f"  {layer:5s} " + ", ".join(f"{k} {v}" for k, v in held.items()))
    print("PUBLIC WORDS THAT MOVE (joined onto §1's export record):")
    spelled = found["public words that move"]
    if isinstance(spelled, str):
        print(f"  {spelled}")
    else:
        for key, value in spelled.items():
            print(f"  {key:70s} {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bundle",
        type=Path,
        default=PUBLISHED,
        help="the PUBLISHED bundle; the patched one is derived from it and both are measured",
    )
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    print("THE CROSS-DOMAIN POPULATION, per layer and over both bundles")
    held = {named: census(where) for named, where in bundles(args.bundle).items()}
    for named, found in held.items():
        _report(named, found)
    print()
    for layer, why in NO_ENTRIES.items():
        print(f"{layer}: no entries to ask -- {why}")

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "homes.json").write_text(json.dumps(held, indent=1) + "\n")
    print(f"\nwritten: {args.out / 'homes.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
