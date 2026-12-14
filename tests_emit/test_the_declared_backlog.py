"""§2's declared backlog and §8's UNDERDETERMINED equality, graded in SECONDS.

**Why these two instruments are HERE and not in the census test that used to hold them**
(``adcp-client-python-10l.109``).  ``architecture.md``'s decision of 2026-10-29 -- "a check
whose precondition is the thing it checks is not a check" -- is about the import
obligation, and these two had the same disease in a milder form, twice over:

* they were read off the COMMITTED artifact's own declarations, where §9's instruction
  ("ratchet the *ours* split down") is about what the WALK mints.  The two do not agree:
  the committed tree declares 130 sites in 59 documents and a fresh run mints 117 in 50.
* they sat behind ``graded_reports()``, which builds 2,347 pair reports and takes the best
  part of an hour -- and which **cannot complete today at all**: ``pair_of`` calls
  ``schema_at``, and ``adcp-client-python-10l.108``'s two refs of
  ``media-buy/buy-products-request.json`` raise ``KeyError: '0'`` on a synthetic ``allOf``
  pointer.  So the one check that reads both ratchets could not run, which is how
  ``DECLARED_WIDENINGS`` came to hold **11 sites against a live 117** and
  ``UNDERDETERMINED_UNIONS`` **the empty list against a live 89** with nothing red.

Neither instrument needs a pair, a draw or a dump.  The declared half is the run's own
``Emitted.approximations``; the UNDERDETERMINED equality needs the declarations and the
documents of record (``bundle.record``), which is §9's own reading of what a document
states.  Both are a warm second here.
"""

from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path
from typing import Any

import fresh
from compiled import compiled
from nodeset import claimed, ratchet

from adcp.types._base import SchemaBound, SchemaRef
from codegen import bundle, catalogue, emit, harness

REPO = Path(__file__).resolve().parents[1]
#: **The bundle a run reads, taken from the ONE declaration of it**
#: (``adcp-client-python-lzzj.11.1``).  This module held its own PUBLISHED literal while
#: every class it grades was emitted from the PATCHED bundle, so its two halves ranged over
#: two different document sets.  Measured against ``fresh.PUBLISHED``: the published
#: directory is portable over 1,054 documents and the run's over 1,059, the five only the
#: patched one holds are documents ``patches/8525`` ADDS, and of the 1,054 they share 211
#: differ -- 200 of those beyond ``$schema``/``title``/``description``.  So the published
#: path is ``adcp-client-python-fr4r``'s lookup error waiting at whichever clause names a
#: document first, and a quietly different answer at each of the others.
BUNDLE = fresh.BUNDLE


def _minted() -> dict[tuple[str, str, str], Any]:
    """Every approximation a FRESH whole-population run declares, by site."""
    out = compiled(BUNDLE, sorted(bundle.portable(BUNDLE)))
    return {
        harness.site_of(one): one
        for sites in out.approximations.values()
        for one in sites
    }


def _carried() -> dict[tuple[str, str, str], Any]:
    """Every approximation the COMMITTED tree carries, by site.

    Read off the artifact the way §9 requires -- "``render.py`` writes
    ``__adcp_approximations__`` onto the class ... and ``verify/`` reads it as a consumer
    reads any other class attribute" -- and through the same two holders ``graded()`` draws
    from: the CLASS for a class and the MODULE for an alias.  **No ``schema_at``**, which is
    what keeps this readable while ``adcp-client-python-10l.108`` is open.
    """
    import adcp.types._schemas as pkg

    out: dict[tuple[str, str, str], Any] = {}
    for info in sorted(pkgutil.walk_packages(pkg.__path__, pkg.__name__ + "."), key=lambda i: i.name):
        module = importlib.import_module(info.name)
        taken: set[int] = set()
        for value in vars(module).values():
            if (
                isinstance(value, type)
                and issubclass(value, SchemaBound)
                and "__adcp_schema__" in value.__dict__
                and value.__module__ == info.name
                and id(value) not in taken
            ):
                taken.add(id(value))
                for one in harness.declarations_of(value):
                    out[harness.site_of(one)] = one
        ref = vars(module).get("__adcp_schema__")
        if isinstance(ref, SchemaRef) and callable(vars(module).get("strict_validate")):
            for one in harness.declarations_of(module):
                out[harness.site_of(one)] = one
    return out


