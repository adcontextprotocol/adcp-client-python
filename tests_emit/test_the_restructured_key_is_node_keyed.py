"""``assign``'s ``restructured`` key joins on the NODE, and survives a bundle bump.

``codegen.structure.THE_NODE_IS_THE_KEY`` is the key and this file is what grades it.  It is
the second producer of one defect: ``survey/adapter_surface.py``'s join compared **upstream's
9.6.1 emission of bundle 3.2** against **our emission of bundle 3.3** on six content-sensitive
keys, and ``codegen/lower/names.assign`` did the same thing with a structural digest --
``codegen.structure.STRUCTURAL_IDENTITY`` -- over ``codegen/published.json``.

**WHAT A CROSS-VERSION STRUCTURE MATCH COSTS, MEASURED HERE.**  One compiler, two bundles,
the digest as the key: **698** words bound on 3.2 and **643** on 3.3.  Sixty lost -- 54 of
them ``unmatched`` because the document's own content moved under the key -- and **five
gained**, which is the half a count hides: a class of ours whose 3.3 content came to equal
upstream's 3.2 content at a position upstream never published that word for.  So the key was
wrong in both directions, and neither direction is visible in the total.

``media_buy/product_fields.ProductResponseField`` is the one that was expensive.  Its
document is an array of a 38-member enumeration on 3.2 and a 40-member one on 3.3
(``installments`` and ``creative_policy`` arrive), the member value list IS the structural
identity of an enumeration, so the digest moved and the word stopped being emitted --
**1,111 + 10 of a 1,228-failure run** were ``ImportError: cannot import name
'ProductResponseField'``.

**THE REPAIR IS THE NODE AND NOT A LOOSER DIGEST**, which is
``survey/repin_applied_decisions.py``'s own sentence: "a decision's subject is a position in
a document ... so the join is on ``(document, pointer)``.  Nothing is matched on spelling, on
a prefix or on a suffix, which is what makes this a re-measure rather than a guess."  The
ladder is run where it is valid -- against our emission of the bundle UPSTREAM emitted -- and
the answer is carried through the pointer into every later emission
(``codegen.structure.nodes_from``, spliced into the index by
``python -m codegen.structure --bundle schemas/cache/3.2 --write``).

**AND IT REFUSES RATHER THAN CHOOSING**, mirroring that module's three refusals rather than
inventing others: the position is no longer declared (``position-no-longer-declared``, which
is ``CLAUDE.md``'s CLOSED row and the owner's call), the position resolves to several symbols
now (``node-ambiguous``, which is ``MAP IT ONE TO MANY``), and the index places the word
nowhere while a digest would still reach something (``structure-only-match``, the
cross-version coincidence named instead of bound).

**WHAT IS ASSERTED.**  Five things:

* the committed node block is what a fresh transport over a 3.2 run derives -- a
  RE-DERIVATION and not a comparison against a recorded figure, which is the one shape
  ``docs/plan/derived-surface-inventory.md`` found cannot go stale;
* on bundle 3.2 the node key and the digest bind the SAME set, word for word, which is what
  makes the transport faithful rather than merely different;
* on bundle 3.3 nothing the digest lost is lost any more, and each word still unbound names
  its refusal;
* ``ProductResponseField`` resolves, by import, off the module a consumer asks;
* and no word is bound by a cross-version structural coincidence.
"""

from __future__ import annotations

import collections
import importlib
import json
import pathlib

import fresh
import pytest
from compiled import compiled
from nodeset import claimed

from codegen import bundle, emit, render, structure

#: Where this module's figures land.  ``CLAUDE.md``: "a figure with no artifact is not a
#: measurement", and the whole reason ``/tmp`` is forbidden for one.
OUT = pathlib.Path("test-results/restructured-key")

#: **THE BUNDLE UPSTREAM'S EMITTED TREE WAS GENERATED FROM**, which is the only one the
#: structural ladder may be run against: both sides then describe one document.  It is
#: ``tests_emit/fresh.py``'s ``SECOND``, patched with the sets that can reach a bundle other
#: than the one they were authored against (``fresh.CROSSABLE``).
#:
#: **AND IT IS THE ONLY 3.2 DERIVATION OBTAINABLE, which is why the committed transport is
#: older than anything a run can compare it against.**  ``patch.for_build(SECOND)`` asks for
#: the whole ``BUILD`` and raises: four replacements were re-authored onto bundle 3.3 at
#: ``7c9bc4e1d``, and a whole file computed from one published text cannot be copied over
#: another (``codegen/patch.py:975``).  The committed block was derived on 2026-12-08 from
#: 3.2 with all thirteen sets, so the pair that remains is a 253-document block against a
#: 252-document derivation.
PINNED = fresh.SECOND_PATCHED

