"""THE SECOND BUNDLE IS GRADED, and until this file nothing in the suite read it.

The owner's standing goal is one sentence: *the SDK is emitted according to the schema, no
duplication, faithful checks -- and the same must be true for 3.3 as for 3.2.*  Bundle
3.3.0-beta.0 was committed at ``2f5a7af3b`` as "the second bundle the goal is verified
against" and then verified by nothing: an AST sweep for a test module naming it found
``tests/test_cells.py``'s DOCSTRING and no code anywhere.  So the one claim the second
bundle makes on the compiler -- that it compiles -- was carried by a lane's terminal and
would have gone red silently.

**WHAT WENT RED WHILE NOTHING READ IT, which is this file's whole subject.**  At
``2f5a7af3b`` the compiler read bundle 3.3 as

::

    emitted 946 / refused 192 (deferred 3, verdict 189); accounted 1135
    primary 6, chained 186

and **189 of those 192 were one loop**.  Three documents carried the primary verdict

::

    $ref at /: a reference cycle:
    core/brand-ref.json -> brand.json -> core/identity-relying-party.json -> core/brand-ref.json

and 186 more refused through the chain.  **Two of the loop's three hops are the bundle's
own ``$ref``s and the third is not in the bundle at all.**  A three-colour DFS over bundle
3.3's own reference graph -- 4,862 absolute and 458 local ``$ref``s over 1,138 portable
documents -- finds 0 cycles.  The closing hop was OURS: §3a's catalogue placed the L2 entry
titled *Data Subject Contestation* -- stated at ``brand.json#/definitions/`` and at
``core/brand-ref.json#/properties/data_subject_contestation`` -- in ``brand.json``, because
the home order was TITLE-FIRST and only ``brand.json``'s position carries the title.  That
made ``core/brand-ref.json`` import from ``brand.json``, which already reached
``core/brand-ref.json`` through ``core/identity-relying-party.json``; ``emit.needs`` unions
the catalogue edge with the ``$ref`` edges, and ``emit.order`` makes a cycle a verdict for
every document on it.

``catalogue.shape_ranked`` is where that was fixed and its docstring carries the
measurement.  **This file is the part that was missing**: the rule went from one that could
produce a cycle to one that is much less able to, and nothing graded the difference on a
bundle that had realised it.

**IT GRADES THE OUTCOME AND NOT THE RULE**, which is deliberate.  The relation
``emit.order`` ranges over is assembled inside ``emit.emit`` from four catalogue layers; a
check that rebuilt it here would be a second statement of that assembly and would pass a
day when the two diverged.  What a refusal's own ``detail`` says is the compiler's answer
and nothing else's, so that is what is read.

**AND WHICH BUNDLE IS SECOND IS NOT A CONSTANT, which is what this file was re-measured
for on 2026-12-13.**  3.3 was the second bundle while 3.2 was emitted; the pin moved and
3.2 is the second bundle now that 3.3 is emitted (``tests_emit/fresh.py``'s ``SECOND``,
whose docstring names this file as owing the re-measurement).  Every figure here was a
reading of 3.3 spelled as a literal, so the pin re-pointed each one at a bundle nobody had
counted: the refusal inventory became a ceiling over 3.2's refusals, ``DISSENTING`` named
3.3's stale reference while asserting 3.2 dissents nowhere, and the loop's third hop is a
document 3.2 does not contain.  Four reds, none of them an emitter defect.

So every figure here is held under the BUNDLE it was measured over
(``tests_emit/nodeset.py``'s ``per_bundle``), both readings are kept, and the next pin
makes a key ABSENT rather than making a figure wrong.
"""

from __future__ import annotations

import json
from pathlib import Path

import fresh
import pytest
from compiled import compiled
from nodeset import claimed, per_bundle, ratchet

from codegen import bundle, patch