#: **§2's declared widenings, NAMED and not counted**, which is what §9 asks for the
#: moment a cell widens: "Do not pin the approximation count.  It rises whenever the
#: emitted set grows ... Pin the four disagreement counts, which do not, and ratchet the
#: *ours* split down."  So this is the *ours* backlog as a SET: a site leaving reddens with
#: the site named, and a site arriving reddens with the site named, where two integers
#: would have said only that a number moved.
#:
#: Both figures §10 prints are read OFF this set rather than stated beside it, because
#: "``K`` and ``D`` are different counts over different denominators and the report never
#: adds them": ``len`` is the facts and the distinct documents are the documents.
#:
#: **RE-MEASURED AT ``adcp-client-python-10l.109``: 11 SITES IN 9 DOCUMENTS -> 117 IN 50,
#: AND THE ELEVEN WERE NOT A FLOOR -- THEY WERE A READING OF A TREE SIX ROWS AGO.**  The
#: set was pinned when the backlog was eleven and every row since has emitted more of the
#: bundle without re-reading it, so the ratchet was a number below the truth -- which is
#: the one state ``nodeset.ratchet``'s own docstring says a floor must never be in, because
#: a floor below the truth gets exempted later instead of acted on.  Nothing was caught by
#: it in either direction for six rows.  **It was invisible because the check that reads it
#: could not run**: ``tests/test_emit.py`` did not collect
#: (``adcp-client-python-10l.105``), and before that the figure it would have moved
#: against was the one ``./check`` prints -- 117 facts in 50 documents -- which nothing
#: compared to this set.
#:
#: **RE-PINNED AT ``adcp-client-python-3be.23``: 117 IN 50 -> 120 IN 53, and this time the
#: check DID run and said so.**  The three that arrived are
#: ``media-buy/proposal-refinement.json#/oneOf/1/anyOf``,
#: ``media-buy/refine-proposals-request.json#/properties/refinements/items/oneOf/1/anyOf``
#: and ``media-buy/request-proposals-request.json#/anyOf``, each an ``anyOf`` at the JOIN
#: rung the dispatch cannot separate, and nothing is pinned-and-no-longer-declared.  So
#: this is the move ``docs/plan/unimplemented.md``'s A-13 calls a RELOCATION rather than a
#: loosening: the gap was three sites of ONE shape already here eighteen times, read off a
#: run three rows after the set was written, and the figure ``./check`` prints -- 120 facts
#: in 53 documents -- is the same reading from the other end.
#:
#: **AND THE POPULATION MOVED WITH IT, which is the same decision ``10l.105`` makes about
#: the import obligation**: "the obligation ranges over the tree a fresh run EMITS, not the
#: one committed".  This set is now compared against the APPROXIMATIONS OF A FRESH
#: WHOLE-POPULATION RUN and not against the COMMITTED artifact's own declarations
#: (:func:`_carried`) -- and the two do not agree: the committed tree declares **130 sites
#: in 59 documents**, 58 of which no fresh run makes and 45 of which a fresh run makes and
#: it does not.  That gap is ``adcp-client-python-uqf``'s ("the committed tree is not what
#: a fresh run emits") and it is held BY DIRECTION below
#: (:func:`test_the_harness_result_is_counted_over_the_whole_population`) rather than as a
#: second 130-entry literal, because its obligation is that it reaches zero.
#:
#: **RE-PINNED AT ``sdk/ident``: 178 IN 70 -> 128 IN 63, BY §8 SENTENCE 2 AND THE
#: DECLARATION IT MADE AFFORDABLE.**  "A fact is
#: declared ONCE, at the node the document STATES it, and never once per pointer the record
#: inlines it to ... An approximation's identity is ``(stating document, stating pointer,
#: keyword)``, and every inlined occurrence resolves to it."  Nothing stopped widening and
#: no cell narrowed: ``emit.repointed`` carried each declaration to every pointer a
#: reference inlines its node to -- a local reference moved it to the referring pointer, a
#: remote one copied the target's to the referrer, a third pass folded it off an ``allOf``
#: conjunct -- and the record resolves references by COPYING, so one conditional reached 58
#: pointers and one cell 80.  The walk minted 37 and that machinery reported 178.
#:
#: **AND 89 OF THE 126 ARE A DECLARATION THAT COULD NOT BE AFFORDED BEFORE.**  §5's
#: ``if`` row compiles an unreadable condition to nothing, §8 sentence 3b's complement
#: does not reach one that states no ``required``, and §2's answer for a model wider
#: than its document is a declaration -- which ``lower.rules._conditional`` now writes.
#: Declaring it under the old rule minted **4,635 sites in 97 documents from 112
#: distinct conditional facts**, 3,641 of them one logo-slot ``if``; that ratio was the
#: measurement of the per-pointer defect and not of this drop.  It closes the six RULE
#: cells ``tests/test_cells.py`` excluded by a derived predicate, and that predicate is
#: deleted in the same commit.
#:
#: **RE-PINNED AT ``sdk/cond``: 128 IN 63 -> 92 IN 58, AND THE SENTENCE ABOVE IS WHAT
#: MOVED.**  "§8 sentence 3b's complement does not reach one that states no ``required``"
#: was read off the lowering and not off the derivation, and the derivation says the
#: opposite: 3b makes presence THREE-STATE, and *immaterial* is precisely draft-07's own
#: reading of a ``properties`` entry for a key nothing requires -- *absent, or present
#: with its value in this set*.  ``lower.rules._clauses`` read that state only in the
#: NEGATIVE direction (``_complement``, where the De Morgan step produced it) and
#: declined to mint it in the positive one, so 35 conditions of this bundle declared a
#: fact the vocabulary could already carry.
#:
#: **36 LEFT AND NOTHING ARRIVED**, measured over the same 1,054 portable documents, in
#: two shapes and both of them one clause about one key:
#:
#: * **35 conditions state ``properties`` and no ``required``** -- 25 of them one
#:   ``scenario`` key under ``compliance/comply-test-controller-request.json``, the rest
#:   at ``core/delivery-metric-aggregate.json``, ``core/reporting-delivery-config-state.json``,
#:   ``creative/preview-creative-request.json``,
#:   ``compliance/comply-test-controller-response.json`` and
#:   ``aao/agent-publishers.json`` -- and each lowers to one IMMATERIAL clause carrying
#:   the ``const`` or ``enum`` the entry pins.
#: * **one states a ``not`` over a ``const`` at a property declaration** --
#:   ``media-buy/get-products-response.json#/allOf/2``, *``status`` present and not
#:   ``"rejected"``* -- which is the key, presence REQUIRED and that value FORBIDDEN:
#:   3b's complement read one level down, at a clause instead of at a whole condition
#:   (``lower.rules._excluded``).
#:
#: Nothing stopped being declared that was not lowered in its place, and no cell moved:
#: ``./check``'s other figures are unchanged (``emitted 1054 / refused 0``, ``primary 0,
#: chained 0``) and the 2,757 pairs gained, lost and changed no verdict.
#:
#: **THE 141 THAT LEFT ARE NOT A SET THIS FILE SHOULD HAVE HELD**, which is why this is a
#: re-pin and not a loosening: every one of them was a second entry for a fact already here,
#: at a pointer a REFERRING document spells for a node another document states.  §3a settled
#: the same question for a vocabulary -- *the entry, not the declaration site* -- and the
#: reader is what resolves an occurrence to the entry (``harness.inseparable_sites``, over
#: the origin map ``bundle.recorded`` exports).
#:
#: **SEVEN SHAPES, and the sentence that keeps each -- per SHAPE, because that is the level
#: at which a declaration is a decision.**  A site is a document's instance of one of
#: these seven and carries no argument of its own:
#:
#: * ``oneOf`` at the JOIN rung, UNDERDETERMINED -- **15 sites in 13 documents**: §4's
#:   dispatch cannot separate the branches, which is the one kind §8 gives an instrument of
#:   its own (``underdetermined_census``, below).
#: * ``anyOf`` at the JOIN rung, UNDERDETERMINED -- **10 sites in 10 documents**, the same
#:   shape under the other combinator.  ``harness.inseparable_unions`` draws no
#:   root/nested distinction and must not, so both positions are here.
#: * ``patternProperties`` at the CONTAINER rung -- **7 sites in 6 documents**, every one
#:   a ``patternProperties`` beside a non-``false`` ``additionalProperties``, whose
#:   faithful answer is a rule family for "keys matching this pattern take this type".
#:   That is a different thing from §2's three value rules and no row has written it;
#:   ``adcp-client-python-10l.12`` is the row that owns the keyword.
#: * ``else`` at the KEYWORD rung -- **4 sites in 4 documents**: a conditional nested
#:   inside another conditional's ``else`` arm compiles to nothing on the model, and
#:   ``docs/plan/final-state.md`` reading 2 makes every exception to reading 1 a DECLARED
#:   widening rather than a named ceiling.
#: * ``maxProperties`` at the KEYWORD rung -- **2 sites**, ``/properties/ext`` in
#:   ``core/account-change.json`` and its webhook twin: the class takes ``ignore`` and
#:   counts over a smaller key set than the document counts over.  Declared nowhere
#:   until ``sdk/ident``, because ``Rules.dropped`` had four producers and one
#:   consumer and ``lower_composition`` read the screen and the distinct set and
#:   never the dropped set.
#: * ``maxLength`` at the KEYWORD rung -- **1 site**, and it is the only one of them that
#:   is a plain keyword rather than a structural answer:
#:   ``compliance/comply-test-controller-response.json`` at
#:   ``#/oneOf/6/properties/recorded_calls/items/properties/payload``.
#: * ``if`` at the KEYWORD rung -- **53 sites in 26 documents**, the condition §5's ``if``
#:   row cannot reduce to a clause list.  **FIVE CAUSES, and each is named because §8
#:   requires a declaration that remains to say why the complement does not cover it.**
#:   Every one of them fails the same way for the same reason: a conjunct of the
#:   document's condition that the clause list cannot carry has to be DROPPED, a ``when``
#:   short of a conjunct holds MORE often than the condition it came from, and a rule
#:   firing where the document's conditional does not refuses a payload the document
#:   admits -- the one direction §2 forbids outright.  So the whole condition declines:
#:
#: **RE-PINNED TWICE: 128 IN 63 -> 126 IN 62 AT ``sdk/collapse``, THEN -> 90 IN 57 AS 36 CONDITIONS BECAME RULES, AND IT IS §3a's OWN PREDICTED
#: DENOMINATOR AND NOT PROGRESS.**  §3a: "An approximation is counted today at the
#: declaration SITE, because each position derives its own type and a dropped fact is
#: dropped at that position.  **Under a catalogue the denominator becomes the ENTRY** ...
#: whatever they become must be re-derived and reported as a changed denominator rather
#: than as progress."  Reading 4's object layer now collects the structures the bundle
#: titles nowhere, so a position that RESTATES one declares no class and drops no fact.
#:
#: **The two that left are one fact each, already declared at the entry's home**, and that
#: is why this is the §8-sentence-2 reading at a second scope rather than a loosening:
#: ``content-standards/update-content-standards-request.json``'s
#: ``#/properties/calibration_exemplars`` is the same structure
#: ``content-standards/create-content-standards-request.json`` states, so the two
#: inseparable ``oneOf``\\ s beneath it are the ones pinned two lines above at the
#: ``create-`` document -- which are live and unmoved.  **Nothing arrived**: ``declared and
#: not pinned`` is empty, so no widening is new and none became silent (the silent
#: direction is :data:`UNDERDETERMINED_UNIONS`, unchanged at 88, with
#: ``harness.underdetermined_census`` resolving a site beneath a collapsed position to the
#: entry's home exactly as it already resolves an inlined occurrence to its stating site).
#:
#: **SEVEN CAUSES, NOT 126**, which is the reading ``codegen/dump_exemptions.py``'s own
#: instrument records for the same shape: one row at 89 conditions, one derivation at 25
#: unions, one cell at 7 containers, one conditional shape at 4 nodes, one discarded drop
#: set at 2, one keyword at 1.  The pointer count and
#: the cause count are different numbers over different denominators and the report never
#: adds them.
#:
#:   * **22 test a ``contains``** -- *the array at this key has an element equal to v* --
#:     19 of them a bare ``contains`` and 3 beside a ``type`` (``core/signal-definition.json``,
#:     ``governance/sync-plans-request.json`` twice).  One key, and the complement does
#:     not reach it because the predicate is EXISTENTIAL OVER A COLLECTION and not a
#:     membership of the key's own value in a set: ``Match`` compares ``values[key]`` to a
#:     value set, and no complement of a value set says "some element of this array".
#:     A third clause state would not help; what this needs is a clause whose predicate is
#:     a quantifier, which §8 does not derive and no row has written.
#:   * **18 test a NESTED OBJECT** -- 11 a bare ``required`` inside the entry
#:     (``core/canonical-product.json``, ``core/product.json`` five times,
#:     ``protocol/get-adcp-capabilities-response.json`` four), 7 a ``properties`` with a
#:     ``const`` inside it (``media-buy/get-reporting-status-response.json``,
#:     ``protocol/get-adcp-capabilities-response.json`` five, ``core/signal-listing.json``).
#:     One key again, and again not a value set: the predicate is about the keys and
#:     values of the object the key HOLDS, which is a clause list one level down.  The
#:     vocabulary has no nesting -- ``Match`` reads a key of the instance and compares a
#:     scalar -- and a complement over the outer key's whole value would be a different
#:     statement.
#:   * **10 state an ``anyOf``** -- ``core/package.json``, ``core/product.json``,
#:     ``formats/canonical/native_in_feed.json``, ``governance/check-governance-request.json``
#:     twice, ``media-buy/build-creative-request.json``,
#:     ``media-buy/get-media-buy-delivery-response.json``,
#:     ``media-buy/get-media-buys-response.json``, ``media-buy/get-products-request.json``,
#:     ``signals/get-signals-request.json``.  **This is the residue §8 sentence 1 names by
#:     hand and the vocabulary is RIGHT not to express**: *``signal_targeting_options``
#:     required OR ``signal_targeting_rules`` required* is a disjunction ACROSS KEYS, a
#:     rule's ``when`` is a conjunction, and the per-key complement states *both absent*
#:     -- strictly stronger than the document.  "The test is whether the disjunction is
#:     inside one key's predicate or across several", and here it is across.
#:   * **2 test a NUMERIC BOUND** -- ``core/reporting-obligation.json#/allOf/0`` and
#:     ``core/reporting-reliability-statistics.json#/allOf/0``, each ``{"minimum": 1}`` at
#:     the entry.  One key, and the complement is of a FINITE SET of named values; a bound
#:     names no values to complement.  (``intersect.declaring`` reports no declaring
#:     keyword at RULE for these, which is a second reading worth its own row -- the
#:     reduction does not rely on it: a declaration it cannot read declines either way.)
#:   * **1 states ``properties`` and no ``required`` and is still unreadable** --
#:     ``core/demographic-targeting-resolution.json#/allOf/0``, whose single entry holds a
#:     nested ``properties``/``required``.  It is the immaterial state's own residue: the
#:     presence is expressible now and the VALUE predicate is the nested-object one above.
#:
#:   The ``else`` shape above is the sixth conditional cause and is NOT a condition the
#:   complement could reach: all four of its conditions lower, and what declares is the
#:   CONSEQUENT, a conditional nested in the ``else`` arm (``adcp-client-python-3bb``).
#:
#: **SEVEN CAUSES AT THE SHAPE LEVEL AND ELEVEN AT THE CAUSE LEVEL, NOT 92**, which is the
#: reading ``codegen/dump_exemptions.py``'s own instrument records for the same shape: five
#: conditional causes over 53 conditions, one derivation at 25 unions, one cell at 7
#: containers, one conditional shape at 4 nodes, one discarded drop set at 2, one keyword
#: at 1.  The pointer count and the cause count are different numbers over different
#: denominators and the report never adds them.
#: **RE-PINNED AT THE 3.3 CENSUS RE-MEASURE (2026-12-14): 373 SITES IN 142 DOCUMENTS
#: -> 1,205 IN 275, MEASURED OVER THE FRESH WHOLE-POPULATION RUN AND DIFFED BOTH WAYS
#: BEFORE THE RE-PIN** (``test-results/declared-backlog-delta.json`` holds the full
#: delta).  854 arrived and 22 left, and neither direction is a loosening:
#:
#: * **705 of the 854 are ONE family under ONE reason**:
#:   ``the-selected-type-refuses-more-than-the-node`` -- the URL type's own NARROWED
#:   declarations (``format`` x248 with ``host_required``/``allowed_schemes``,
#:   ``maxLength: 2083`` x226, ``minLength: 1`` x231) written at every URL-stating
#:   position, which is the DECLARATION the accepted ``AdCPUrl`` decision requires
#:   (rebuild-plan: the cap is accepted, and an accepted decision is declared, never
#:   silent).
#: * **124 more are ``if`` conditions bundle 3.3 states** that §5's row cannot reduce
#:   to a clause list, under the standing ``no-rule-carries-the-conditional`` reason;
#:   9 ``pattern``, 7 ``additionalProperties`` mapping merges
#:   (``one-mapping-cannot-hold-two-value-sets``), 6 ``oneOf`` JOINs the dispatch
#:   cannot count, 2 ``required`` on an inherited member and 1 ``maxProperties``
#:   complete the arrivals.
#: * **The 22 that left are 15 ``if`` sites whose documents 3.3 restates and ALL 7
#:   ``patternProperties`` CONTAINER sites** -- the lowering carries a pattern's value
#:   typing on the mapping's value now, so the dropped fact those 7 declared no longer
#:   exists (``test_emit.py``'s mapping clause records the same change from the
#:   emission side).
DECLARED_WIDENINGS = {
    # additionalProperties: 10 sites in 9 documents
    ('core/canonical-media-buy-features.json', '#', 'additionalProperties'),
    ('core/creative-asset.json', '#/properties/assets', 'additionalProperties'),
    ('core/creative-assets.json', '#', 'additionalProperties'),
    ('core/creative-manifest.json', '#/properties/assets', 'additionalProperties'),
    ('core/media-buy-features.json', '#', 'additionalProperties'),
    (
        'creative/list-creatives-response.json',
        '#/properties/creatives/items/properties/assets',
        'additionalProperties',
    ),
    (
        'creative/list-creatives-response.json',
        '#/properties/format_summary',
        'additionalProperties',
    ),
    (
        'creative/sync-creatives-response.json',
        '#/oneOf/0/properties/creatives/items/properties/assignment_errors',
        'additionalProperties',
    ),
    ('media-buy/get-products-response.json', '#/properties/extensions', 'additionalProperties'),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/signals/properties/features',
        'additionalProperties',
    ),
    # format: 248 sites in 139 documents
    ('aao/agent-publishers.json', '#/properties/agent_url', 'format'),
    (
        'account/sync-accounts-response.json',
        '#/oneOf/0/properties/accounts/items/properties/setup/properties/url',
        'format',
    ),
    ('adagents.json', '#/oneOf/1/properties/contact/properties/privacy_policy_url', 'format'),
    ('adagents.json', '#/oneOf/1/properties/property_features/items/properties/url', 'format'),
    ('brand.json', '#/definitions/asset/properties/url', 'format'),
    ('brand.json', '#/definitions/asset_library/properties/url', 'format'),
    (
        'brand.json',
        '#/definitions/brand/properties/collections/items/properties/seller_agent_url',
        'format',
    ),
    ('brand.json', '#/definitions/brand/properties/privacy_policy_url', 'format'),
    ('brand.json', '#/definitions/brand/properties/url', 'format'),
    ('brand.json', '#/definitions/logo/properties/url', 'format'),
    ('brand.json', '#/definitions/logo_usage_rule/properties/logo_url', 'format'),
    (
        'brand.json',
        '#/definitions/product_catalog/properties/agentic_checkout/properties/endpoint',
        'format',
    ),
    ('brand.json', '#/definitions/product_catalog/properties/feed_url', 'format'),
    ('brand/acquire-rights-response.json', '#/oneOf/0/properties/usage_reporting_url', 'format'),
    ('brand/creative-approval-request.json', '#/properties/creative_url', 'format'),
    ('brand/creative-approval-response.json', '#/oneOf/0/properties/creative_url', 'format'),
    ('brand/creative-approval-response.json', '#/oneOf/1/properties/creative_url', 'format'),
    ('brand/creative-approval-response.json', '#/oneOf/2/properties/creative_url', 'format'),
    ('brand/creative-approval-response.json', '#/oneOf/2/properties/status_url', 'format'),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/assets/items/properties/url',
        'format',
    ),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/collections/items/properties/seller_agent_url',
        'format',
    ),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/logos/items/properties/url',
        'format',
    ),
    (
        'brand/get-rights-response.json',
        '#/oneOf/0/properties/rights/items/properties/preview_assets/items/properties/url',
        'format',
    ),
    (
        'brand/search-brands-response.json',
        '#/definitions/SearchBrandResult/properties/logos/items/properties/url',
        'format',
    ),
    ('collection/collection-list.json', '#/properties/webhook_url', 'format'),
    ('collection/update-collection-list-request.json', '#/properties/webhook_url', 'format'),
    (
        'compliance/comply-test-controller-response.json',
        '#/oneOf/6/properties/recorded_calls/items/properties/url',
        'format',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/1/properties/url',
        'format',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/2/properties/thumbnail_url',
        'format',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/2/properties/url',
        'format',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/3/properties/url',
        'format',
    ),
    ('content-standards/artifact.json', '#/properties/identifiers/properties/rss_url', 'format'),
    ('content-standards/artifact.json', '#/properties/metadata/properties/canonical', 'format'),
    ('content-standards/artifact.json', '#/properties/url', 'format'),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/fail/items/oneOf/0/properties/value',
        'format',
    ),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/pass/items/oneOf/0/properties/value',
        'format',
    ),
    ('core/account-request-changed-webhook.json', '#/properties/agent_url', 'format'),
    ('core/account.json', '#/properties/setup/properties/url', 'format'),
    ('core/agent-notification-config-state.json', '#/properties/url', 'format'),
    ('core/agent-notification-config.json', '#/properties/url', 'format'),
    ('core/agent-onboarding-tier.json', '#/properties/url', 'format'),
    ('core/agent-onboarding.json', '#/properties/url', 'format'),
    ('core/agent-webhook-challenge.json', '#/properties/seller_agent_url', 'format'),
    ('core/app-item.json', '#/properties/deep_link_url/oneOf/0', 'format'),
    ('core/app-item.json', '#/properties/icon_url', 'format'),
    ('core/app-item.json', '#/properties/preview_video_url', 'format'),
    ('core/app-item.json', '#/properties/screenshots/items', 'format'),
    ('core/app-item.json', '#/properties/store_url', 'format'),
    ('core/assets/audio-asset.json', '#/properties/transcript_url', 'format'),
    ('core/assets/audio-asset.json', '#/properties/url', 'format'),
    ('core/assets/daast-asset.json', '#/properties/transcript_url', 'format'),
    ('core/assets/image-asset.json', '#/properties/url', 'format'),
    (
        'core/assets/published-post-asset.json',
        '#/properties/identity_ref/properties/profile_url',
        'format',
    ),
    ('core/assets/published-post-asset.json', '#/properties/post_url', 'format'),
    (
        'core/assets/published-post-asset.json',
        '#/properties/reference_authorization/properties/authorization_url',
        'format',
    ),
    ('core/assets/vast-asset.json', '#/properties/audio_description_url', 'format'),
    ('core/assets/vast-asset.json', '#/properties/captions_url', 'format'),
    ('core/assets/video-asset.json', '#/properties/audio_description_url', 'format'),
    ('core/assets/video-asset.json', '#/properties/captions_url', 'format'),
    ('core/assets/video-asset.json', '#/properties/transcript_url', 'format'),
    ('core/assets/video-asset.json', '#/properties/url', 'format'),
    ('core/assets/webhook-asset.json', '#/properties/url', 'format'),
    ('core/assets/zip-asset.json', '#/properties/backup_image_url', 'format'),
    ('core/assets/zip-asset.json', '#/properties/url', 'format'),
    ('core/attestation-capabilities.json', '#/properties/accepted_claim_types/items', 'format'),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/claim_types/items',
        'format',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/credential_origins/items',
        'format',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/proof_formats/items',
        'format',
    ),
    ('core/attestation-capabilities.json', '#/properties/accepted_proof_formats/items', 'format'),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_verifiers/items/properties/claim_types/items',
        'format',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_verifiers/items/properties/proof_formats/items',
        'format',
    ),
    (
        'core/attestation-evaluation.json',
        '#/properties/action_binding/properties/action_type',
        'format',
    ),
    ('core/attestation-evaluation.json', '#/properties/proof_format', 'format'),
    ('core/attestation-issuer.json', '#/oneOf/2/properties/origin', 'format'),
    ('core/attestation-reference.json', '#/properties/claim_type', 'format'),
    (
        'core/attestation-reference.json',
        '#/properties/embedded_credential/properties/format',
        'format',
    ),
    ('core/attestation-subject.json', '#/oneOf/2/properties/namespace', 'format'),
    ('core/attestation-subject.json', '#/oneOf/2/properties/resource_type', 'format'),
    (
        'core/audience-activation-method.json',
        '#/oneOf/1/properties/buyer_agent/properties/agent_url',
        'format',
    ),
    ('core/audience-characteristic.json', '#/properties/dimension/anyOf/1', 'format'),
    (
        'core/audience-evidence-requirements.json',
        '#/properties/accepted_attestation_claim_types/items',
        'format',
    ),
    ('core/authorized-agent-base.json', '#/properties/url', 'format'),
    ('core/buyer-onboarding-posture.json', '#/properties/url', 'format'),
    ('core/capabilities-changed-webhook.json', '#/properties/agent_url', 'format'),
    ('core/catalog.json', '#/properties/url', 'format'),
    ('core/collection-list-ref.json', '#/properties/agent_url', 'format'),
    ('core/creative-item.json', '#/oneOf/0/properties/content_uri', 'format'),
    ('core/deployment.json', '#/oneOf/1/properties/agent_url', 'format'),
    ('core/destination-item.json', '#/properties/image_url', 'format'),
    ('core/destination-item.json', '#/properties/url', 'format'),
    ('core/destination.json', '#/oneOf/1/properties/agent_url', 'format'),
    ('core/downstream-connection-requirement.json', '#/properties/authorization_url', 'format'),
    (
        'core/downstream-connection-requirement.json',
        '#/properties/resource_ref/properties/post_url',
        'format',
    ),
    (
        'core/downstream-connection-requirement.json',
        '#/properties/resource_ref/properties/profile_url',
        'format',
    ),
    ('core/education-item.json', '#/properties/image_url', 'format'),
    ('core/education-item.json', '#/properties/url', 'format'),
    ('core/event.json', '#/properties/event_source_url', 'format'),
    ('core/flight-item.json', '#/properties/image_url', 'format'),
    ('core/flight-item.json', '#/properties/url', 'format'),
    ('core/format-id.json', '#/properties/agent_url', 'format'),
    ('core/format.json', '#/properties/example_url', 'format'),
    ('core/generation-credential.json', '#/properties/endpoint', 'format'),
    ('core/hotel-item.json', '#/properties/image_url', 'format'),
    ('core/hotel-item.json', '#/properties/url', 'format'),
    ('core/https-url.json', '#', 'format'),
    ('core/insertion-order.json', '#/properties/signing_url', 'format'),
    ('core/insertion-order.json', '#/properties/terms_url', 'format'),
    ('core/inventory-list-application.json', '#/oneOf/0/properties/agent_url', 'format'),
    ('core/inventory-list-application.json', '#/oneOf/1/properties/agent_url', 'format'),
    ('core/job-item.json', '#/properties/apply_url', 'format'),
    ('core/macro-bearing-url.json', '#/anyOf/1', 'format'),
    ('core/macro-declaration.json', '#/properties/dialect_namespace', 'format'),
    ('core/macro-resolution-capability.json', '#/properties/dialect_namespace', 'format'),
    ('core/macro-resolution-result.json', '#/properties/dialect_namespace', 'format'),
    ('core/macro-translation-target.json', '#/properties/dialect_namespace', 'format'),
    ('core/notification-config.json', '#/properties/url', 'format'),
    ('core/offering.json', '#/properties/checkout_url', 'format'),
    ('core/offering.json', '#/properties/landing_url', 'format'),
    ('core/overlay.json', '#/properties/visual/properties/dark', 'format'),
    ('core/overlay.json', '#/properties/visual/properties/light', 'format'),
    ('core/overlay.json', '#/properties/visual/properties/url', 'format'),
    ('core/performance-feedback-assertion.json', '#/properties/evidence_ref', 'format'),
    ('core/placement-evidence.json', '#/properties/url', 'format'),
    ('core/principal-changed-webhook.json', '#/properties/agent_url', 'format'),
    ('core/principal-relationship.json', '#/properties/setup/properties/url', 'format'),
    (
        'core/product-audience-evidence-requirements.json',
        '#/properties/accepted_attestation_claim_types/items',
        'format',
    ),
    (
        'core/product-audience-evidence-requirements.json',
        '#/properties/accepted_attestation_issuers/items/oneOf/2/properties/origin',
        'format',
    ),
    ('core/product-filters.json', '#/properties/required_axe_integrations/items', 'format'),
    (
        'core/product-filters.json',
        '#/properties/trusted_match/properties/providers/items/properties/agent_url',
        'format',
    ),
    (
        'core/product.json',
        '#/properties/trusted_match/properties/providers/items/properties/agent_url',
        'format',
    ),
    ('core/property-list-ref.json', '#/properties/agent_url', 'format'),
    ('core/provenance.json', '#/properties/c2pa/properties/manifest_url', 'format'),
    ('core/provenance.json', '#/properties/declared_by/properties/agent_url', 'format'),
    ('core/provenance.json', '#/properties/verification/items/properties/details_url', 'format'),
    ('core/push-notification-config.json', '#/properties/url', 'format'),
    ('core/real-estate-item.json', '#/properties/image_url', 'format'),
    ('core/real-estate-item.json', '#/properties/url', 'format'),
    ('core/reference-asset.json', '#/properties/url', 'format'),
    (
        'core/reference-renderer.json',
        '#/properties/provenance/properties/source_repository',
        'format',
    ),
    ('core/registry-event.json', '#/$defs/agentProfilePayload/properties/agent_url', 'format'),
    ('core/registry-event.json', '#/$defs/authorizationPayload/properties/agent_url', 'format'),
    ('core/registry-event.json', '#/$defs/authorizationPayload/properties/id', 'format'),
    ('core/registry-event.json', '#/$defs/authorizationPayload/properties/property_rid', 'format'),
    ('core/registry-event.json', '#/$defs/collectionPayload/properties/collection_rid', 'format'),
    ('core/registry-event.json', '#/$defs/compliancePayload/properties/agent_url', 'format'),
    ('core/registry-event.json', '#/$defs/propertyPayload/properties/property_rid', 'format'),
    (
        'core/registry-event.json',
        '#/$defs/publisherAdagentsPayload/properties/agents_added/items',
        'format',
    ),
    (
        'core/registry-event.json',
        '#/$defs/publisherAdagentsPayload/properties/agents_removed/items',
        'format',
    ),
    ('core/registry-event.json', '#/oneOf/10/properties/payload/properties/agent_url', 'format'),
    ('core/registry-event.json', '#/oneOf/13/properties/payload/properties/agent_url', 'format'),
    ('core/registry-event.json', '#/oneOf/14/properties/payload/properties/agent_url', 'format'),
    ('core/registry-event.json', '#/oneOf/2/properties/payload/properties/alias_rid', 'format'),
    ('core/registry-event.json', '#/oneOf/2/properties/payload/properties/canonical_rid', 'format'),
    ('core/registry-event.json', '#/oneOf/3/properties/payload/properties/property_rid', 'format'),
    ('core/registry-event.json', '#/oneOf/7/properties/payload/properties/alias_rid', 'format'),
    ('core/registry-event.json', '#/oneOf/7/properties/payload/properties/canonical_rid', 'format'),
    ('core/registry-event.json', '#/properties/event_id', 'format'),
    ('core/registry-feed-response.json', '#/properties/cursor', 'format'),
    (
        'core/reporting-delivery-capabilities.json',
        '#/properties/operations_contact/properties/url',
        'format',
    ),
    ('core/reporting-webhook.json', '#/properties/url', 'format'),
    (
        'core/response-payload-jws-envelope.json',
        '#/definitions/response_payload/properties/agent_url',
        'format',
    ),
    ('core/rights-constraint.json', '#/properties/rights_agent/properties/url', 'format'),
    ('core/rights-constraint.json', '#/properties/verification_url', 'format'),
    ('core/seller-agent-ref.json', '#/properties/agent_url', 'format'),
    ('core/signal-definition-enrichment.json', '#/properties/criteria_url', 'format'),
    ('core/signal-definition.json', '#/properties/criteria_url', 'format'),
    ('core/signal-definition.json', '#/properties/taxonomy/properties/ref', 'format'),
    ('core/signal-id.json', '#/oneOf/1/properties/agent_url', 'format'),
    ('core/signal-listing.json', '#/properties/methodology_url', 'format'),
    (
        'core/signal-modeling-disclosure.json',
        '#/properties/jurisdictions/items/properties/disclosure_url',
        'format',
    ),
    ('core/signal-ref.json', '#/oneOf/2/properties/signal_source_url', 'format'),
    ('core/store-item.json', '#/properties/url', 'format'),
    ('core/talent.json', '#/properties/brand_url', 'format'),
    (
        'core/transformer.json',
        '#/properties/voice_synthesis_ref/items/properties/brand_agent/properties/url',
        'format',
    ),
    ('core/vehicle-item.json', '#/properties/image_url', 'format'),
    ('core/vehicle-item.json', '#/properties/url', 'format'),
    ('core/verification-token-claims.json', '#/properties/agent_url', 'format'),
    ('core/verification-token-claims.json', '#/properties/sub', 'format'),
    ('core/webhook-activity-record.json', '#/properties/url', 'format'),
    ('core/webhook-challenge.json', '#/properties/seller_agent_url', 'format'),
    (
        'core/wholesale-feed-event.json',
        '#/oneOf/2/properties/payload/properties/retracts_event_id',
        'format',
    ),
    (
        'core/wholesale-feed-event.json',
        '#/oneOf/6/properties/payload/properties/retracts_event_id',
        'format',
    ),
    ('core/wholesale-feed-event.json', '#/properties/event_id', 'format'),
    ('core/wholesale-feed-webhook.json', '#/properties/notification_id', 'format'),
    ('creative/audit-observation.json', '#/properties/details/properties/agent_url', 'format'),
    (
        'creative/audit-observation.json',
        '#/properties/details/properties/substituted_for',
        'format',
    ),
    ('creative/get-creative-features-terminal-success.json', '#/properties/detail_url', 'format'),
    (
        'creative/list-creative-formats-response.json',
        '#/properties/creative_agents/items/properties/agent_url',
        'format',
    ),
    ('creative/preview-creative-response.json', '#/oneOf/0/properties/interactive_url', 'format'),
    (
        'creative/preview-creative-response.json',
        '#/oneOf/1/properties/results/items/properties/response/properties/interactive_url',
        'format',
    ),
    ('creative/preview-render.json', '#/oneOf/0/properties/preview_url', 'format'),
    ('creative/preview-render.json', '#/oneOf/2/properties/preview_url', 'format'),
    (
        'creative/sync-creatives-response.json',
        '#/oneOf/0/properties/creatives/items/properties/preview_url',
        'format',
    ),
    (
        'creative/validate-input-request.json',
        '#/properties/targets/items/oneOf/2/properties/id',
        'format',
    ),
    ('error-details/account-setup-required.json', '#/properties/setup_url', 'format'),
    ('error-details/authorization-required.json', '#/properties/authorization_url', 'format'),
    ('error-details/creative-rejected.json', '#/properties/policy_url', 'format'),
    (
        'error-details/governance-agent-not-accepted.json',
        '#/oneOf/0/properties/attempted_agent_origin',
        'format',
    ),
    ('error-details/policy-violation.json', '#/properties/policy_url', 'format'),
    ('error-details/stale-response.json', '#/properties/upstream/properties/url', 'format'),
    (
        'error-details/vendor-error-codes.json',
        '#/properties/vendors/additionalProperties/properties/url',
        'format',
    ),
    ('extensions/extension-meta.json', '#/properties/docs_url', 'format'),
    (
        'governance/accepted-governance-agents.json',
        '#/properties/any_of/items/oneOf/0/properties/agent_url',
        'format',
    ),
    (
        'governance/accepted-governance-agents.json',
        '#/properties/any_of/items/oneOf/1/properties/registry',
        'format',
    ),
    ('governance/check-governance-request.json', '#/properties/caller', 'format'),
    ('governance/check-governance-request.json', '#/properties/target_agent', 'format'),
    (
        'governance/get-plan-audit-logs-response.json',
        '#/properties/plans/items/properties/entries/items/properties/caller',
        'format',
    ),
    (
        'governance/get-plan-audit-logs-response.json',
        '#/properties/plans/items/properties/entries/items/properties/reviewed_by',
        'format',
    ),
    ('governance/policy-entry.json', '#/properties/source_url', 'format'),
    (
        'governance/sync-plans-request.json',
        '#/properties/plans/items/properties/approved_sellers/items',
        'format',
    ),
    (
        'governance/sync-plans-request.json',
        '#/properties/plans/items/properties/delegations/items/properties/agent_url',
        'format',
    ),
    (
        'media-buy/build-creative-response.json',
        '#/oneOf/0/properties/preview/properties/interactive_url',
        'format',
    ),
    (
        'media-buy/build-creative-response.json',
        '#/oneOf/1/properties/preview/properties/interactive_url',
        'format',
    ),
    (
        'media-buy/create-media-buy-request.json',
        '#/properties/artifact_webhook/properties/url',
        'format',
    ),
    ('media-buy/legacy-purchase-continuation-input.json', '#/properties/idempotency_key', 'format'),
    ('property/authorization-result.json', '#/properties/sales_agent_url', 'format'),
    ('property/delivery-record.json', '#/properties/sales_agent_url', 'format'),
    ('property/property-feature-definition.json', '#/properties/methodology_url', 'format'),
    ('property/property-list.json', '#/properties/webhook_url', 'format'),
    ('property/update-property-list-request.json', '#/properties/webhook_url', 'format'),
    (
        'property/validate-property-delivery-response.json',
        '#/properties/aggregate/properties/methodology_url',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/account/properties/authorization_endpoint',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/creative_features/items/properties/methodology_url',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/property_features/items/properties/methodology_url',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/runtime_attestations/properties/signal_activation/properties/claim_types/items',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/governance_signing',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/request_signing',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/tmp_signing',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/webhook_signing',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/accreditations/items/properties/evidence_url',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/methodology_url',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/standard_reference',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/execution/properties/axe_integrations/items',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/sponsored_intelligence/properties/brand_url',
        'format',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/sponsored_intelligence/properties/endpoint/properties/transports/items/properties/url',
        'format',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/matching_products/items/properties/image_url',
        'format',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/matching_products/items/properties/url',
        'format',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/offering/properties/image_url',
        'format',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/offering/properties/landing_url',
        'format',
    ),
    (
        'sponsored-intelligence/si-identity.json',
        '#/properties/privacy_policy_acknowledged/properties/brand_policy_url',
        'format',
    ),
    (
        'sponsored-intelligence/si-terminate-session-response.json',
        '#/properties/acp_handoff/properties/checkout_url',
        'format',
    ),
    ('trusted-match/context-match-request.json', '#/properties/$schema', 'format'),
    ('trusted-match/context-match-request.json', '#/properties/property_rid', 'format'),
    ('trusted-match/context-match-request.json', '#/properties/seller_agent_url', 'format'),
    ('trusted-match/identity-match-request.json', '#/properties/$schema', 'format'),
    ('trusted-match/identity-match-request.json', '#/properties/seller_agent_url', 'format'),
    ('trusted-match/provider-registration.json', '#/properties/endpoint', 'format'),
    ('trusted-match/provider-registration.json', '#/properties/properties/items', 'format'),
    # if: 456 sites in 146 documents
    ('aao/agent-publishers.json', '#/definitions/PublisherEntry/allOf/0', 'if'),
    (
        'account/sync-accounts-request.json',
        '#/properties/accounts/items/properties/notification_configs/items/allOf/1',
        'if',
    ),
    ('account/sync-accounts-response.json', '#/oneOf/0/allOf/0', 'if'),
    ('account/sync-accounts-response.json', '#/oneOf/0/properties/accounts/items/allOf/2', 'if'),
    ('adagents.json', '#/oneOf/1/allOf/1', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/1', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/10', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/11', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/12', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/13', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/14', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/15', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/16', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/17', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/18', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/19', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/2', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/20', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/21', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/22', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/23', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/24', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/25', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/26', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/27', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/28', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/29', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/3', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/30', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/31', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/32', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/33', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/34', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/4', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/5', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/6', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/7', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/8', 'if'),
    ('compliance/comply-test-controller-request.json', '#/allOf/9', 'if'),
    ('compliance/comply-test-controller-response.json', '#/oneOf/2/allOf/0', 'if'),
    ('core/account-change.json', '#/allOf/0', 'if'),
    ('core/account-change.json', '#/allOf/1', 'if'),
    ('core/account-request-record.json', '#/allOf/1', 'if'),
    ('core/account-request-record.json', '#/allOf/2', 'if'),
    ('core/agent-notification-config.json', '#', 'if'),
    ('core/agent-reporting-destination-state.json', '#/allOf/1', 'if'),
    ('core/agent-reporting-destination-state.json', '#/allOf/2', 'if'),
    ('core/attestation-capabilities.json', '#/allOf/0', 'if'),
    ('core/audience-characteristic.json', '#/allOf/0', 'if'),
    ('core/audience-evidence.json', '#/allOf/0', 'if'),
    ('core/audience-evidence.json', '#/allOf/1', 'if'),
    ('core/audience-evidence.json', '#/allOf/2', 'if'),
    ('core/bidding-policy-capability.json', '#/definitions/policy_profile/allOf/0', 'if'),
    ('core/bidding-policy-capability.json', '#/definitions/policy_profile/allOf/1', 'if'),
    ('core/canonical-audience-evidence.json', '#/allOf/0', 'if'),
    ('core/canonical-audience-evidence.json', '#/allOf/1', 'if'),
    ('core/canonical-audience-evidence.json', '#/allOf/2', 'if'),
    ('core/canonical-media-buy-action-fields.json', '#/allOf/0', 'if'),
    ('core/canonical-media-buy-action.json', '#/oneOf/1/allOf/1', 'if'),
    ('core/canonical-optimization-goal.json', '#/oneOf/0/allOf/0', 'if'),
    ('core/canonical-product-action.json', '#/allOf/0', 'if'),
    ('core/canonical-product.json', '#/allOf/0', 'if'),
    ('core/canonical-product.json', '#/allOf/1', 'if'),
    ('core/canonical-product.json', '#/allOf/2', 'if'),
    ('core/canonical-projection-ref.json', '#', 'if'),
    ('core/canonical-proposal.json', '#/allOf/0', 'if'),
    ('core/canonical-proposal.json', '#/allOf/10', 'if'),
    ('core/canonical-proposal.json', '#/allOf/4', 'if'),
    ('core/canonical-proposal.json', '#/allOf/5', 'if'),
    ('core/canonical-proposal.json', '#/allOf/6', 'if'),
    ('core/canonical-proposal.json', '#/allOf/7', 'if'),
    ('core/canonical-proposal.json', '#/allOf/8', 'if'),
    ('core/canonical-proposal.json', '#/allOf/9', 'if'),
    ('core/canvas-constraint.json', '#/properties/region/allOf/0', 'if'),
    ('core/catalog-ingestion-capability.json', '#/allOf/0', 'if'),
    ('core/catalog-ingestion-capability.json', '#/allOf/1', 'if'),
    ('core/catalog-item-availability-error.json', '#/allOf/1', 'if'),
    ('core/catalog-item-availability-state.json', '#/allOf/1', 'if'),
    ('core/catalog-item-availability-state.json', '#/allOf/2', 'if'),
    ('core/catalog-item-availability-update-result.json', '#/allOf/1', 'if'),
    ('core/catalog-item-availability-update-result.json', '#/allOf/3', 'if'),
    ('core/catalog-item-availability-update-result.json', '#/allOf/4', 'if'),
    ('core/catalog-item-availability-update-result.json', '#/allOf/5', 'if'),
    ('core/catalog-item-availability-update.json', '#/allOf/0', 'if'),
    ('core/catalog-item-availability-update.json', '#/allOf/1', 'if'),
    ('core/creative-assignment.json', '#/allOf/1', 'if'),
    ('core/creative-manifest.json', '#/allOf/1', 'if'),
    ('core/creative-operation-format-declaration.json', '#/allOf/2', 'if'),
    ('core/creative-operation-format-declaration.json', '#/allOf/5', 'if'),
    ('core/creative-representation.json', '#/allOf/2', 'if'),
    ('core/creative-review-sla.json', '#/allOf/0', 'if'),
    ('core/daast-tracker-constraints.json', '#/allOf/0', 'if'),
    ('core/daast-tracker-constraints.json', '#/allOf/1', 'if'),
    ('core/delivery-metrics.json', '#/properties/viewability/allOf/0', 'if'),
    ('core/delivery-metrics.json', '#/properties/viewability/allOf/1', 'if'),
    ('core/demographic-reporting-capability.json', '#/properties/age/allOf/0', 'if'),
    ('core/demographic-reporting-capability.json', '#/properties/age/allOf/1', 'if'),
    ('core/demographic-targeting-capability.json', '#/properties/age/allOf/0', 'if'),
    ('core/demographic-targeting-capability.json', '#/properties/age/allOf/1', 'if'),
    ('core/demographic-targeting-capability.json', '#/properties/age/allOf/2', 'if'),
    ('core/demographic-targeting-capability.json', '#/properties/age/allOf/3', 'if'),
    ('core/demographic-targeting-intent.json', '#/properties/age/allOf/1/allOf/0', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/0', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/1', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/2', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/3', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/4', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/5', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/6', 'if'),
    ('core/demographic-targeting-resolution.json', '#/allOf/7', 'if'),
    ('core/dooh-inventory-summary.json', '#/definitions/DoohVenueCount/allOf/0', 'if'),
    ('core/dooh-inventory-summary.json', '#/definitions/DoohVenueCount/allOf/1', 'if'),
    ('core/dooh-inventory-summary.json', '#/definitions/DoohVenueCount/allOf/2', 'if'),
    ('core/dooh-inventory-summary.json', '#/definitions/DoohVenueCount/allOf/3', 'if'),
    ('core/downstream-connection-requirement.json', '#/allOf/0', 'if'),
    ('core/event.json', '#/allOf/0', 'if'),
    ('core/execution-requirement-readiness.json', '#/allOf/3', 'if'),
    ('core/forecast-dimension-geo.json', '#/allOf/0', 'if'),
    ('core/forecast-dimension-geo.json', '#/allOf/1', 'if'),
    ('core/forecast-dimension-geo.json', '#/allOf/2', 'if'),
    ('core/forecast-dimension-geo.json', '#/allOf/3', 'if'),
    ('core/forecast-dimension-signal.json', '#/allOf/0', 'if'),
    ('core/format.json', '#/allOf/0', 'if'),
    ('core/frequency-cap-interval-constraints.json', '#', 'if'),
    ('core/geo-delivery-metrics.json', '#/allOf/1/allOf/2', 'if'),
    ('core/geo-delivery-metrics.json', '#/allOf/1/allOf/3', 'if'),
    ('core/geo-place-area.json', '#/allOf/0', 'if'),
    ('core/get-geo-place-resolution-response.json', '#/allOf/0', 'if'),
    ('core/identifier.json', '#/allOf/0', 'if'),
    ('core/identifier.json', '#/allOf/1', 'if'),
    ('core/indicator-bearing.json', '#/allOf/0', 'if'),
    ('core/indicator-bearing.json', '#/allOf/1', 'if'),
    ('core/indicator-bearing.json', '#/allOf/2', 'if'),
    ('core/indicator-bearing.json', '#/allOf/3', 'if'),
    ('core/indicator-bearing.json', '#/allOf/4', 'if'),
    ('core/indicator-bearing.json', '#/allOf/5', 'if'),
    ('core/indicator-bearing.json', '#/allOf/6', 'if'),
    ('core/indicator-bearing.json', '#/allOf/7', 'if'),
    ('core/indicator-bearing.json', '#/allOf/8', 'if'),
    ('core/indicator-bearing.json', '#/allOf/9', 'if'),
    ('core/macro-declaration.json', '#/allOf/10', 'if'),
    ('core/macro-declaration.json', '#/allOf/11', 'if'),
    ('core/macro-declaration.json', '#/allOf/12', 'if'),
    ('core/macro-declaration.json', '#/allOf/13', 'if'),
    ('core/macro-declaration.json', '#/allOf/14', 'if'),
    ('core/macro-declaration.json', '#/allOf/3', 'if'),
    ('core/macro-declaration.json', '#/allOf/4', 'if'),
    ('core/macro-declaration.json', '#/allOf/5', 'if'),
    ('core/macro-declaration.json', '#/allOf/6', 'if'),
    ('core/macro-declaration.json', '#/allOf/7', 'if'),
    ('core/macro-declaration.json', '#/allOf/8', 'if'),
    ('core/macro-declaration.json', '#/allOf/9', 'if'),
    ('core/macro-encoding.json', '#/allOf/0', 'if'),
    ('core/macro-encoding.json', '#/allOf/1', 'if'),
    ('core/macro-encoding.json', '#/allOf/2', 'if'),
    ('core/macro-resolution-capability.json', '#/allOf/2', 'if'),
    ('core/macro-resolution-capability.json', '#/allOf/4', 'if'),
    ('core/macro-resolution-capability.json', '#/allOf/5', 'if'),
    ('core/macro-resolution-capability.json', '#/allOf/7', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/10', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/11', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/12', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/4', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/5', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/6', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/7', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/8', 'if'),
    ('core/macro-resolution-result.json', '#/allOf/9', 'if'),
    ('core/macro-translation-target.json', '#/allOf/2', 'if'),
    ('core/macro-translation-target.json', '#/allOf/4', 'if'),
    ('core/macro-translation-target.json', '#/allOf/5', 'if'),
    ('core/macro-translation-target.json', '#/allOf/6', 'if'),
    ('core/match-key.json', '#/allOf/1', 'if'),
    ('core/match-key.json', '#/allOf/2', 'if'),
    ('core/match-key.json', '#/allOf/3', 'if'),
    ('core/mcp-webhook-payload.json', '#/allOf/0', 'if'),
    ('core/media-buy-available-action.json', '#/allOf/0', 'if'),
    ('core/media-buy-available-action.json', '#/allOf/1', 'if'),
    ('core/media-buy-available-action.json', '#/allOf/2', 'if'),
    ('core/media-buy-available-action.json', '#/allOf/3', 'if'),
    ('core/media-buy.json', '#/allOf/0', 'if'),
    ('core/notification-config.json', '#/allOf/0', 'if'),
    ('core/optimization-goal.json', '#/oneOf/0/allOf/0', 'if'),
    ('core/package.json', '#/allOf/1', 'if'),
    ('core/package.json', '#/allOf/2', 'if'),
    ('core/product-allowed-action.json', '#/allOf/0', 'if'),
    ('core/product-filters.json', '#/properties/required_geo_targeting/items/allOf/1', 'if'),
    ('core/product-filters.json', '#/properties/required_geo_targeting/items/allOf/2', 'if'),
    ('core/product-format-declaration.json', '#/allOf/0', 'if'),
    ('core/product-format-declaration.json', '#/allOf/2', 'if'),
    ('core/product-format-declaration.json', '#/allOf/5', 'if'),
    ('core/product-identity.json', '#/allOf/0', 'if'),
    ('core/product.json', '#/allOf/0', 'if'),
    ('core/product.json', '#/allOf/1', 'if'),
    ('core/product.json', '#/allOf/10', 'if'),
    ('core/product.json', '#/allOf/11', 'if'),
    ('core/product.json', '#/allOf/2', 'if'),
    ('core/product.json', '#/allOf/3', 'if'),
    ('core/product.json', '#/allOf/4', 'if'),
    ('core/product.json', '#/allOf/5', 'if'),
    ('core/product.json', '#/allOf/6', 'if'),
    ('core/product.json', '#/allOf/7', 'if'),
    ('core/product.json', '#/allOf/8', 'if'),
    ('core/product.json', '#/allOf/9', 'if'),
    ('core/proposal.json', '#/allOf/0', 'if'),
    ('core/proposal.json', '#/allOf/1', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/1', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/10', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/11', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/12', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/2', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/3', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/4', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/8', 'if'),
    ('core/reporting-delivery-capabilities.json', '#/allOf/9', 'if'),
    ('core/reporting-delivery-config-state.json', '#/allOf/0', 'if'),
    ('core/reporting-delivery-config-state.json', '#/allOf/1', 'if'),
    ('core/reporting-delivery-config.json', '#/allOf/0', 'if'),
    ('core/reporting-delivery-config.json', '#/allOf/1', 'if'),
    ('core/reporting-delivery-offering.json', '#/allOf/0', 'if'),
    ('core/reporting-delivery-offering.json', '#/allOf/1', 'if'),
    ('core/reporting-delivery-offering.json', '#/allOf/2', 'if'),
    ('core/reporting-delivery-offering.json', '#/allOf/3', 'if'),
    ('core/reporting-materialization.json', '#/allOf/2', 'if'),
    ('core/reporting-materialization.json', '#/allOf/3', 'if'),
    ('core/reporting-materialization.json', '#/allOf/4', 'if'),
    ('core/reporting-materialization.json', '#/allOf/5', 'if'),
    ('core/reporting-obligation.json', '#/allOf/0', 'if'),
    ('core/reporting-obligation.json', '#/allOf/1', 'if'),
    ('core/reporting-obligation.json', '#/allOf/10', 'if'),
    ('core/reporting-obligation.json', '#/allOf/2', 'if'),
    ('core/reporting-obligation.json', '#/allOf/3', 'if'),
    ('core/reporting-obligation.json', '#/allOf/4', 'if'),
    ('core/reporting-obligation.json', '#/allOf/5', 'if'),
    ('core/reporting-obligation.json', '#/allOf/6', 'if'),
    ('core/reporting-obligation.json', '#/allOf/7', 'if'),
    ('core/reporting-obligation.json', '#/allOf/8', 'if'),
    ('core/reporting-obligation.json', '#/allOf/9', 'if'),
    ('core/reporting-reliability-statistics.json', '#/allOf/0', 'if'),
    ('core/reporting-report-definition.json', '#/allOf/0', 'if'),
    ('core/reporting-report-definition.json', '#/allOf/1', 'if'),
    ('core/reporting-revision.json', '#/allOf/0', 'if'),
    ('core/reporting-schedule-offering.json', '#/allOf/0', 'if'),
    ('core/reporting-schedule-offering.json', '#/allOf/1', 'if'),
    ('core/reporting-schedule.json', '#/allOf/0', 'if'),
    ('core/reporting-schedule.json', '#/allOf/1', 'if'),
    ('core/reporting-status-changed-webhook.json', '#/allOf/0', 'if'),
    ('core/reporting-status-issue.json', '#/allOf/1', 'if'),
    ('core/reporting-subscription-coverage.json', '#/allOf/0', 'if'),
    ('core/reporting-subscription-coverage.json', '#/allOf/1', 'if'),
    ('core/reporting-subscription-coverage.json', '#/allOf/2', 'if'),
    ('core/reporting-subscription-coverage.json', '#/properties/excluded/items/allOf/2', 'if'),
    ('core/reporting-subscription-state.json', '#/allOf/0', 'if'),
    ('core/reporting-subscription.json', '#/allOf/0', 'if'),
    ('core/reporting-subscription.json', '#/allOf/1', 'if'),
    ('core/reporting-subscription.json', '#/allOf/2', 'if'),
    ('core/reporting-subscription.json', '#/allOf/3', 'if'),
    ('core/reporting-subscription.json', '#/allOf/4', 'if'),
    ('core/reporting-subscription.json', '#/allOf/5', 'if'),
    ('core/reporting-subscription.json', '#/properties/destination_overrides/items', 'if'),
    ('core/signal-coverage-forecast.json', '#/allOf/0', 'if'),
    ('core/signal-definition-enrichment.json', '#/allOf/0', 'if'),
    ('core/signal-definition-enrichment.json', '#/allOf/1', 'if'),
    ('core/signal-definition-enrichment.json', '#/allOf/2', 'if'),
    ('core/signal-definition.json', '#/allOf/0', 'if'),
    ('core/signal-definition.json', '#/allOf/1', 'if'),
    ('core/signal-definition.json', '#/allOf/5', 'if'),
    ('core/signal-definition.json', '#/allOf/6', 'if'),
    ('core/signal-definition.json', '#/allOf/7', 'if'),
    ('core/signal-listing.json', '#/allOf/0', 'if'),
    ('core/signal-listing.json', '#/allOf/1', 'if'),
    ('core/signal-listing.json', '#/allOf/2', 'if'),
    ('core/signal-listing.json', '#/allOf/3', 'if'),
    (
        'core/targeting-overlay-requirements.json',
        '#/definitions/daypartRequirement/anyOf/1/allOf/0',
        'if',
    ),
    ('core/targeting-overlay-support.json', '#/definitions/daypartSupport/anyOf/1/allOf/0', 'if'),
    ('core/tasks-get-response.json', '#/allOf/1', 'if'),
    ('core/transformer-param.json', '#/allOf/2', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/0', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/1', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/10', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/2', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/4', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/5', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/6', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/7', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/8', 'if'),
    ('core/vast-tracker-constraints.json', '#/allOf/9', 'if'),
    ('core/warning.json', '#/allOf/0', 'if'),
    ('core/warning.json', '#/allOf/1', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/1', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/10', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/11', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/12', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/13', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/14', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/2', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/3', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/4', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/5', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/6', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/7', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/8', 'if'),
    ('core/wholesale-feed-webhook.json', '#/allOf/9', 'if'),
    ('creative/creative-staged-update-changed-webhook.json', '#/allOf/0', 'if'),
    ('creative/creative-staged-update-changed-webhook.json', '#/allOf/1', 'if'),
    ('creative/creative-status-changed-webhook.json', '#/properties/transition/allOf/0', 'if'),
    ('creative/creative-status-changed-webhook.json', '#/properties/transition/allOf/1', 'if'),
    ('creative/creative-status-changed-webhook.json', '#/properties/transition/allOf/2', 'if'),
    ('creative/creative-status-changed-webhook.json', '#/properties/transition/allOf/3', 'if'),
    ('creative/list-creatives-request.json', '#/allOf/2', 'if'),
    (
        'creative/list-creatives-response.json',
        '#/properties/creatives/items/properties/assignments/properties/assigned_packages/items/allOf/2',
        'if',
    ),
    (
        'creative/list-creatives-response.json',
        '#/properties/creatives/items/properties/assignments/properties/assigned_packages/items/allOf/3',
        'if',
    ),
    (
        'creative/list-creatives-response.json',
        '#/properties/creatives/items/properties/assignments/properties/assigned_packages/items/allOf/4',
        'if',
    ),
    ('creative/preview-creative-request.json', '#/allOf/1', 'if'),
    ('creative/sync-creatives-request.json', '#/allOf/3', 'if'),
    ('creative/validate-input-result.json', '#/properties/target/allOf/0', 'if'),
    ('formats/canonical/_base.json', '#/properties/slots/items/allOf/4', 'if'),
    ('formats/canonical/image.json', '#/allOf/2', 'if'),
    ('formats/canonical/native_in_feed.json', '#/allOf/1', 'if'),
    ('formats/canonical/native_in_feed.json', '#/allOf/2', 'if'),
    ('formats/canonical/sponsored_placement.json', '#/allOf/1', 'if'),
    ('formats/canonical/video_hosted.json', '#/allOf/1', 'if'),
    ('formats/canonical/video_vast.json', '#/allOf/1', 'if'),
    ('formats/canonical/video_vast.json', '#/allOf/2', 'if'),
    ('governance/check-governance-request.json', '#/allOf/10', 'if'),
    ('governance/check-governance-request.json', '#/allOf/11', 'if'),
    ('governance/check-governance-request.json', '#/allOf/13', 'if'),
    ('governance/check-governance-request.json', '#/allOf/14', 'if'),
    ('governance/check-governance-request.json', '#/allOf/16', 'if'),
    ('governance/check-governance-request.json', '#/allOf/6', 'if'),
    ('governance/check-governance-response.json', '#/allOf/1', 'if'),
    ('governance/report-plan-adjustment-request.json', '#/allOf/4', 'if'),
    ('governance/report-plan-adjustment-request.json', '#/allOf/5', 'if'),
    ('governance/report-plan-adjustment-request.json', '#/allOf/6', 'if'),
    ('governance/report-plan-adjustment-request.json', '#/allOf/7', 'if'),
    ('governance/sync-plans-request.json', '#/properties/plans/items/allOf/0', 'if'),
    ('governance/sync-plans-request.json', '#/properties/plans/items/allOf/1', 'if'),
    ('media-buy/accept-proposal-request.json', '#/properties/opportunity/allOf/1', 'if'),
    ('media-buy/build-creative-request.json', '#/allOf/7', 'if'),
    ('media-buy/build-creative-request.json', '#/allOf/8', 'if'),
    ('media-buy/build-creative-request.json', '#/allOf/9', 'if'),
    ('media-buy/build-creative-response.json', '#/oneOf/2', 'if'),
    ('media-buy/buy-products-request.json', '#/properties/opportunity/allOf/1', 'if'),
    ('media-buy/create-media-buy-request.json', '#/allOf/1', 'if'),
    ('media-buy/create-media-buy-request.json', '#/anyOf/2/properties/opportunity', 'if'),
    ('media-buy/create-media-buy-response.json', '#/oneOf/0/allOf/0', 'if'),
    ('media-buy/decline-proposals-request.json', '#', 'if'),
    (
        'media-buy/get-media-buy-delivery-request.json',
        '#/properties/reporting_dimensions/properties/geo/allOf/1',
        'if',
    ),
    (
        'media-buy/get-media-buy-delivery-request.json',
        '#/properties/reporting_dimensions/properties/geo/allOf/2',
        'if',
    ),
    ('media-buy/get-media-buy-delivery-response.json', '#/allOf/2', 'if'),
    (
        'media-buy/get-media-buy-delivery-response.json',
        '#/properties/media_buy_deliveries/items/allOf/0',
        'if',
    ),
    ('media-buy/get-media-buys-response.json', '#/properties/media_buys/items/allOf/0', 'if'),
    ('media-buy/get-media-buys-response.json', '#/properties/media_buys/items/allOf/3', 'if'),
    (
        'media-buy/get-media-buys-response.json',
        '#/properties/media_buys/items/properties/packages/items/allOf/3',
        'if',
    ),
    (
        'media-buy/get-media-buys-response.json',
        '#/properties/media_buys/items/properties/packages/items/allOf/4',
        'if',
    ),
    (
        'media-buy/get-media-buys-response.json',
        '#/properties/media_buys/items/properties/packages/items/properties/creative_approvals/items/allOf/2',
        'if',
    ),
    (
        'media-buy/get-media-buys-response.json',
        '#/properties/media_buys/items/properties/packages/items/properties/creative_approvals/items/allOf/3',
        'if',
    ),
    (
        'media-buy/get-media-buys-response.json',
        '#/properties/media_buys/items/properties/packages/items/properties/creative_approvals/items/allOf/4',
        'if',
    ),
    ('media-buy/get-products-request.json', '#/allOf/1', 'if'),
    ('media-buy/get-products-response.json', '#/allOf/2', 'if'),
    ('media-buy/get-reporting-status-response.json', '#/allOf/1', 'if'),
    ('media-buy/get-reporting-status-response.json', '#/allOf/2', 'if'),
    ('media-buy/get-reporting-status-response.json', '#/allOf/3', 'if'),
    ('media-buy/get-reporting-status-response.json', '#/allOf/4', 'if'),
    ('media-buy/get-reporting-status-response.json', '#/allOf/5', 'if'),
    ('media-buy/get-reporting-status-response.json', '#/oneOf/0/oneOf/1', 'if'),
    ('media-buy/get-reporting-status-response.json', '#/oneOf/0/properties/scope/allOf/0', 'if'),
    ('media-buy/list-products-request.json', '#/allOf/1', 'if'),
    ('media-buy/list-proposals-response.json', '#/properties/proposals/items', 'if'),
    ('media-buy/list-proposals-response.json', '#/properties/proposals/items/allOf/0', 'if'),
    (
        'media-buy/media-buy-delivery-webhook-result.json',
        '#/properties/media_buy_deliveries/items/allOf/0',
        'if',
    ),
    ('media-buy/package-request.json', '#/allOf/1', 'if'),
    ('media-buy/package-request.json', '#/allOf/2', 'if'),
    ('media-buy/package-update.json', '#/allOf/0', 'if'),
    ('media-buy/refine-proposals-response.json', '#/properties/results/items/allOf/0', 'if'),
    ('media-buy/request-proposals-response.json', '#/anyOf/1/allOf/0', 'if'),
    (
        'media-buy/request-proposals-response.json',
        '#/properties/purchase_continuation/oneOf/1/allOf/0',
        'if',
    ),
    ('media-buy/sync-catalogs-response.json', '#/oneOf/1/allOf/0', 'if'),
    ('media-buy/sync-catalogs-response.json', '#/oneOf/1/properties/errors/items/allOf/1', 'if'),
    ('media-buy/update-media-buy-request.json', '#/allOf/1', 'if'),
    ('media-buy/update-media-buy-request.json', '#/allOf/2', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/0', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/10', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/11', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/12', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/13', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/14', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/15', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/16', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/17', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/18', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/19', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/2', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/20', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/21', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/22', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/23', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/24', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/25', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/26', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/27', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/28', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/29', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/3', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/30', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/31', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/32', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/4', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/5', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/6', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/7', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/8', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/allOf/9', 'if'),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/adcp/properties/capability_changes/allOf/0',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/adcp/properties/principal/allOf/0',
        'if',
    ),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/0', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/1', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/10', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/2', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/3', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/4', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/5', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/6', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/7', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/8', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/creative/allOf/9', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/media_buy/allOf/0', 'if'),
    ('protocol/get-adcp-capabilities-response.json', '#/properties/media_buy/allOf/1', 'if'),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/audience_targeting',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/features/allOf/1',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/features/allOf/2',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/features/allOf/3',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/features/allOf/4',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/features/allOf/5',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/open_opportunities',
        'if',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/proposal_refinement/allOf/0',
        'if',
    ),
    ('protocol/get-principal-response.json', '#', 'if'),
    ('protocol/get-task-status-response.json', '#/allOf/1', 'if'),
    (
        'protocol/sync-agent-notification-configs-request.json',
        '#/properties/notification_configs/items/allOf/1',
        'if',
    ),
    (
        'protocol/sync-principal-request.json',
        '#/properties/configuration/properties/notification_configs/items/allOf/1',
        'if',
    ),
    ('protocol/sync-principal-response.json', '#', 'if'),
    ('signals/get-signals-request.json', '#', 'if'),
    ('signals/get-signals-request.json', '#/allOf/1', 'if'),
    ('signals/get-signals-response.json', '#', 'if'),
    ('sponsored-intelligence/si-sponsored-context-receipt.json', '#/allOf/0', 'if'),
    ('sponsored-intelligence/si-sponsored-context-receipt.json', '#/allOf/1', 'if'),
    ('sponsored-intelligence/si-sponsored-context-receipt.json', '#/allOf/2', 'if'),
    ('sponsored-intelligence/si-sponsored-context-receipt.json', '#/allOf/3', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/0', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/1', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/2', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/3', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/4', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/5', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/6', 'if'),
    ('sponsored-intelligence/si-ui-element.json', '#/allOf/7', 'if'),
    # maxLength: 227 sites in 132 documents
    ('aao/agent-publishers.json', '#/properties/agent_url', 'maxLength'),
    (
        'account/sync-accounts-response.json',
        '#/oneOf/0/properties/accounts/items/properties/setup/properties/url',
        'maxLength',
    ),
    ('adagents.json', '#/oneOf/1/properties/contact/properties/privacy_policy_url', 'maxLength'),
    ('adagents.json', '#/oneOf/1/properties/property_features/items/properties/url', 'maxLength'),
    ('brand.json', '#/definitions/asset/properties/url', 'maxLength'),
    ('brand.json', '#/definitions/asset_library/properties/url', 'maxLength'),
    (
        'brand.json',
        '#/definitions/brand/properties/collections/items/properties/seller_agent_url',
        'maxLength',
    ),
    ('brand.json', '#/definitions/brand/properties/privacy_policy_url', 'maxLength'),
    ('brand.json', '#/definitions/brand/properties/url', 'maxLength'),
    ('brand.json', '#/definitions/logo/properties/url', 'maxLength'),
    ('brand.json', '#/definitions/logo_usage_rule/properties/logo_url', 'maxLength'),
    (
        'brand.json',
        '#/definitions/product_catalog/properties/agentic_checkout/properties/endpoint',
        'maxLength',
    ),
    ('brand.json', '#/definitions/product_catalog/properties/feed_url', 'maxLength'),
    ('brand/acquire-rights-response.json', '#/oneOf/0/properties/usage_reporting_url', 'maxLength'),
    ('brand/creative-approval-request.json', '#/properties/creative_url', 'maxLength'),
    ('brand/creative-approval-response.json', '#/oneOf/0/properties/creative_url', 'maxLength'),
    ('brand/creative-approval-response.json', '#/oneOf/1/properties/creative_url', 'maxLength'),
    ('brand/creative-approval-response.json', '#/oneOf/2/properties/creative_url', 'maxLength'),
    ('brand/creative-approval-response.json', '#/oneOf/2/properties/status_url', 'maxLength'),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/assets/items/properties/url',
        'maxLength',
    ),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/collections/items/properties/seller_agent_url',
        'maxLength',
    ),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/logos/items/properties/url',
        'maxLength',
    ),
    (
        'brand/get-rights-response.json',
        '#/oneOf/0/properties/rights/items/properties/preview_assets/items/properties/url',
        'maxLength',
    ),
    (
        'brand/search-brands-response.json',
        '#/definitions/SearchBrandResult/properties/logos/items/properties/url',
        'maxLength',
    ),
    ('collection/collection-list.json', '#/properties/webhook_url', 'maxLength'),
    ('collection/update-collection-list-request.json', '#/properties/webhook_url', 'maxLength'),
    (
        'compliance/comply-test-controller-response.json',
        '#/oneOf/6/properties/recorded_calls/items/properties/payload',
        'maxLength',
    ),
    (
        'compliance/comply-test-controller-response.json',
        '#/oneOf/6/properties/recorded_calls/items/properties/url',
        'maxLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/1/properties/url',
        'maxLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/2/properties/thumbnail_url',
        'maxLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/2/properties/url',
        'maxLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/3/properties/url',
        'maxLength',
    ),
    ('content-standards/artifact.json', '#/properties/identifiers/properties/rss_url', 'maxLength'),
    ('content-standards/artifact.json', '#/properties/metadata/properties/canonical', 'maxLength'),
    ('content-standards/artifact.json', '#/properties/url', 'maxLength'),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/fail/items/oneOf/0/properties/value',
        'maxLength',
    ),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/pass/items/oneOf/0/properties/value',
        'maxLength',
    ),
    ('core/account-request-changed-webhook.json', '#/properties/agent_url', 'maxLength'),
    ('core/account.json', '#/properties/setup/properties/url', 'maxLength'),
    ('core/agent-notification-config-state.json', '#/properties/url', 'maxLength'),
    ('core/agent-notification-config.json', '#/properties/url', 'maxLength'),
    ('core/agent-onboarding-tier.json', '#/properties/url', 'maxLength'),
    ('core/agent-onboarding.json', '#/properties/url', 'maxLength'),
    ('core/agent-webhook-challenge.json', '#/properties/seller_agent_url', 'maxLength'),
    ('core/app-item.json', '#/properties/deep_link_url/oneOf/0', 'maxLength'),
    ('core/app-item.json', '#/properties/icon_url', 'maxLength'),
    ('core/app-item.json', '#/properties/preview_video_url', 'maxLength'),
    ('core/app-item.json', '#/properties/screenshots/items', 'maxLength'),
    ('core/app-item.json', '#/properties/store_url', 'maxLength'),
    ('core/assets/audio-asset.json', '#/properties/transcript_url', 'maxLength'),
    ('core/assets/audio-asset.json', '#/properties/url', 'maxLength'),
    ('core/assets/daast-asset.json', '#/properties/transcript_url', 'maxLength'),
    ('core/assets/image-asset.json', '#/properties/url', 'maxLength'),
    (
        'core/assets/published-post-asset.json',
        '#/properties/identity_ref/properties/profile_url',
        'maxLength',
    ),
    ('core/assets/published-post-asset.json', '#/properties/post_url', 'maxLength'),
    (
        'core/assets/published-post-asset.json',
        '#/properties/reference_authorization/properties/authorization_url',
        'maxLength',
    ),
    ('core/assets/vast-asset.json', '#/properties/audio_description_url', 'maxLength'),
    ('core/assets/vast-asset.json', '#/properties/captions_url', 'maxLength'),
    ('core/assets/video-asset.json', '#/properties/audio_description_url', 'maxLength'),
    ('core/assets/video-asset.json', '#/properties/captions_url', 'maxLength'),
    ('core/assets/video-asset.json', '#/properties/transcript_url', 'maxLength'),
    ('core/assets/video-asset.json', '#/properties/url', 'maxLength'),
    ('core/assets/webhook-asset.json', '#/properties/url', 'maxLength'),
    ('core/assets/zip-asset.json', '#/properties/backup_image_url', 'maxLength'),
    ('core/assets/zip-asset.json', '#/properties/url', 'maxLength'),
    ('core/attestation-capabilities.json', '#/properties/accepted_claim_types/items', 'maxLength'),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/claim_types/items',
        'maxLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/credential_origins/items',
        'maxLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/proof_formats/items',
        'maxLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_proof_formats/items',
        'maxLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_verifiers/items/properties/claim_types/items',
        'maxLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_verifiers/items/properties/proof_formats/items',
        'maxLength',
    ),
    (
        'core/attestation-evaluation.json',
        '#/properties/action_binding/properties/action_type',
        'maxLength',
    ),
    ('core/attestation-evaluation.json', '#/properties/proof_format', 'maxLength'),
    ('core/attestation-issuer.json', '#/oneOf/2/properties/origin', 'maxLength'),
    ('core/attestation-reference.json', '#/properties/claim_type', 'maxLength'),
    (
        'core/attestation-reference.json',
        '#/properties/embedded_credential/properties/format',
        'maxLength',
    ),
    ('core/attestation-subject.json', '#/oneOf/2/properties/namespace', 'maxLength'),
    ('core/attestation-subject.json', '#/oneOf/2/properties/resource_type', 'maxLength'),
    (
        'core/audience-activation-method.json',
        '#/oneOf/1/properties/buyer_agent/properties/agent_url',
        'maxLength',
    ),
    ('core/audience-characteristic.json', '#/properties/dimension/anyOf/1', 'maxLength'),
    (
        'core/audience-evidence-requirements.json',
        '#/properties/accepted_attestation_claim_types/items',
        'maxLength',
    ),
    ('core/authorized-agent-base.json', '#/properties/url', 'maxLength'),
    ('core/buyer-onboarding-posture.json', '#/properties/url', 'maxLength'),
    ('core/capabilities-changed-webhook.json', '#/properties/agent_url', 'maxLength'),
    ('core/catalog.json', '#/properties/url', 'maxLength'),
    ('core/collection-list-ref.json', '#/properties/agent_url', 'maxLength'),
    ('core/creative-item.json', '#/oneOf/0/properties/content_uri', 'maxLength'),
    ('core/deployment.json', '#/oneOf/1/properties/agent_url', 'maxLength'),
    ('core/destination-item.json', '#/properties/image_url', 'maxLength'),
    ('core/destination-item.json', '#/properties/url', 'maxLength'),
    ('core/destination.json', '#/oneOf/1/properties/agent_url', 'maxLength'),
    ('core/downstream-connection-requirement.json', '#/properties/authorization_url', 'maxLength'),
    (
        'core/downstream-connection-requirement.json',
        '#/properties/resource_ref/properties/post_url',
        'maxLength',
    ),
    (
        'core/downstream-connection-requirement.json',
        '#/properties/resource_ref/properties/profile_url',
        'maxLength',
    ),
    ('core/education-item.json', '#/properties/image_url', 'maxLength'),
    ('core/education-item.json', '#/properties/url', 'maxLength'),
    ('core/event.json', '#/properties/event_source_url', 'maxLength'),
    ('core/flight-item.json', '#/properties/image_url', 'maxLength'),
    ('core/flight-item.json', '#/properties/url', 'maxLength'),
    ('core/format-id.json', '#/properties/agent_url', 'maxLength'),
    ('core/format.json', '#/properties/example_url', 'maxLength'),
    ('core/generation-credential.json', '#/properties/endpoint', 'maxLength'),
    ('core/hotel-item.json', '#/properties/image_url', 'maxLength'),
    ('core/hotel-item.json', '#/properties/url', 'maxLength'),
    ('core/https-url.json', '#', 'maxLength'),
    ('core/insertion-order.json', '#/properties/signing_url', 'maxLength'),
    ('core/insertion-order.json', '#/properties/terms_url', 'maxLength'),
    ('core/inventory-list-application.json', '#/oneOf/0/properties/agent_url', 'maxLength'),
    ('core/inventory-list-application.json', '#/oneOf/1/properties/agent_url', 'maxLength'),
    ('core/job-item.json', '#/properties/apply_url', 'maxLength'),
    ('core/macro-bearing-url.json', '#/anyOf/1', 'maxLength'),
    ('core/macro-declaration.json', '#/properties/dialect_namespace', 'maxLength'),
    ('core/macro-resolution-capability.json', '#/properties/dialect_namespace', 'maxLength'),
    ('core/macro-resolution-result.json', '#/properties/dialect_namespace', 'maxLength'),
    ('core/macro-translation-target.json', '#/properties/dialect_namespace', 'maxLength'),
    ('core/notification-config.json', '#/properties/url', 'maxLength'),
    ('core/offering.json', '#/properties/checkout_url', 'maxLength'),
    ('core/offering.json', '#/properties/landing_url', 'maxLength'),
    ('core/overlay.json', '#/properties/visual/properties/dark', 'maxLength'),
    ('core/overlay.json', '#/properties/visual/properties/light', 'maxLength'),
    ('core/overlay.json', '#/properties/visual/properties/url', 'maxLength'),
    ('core/performance-feedback-assertion.json', '#/properties/evidence_ref', 'maxLength'),
    ('core/placement-evidence.json', '#/properties/url', 'maxLength'),
    ('core/principal-changed-webhook.json', '#/properties/agent_url', 'maxLength'),
    ('core/principal-relationship.json', '#/properties/setup/properties/url', 'maxLength'),
    (
        'core/product-audience-evidence-requirements.json',
        '#/properties/accepted_attestation_claim_types/items',
        'maxLength',
    ),
    (
        'core/product-audience-evidence-requirements.json',
        '#/properties/accepted_attestation_issuers/items/oneOf/2/properties/origin',
        'maxLength',
    ),
    ('core/product-filters.json', '#/properties/required_axe_integrations/items', 'maxLength'),
    (
        'core/product-filters.json',
        '#/properties/trusted_match/properties/providers/items/properties/agent_url',
        'maxLength',
    ),
    (
        'core/product.json',
        '#/properties/trusted_match/properties/providers/items/properties/agent_url',
        'maxLength',
    ),
    ('core/property-list-ref.json', '#/properties/agent_url', 'maxLength'),
    ('core/provenance.json', '#/properties/c2pa/properties/manifest_url', 'maxLength'),
    ('core/provenance.json', '#/properties/declared_by/properties/agent_url', 'maxLength'),
    ('core/provenance.json', '#/properties/verification/items/properties/details_url', 'maxLength'),
    ('core/push-notification-config.json', '#/properties/url', 'maxLength'),
    ('core/real-estate-item.json', '#/properties/image_url', 'maxLength'),
    ('core/real-estate-item.json', '#/properties/url', 'maxLength'),
    ('core/reference-asset.json', '#/properties/url', 'maxLength'),
    (
        'core/reference-renderer.json',
        '#/properties/provenance/properties/source_repository',
        'maxLength',
    ),
    ('core/registry-event.json', '#/$defs/agentProfilePayload/properties/agent_url', 'maxLength'),
    ('core/registry-event.json', '#/$defs/authorizationPayload/properties/agent_url', 'maxLength'),
    ('core/registry-event.json', '#/$defs/compliancePayload/properties/agent_url', 'maxLength'),
    (
        'core/registry-event.json',
        '#/$defs/publisherAdagentsPayload/properties/agents_added/items',
        'maxLength',
    ),
    (
        'core/registry-event.json',
        '#/$defs/publisherAdagentsPayload/properties/agents_removed/items',
        'maxLength',
    ),
    ('core/registry-event.json', '#/oneOf/10/properties/payload/properties/agent_url', 'maxLength'),
    ('core/registry-event.json', '#/oneOf/13/properties/payload/properties/agent_url', 'maxLength'),
    ('core/registry-event.json', '#/oneOf/14/properties/payload/properties/agent_url', 'maxLength'),
    ('core/reporting-webhook.json', '#/properties/url', 'maxLength'),
    (
        'core/response-payload-jws-envelope.json',
        '#/definitions/response_payload/properties/agent_url',
        'maxLength',
    ),
    ('core/rights-constraint.json', '#/properties/rights_agent/properties/url', 'maxLength'),
    ('core/rights-constraint.json', '#/properties/verification_url', 'maxLength'),
    ('core/seller-agent-ref.json', '#/properties/agent_url', 'maxLength'),
    ('core/signal-definition-enrichment.json', '#/properties/criteria_url', 'maxLength'),
    ('core/signal-definition.json', '#/properties/criteria_url', 'maxLength'),
    ('core/signal-definition.json', '#/properties/taxonomy/properties/ref', 'maxLength'),
    ('core/signal-id.json', '#/oneOf/1/properties/agent_url', 'maxLength'),
    ('core/signal-listing.json', '#/properties/methodology_url', 'maxLength'),
    (
        'core/signal-modeling-disclosure.json',
        '#/properties/jurisdictions/items/properties/disclosure_url',
        'maxLength',
    ),
    ('core/signal-ref.json', '#/oneOf/2/properties/signal_source_url', 'maxLength'),
    ('core/store-item.json', '#/properties/url', 'maxLength'),
    ('core/talent.json', '#/properties/brand_url', 'maxLength'),
    (
        'core/transformer.json',
        '#/properties/voice_synthesis_ref/items/properties/brand_agent/properties/url',
        'maxLength',
    ),
    ('core/vehicle-item.json', '#/properties/image_url', 'maxLength'),
    ('core/vehicle-item.json', '#/properties/url', 'maxLength'),
    ('core/verification-token-claims.json', '#/properties/agent_url', 'maxLength'),
    ('core/verification-token-claims.json', '#/properties/sub', 'maxLength'),
    ('core/webhook-activity-record.json', '#/properties/url', 'maxLength'),
    ('core/webhook-challenge.json', '#/properties/seller_agent_url', 'maxLength'),
    ('creative/audit-observation.json', '#/properties/details/properties/agent_url', 'maxLength'),
    (
        'creative/audit-observation.json',
        '#/properties/details/properties/substituted_for',
        'maxLength',
    ),
    (
        'creative/get-creative-features-terminal-success.json',
        '#/properties/detail_url',
        'maxLength',
    ),
    (
        'creative/list-creative-formats-response.json',
        '#/properties/creative_agents/items/properties/agent_url',
        'maxLength',
    ),
    (
        'creative/preview-creative-response.json',
        '#/oneOf/0/properties/interactive_url',
        'maxLength',
    ),
    (
        'creative/preview-creative-response.json',
        '#/oneOf/1/properties/results/items/properties/response/properties/interactive_url',
        'maxLength',
    ),
    ('creative/preview-render.json', '#/oneOf/0/properties/preview_url', 'maxLength'),
    ('creative/preview-render.json', '#/oneOf/2/properties/preview_url', 'maxLength'),
    (
        'creative/sync-creatives-response.json',
        '#/oneOf/0/properties/creatives/items/properties/preview_url',
        'maxLength',
    ),
    (
        'creative/validate-input-request.json',
        '#/properties/targets/items/oneOf/2/properties/id',
        'maxLength',
    ),
    ('error-details/account-setup-required.json', '#/properties/setup_url', 'maxLength'),
    ('error-details/authorization-required.json', '#/properties/authorization_url', 'maxLength'),
    ('error-details/creative-rejected.json', '#/properties/policy_url', 'maxLength'),
    ('error-details/policy-violation.json', '#/properties/policy_url', 'maxLength'),
    ('error-details/stale-response.json', '#/properties/upstream/properties/url', 'maxLength'),
    (
        'error-details/vendor-error-codes.json',
        '#/properties/vendors/additionalProperties/properties/url',
        'maxLength',
    ),
    ('extensions/extension-meta.json', '#/properties/docs_url', 'maxLength'),
    ('governance/check-governance-request.json', '#/properties/caller', 'maxLength'),
    ('governance/check-governance-request.json', '#/properties/target_agent', 'maxLength'),
    (
        'governance/get-plan-audit-logs-response.json',
        '#/properties/plans/items/properties/entries/items/properties/caller',
        'maxLength',
    ),
    (
        'governance/get-plan-audit-logs-response.json',
        '#/properties/plans/items/properties/entries/items/properties/reviewed_by',
        'maxLength',
    ),
    ('governance/policy-entry.json', '#/properties/source_url', 'maxLength'),
    (
        'governance/sync-plans-request.json',
        '#/properties/plans/items/properties/approved_sellers/items',
        'maxLength',
    ),
    (
        'governance/sync-plans-request.json',
        '#/properties/plans/items/properties/delegations/items/properties/agent_url',
        'maxLength',
    ),
    (
        'media-buy/build-creative-response.json',
        '#/oneOf/0/properties/preview/properties/interactive_url',
        'maxLength',
    ),
    (
        'media-buy/build-creative-response.json',
        '#/oneOf/1/properties/preview/properties/interactive_url',
        'maxLength',
    ),
    (
        'media-buy/create-media-buy-request.json',
        '#/properties/artifact_webhook/properties/url',
        'maxLength',
    ),
    ('property/authorization-result.json', '#/properties/sales_agent_url', 'maxLength'),
    ('property/delivery-record.json', '#/properties/sales_agent_url', 'maxLength'),
    ('property/property-feature-definition.json', '#/properties/methodology_url', 'maxLength'),
    ('property/property-list.json', '#/properties/webhook_url', 'maxLength'),
    ('property/update-property-list-request.json', '#/properties/webhook_url', 'maxLength'),
    (
        'property/validate-property-delivery-response.json',
        '#/properties/aggregate/properties/methodology_url',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/account/properties/authorization_endpoint',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/creative_features/items/properties/methodology_url',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/property_features/items/properties/methodology_url',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/runtime_attestations/properties/signal_activation/properties/claim_types/items',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/governance_signing',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/request_signing',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/tmp_signing',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/webhook_signing',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/accreditations/items/properties/evidence_url',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/methodology_url',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/standard_reference',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/execution/properties/axe_integrations/items',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/sponsored_intelligence/properties/brand_url',
        'maxLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/sponsored_intelligence/properties/endpoint/properties/transports/items/properties/url',
        'maxLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/matching_products/items/properties/image_url',
        'maxLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/matching_products/items/properties/url',
        'maxLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/offering/properties/image_url',
        'maxLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/offering/properties/landing_url',
        'maxLength',
    ),
    (
        'sponsored-intelligence/si-identity.json',
        '#/properties/privacy_policy_acknowledged/properties/brand_policy_url',
        'maxLength',
    ),
    (
        'sponsored-intelligence/si-terminate-session-response.json',
        '#/properties/acp_handoff/properties/checkout_url',
        'maxLength',
    ),
    ('trusted-match/context-match-request.json', '#/properties/$schema', 'maxLength'),
    ('trusted-match/context-match-request.json', '#/properties/seller_agent_url', 'maxLength'),
    ('trusted-match/identity-match-request.json', '#/properties/$schema', 'maxLength'),
    ('trusted-match/identity-match-request.json', '#/properties/seller_agent_url', 'maxLength'),
    ('trusted-match/provider-registration.json', '#/properties/endpoint', 'maxLength'),
    # maxProperties: 3 sites in 3 documents
    ('core/account-change-recorded-webhook.json', '#/properties/ext', 'maxProperties'),
    ('core/account-change.json', '#/properties/ext', 'maxProperties'),
    ('core/proposal-created-webhook.json', '#/properties/ext', 'maxProperties'),
    # minLength: 231 sites in 135 documents
    ('aao/agent-publishers.json', '#/properties/agent_url', 'minLength'),
    (
        'account/sync-accounts-response.json',
        '#/oneOf/0/properties/accounts/items/properties/setup/properties/url',
        'minLength',
    ),
    ('adagents.json', '#/oneOf/1/properties/contact/properties/privacy_policy_url', 'minLength'),
    ('adagents.json', '#/oneOf/1/properties/property_features/items/properties/url', 'minLength'),
    ('brand.json', '#/definitions/asset/properties/url', 'minLength'),
    ('brand.json', '#/definitions/asset_library/properties/url', 'minLength'),
    (
        'brand.json',
        '#/definitions/brand/properties/collections/items/properties/seller_agent_url',
        'minLength',
    ),
    ('brand.json', '#/definitions/brand/properties/privacy_policy_url', 'minLength'),
    ('brand.json', '#/definitions/brand/properties/url', 'minLength'),
    ('brand.json', '#/definitions/logo/properties/url', 'minLength'),
    ('brand.json', '#/definitions/logo_usage_rule/properties/logo_url', 'minLength'),
    (
        'brand.json',
        '#/definitions/product_catalog/properties/agentic_checkout/properties/endpoint',
        'minLength',
    ),
    ('brand.json', '#/definitions/product_catalog/properties/feed_url', 'minLength'),
    ('brand/acquire-rights-response.json', '#/oneOf/0/properties/usage_reporting_url', 'minLength'),
    ('brand/creative-approval-request.json', '#/properties/creative_url', 'minLength'),
    ('brand/creative-approval-response.json', '#/oneOf/0/properties/creative_url', 'minLength'),
    ('brand/creative-approval-response.json', '#/oneOf/1/properties/creative_url', 'minLength'),
    ('brand/creative-approval-response.json', '#/oneOf/2/properties/creative_url', 'minLength'),
    ('brand/creative-approval-response.json', '#/oneOf/2/properties/status_url', 'minLength'),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/assets/items/properties/url',
        'minLength',
    ),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/collections/items/properties/seller_agent_url',
        'minLength',
    ),
    (
        'brand/get-brand-identity-response.json',
        '#/oneOf/0/properties/logos/items/properties/url',
        'minLength',
    ),
    (
        'brand/get-rights-response.json',
        '#/oneOf/0/properties/rights/items/properties/preview_assets/items/properties/url',
        'minLength',
    ),
    (
        'brand/search-brands-response.json',
        '#/definitions/SearchBrandResult/properties/logos/items/properties/url',
        'minLength',
    ),
    ('collection/collection-list.json', '#/properties/webhook_url', 'minLength'),
    ('collection/update-collection-list-request.json', '#/properties/webhook_url', 'minLength'),
    (
        'compliance/comply-test-controller-response.json',
        '#/oneOf/6/properties/recorded_calls/items/properties/url',
        'minLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/1/properties/url',
        'minLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/2/properties/thumbnail_url',
        'minLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/2/properties/url',
        'minLength',
    ),
    (
        'content-standards/artifact.json',
        '#/properties/assets/items/oneOf/3/properties/url',
        'minLength',
    ),
    ('content-standards/artifact.json', '#/properties/identifiers/properties/rss_url', 'minLength'),
    ('content-standards/artifact.json', '#/properties/metadata/properties/canonical', 'minLength'),
    ('content-standards/artifact.json', '#/properties/url', 'minLength'),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/fail/items/oneOf/0/properties/value',
        'minLength',
    ),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/pass/items/oneOf/0/properties/value',
        'minLength',
    ),
    ('core/account-request-changed-webhook.json', '#/properties/agent_url', 'minLength'),
    ('core/account.json', '#/properties/setup/properties/url', 'minLength'),
    ('core/agent-notification-config-state.json', '#/properties/url', 'minLength'),
    ('core/agent-notification-config.json', '#/properties/url', 'minLength'),
    ('core/agent-onboarding-tier.json', '#/properties/url', 'minLength'),
    ('core/agent-onboarding.json', '#/properties/url', 'minLength'),
    ('core/agent-webhook-challenge.json', '#/properties/seller_agent_url', 'minLength'),
    ('core/app-item.json', '#/properties/deep_link_url/oneOf/0', 'minLength'),
    ('core/app-item.json', '#/properties/deep_link_url/oneOf/1', 'minLength'),
    ('core/app-item.json', '#/properties/icon_url', 'minLength'),
    ('core/app-item.json', '#/properties/preview_video_url', 'minLength'),
    ('core/app-item.json', '#/properties/screenshots/items', 'minLength'),
    ('core/app-item.json', '#/properties/store_url', 'minLength'),
    ('core/assets/audio-asset.json', '#/properties/transcript_url', 'minLength'),
    ('core/assets/audio-asset.json', '#/properties/url', 'minLength'),
    ('core/assets/daast-asset.json', '#/properties/transcript_url', 'minLength'),
    ('core/assets/image-asset.json', '#/properties/url', 'minLength'),
    (
        'core/assets/published-post-asset.json',
        '#/properties/identity_ref/properties/profile_url',
        'minLength',
    ),
    ('core/assets/published-post-asset.json', '#/properties/post_url', 'minLength'),
    (
        'core/assets/published-post-asset.json',
        '#/properties/reference_authorization/properties/authorization_url',
        'minLength',
    ),
    ('core/assets/vast-asset.json', '#/properties/audio_description_url', 'minLength'),
    ('core/assets/vast-asset.json', '#/properties/captions_url', 'minLength'),
    ('core/assets/video-asset.json', '#/properties/audio_description_url', 'minLength'),
    ('core/assets/video-asset.json', '#/properties/captions_url', 'minLength'),
    ('core/assets/video-asset.json', '#/properties/transcript_url', 'minLength'),
    ('core/assets/video-asset.json', '#/properties/url', 'minLength'),
    ('core/assets/webhook-asset.json', '#/properties/url', 'minLength'),
    ('core/assets/zip-asset.json', '#/properties/backup_image_url', 'minLength'),
    ('core/assets/zip-asset.json', '#/properties/url', 'minLength'),
    ('core/attestation-capabilities.json', '#/properties/accepted_claim_types/items', 'minLength'),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/claim_types/items',
        'minLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/credential_origins/items',
        'minLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/proof_formats/items',
        'minLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_proof_formats/items',
        'minLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_verifiers/items/properties/claim_types/items',
        'minLength',
    ),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_verifiers/items/properties/proof_formats/items',
        'minLength',
    ),
    (
        'core/attestation-evaluation.json',
        '#/properties/action_binding/properties/action_type',
        'minLength',
    ),
    ('core/attestation-evaluation.json', '#/properties/proof_format', 'minLength'),
    ('core/attestation-issuer.json', '#/oneOf/2/properties/origin', 'minLength'),
    ('core/attestation-reference.json', '#/properties/claim_type', 'minLength'),
    (
        'core/attestation-reference.json',
        '#/properties/embedded_credential/properties/format',
        'minLength',
    ),
    ('core/attestation-subject.json', '#/oneOf/2/properties/namespace', 'minLength'),
    ('core/attestation-subject.json', '#/oneOf/2/properties/resource_type', 'minLength'),
    (
        'core/audience-activation-method.json',
        '#/oneOf/1/properties/buyer_agent/properties/agent_url',
        'minLength',
    ),
    ('core/audience-characteristic.json', '#/properties/dimension/anyOf/1', 'minLength'),
    (
        'core/audience-evidence-requirements.json',
        '#/properties/accepted_attestation_claim_types/items',
        'minLength',
    ),
    ('core/authorized-agent-base.json', '#/properties/url', 'minLength'),
    ('core/buyer-onboarding-posture.json', '#/properties/url', 'minLength'),
    ('core/capabilities-changed-webhook.json', '#/properties/agent_url', 'minLength'),
    ('core/catalog.json', '#/properties/url', 'minLength'),
    ('core/collection-list-ref.json', '#/properties/agent_url', 'minLength'),
    ('core/creative-item.json', '#/oneOf/0/properties/content_uri', 'minLength'),
    ('core/deployment.json', '#/oneOf/1/properties/agent_url', 'minLength'),
    ('core/destination-item.json', '#/properties/image_url', 'minLength'),
    ('core/destination-item.json', '#/properties/url', 'minLength'),
    ('core/destination.json', '#/oneOf/1/properties/agent_url', 'minLength'),
    ('core/downstream-connection-requirement.json', '#/properties/authorization_url', 'minLength'),
    (
        'core/downstream-connection-requirement.json',
        '#/properties/resource_ref/properties/post_url',
        'minLength',
    ),
    (
        'core/downstream-connection-requirement.json',
        '#/properties/resource_ref/properties/profile_url',
        'minLength',
    ),
    ('core/education-item.json', '#/properties/image_url', 'minLength'),
    ('core/education-item.json', '#/properties/url', 'minLength'),
    ('core/event.json', '#/properties/event_source_url', 'minLength'),
    ('core/flight-item.json', '#/properties/image_url', 'minLength'),
    ('core/flight-item.json', '#/properties/url', 'minLength'),
    ('core/format-id.json', '#/properties/agent_url', 'minLength'),
    ('core/format.json', '#/properties/example_url', 'minLength'),
    ('core/generation-credential.json', '#/properties/endpoint', 'minLength'),
    ('core/hotel-item.json', '#/properties/image_url', 'minLength'),
    ('core/hotel-item.json', '#/properties/url', 'minLength'),
    ('core/https-url.json', '#', 'minLength'),
    ('core/insertion-order.json', '#/properties/signing_url', 'minLength'),
    ('core/insertion-order.json', '#/properties/terms_url', 'minLength'),
    ('core/inventory-list-application.json', '#/oneOf/0/properties/agent_url', 'minLength'),
    ('core/inventory-list-application.json', '#/oneOf/1/properties/agent_url', 'minLength'),
    ('core/job-item.json', '#/properties/apply_url', 'minLength'),
    ('core/macro-bearing-url.json', '#/anyOf/1', 'minLength'),
    ('core/macro-declaration.json', '#/properties/dialect_namespace', 'minLength'),
    ('core/macro-resolution-capability.json', '#/properties/dialect_namespace', 'minLength'),
    ('core/macro-resolution-result.json', '#/properties/dialect_namespace', 'minLength'),
    ('core/macro-translation-target.json', '#/properties/dialect_namespace', 'minLength'),
    ('core/notification-config.json', '#/properties/url', 'minLength'),
    ('core/offering.json', '#/properties/checkout_url', 'minLength'),
    ('core/offering.json', '#/properties/landing_url', 'minLength'),
    ('core/overlay.json', '#/properties/visual/properties/dark', 'minLength'),
    ('core/overlay.json', '#/properties/visual/properties/light', 'minLength'),
    ('core/overlay.json', '#/properties/visual/properties/url', 'minLength'),
    ('core/performance-feedback-assertion.json', '#/properties/evidence_ref', 'minLength'),
    ('core/placement-evidence.json', '#/properties/url', 'minLength'),
    ('core/principal-changed-webhook.json', '#/properties/agent_url', 'minLength'),
    ('core/principal-relationship.json', '#/properties/setup/properties/url', 'minLength'),
    (
        'core/product-audience-evidence-requirements.json',
        '#/properties/accepted_attestation_claim_types/items',
        'minLength',
    ),
    (
        'core/product-audience-evidence-requirements.json',
        '#/properties/accepted_attestation_issuers/items/oneOf/2/properties/origin',
        'minLength',
    ),
    ('core/product-filters.json', '#/properties/required_axe_integrations/items', 'minLength'),
    (
        'core/product-filters.json',
        '#/properties/trusted_match/properties/providers/items/properties/agent_url',
        'minLength',
    ),
    (
        'core/product.json',
        '#/properties/trusted_match/properties/providers/items/properties/agent_url',
        'minLength',
    ),
    ('core/property-list-ref.json', '#/properties/agent_url', 'minLength'),
    ('core/provenance.json', '#/properties/c2pa/properties/manifest_url', 'minLength'),
    ('core/provenance.json', '#/properties/declared_by/properties/agent_url', 'minLength'),
    ('core/provenance.json', '#/properties/verification/items/properties/details_url', 'minLength'),
    ('core/push-notification-config.json', '#/properties/url', 'minLength'),
    ('core/real-estate-item.json', '#/properties/image_url', 'minLength'),
    ('core/real-estate-item.json', '#/properties/url', 'minLength'),
    ('core/reference-asset.json', '#/properties/url', 'minLength'),
    (
        'core/reference-renderer.json',
        '#/properties/provenance/properties/source_repository',
        'minLength',
    ),
    ('core/registry-event.json', '#/$defs/agentProfilePayload/properties/agent_url', 'minLength'),
    ('core/registry-event.json', '#/$defs/authorizationPayload/properties/agent_url', 'minLength'),
    ('core/registry-event.json', '#/$defs/compliancePayload/properties/agent_url', 'minLength'),
    (
        'core/registry-event.json',
        '#/$defs/publisherAdagentsPayload/properties/agents_added/items',
        'minLength',
    ),
    (
        'core/registry-event.json',
        '#/$defs/publisherAdagentsPayload/properties/agents_removed/items',
        'minLength',
    ),
    ('core/registry-event.json', '#/oneOf/10/properties/payload/properties/agent_url', 'minLength'),
    ('core/registry-event.json', '#/oneOf/13/properties/payload/properties/agent_url', 'minLength'),
    ('core/registry-event.json', '#/oneOf/14/properties/payload/properties/agent_url', 'minLength'),
    (
        'core/reporting-delivery-capabilities.json',
        '#/properties/operations_contact/properties/url',
        'minLength',
    ),
    ('core/reporting-webhook.json', '#/properties/url', 'minLength'),
    (
        'core/response-payload-jws-envelope.json',
        '#/definitions/response_payload/properties/agent_url',
        'minLength',
    ),
    ('core/rights-constraint.json', '#/properties/rights_agent/properties/url', 'minLength'),
    ('core/rights-constraint.json', '#/properties/verification_url', 'minLength'),
    ('core/seller-agent-ref.json', '#/properties/agent_url', 'minLength'),
    ('core/signal-definition-enrichment.json', '#/properties/criteria_url', 'minLength'),
    ('core/signal-definition.json', '#/properties/criteria_url', 'minLength'),
    ('core/signal-definition.json', '#/properties/taxonomy/properties/ref', 'minLength'),
    ('core/signal-id.json', '#/oneOf/1/properties/agent_url', 'minLength'),
    ('core/signal-listing.json', '#/properties/methodology_url', 'minLength'),
    (
        'core/signal-modeling-disclosure.json',
        '#/properties/jurisdictions/items/properties/disclosure_url',
        'minLength',
    ),
    ('core/signal-ref.json', '#/oneOf/2/properties/signal_source_url', 'minLength'),
    ('core/store-item.json', '#/properties/url', 'minLength'),
    ('core/talent.json', '#/properties/brand_url', 'minLength'),
    (
        'core/transformer.json',
        '#/properties/voice_synthesis_ref/items/properties/brand_agent/properties/url',
        'minLength',
    ),
    ('core/vehicle-item.json', '#/properties/image_url', 'minLength'),
    ('core/vehicle-item.json', '#/properties/url', 'minLength'),
    ('core/verification-token-claims.json', '#/properties/agent_url', 'minLength'),
    ('core/verification-token-claims.json', '#/properties/sub', 'minLength'),
    ('core/webhook-activity-record.json', '#/properties/url', 'minLength'),
    ('core/webhook-challenge.json', '#/properties/seller_agent_url', 'minLength'),
    ('creative/audit-observation.json', '#/properties/details/properties/agent_url', 'minLength'),
    (
        'creative/audit-observation.json',
        '#/properties/details/properties/substituted_for',
        'minLength',
    ),
    (
        'creative/get-creative-features-terminal-success.json',
        '#/properties/detail_url',
        'minLength',
    ),
    (
        'creative/list-creative-formats-response.json',
        '#/properties/creative_agents/items/properties/agent_url',
        'minLength',
    ),
    (
        'creative/preview-creative-response.json',
        '#/oneOf/0/properties/interactive_url',
        'minLength',
    ),
    (
        'creative/preview-creative-response.json',
        '#/oneOf/1/properties/results/items/properties/response/properties/interactive_url',
        'minLength',
    ),
    ('creative/preview-render.json', '#/oneOf/0/properties/preview_url', 'minLength'),
    ('creative/preview-render.json', '#/oneOf/2/properties/preview_url', 'minLength'),
    (
        'creative/sync-creatives-response.json',
        '#/oneOf/0/properties/creatives/items/properties/preview_url',
        'minLength',
    ),
    (
        'creative/validate-input-request.json',
        '#/properties/targets/items/oneOf/2/properties/id',
        'minLength',
    ),
    ('error-details/account-setup-required.json', '#/properties/setup_url', 'minLength'),
    ('error-details/authorization-required.json', '#/properties/authorization_url', 'minLength'),
    ('error-details/creative-rejected.json', '#/properties/policy_url', 'minLength'),
    (
        'error-details/governance-agent-not-accepted.json',
        '#/oneOf/0/properties/attempted_agent_origin',
        'minLength',
    ),
    ('error-details/policy-violation.json', '#/properties/policy_url', 'minLength'),
    ('error-details/stale-response.json', '#/properties/upstream/properties/url', 'minLength'),
    (
        'error-details/vendor-error-codes.json',
        '#/properties/vendors/additionalProperties/properties/url',
        'minLength',
    ),
    ('extensions/extension-meta.json', '#/properties/docs_url', 'minLength'),
    (
        'governance/accepted-governance-agents.json',
        '#/properties/any_of/items/oneOf/0/properties/agent_url',
        'minLength',
    ),
    (
        'governance/accepted-governance-agents.json',
        '#/properties/any_of/items/oneOf/1/properties/registry',
        'minLength',
    ),
    ('governance/check-governance-request.json', '#/properties/caller', 'minLength'),
    ('governance/check-governance-request.json', '#/properties/target_agent', 'minLength'),
    (
        'governance/get-plan-audit-logs-response.json',
        '#/properties/plans/items/properties/entries/items/properties/caller',
        'minLength',
    ),
    (
        'governance/get-plan-audit-logs-response.json',
        '#/properties/plans/items/properties/entries/items/properties/reviewed_by',
        'minLength',
    ),
    ('governance/policy-entry.json', '#/properties/source_url', 'minLength'),
    (
        'governance/sync-plans-request.json',
        '#/properties/plans/items/properties/approved_sellers/items',
        'minLength',
    ),
    (
        'governance/sync-plans-request.json',
        '#/properties/plans/items/properties/delegations/items/properties/agent_url',
        'minLength',
    ),
    (
        'media-buy/build-creative-response.json',
        '#/oneOf/0/properties/preview/properties/interactive_url',
        'minLength',
    ),
    (
        'media-buy/build-creative-response.json',
        '#/oneOf/1/properties/preview/properties/interactive_url',
        'minLength',
    ),
    (
        'media-buy/create-media-buy-request.json',
        '#/properties/artifact_webhook/properties/url',
        'minLength',
    ),
    ('property/authorization-result.json', '#/properties/sales_agent_url', 'minLength'),
    ('property/delivery-record.json', '#/properties/sales_agent_url', 'minLength'),
    ('property/property-feature-definition.json', '#/properties/methodology_url', 'minLength'),
    ('property/property-list.json', '#/properties/webhook_url', 'minLength'),
    ('property/update-property-list-request.json', '#/properties/webhook_url', 'minLength'),
    (
        'property/validate-property-delivery-response.json',
        '#/properties/aggregate/properties/methodology_url',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/account/properties/authorization_endpoint',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/creative_features/items/properties/methodology_url',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/property_features/items/properties/methodology_url',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/governance/properties/runtime_attestations/properties/signal_activation/properties/claim_types/items',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/governance_signing',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/request_signing',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/tmp_signing',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/identity/properties/key_origins/properties/webhook_signing',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/accreditations/items/properties/evidence_url',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/methodology_url',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/measurement/properties/metrics/items/properties/standard_reference',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/media_buy/properties/execution/properties/axe_integrations/items',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/sponsored_intelligence/properties/brand_url',
        'minLength',
    ),
    (
        'protocol/get-adcp-capabilities-response.json',
        '#/properties/sponsored_intelligence/properties/endpoint/properties/transports/items/properties/url',
        'minLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/matching_products/items/properties/image_url',
        'minLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/matching_products/items/properties/url',
        'minLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/offering/properties/image_url',
        'minLength',
    ),
    (
        'sponsored-intelligence/si-get-offering-response.json',
        '#/properties/offering/properties/landing_url',
        'minLength',
    ),
    (
        'sponsored-intelligence/si-identity.json',
        '#/properties/privacy_policy_acknowledged/properties/brand_policy_url',
        'minLength',
    ),
    (
        'sponsored-intelligence/si-terminate-session-response.json',
        '#/properties/acp_handoff/properties/checkout_url',
        'minLength',
    ),
    ('trusted-match/context-match-request.json', '#/properties/$schema', 'minLength'),
    ('trusted-match/context-match-request.json', '#/properties/seller_agent_url', 'minLength'),
    ('trusted-match/identity-match-request.json', '#/properties/$schema', 'minLength'),
    ('trusted-match/identity-match-request.json', '#/properties/seller_agent_url', 'minLength'),
    ('trusted-match/provider-registration.json', '#/properties/endpoint', 'minLength'),
    # oneOf: 19 sites in 18 documents
    ('adagents.json', '#/oneOf', 'oneOf'),
    ('brand.json', '#/oneOf', 'oneOf'),
    ('content-standards/calibrate-content-response.json', '#/oneOf', 'oneOf'),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/fail/items/oneOf',
        'oneOf',
    ),
    (
        'content-standards/create-content-standards-request.json',
        '#/properties/calibration_exemplars/properties/pass/items/oneOf',
        'oneOf',
    ),
    ('content-standards/create-content-standards-response.json', '#/oneOf', 'oneOf'),
    ('content-standards/get-content-standards-response.json', '#/oneOf', 'oneOf'),
    ('content-standards/get-media-buy-artifacts-response.json', '#/oneOf', 'oneOf'),
    ('content-standards/list-content-standards-response.json', '#/oneOf', 'oneOf'),
    ('content-standards/validate-content-delivery-response.json', '#/oneOf', 'oneOf'),
    ('core/evaluator-spec.json', '#/oneOf', 'oneOf'),
    ('creative/sync-creatives-response.json', '#/oneOf', 'oneOf'),
    ('media-buy/build-creative-response.json', '#/oneOf', 'oneOf'),
    ('media-buy/create-media-buy-response.json', '#/oneOf', 'oneOf'),
    ('media-buy/get-products-response.json', '#/oneOf', 'oneOf'),
    ('media-buy/sync-audiences-response.json', '#/oneOf', 'oneOf'),
    ('media-buy/sync-catalogs-response.json', '#/oneOf', 'oneOf'),
    ('media-buy/update-media-buy-response.json', '#/oneOf', 'oneOf'),
    (
        'registries/v1-canonical-mapping.json',
        '#/properties/mappings/items/properties/v1_pattern/oneOf',
        'oneOf',
    ),
    # pattern: 9 sites in 8 documents
    ('core/app-item.json', '#/properties/deep_link_url/oneOf/1', 'pattern'),
    (
        'core/attestation-capabilities.json',
        '#/properties/accepted_issuers/items/properties/credential_origins/items',
        'pattern',
    ),
    ('core/attestation-issuer.json', '#/oneOf/2/properties/origin', 'pattern'),
    ('core/macro-bearing-url.json', '#/anyOf/1', 'pattern'),
    (
        'core/product-audience-evidence-requirements.json',
        '#/properties/accepted_attestation_issuers/items/oneOf/2/properties/origin',
        'pattern',
    ),
    (
        'core/reference-renderer.json',
        '#/properties/provenance/properties/source_repository',
        'pattern',
    ),
    (
        'error-details/governance-agent-not-accepted.json',
        '#/oneOf/0/properties/attempted_agent_origin',
        'pattern',
    ),
    (
        'governance/accepted-governance-agents.json',
        '#/properties/any_of/items/oneOf/0/properties/agent_url',
        'pattern',
    ),
    (
        'governance/accepted-governance-agents.json',
        '#/properties/any_of/items/oneOf/1/properties/registry',
        'pattern',
    ),
    # required: 2 sites in 2 documents
    ('media-buy/buy-products-request.json', '#/anyOf/1/properties/account', 'required'),
    ('media-buy/request-proposals-request.json', '#/anyOf/1/properties/account', 'required'),
}