#: **THE BUNDLE THIS BRANCH EMITS**, ``tests_emit/fresh.py``'s ``BUNDLE``.  Every figure this
#: module states names which of the two it came from, because a reader comparing two numbers
#: from two bundles is how this defect was produced.
CURRENT = fresh.BUNDLE

#: **THE CASE THAT COST THE SUITE, as the one row this file states by hand.**  Upstream's
#: ``ProductResponseField`` is the 38-member enumeration of
#: ``media-buy/product-fields.json#/items`` on bundle 3.2; the same position states 40 members
#: on 3.3, and ours is named from the position (``Item``) rather than from upstream's word.
#: The module is a pure prefix mirror of ``_schemas``, which is the path the demand arrives
#: at: ``adcp.types.domains.media_buy.product_fields``.
THE_CASE = (
    "media-buy/product-fields.json",
    "/items",
    "ProductResponseField",
    "adcp.types.domains.media_buy.product_fields",
)


#: **THE SECOND CASE, AND THE ONE THE NODE KEY GETS WRONG WITHOUT THE ARITY GATE.**
#: ``core/evaluator-spec.json`` states three root ``oneOf`` arms on bundle 3.2 --
#: ``exemplars``, ``evaluator_id``, ``agent_url`` -- and 3.3 removes the MIDDLE one.  So
#: ``/oneOf/1`` means a different subject in the two bundles and ``/oneOf/2`` is gone, and a
#: transport keyed on the bare pointer binds upstream's word for the REMOVED subject
#: (``EvaluatorSpec2``) while refusing their word for the surviving one
#: (``EvaluatorSpec3``).  Measured: that cost **9,747** collection errors, because
#: ``src/adcp/types/legacy_names.py`` -- a generated restatement with no clause over it,
#: ``docs/plan/derived-surface-inventory.md`` row 6 -- imports ``EvaluatorSpec3`` at module
#: scope and every test that touches ``adcp.types`` goes through it.
#:
#: ``(document, module, the word that must bind, the symbol it must reach, the word that must
#: be refused)``.
THE_SHIFTED_ARM = (
    "core/evaluator-spec.json",
    "core/evaluator_spec",
    "EvaluatorSpec3",
    "/oneOf/1",
    "EvaluatorSpec2",
)


@pytest.fixture(scope="module")
def on_32() -> emit.Emitted:
    return compiled(PINNED, sorted(bundle.portable(PINNED)))


@pytest.fixture(scope="module")
def on_33() -> emit.Emitted:
    return compiled(CURRENT, sorted(bundle.portable(CURRENT)))


def _flat(record: dict[str, dict[str, str]]) -> dict[tuple[str, str], str]:
    """``(module, word) -> value`` over one of ``Emitted``'s module-keyed records."""
    return {(m, w): s for m, words in record.items() for w, s in words.items()}


def _symbols(run: emit.Emitted) -> dict[str, dict[str, str]]:
    """document -> pointer -> symbol: ``ir.Module.symbols``, through the one re-joiner.

    ``codegen.structure.symbol_tables`` and not a merge spelled here, for the reason its own
    docstring carries: the merge ORDER is wrong one way round and the wrong way cost seven
    words of bundle 3.2 a ``node-ambiguous`` refusal.  Two spellings of it would be two
    places that mistake can be made again.
    """
    return structure.symbol_tables(run.declared, run.adopted)