#: The second bundle, taken from the ONE declaration (``tests/fresh.py``) rather than
#: spelled here -- ``adcp-client-python-lzzj.11``'s rule.
SECOND = fresh.SECOND
#: The FIRST bundle, published and unpatched, for the two claims below that are about both.
PUBLISHED = fresh.PUBLISHED

#: **The patch set the second bundle is graded against: five extractions and no addition.**
#:
#: **UPSTREAM HAS NOT LANDED #8735 AND NEITHER PINNED BUNDLE STATES IT**, which is a
#: re-measurement of 2026-12-13 and reverses what this comment said.  The bundle whose bytes
#: carried the title was built at ``9c32fa997``, a commit on the FORK's branch
#: ``schemas/title-data-subject-contestation-8735``; it sat at ``schemas/cache/3.3`` and is
#: not in this checkout.  ``schemas/cache/3.3`` is upstream's 3.3.0 release
#: (``adcp-client-python`` ``10.2.1``, 1,770 documents), and
#: ``brand.json#/definitions/data_subject_contestation`` carries no ``title`` key in it or in
#: ``schemas/cache/3.2``.  So all thirteen entries of ``patches/8735`` APPLY to both pins and
#: the removability guarantee is graded on a bundle this file CONSTRUCTS -- see
#: :func:`test_the_addition_a_bundle_already_states_refuses_by_name` for why a guarantee
#: graded by whichever pin happens to state a keyword stops being graded when a pin moves.
EXTRACTIONS = Path("patches/8525")
#: ``patches/8735``: thirteen additions and **zero extractions**, which is the second half of
#: :func:`codegen.patch.load`'s revision -- a manifest that adds no reference asks the bundle
#: for no base URI.
ADDITIONS = Path("patches/8735")

#: **The base URI each bundle publishes under, read off its own references.**
#:
#: Held per bundle because the prefix IS the bundle's version: a literal here is a
#: statement about one pin, and the pin moved twice -- 3.3 published under
#: ``3.3.0-beta.0`` when this file was written and publishes under ``3.3.0`` at the
#: release.  Keyed, the stale spelling is a missing key and not a wrong answer.
PREFIX = {
    "3.2": "https://adcontextprotocol.org/schemas/3.2.7/",
    "3.3": "https://adcontextprotocol.org/schemas/3.3.0/",
}

#: **Every reference that disowns the base URI its own bundle publishes under, per bundle.**
#:
#: **3.3 DISSENTS ONCE and it is an upstream ask**: ``static/schemas/source/extensions/
#: adcp.json:12`` carries a literal ``.../schemas/3.2.1/`` URI, the bundle publishes under
#: ``3.3.0``, and ``core/opportunity-context.json`` EXISTS in 3.3 -- so the reference
#: resolves by document path and what it resolves to is 3.3's copy and not 3.2.1's.  One
#: line upstream: the URI spelled ``3.3.0``, or relative.
#:
#: **3.2 DISSENTS NOWHERE**, which is the half that makes the reading a reading of the
#: FUNCTION rather than of one bundle: one derivation answers for a bundle that is
#: unanimous and for a bundle that is not.
#:
#: **THE PIN MOVED AND THIS PAIR READ BACKWARDS.**  Until 2026-12-13 the dissent was
#: asserted of :data:`SECOND` and unanimity of :data:`PUBLISHED`, because 3.3 was the second
#: bundle; after the pin that asked 3.3 to be unanimous and 3.2 to carry the stale
#: reference, and the clause reported the dissent as news in the wrong direction.  Keyed by
#: bundle, the assignment can move again without touching either reading.
#:
#: Asserted as an EQUALITY in both directions, unlike :data:`REFUSES`, because both
#: directions are news: a second such reference is a bundle whose base is drifting, and the
#: day upstream fixes this one the check reddens and names the line to delete.  The bundles
#: are pinned and ``tests/test_a_bundle_states_which_upstream_it_is.py`` gates the pin, so
#: this is a fact about a frozen input and not a count that moves with emission.
DISSENTING: dict[str, tuple[tuple[str, str], ...]] = {
    "3.2": (),
    "3.3": (("extensions/adcp.json", "/properties/opportunity"),),
}