#: **§8's UNDERDETERMINED equality, as the set the derivation cannot separate.**  "The set
#: of unions declaring one equals the set the derivation cannot separate, in both
#: directions, so a union that becomes separable loses its declaration and a union that
#: stops being separable gains one."
#:
#: It was ``[]``, and the three readings its comment gave for that zero were each a decided
#: sentence -- ``harness.inseparable_unions`` carries all three with its measurement:
#:
#: * a presence-only combinator is not a union (architecture §4's ``presence_only``
#:   reading): 185 pointers before this clause, 16 of them roots;
#: * a union at a RULE position lowers no type (semantics §3): 3 pointers;
#: * a union whose branches are not all shapes lowers to an alias over their types, so
#:   there are no branch classes for a declaration order to choose between.
#:
#: **ALL THREE STILL HOLD AND THE ZERO WAS STILL FALSE: 89 pointers,
#: ``adcp-client-python-10l.109``.**  The three clauses say which pointers are NOT in this
#: list; they never said the remainder was empty, and the remainder grew with every row
#: that emitted more of the bundle.  The comment's own defence of the zero -- "at zero the
#: list is the one form that cannot be mistaken for an allowlist" -- was true of a zero
#: that was a fact and is the reason this is a LIST of 89 and not the number 89: a pointer
#: arriving or leaving is a fact about a document and a count cannot say which.
#:
#: **BOTH SIDES ARE SETS OF §8's IDENTITY NOW, AND THE LIVE FIGURE FELL 1,081 -> 88
#: (``sdk/ident``).**  §8 sentence 2 declares a fact once, at the node the document states
#: it, so the DECLARED side is a set of ``(stating document, stating pointer)``.  The
#: derived side was not: ``harness.inseparable_unions`` reads a RECORD, and a record spells
#: one stating pointer once per path through the reference graph that reaches it -- so one
#: inseparable union owed as many declarations as it had referrers, and this list was a
#: reading of the reference graph rather than of the declarations.  With the derivation read
#: through ``harness.inseparable_sites`` -- which resolves an occurrence to the site it
#: states, over the origin map ``bundle.recorded`` exports -- the two sides are the same
#: kind of thing and the remainder is 88.
#:
#: **At ``c2d2f650`` this list was pinned at 89 against a live 1,081**, which is the same
#: disease its own history records twice over: a list below the truth gets exempted later
#: instead of acted on.  88 is a SHRINK of the pin and the first figure it has been equal
#: to since it was written.
#:
#: **Every one is a union §4's dispatch cannot separate and ``lower.union`` declares
#: nothing at**, and **none of them is a widening any row chose**: the walk declares where
#: it LOWERS a union, and these are nodes it reaches as an alias, a rule source or not at
#: all.  The row that teaches §4's dispatch a fourth separator empties most of this list in
#: one change; the row that teaches the walk to declare at a union it does not lower empties
#: the rest.
#:
#: Compared against a FRESH run's declarations and a FRESH run's documents of record, for
#: :data:`DECLARED_WIDENINGS`' reason.
#:
#: Held as ``document#pointer`` and not as ``harness``'s own sentence: the sentence is
#: constant text and the site is the fact.
#: **EMPTY, AND BOTH DIRECTIONS NOW HOLD WITH NOTHING PINNED** (2026-11-16).  The five
#: sites that stood here were all ``anyOf``, and they were silent because the equality
#: asked an ``anyOf`` for a declaration §4 says it does not owe -- "nothing at all where
#: it is ``anyOf``".  ``harness.underdetermined_census`` now derives over inseparable
#: ``oneOf`` sites on BOTH sides, which is the combinator that owes one, and the residue
#: is empty rather than pinned.  An equality is an obligation and not a ratchet: a site
#: arriving here reddens and is not to be added back.
UNDERDETERMINED_UNIONS: list[str] = []