def test_the_index_carries_the_node_key_at_all() -> None:
    """``codegen/published.json`` has a ``nodes`` block, and the run therefore joins on it.

    **THE ONE ASSERTION THAT KEEPS EVERY OTHER FIGURE HERE NON-VACUOUS.**
    ``codegen.structure.bind`` treats a missing block as "this index predates the key" and
    falls back to the digest, so a checkout whose index was regenerated by ``python -m survey
    published_structures`` -- which does not know about this block and drops it -- would quietly
    go back to the broken join with no count moving at the join's own call site.  That writer
    is the hazard this test exists for.
    """
    assert structure.has_nodes(), (
        "codegen/published.json carries no `nodes` block, so the run has fallen back to the "
        "structural digest -- regenerate with `python -m codegen.structure --bundle "
        f"schemas/cache/3.2 --write`.  {structure.THE_NODE_IS_THE_KEY}"
    )
    placed = structure.published_nodes()
    claimed("documents the committed transport places a word in", placed)
    words = claimed(
        "words the committed transport places at a node",
        ((d, w) for d, r in placed.items() for w, ps in r["at"].items() if ps),
    )
    claimed(
        "documents whose array ARITY the transport records, so a shifted pointer is caught",
        (d for d, r in placed.items() if r["arity"]),
    )
    header = structure.provenance()
    assert header.get("nodes_words") == len(words), {
        "the index's own header": header.get("nodes_words"),
        "the block holds": len(words),
    }


def test_the_committed_transport_is_what_a_fresh_derivation_says(on_32: emit.Emitted) -> None:
    """The node block is RE-DERIVED from a 3.2 run and compared, not read against a figure.

    ``docs/plan/derived-surface-inventory.md``'s own conclusion about the thirteen generated
    restatements: "a clause that re-derives cannot go stale; a clause that compares against a
    committed figure goes stale with the figure."  So this recomputes the transport from the
    same run the committed block was derived from and demands equality document for document.

    It is also the fire probe for the notion: change ``from_declarations``, change §4's
    content dedup, or move an emitted name, and this reddens -- which is the signal wanted,
    because a transport nobody re-derived is a transport the run is joining on by accident.

    **WHAT IT DOES NOT GRADE, SAID OUT LOUD.**  The run it re-derives from joins on the block
    it is being compared against, so this is a FIXED POINT and not the bootstrap: it catches
    a block that has drifted from the emission and cannot catch a block that was wrong when
    it was first derived.  :func:`test_on_upstream_s_own_bundle_the_two_keys_agree` is the
    bootstrap, and it reads the digest off the run's own text precisely so the block cannot
    reach it.
    """
    fresh = structure.nodes_from(
        on_32.restructured,
        _symbols(on_32),
        {emit.module_path(document): document for document in on_32.emitted},
    )
    committed = structure.published_nodes()
    fresh = {d: r for d, r in fresh.items() if r["at"]}
    committed = {d: r for d, r in committed.items() if r["at"]}
    claimed("documents compared between the committed transport and a fresh one", fresh)
    only_fresh = sorted(set(fresh) - set(committed))
    only_committed = sorted(set(committed) - set(fresh))
    differ = sorted(d for d in set(fresh) & set(committed) if fresh[d] != committed[d])
    # **THE WHOLE DELTA, ON DISK.**  ``CLAUDE.md``: a figure with no artifact is not a
    # measurement, and the assertion below prints eight documents of each set and four of the
    # differences.  Written before the assertion so a red run leaves the record behind.
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "transport-delta.json").write_text(
        json.dumps(
            {
                "bundle the fresh derivation reads": str(PINNED),
                "bundle the committed block names": structure.provenance().get("nodes_bundle"),
                "documents in a fresh derivation": len(fresh),
                "documents in the committed block": len(committed),
                "in a fresh derivation only": only_fresh,
                "in the committed block only": only_committed,
                "placed differently": {
                    document: {"fresh": fresh[document], "committed": committed[document]}
                    for document in differ
                },
            },
            indent=1,
            sort_keys=True,
        )
        + "\n"
    )
    assert not (only_fresh or only_committed or differ), {
        "in a fresh derivation only": only_fresh[:8],
        "in the committed block only": only_committed[:8],
        "placed differently": {d: (fresh[d], committed[d]) for d in differ[:4]},
        "artifact": str(OUT / "transport-delta.json"),
        "regenerate": "python -m codegen.structure --bundle schemas/cache/3.2 --write",
        "and that command RAISES today": "`_main` calls `patch.for_build(ns.bundle)` with the "
        "whole BUILD, and four replacements are authored against bundle 3.3. It owes the "
        "selection the refusal itself names -- `for_build(<bundle>, [s for s in BUILD if "
        "...])`, which `tests_emit.fresh.CROSSABLE` already derives from the manifests.",
    }