#: Every document of bundle 3.3 the compiler refuses, and the row that owns each.
#:
#: **MEASURED over the 1,138 portable documents of ``schemas/cache/3.3``**: 6 refusals, 4
#: primary over 4 keywords and 2 chained behind two of them.  Each primary is named by the
#: keyword the compiler reports and the pointer it reports it at, so a reader can re-derive
#: the row with ``./check --why``.
#:
#: **THIS SET MAY SHRINK AND MAY NOT GROW.**  It is a refusal INVENTORY and not a
#: permission: a document leaving it is the work landing, and a document joining it is a
#: regression this file exists to name.  A new refusal is therefore a failure here and not
#: an edit to this constant.
#:
#: **SIX DOCUMENTS LEFT IT, and they are the whole of the bundle's VERDICT count**
#: (``adcp-client-python-82m.59``).  3.3's only hard verdict was ``title`` at
#: ``core/targeting-overlay-requirements.json#/definitions/daypartRequirement`` -- two
#: positions of one union deriving ``TargetingOverlayRequirementsDaypartRequirement``, and
#: a MEMBER TYPE has no candidate to fall to -- with five documents chained behind it:
#: ``media-buy/list-products-request.json``,
#: ``media-buy/product-discovery-criteria.json``, ``media-buy/proposal-refinement.json``,
#: ``media-buy/refine-proposals-request.json`` and
#: ``media-buy/request-proposals-request.json``.  What closed all six is §4's LAST branch
#: candidate (``lower.names.REQUIREMENT_IS_THE_FALL_OF_LAST_RESORT``): the branch states one
#: level down that it requires one of ``timezone_modes`` and ``time_granularity``, so it
#: has a name to fall to and takes ``DaypartRequirementTimeGranularityTimezoneModes``.
#: **The bundle's VERDICT count is now 0** -- every refusal below is DEFERRED, which is a
#: row of ours that is not written rather than a defect of the bundle's.
#:
#: ``adcp-client-python-23cs`` is the row that measured the 192 and named the loop; the
#: residue below is filed under ``adcp-client-python-ps1h``.
#:
#: **THE 3.2 READING IS NEW, and it is why the inventory is keyed.**  3.3 is the pin and 3.2
#: is the second bundle, so the ceiling of six 3.3 documents was being applied to 3.2's own
#: refusals from 2026-12-13.  It reported three documents JOINING an inventory they had
#: never been in and read as a regression; re-measured, 3.2 refuses its own set and the
#: inventory for each bundle may shrink independently.
REFUSES: dict[str, set[str]] = {
    "3.2": {
        # PRIMARY: the title at a renders branch, with the two list responses chained
        # behind it through ``/properties/formats/items``.
        # title: a oneOf branch at /properties/renders/items with no word to fall to
        "core/format.json",
        "creative/list-creative-formats-response.json",  # $ref, chained through core/format.json
        "media-buy/list-creative-formats-response.json",  # $ref, chained through core/format.json
    },
    "3.3": {
        # PRIMARY, one per keyword, and all four are DEFERRED.
        "compliance/comply-test-controller-request.json",  # required, deferred: no row lowers it
        # pattern, deferred: a restatement that neither matches nor narrows
        "core/escalation-sla.json",
        # $ref, deferred: the target declares no symbol at /allOf/1
        "media-buy/package-forecast-input.json",
        "trust/v1/trust.json",  # allOf, deferred: a $ref at a conjunct to a non-field-set target
        # CHAINED, each through one of the two above it quotes.
        "media-buy/get-products-request.json",
        "trust/v1/trust-acknowledgements.json",
    },
}