def test_the_declared_backlog_is_the_set_this_compiler_mints() -> None:
    """:data:`DECLARED_WIDENINGS`, against a fresh whole-population run.

    The two figures §10 prints are read OFF the set rather than stated beside it, because
    "``K`` and ``D`` are different counts over different denominators and the report never
    adds them".  A site arriving or leaving reddens with the site named.
    """
    minted = claimed("sites a fresh run declares", set(_minted()))
    assert minted == DECLARED_WIDENINGS, {
        "declared and not pinned": sorted(minted - DECLARED_WIDENINGS),
        "pinned and no longer declared": sorted(DECLARED_WIDENINGS - minted),
        "live": len(minted),
    }
    assert len({document for document, _, _ in minted}) == len(
        {document for document, _, _ in DECLARED_WIDENINGS}
    )


def test_the_underdetermined_equality_holds_in_both_directions() -> None:
    """§8's third equality: the unions declaring one are the unions §4 cannot separate.

    "The set of unions declaring one equals the set the derivation cannot separate, in both
    directions, so a union that becomes separable loses its declaration and a union that
    stops being separable gains one."

    **BOTH DIRECTIONS REPORTED TOGETHER**, which is ``architecture.md``'s decision of
    2026-10-29 applied to a pair of assertions: written as two bare asserts, the first to
    fail hides the second -- and the STALE direction is red today, so the SILENT ratchet
    would never be read and could rot exactly the way the empty list it replaces did.

    **THE STALE DIRECTION IS RED, AT 7, AND DELIBERATELY NOT PINNED
    (``adcp-client-python-10l.110``; re-measured at ``sdk/ident``).**  It was **16 at
    ``c2d2f650``** and the cause §8 sentence 2 removed is the one
    ``adcp-client-python-10l.110`` named: a declaration carried to a pointer OTHER than the
    one the document states the combinator at -- ``adagents.json#/oneOf/1/anyOf`` declared
    and separable while ``adagents.json#/oneOf/1/allOf/0/anyOf`` was inseparable and
    declared by nothing, one union under two spellings.  With the declaration at the
    stating pointer and the derivation read as identities, that pair is one site and 9 of
    the 16 go with it.

    **6 OF THE 7 THAT REMAIN ARE ONE CAUSE, AND IT IS §8 SENTENCE 3a UNBUILT HERE.**  Each
    is a union the walk lowers and declares whose branches the STORED record spells as
    references into its own section -- measured: 1 of 2 branches at each of the four
    ``calibration_exemplars`` sites and at ``available_actions/items``, 6 of 7 at
    ``media-buy/proposal-refinement.json#/oneOf/1/anyOf`` -- and
    ``inseparable_unions``' shape test reads a bare ``$ref`` branch as neither an object
    nor a node with ``properties``, so the pair is never put to ``separates`` and the union
    is absent from the derived side.  §8 sentence 3a is exactly the sentence that answers
    it: *a reader asking what the document states reads through the storage*.
    ``inseparable_unions`` is such a reader and does not yet read through it, and
    ``bundle.expanded`` is the reading it needs.

    **The seventh is ``core/async-response-data.json#/anyOf`` and it is a different
    disagreement**: 42 branches, none a bare reference, so the derivation reaches it and
    answers SEPARABLE where ``lower.union.overlapping`` answered OVERLAPPING.  Two readings
    of one node disagreeing is this equality's own point; which of them is wrong is
    unmeasured and is not this row's.

    An equality is an OBLIGATION and not a ratchet, so while that held this stayed red and
    named the 7 rather than pinning them.

    **THE STALE DIRECTION IS AT ZERO AND THE EQUALITY HOLDS**
    (``adcp-client-python-tsg``).  It was 16, then 7, then 1, and the figures are four
    deliveries of one obligation rather than a pin, which is why the sentences above are
    kept beside this one.  §3a's catalogue pass took it from 7 to 1 -- the four
    ``calibration_exemplars`` sites, ``available_actions/items`` and
    ``core/async-response-data.json#/anyOf`` left with it -- and the LAST entry was
    ``media-buy/proposal-refinement.json#/oneOf/1/anyOf``.

    **AND THE DERIVATION WAS THE SIDE THAT WAS WRONG, not the declaration.**  Measured
    rather than argued: 6 of that union's 7 branches expand through the store to
    ``{"required": [one name]}`` and the seventh pins ``change_kind`` to ``cancellation``,
    so the derivation's shape test rejected 6 of 7 and skipped the union whole -- on the
    premise, stated in its own docstring, that a union whose branches are not all shapes
    lowers to an alias with "no branch classes to order".  §4 lowers this one to
    ``ProposalRefinementRevise`` plus SEVEN branch subclasses in the document's own order,
    dispatching on no key; the payload ``{"proposal_id": "p-1", "action": "revise",
    "constraints": {"impressions": {"min": 1000}}, "ask": "cheaper please"}`` is admitted
    by branches 0 AND 3 and becomes ``ProposalRefinementReviseConstraints``, and the same
    payload without ``constraints`` becomes ``ProposalRefinementReviseAsk``.  Declaration
    order is what decides, so the declaration is earned.
    ``harness._branch_is_a_shape`` carries the correction and admits exactly this one
    union: the stale direction goes 1 to 0 and the silent direction is unchanged at the
    same 5 sites.

    ``silent`` arrives as ``harness``'s own SENTENCE and :data:`UNDERDETERMINED_UNIONS`
    holds the SITE, so the site is taken off the front: the suffix is constant text and
    the site is the fact.
    """
    known = set(bundle.portable(BUNDLE))
    out = compiled(BUNDLE, sorted(known))
    # ``bundle.recorded`` and not ``bundle.record``: §8 sentence 2 makes both sides of this
    # equality sets of ``(stating document, stating pointer)``, and resolving an inlined
    # occurrence to the site it states needs the origin map the inliner exports beside the
    # record (``harness.inseparable_sites``).  The pair travels together because an
    # ``id``-keyed map is sound only while its record is alive.
    records = {
        document: got
        for document in sorted(out.emitted)
        if isinstance(got := bundle.recorded(BUNDLE, document, known), tuple)
    }
    claimed("documents of record a fresh run emits", set(records))
    # **§3a's CATALOGUE as the SECOND resolution** (``harness.underdetermined_census``): a
    # position whose type is a catalogue entry declares nothing in this module, so a union
    # beneath it is the ENTRY's site and is counted at the entry's home.  Read off the one
    # collection the run reads, so this instrument and the walk cannot disagree about which
    # positions those are.
    collapsed = {
        document: frozenset(row)
        for document, row in catalogue.collect_shapes(
            catalogue.Admitted(BUNDLE), "L2", emit.standing_order(BUNDLE)
        )
        .restating()
        .items()
    }
    stale, silent = harness.underdetermined_census(
        [one for sites in out.approximations.values() for one in sites], records, collapsed
    )
    at = [one.split(": ", 1)[0] for one in silent]
    disagreements: list[Any] = []
    if at != UNDERDETERMINED_UNIONS:
        disagreements.append(
            {
                "the derivation cannot separate these and nothing declares one": sorted(
                    set(at) - set(UNDERDETERMINED_UNIONS)
                ),
                "pinned and no longer silent": sorted(set(UNDERDETERMINED_UNIONS) - set(at)),
                "live": len(at),
            }
        )
    if stale:
        disagreements.append({"declared UNDERDETERMINED and separable": stale})
    assert not disagreements, disagreements