def test_on_upstream_s_own_bundle_the_two_keys_agree(on_32: emit.Emitted) -> None:
    """On bundle 3.2 the node key binds exactly what the digest bound -- word for word.

    **THIS IS THE BOOTSTRAP, AND WITHOUT IT THE TRANSPORT'S JUSTIFICATION IS CIRCULAR.**
    ``codegen/published.json``'s node block is derived from a run, and that run now joins on
    the block -- which is ``CLAUDE.md``'s ``BOUND-WITHOUT-A-KEY`` shape exactly: "the
    justification was the previous run's output, and a regeneration is precisely the moment
    such a justification evaporates".  So the DIGEST arm is recomputed here from the run's
    own emitted TEXT, which is a reading the block cannot influence, and the node arm's
    record is required to equal it on the one bundle where the digest is valid.

    ``structure.bind`` is called with four arguments, which is its own spelling of "this
    index carries no node key", so the comparison is between the two ARMS of one function
    rather than against a remembered number.  It is the same derivation
    ``tests_emit/test_the_published_structure_is_bound.py`` makes and asked for the opposite
    reason: that one grades the two READERS of one key, this one grades the two KEYS.
    """
    index = structure.published()
    roots = bundle.package_roots(PINNED)
    at = {emit.module_path(document): document for document in on_32.emitted}
    vocabularies = structure.value_lists(
        text for name, text in sorted(on_32.files.items()) if name.endswith(".py")
    )
    disagree: dict[str, dict[str, object]] = {}
    for module, words in sorted(on_32.restructured.items()):
        text = on_32.files.get(f"{emit.module_file(at[module], roots)}.py")
        if text is None:
            continue
        ours = structure.from_source(text, vocabularies)
        root = next((s for s, kind in on_32.surface.get(module, {}).items() if kind == "root"), "")
        occupied = (structure.names_bound(text) | render.CARRIERS) - frozenset(words)
        digest, _ = structure.bind(ours, index.get(module, {}), root, occupied)
        if digest != words:
            disagree[module] = {
                "the node key bound": {k: v for k, v in words.items() if digest.get(k) != v},
                "the digest binds": {k: v for k, v in digest.items() if words.get(k) != v},
            }
    claimed("modules the two keys were compared on", on_32.restructured)
    assert not disagree, {
        "the transport and the digest disagree on upstream's own bundle": dict(
            sorted(disagree.items())[:4]
        ),
        "key": structure.THE_NODE_IS_THE_KEY,
    }


def test_the_bundle_bump_loses_no_word_the_document_still_declares(
    on_32: emit.Emitted, on_33: emit.Emitted
) -> None:
    """Across 3.2 -> 3.3 a word is bound, or its POSITION is gone and the refusal says so.

    **THE MEASUREMENT AND THE GATE IN ONE**, because the figure is the assertion: every word
    the digest bound on 3.2 must be bound on 3.3 unless something about the word's own
    position changed -- and "the content under it moved" is not something about its position.
    A word that is unbound and refused ``unmatched`` is the defect reappearing, so that
    refusal is what this fails on.
    """
    was, now = _flat(on_32.restructured), _flat(on_33.restructured)
    refusal = _flat(on_33.unbound)
    lost = sorted(set(was) - set(now))
    reasons = collections.Counter(
        refusal.get(key, "ABSENT-FROM-THE-RECORD") for key in lost
    )
    report = {
        "bundles": {"was": "schemas/cache/3.2", "now": "schemas/cache/3.3"},
        "modules": {"was": len(on_32.restructured), "now": len(on_33.restructured)},
        "restructured": {"was": len(was), "now": len(now)},
        "recased": {"was": len(_flat(on_32.recased)), "now": len(_flat(on_33.recased))},
        "stated": {"was": len(_flat(on_32.stated)), "now": len(_flat(on_33.stated))},
        "lost": len(lost),
        "gained": len(set(now) - set(was)),
        "moved": sum(1 for k in set(was) & set(now) if was[k] != now[k]),
        "lost_by_reason": dict(reasons),
        "refusals_now": dict(collections.Counter(refusal.values())),
        "lost_rows": [
            {
                "module": m,
                "word": w,
                "was": was[(m, w)],
                "refusal": refusal.get((m, w), "ABSENT-FROM-THE-RECORD"),
            }
            for m, w in lost
        ],
        "gained_rows": [
            {"module": m, "word": w, "now": now[(m, w)]} for m, w in sorted(set(now) - set(was))
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "population.json").write_text(json.dumps(report, indent=1) + "\n")
    claimed("words the key binds on the bundle this branch emits", now)
    content_moved = sorted(
        (m, w) for m, w in lost if refusal.get((m, w)) in ("unmatched", "ambiguous")
    )
    assert not content_moved, {
        "words lost to a CONTENT move, which the node key exists to carry": content_moved,
        "artifact": str(OUT / "population.json"),
        "key": structure.THE_NODE_IS_THE_KEY,
    }


def test_no_word_is_bound_by_a_cross_version_coincidence(on_33: emit.Emitted) -> None:
    """A digest match the transport does not place is REPORTED, never bound.

    The other half of the bump, and the half a total hides: five words bound on 3.3 that the
    ladder could not place on 3.2, each reaching a class of ours whose content came to equal
    upstream's at a position upstream never published the word for.  Under the node key those
    are ``structure-only-match`` -- a named refusal and a population a reader can range over,
    which is ``REFUSALS``' own rule that an undecidable join is a defect to name.
    """
    coincidences = sorted(
        (module, word)
        for module, words in on_33.unbound.items()
        for word, why in words.items()
        if why == "structure-only-match"
    )
    bound = _flat(on_33.restructured)
    assert not [k for k in coincidences if k in bound], "refused and bound at once"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "coincidences.json").write_text(
        json.dumps([{"module": m, "word": w} for m, w in coincidences], indent=1) + "\n"
    )
    claimed("digest matches the transport refuses as cross-version coincidences", coincidences)