#: The documents the title-first home order refused, in the order the cycle named them.
#: They are asserted to EMIT, which is the strongest thing a reader can ask of the fix: the
#: loop is gone from the relation, not merely reported differently.
#:
#: **THE THIRD HOP IS A DOCUMENT ONLY 3.3 HAS.**  ``core/identity-relying-party.json``
#: carries ``x-added-in: 3.3.0``, so over 3.2 the loop has two hops and ``claimed(...,
#: inside=...)`` refused the third as not drawn from the population -- correctly, and that
#: was the red.  The loop was seen on both bundles (3.3 published, and 3.2 as
#: ``patches/8525`` rewrites it, ``adcp-client-python-6qi7``), so both readings are kept and
#: each names the hops its own bundle states.
ON_THE_LOOP: dict[str, tuple[str, ...]] = {
    "3.2": ("core/brand-ref.json", "brand.json"),
    "3.3": ("core/brand-ref.json", "brand.json", "core/identity-relying-party.json"),
}


def _population() -> list[str]:
    """The set every check below ranges over: the second bundle's portable documents.

    Named through :func:`tests.nodeset.claimed` because three of the four checks are
    NEGATIVE -- no cycle, no new refusal, no cycle in the bundle's own graph -- and a
    negative over an empty set is the one shape section 8 forbids outright.  The name
    carries the bundle, so a census row says which bundle it counted.
    """
    population = sorted(bundle.portable(SECOND))
    claimed(f"bundle {SECOND.name} portable documents", population)
    return population


def _compiled():
    """One compile of the second bundle's whole portable population, shared on disk.

    ``tests.compiled`` holds it under a digest over the bundle's bytes, the population and
    every ``.py`` of ``codegen/``, so the figure below is what the loop pays per compiler
    revision and not per test: **72.0 s cold over 1,138 portable documents**, a stat warm.
    """
    return compiled(SECOND, _population())


def test_no_document_of_the_second_bundle_refuses_on_a_reference_cycle() -> None:
    """The regression guard: 189 of 192 refusals were one loop, and it was ours.

    Read off the refusals' own ``detail``, which is the only place the compiler says a
    reference cycle stopped it (``emit.order``, ``bundle.record``'s two cycle guards).  A
    cycle the BUNDLE states would be an upstream ask and would be named here with its
    document and pointer; bundle 3.3 states none, so every member of this set is ours.
    """
    out = _compiled()
    cyclic = {
        document: refusal["detail"]
        for document, refusal in out.refusals.items()
        if "cycle" in refusal["detail"]
    }
    assert cyclic == {}, (
        f"{len(cyclic)} of {len(out.refusals)} refusals over bundle {SECOND.name} report a "
        f"reference cycle. The bundle's own $ref graph is acyclic, so a cycle in the "
        f"relation emit.order ranges over is one the catalogue added: {cyclic}"
    )


def test_the_three_documents_on_the_loop_emit() -> None:
    """The loop is gone from the relation, stated as the three modules it cost.

    ``brand.json`` and ``core/brand-ref.json`` carried the verdict on both bundles the loop
    has been seen on -- bundle 3.3 published, and bundle 3.2 as ``patches/8525`` rewrites it
    (``adcp-client-python-6qi7``) -- and ``core/identity-relying-party.json`` is 3.3's own
    addition (``x-added-in: 3.3.0``), which is the hop that closed the loop without a patch.
    """
    out = _compiled()
    on_the_loop = claimed(
        f"the documents the loop named in bundle {SECOND.name}",
        per_bundle("the hops of the loop", SECOND, ON_THE_LOOP),
        inside=_population(),
    )
    missing = {
        d: out.refusals.get(d, {}).get("detail")
        for d in sorted(on_the_loop)
        if d not in out.emitted
    }
    assert missing == {}, missing