def test_the_committed_trees_declarations_are_the_runs() -> None:
    """**THE GAP BETWEEN THE ARTIFACT AND THE RUN, held BY DIRECTION.**

    ``nodeset.ratchet``'s own shape for a quantity whose obligation is that it reaches
    zero, and ``adcp-client-python-uqf`` is the row: "the committed tree is not what a
    fresh run emits".  Measured at ``adcp-client-python-10l.109``: the artifact declares 58
    sites no fresh run mints and misses 45 a fresh run does, and both ceilings may only
    come DOWN.  Named as two numbers rather than as a 103-entry literal because neither
    set is a decision -- each entry is a file that was not rewritten.

    **This is the figure that makes the two populations' disagreement actionable**, and
    nothing held it before: the artifact's own declarations were what the backlog was
    read against, so the gap was not a quantity anywhere.

    **BOTH CEILINGS ARE 0 AT ``sdk/cond``, which is the first time either has been**, and
    they are lowered rather than left at 58 and 45 for the reason ``nodeset.ratchet``'s own
    docstring gives about a floor above the truth: it gets exempted later instead of acted
    on.  The row that lowered them is the row that re-emitted the tree in the commit that
    changed what the walk emits -- which is what the ``because`` clauses already said was
    the only thing that could.  A lane that moves the walk and writes no tree now reddens
    here by name, which is the whole point of holding this BY DIRECTION.
    """
    minted, carried = set(_minted()), set(_carried())
    claimed("sites a fresh run declares", minted)
    claimed("sites the committed tree carries", carried)
    ratchet(
        "declarations the committed tree carries and a fresh run does not",
        len(carried - minted),
        at_most=0,
        because="regenerating the tree (adcp-client-python-uqf) can only remove these; a "
        "rise means a row changed the walk and wrote no tree",
    )
    ratchet(
        "declarations a fresh run mints and the committed tree does not carry",
        len(minted - carried),
        at_most=0,
        because="the same row removes these; a rise means the walk moved further ahead of "
        "the artifact every pair in tests/test_emit.py is graded from",
    )