def test_a_removed_middle_arm_does_not_shift_a_published_word(on_33: emit.Emitted) -> None:
    """:data:`THE_SHIFTED_ARM`: the word follows the SUBJECT and not the index.

    **A POINTER THROUGH AN ARRAY IS THE ONE NODE THAT CAN LIE**, and this is the pair that
    proves the arity gate is doing something: the word whose recorded index is gone must
    bind, and the word whose recorded index SURVIVED WITH A DIFFERENT MEANING must not.  Both
    halves, because binding the second one is the failure that looks like a success -- a
    count of bound words is identical either way, and the public surface then advertises
    upstream's word for a subject bundle 3.3 deleted.
    """
    document, module, binds, pointer, refused = THE_SHIFTED_ARM
    symbols = _symbols(on_33).get(document, {})
    ours = symbols.get(pointer)
    assert ours is not None, f"this run declares nothing at {document}#{pointer}"
    recorded = on_33.restructured.get(module, {})
    assert recorded.get(binds) == ours, {
        "the run bound": recorded.get(binds),
        "the surviving arm": f"{ours} at {pointer}",
        "the transport recorded": structure.published_nodes()[document]["at"].get(binds),
    }
    assert refused not in recorded, {
        "bound upstream's word for a subject bundle 3.3 removed": recorded.get(refused),
        "owed": "a refusal, because the index it names now holds another arm",
    }
    assert on_33.unbound.get(module, {}).get(refused) == "arity", {
        refused: on_33.unbound.get(module, {}).get(refused),
        "owed": "arity",
        "why": structure.REFUSALS["arity"],
    }


def test_the_word_the_suite_turned_on_resolves(on_33: emit.Emitted) -> None:
    """``ProductResponseField`` is the class at ``media-buy/product-fields.json#/items``.

    Asserted twice and the second one is the gate: the run's RECORD says the word is bound to
    the symbol the current emission declares at that pointer, and the IMPORT a consumer makes
    answers with the same object.  ``1,111 + 10`` of a 1,228-failure run were that import.
    """
    document, pointer, word, module = THE_CASE
    placed = structure.published_nodes().get(document, {}).get("at", {})
    assert placed.get(word) == [pointer], {
        "where the transport places it": placed.get(word),
        "where upstream published it": pointer,
    }
    symbols = _symbols(on_33).get(document, {})
    ours = symbols.get(pointer)
    assert ours is not None, f"this run declares nothing at {document}#{pointer}"
    recorded = on_33.restructured.get(emit.module_path(document), {})
    assert recorded.get(word) == ours, {"the run bound": recorded.get(word), "at the node": ours}
    carried = importlib.import_module(module)
    theirs, mine = getattr(carried, word, None), getattr(carried, ours, None)
    assert theirs is not None, f"{module} does not carry {word}"
    assert theirs is mine, f"{module}: {word} is not {ours}"