def test_the_second_bundle_s_refusal_set_may_only_shrink() -> None:
    """No document joins the inventory, and the ones that left are named.

    Two directions and they are not the same claim: a document that JOINS is a regression
    and fails, and a document that LEFT is work landing and is reported so the constant can
    be shrunk rather than left to describe a state that has passed.
    """
    out = _compiled()
    inventory = per_bundle("the second bundle's refusal inventory", SECOND, REFUSES)
    joined = sorted(set(out.refusals) - inventory)
    assert joined == [], (
        f"{len(joined)} document(s) of bundle {SECOND.name} refuse and are not in "
        f"REFUSES[{SECOND.name!r}]: "
        + ", ".join(
            f"{d} ({out.refusals[d]['keyword']} at {out.refusals[d]['pointer']})" for d in joined
        )
    )
    ratchet(
        f"bundle {SECOND.name} refusals",
        len(out.refusals),
        at_most=len(inventory),
        because=(
            "REFUSES is an inventory that may only shrink; a document joining it is red earlier"
        ),
    )
    assert len(out.emitted) + len(out.refusals) == len(_population()), (
        len(out.emitted),
        len(out.refusals),
    )


def test_the_base_uri_each_bundle_publishes_under_is_read_off_its_own_references() -> None:
    """**The reading that shut the second bundle out of the patch path entirely.**

    ``patch.base_uri`` refused a bundle whose absolute references stated more than one
    prefix, and the refusal ranges over the BUNDLE rather than over a patch entry -- so ONE
    stale literal in upstream's source made bundle 3.3 unpatchable in full, and
    ``python -m codegen --bundle schemas/cache/3.3`` raised with it
    (``adcp-client-python-82m.58``).  Every figure anyone had quoted for 3.3 was therefore
    taken against a raw bundle.

    What the rule is now: the prefix the bundle's references AGREE on, by
    ``patch.BASE_URI_AGREEMENT``, with every dissenting reference NAMED.  Both bundles are
    read here because the claim is about the reading and not about one bundle -- 3.2 states
    one base and dissents nowhere, 3.3 states one base and dissents once, and the two
    readings come out of one function.

    **WHICH OF THE TWO DISSENTS IS A FACT ABOUT THE DOCUMENT AND NOT ABOUT THE PIN**, so
    both readings are keyed and neither clause names a bundle.  Spelled against ``SECOND``
    and ``PUBLISHED`` directly, the pin swap asked 3.3 to be unanimous and 3.2 to carry the
    stale ``3.2.1/`` reference, and the clause reported a dissent it had itself mis-keyed.
    """
    for read in (PUBLISHED, SECOND):
        bases = patch.bases(read)
        assert bases.prefix == per_bundle("the base URI the bundle publishes under", read, PREFIX)
        assert tuple((d.document, d.pointer) for d in bases.dissenting) == per_bundle(
            "the references that disown their own bundle's base", read, DISSENTING
        ), (
            f"bundle {read.name}'s dissenting base URIs are not the ones this file names: "
            f"{bases.report()}"
        )
        # And the prefix is NOT a dissenting one, which is the half a majority vote gets
        # right by accident and a ``max()`` over an even split gets wrong silently.
        assert all(d.prefix != bases.prefix for d in bases.dissenting)


def test_a_bundle_with_no_single_base_uri_is_still_refused(tmp_path: Path) -> None:
    """The refusal keeps its teeth, which is what makes the agreement a THRESHOLD.

    Two bundles no new reference has a spelling for, and the rule has to refuse both: one
    that publishes under two bases in equal measure -- where a ``max()`` would pick a side
    and hand a new reference a prefix half the bundle disowns -- and one that states no
    absolute reference at all, so there is no prefix to read.  ``patch.BASE_URI_AGREEMENT``
    carries the share and the reason for it.
    """
    split = tmp_path / "split"
    split.mkdir()
    for name, other, base in (
        ("a.json", "b.json", "https://x/1.0/"),
        ("b.json", "a.json", "https://y/2.0/"),
    ):
        (split / name).write_text(
            json.dumps({"type": "object", "properties": {"p": {"$ref": f"{base}{other}"}}})
        )
    assert claimed("the split bundle's documents", bundle.portable(split)) == {"a.json", "b.json"}
    with pytest.raises(ValueError, match="does not publish under one base"):
        patch.base_uri(split)

    bare = tmp_path / "bare"
    bare.mkdir()
    (bare / "a.json").write_text(json.dumps({"type": "string"}))
    assert claimed("the bundle with no reference", bundle.portable(bare)) == {"a.json"}
    with pytest.raises(ValueError, match="no absolute reference that resolves"):
        patch.base_uri(bare)


def test_a_patch_set_applies_to_the_second_bundle(tmp_path: Path) -> None:
    """**The claim the goal's 3.3 clause has to be graded on: a patch set reaches it.**

    ``patch.apply`` calls ``patch.load``, which asked for the base URI before it read an
    entry, so this raised for every patch set and every bundle whose references were not
    unanimous.  The five documents ``patches/8525`` extracts are worth MORE on 3.3 than on
    3.2 -- 332 sites against 307 -- and not one of them had ever been in a bundle anything
    read.

    The URIs are asserted to carry 3.3's OWN prefix, which is the whole reason the prefix is
    derived from the bundle rather than written down: a patch set is one set of files and the
    reference it writes is spelled in whichever bundle's idiom it is applied to.
    """
    extractions = patch.load(EXTRACTIONS, SECOND)
    prefix = patch.bases(SECOND).prefix
    assert [held.document for held in extractions] == [
        "core/currency-code.json",
        "core/country-code.json",
        "core/domain-name.json",
        "core/https-url.json",
        "core/idempotency-key.json",
    ]
    assert [held.uri for held in extractions] == [
        f"{prefix}{held.document}" for held in extractions
    ]
    out = tmp_path / "patched"
    patch.apply(SECOND, EXTRACTIONS, out)
    assert patch.added(SECOND, out) == sorted(held.document for held in extractions)
    assert patch.removed(SECOND, out) == []
    assert patch.stale(SECOND, extractions) == []


def test_a_manifest_with_no_extraction_asks_the_bundle_for_no_base_uri(tmp_path: Path) -> None:
    """``patches/8735`` adds thirteen keywords and references nothing, so it needs no prefix.

    The second half of ``adcp-client-python-82m.58``, and separable from the first: ``load``
    computed the prefix EAGERLY, before the extractions loop, so a manifest that asks the
    bundle for no spelling was refused for not having one.  Read against the bundle that HAS
    a dissenting reference, because that is the bundle the eager read refused -- and then
    against a bundle that has no base URI AT ALL, which is the claim stated so that it holds
    for every bundle rather than for one whose dissent happens to be under the threshold.
    """
    assert patch.load(ADDITIONS, SECOND) == ()
    assert patch.load(ADDITIONS, PUBLISHED) == ()
    baseless = tmp_path / "baseless"
    baseless.mkdir()
    (baseless / "brand.json").write_text(json.dumps({"type": "object"}))
    assert claimed("the bundle with no base URI", bundle.portable(baseless)) == {"brand.json"}
    with pytest.raises(ValueError, match="no absolute reference that resolves"):
        patch.base_uri(baseless)
    assert patch.load(ADDITIONS, baseless) == (), (
        "a manifest holding no extraction must not be gated on a spelling it never asks "
        "the bundle for"
    )


def test_the_addition_a_bundle_already_states_refuses_by_name(tmp_path: Path) -> None:
    """THE REMOVABILITY GUARANTEE, graded on a bundle that states the keyword.

    ``patch.additions`` raises rather than overwriting the day the node carries the keyword
    the entry adds, and the instruction in the refusal is to DELETE the entry -- never to
    prefer our value to the protocol's, which is the one way an override here could outlive
    its cause while looking like success.  That is the failure clause an additive override
    cannot do without, so it is what this grades.

    **NEITHER PINNED BUNDLE FIRES IT ANY MORE, and the clause was graded on the one that
    used to.**  The bundle that stated the title was built at ``9c32fa997``, a commit on the
    FORK's branch ``schemas/title-data-subject-contestation-8735`` carrying our ask #8735; it
    sat at ``schemas/cache/3.3`` while 3.2 was the pin.  ``schemas/cache/3.3`` is upstream's
    3.3.0 RELEASE now (``schemas/cache/3.3.provenance.json``: ``adcp-client-python``
    ``10.2.1``, 1,770 documents), and **upstream has still not landed the title**:
    ``brand.json#/definitions/data_subject_contestation`` carries no ``title`` key in either
    pinned bundle, measured over both.  So all thirteen entries APPLY to both pins, nothing
    raised, and the clause reported the guarantee gone when what had gone was the bundle.

    **THE REPAIR IS NOT A THIRD PIN.**  A guarantee graded by whichever bundle happens to
    state a keyword is a guarantee that stops being graded when a pin moves -- which is what
    happened, twice.  The bundle that states it is CONSTRUCTED here instead, exactly as the
    two clauses preceding this one construct a split bundle and a baseless one, so the
    refusal is graded on every pin and on none in particular.

    Both halves are asserted, because each is useless without the other: the entries APPLY
    to a bundle that does not state the title, and the first one RAISES against a bundle
    that does.  Without the first, an entry refused for any other reason would read as the
    guarantee firing.
    """
    for pinned in (PUBLISHED, SECOND):
        applies = patch.additions(ADDITIONS, pinned)
        assert len(applies) == len(
            json.loads((ADDITIONS / "manifest.json").read_text())["additions"]
        ), (
            f"bundle {pinned.name} refuses or skips an entry, so the raise following would "
            "not be the removability guarantee: " + str([a.document for a in applies])
        )

    states = tmp_path / "states-the-title"
    states.mkdir()
    entry = json.loads((ADDITIONS / "manifest.json").read_text())["additions"][0]
    root = json.loads((PUBLISHED / entry["document"]).read_text())
    root["definitions"]["data_subject_contestation"]["title"] = "Data Subject Contestation"
    (states / entry["document"]).write_text(json.dumps(root))
    assert claimed("the bundle stating the title", bundle.portable(states)) == {entry["document"]}
    with pytest.raises(ValueError, match="already states 'title'"):
        patch.additions(ADDITIONS, states)


def test_the_second_bundle_s_own_reference_graph_is_acyclic() -> None:
    """WHOSE defect the loop was, as a reading of the bundle rather than of the compiler.

    The decision in ``adcp-client-python-23cs`` turns entirely on this: if 3.3 STATED a
    recursive reference then a compiler refusing it would be our defect to fix in the
    compiler, and if 3.3 stated a loop no instance could satisfy it would be an upstream ask
    with a document and a pointer.  It states neither -- so the third hop of the loop was
    added by us and there is nothing to file upstream.

    Over ``bundle.edges``, which is the compiler's own reading of what a reference edge is,
    so this and ``emit.needs`` cannot disagree about the ``$ref`` half.
    """
    read = bundle.edges(SECOND)
    claimed("bundle 3.3 reference edges", {(e.document, e.pointer) for e in read})
    edges: dict[str, set[str]] = {}
    for edge in read:
        if edge.target is not None and edge.target != edge.document:
            edges.setdefault(edge.document, set()).add(edge.target)
        edges.setdefault(edge.document, set())
    colour: dict[str, int] = {}
    found: list[list[str]] = []

    def walk(at: str, path: list[str]) -> None:
        colour[at] = 1
        path.append(at)
        for onward in sorted(edges.get(at, ())):
            if onward not in edges:
                continue
            if colour.get(onward) == 1:
                found.append([*path[path.index(onward) :], onward])
            elif colour.get(onward) is None:
                walk(onward, path)
        path.pop()
        colour[at] = 2

    for document in sorted(edges):
        if colour.get(document) is None:
            walk(document, [])
    assert found == [], [" -> ".join(cycle) for cycle in found]
    assert edges, "no reference edge was read, so the acyclicity above is vacuous"
