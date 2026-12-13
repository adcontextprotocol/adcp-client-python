"""The site-level upstream issue a widening is attributed to: one registry, a LEAF.

``docs/plan/architecture.md`` section 1 declares this module and section 3 puts it beside
``codegen/keywords.py``: "the one registry of site-level upstream issues, keyed by
document, pointer and keyword.  A second declaration module beside ``keywords.py`` and a
leaf like it, read by ``lower/`` to attribute an approximation and by ``verify/`` to
grade one.  It is a declaration and not a verifier artifact, which is why it is here and
not under ``verify/``: a keyword-level decision lives in a cell, a site-level one lives
here, and nothing else holds either."

**A cell holds what is true of a KEYWORD; this holds what is true of a SITE.**  Section 3
again, on why the ours attribution is derived and this one is not: "the attribution of a
widening the design decided is 'the row that decided it', and the cell IS that row ...
The attribution that cannot be derived is the upstream one, and it is not a keyword fact
at all -- the same keyword widens by our decision at one pointer and by an upstream
defect at another."

**It imports nothing of ``codegen/``**, which section 11 makes the point of it: "a leaf
like ``keywords.py`` and imports nothing of ``codegen/``, which is what lets both the
walk and the verifier read it without either reading the other."

**An entry with no issue reference is a build failure, not a missing field** (section 3,
which calls it "the semantics document's section 9 rule -- 'an exemption names an
upstream issue, or it is this SDK's own decision' -- made mechanical").  Two mechanisms
hold it and the first makes the second unreachable:

* :class:`Issue` cannot be CONSTRUCTED without a reference: :meth:`Issue.__post_init__`
  refuses an empty or whitespace one, so an entry with no issue is not a value this
  module can hold;
* :func:`malformed` is the registry-level reading, so a reader -- the verifier's own
  test, section 9's named grader for this -- can ask the question of the whole registry
  rather than of one entry.

*It imports ``codegen.refusal`` for ``BuildFailure``, which is the ONE sentence of section
11 this module cannot hold, and the clash is measured rather than argued.*  Sections 3 and
14 step 8 both name the class ``BuildFailure`` by name; ``tests/test_import_rule.py``'s
``MAY_RAISE`` is a committed ratchet that "may SHRINK and may not grow", so naming a
different exception here would have to grow it.  Section 11's own sentence says "imports
nothing of ``codegen/``".  The three cannot all hold, and the one that gives is section
11's wording, because its REASON survives the import exactly: "a leaf like ``keywords.py``
... which is what lets both the walk and the verifier read it without either reading the
other."  ``codegen.refusal`` imports nothing of this package at all (its own docstring:
"Nothing of this package is imported here"), it is already in section 9's permitted set
for the verifier, and it is the leaf-most module of section 11's own arrow
(``refusal <- keywords <- ir <- schema <- lower <- emit``).  So ``import
codegen.attribution`` reaches exactly one ``codegen`` module, that one, and reaches no
module of the walk --
``tests/test_import_rule.py::test_the_verifier_reaches_no_module_of_the_walk_transitively``
is what measures it.

**The registry is EMPTY, and it is not a step's exit condition any more.**  It was one:
the row that built this module widened no cell, so no widening existed to attribute --
section 14 step 8 is "the approximation, end to end, with no cell widened".  That row's
note then quoted step 10 as "the upstream issues must be filed before this step lands,
not after ... the step cannot be completed around it", and **that sentence was
WITHDRAWN** by the design owner on 2026-10-26: step 10 as it stands says the issues do
not block it, because a compiler's own completion cannot wait on a third party's issue
tracker.  The gate moved onto the WORD instead: an attribution is OURS until an issue
exists, and only an UPSTREAM one needs a live reference -- :class:`Issue` is where that
is enforced, and it raises rather than admitting a reference-less entry.  So the registry
being empty is the reading that every declared approximation is OURS, which
``python -m codegen``'s report prints as the ours/upstream split and never sums; filing an
issue reclassifies an attribution and changes no type and no emission.
``adcp-client-python-10l.22`` is the filing row and nothing waits on it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from codegen.refusal import BuildFailure


@dataclass(frozen=True)
class Issue:
    """One upstream issue, as a reference and a sentence.

    ``reference`` is how a reader REACHES the issue -- ``"adcontextprotocol/adcp#8472"``
    is the spelling the semantics document's section 6 already uses -- and ``summary``
    is what the document should state and does not.  Both are required: a reference with
    no sentence is a link a reader has to follow to learn what the widening is about, and
    section 2 wants the attribution to answer that where it is read.

    Frozen, so an entry cannot be re-pointed at another issue after import.
    """

    reference: str
    summary: str

    def __post_init__(self) -> None:
        if not self.reference.strip():
            raise BuildFailure(
                "an attribution entry names an upstream issue, or it is this SDK's own "
                "decision and belongs in the semantics document (section 9).  An entry "
                "with no reference attributes our own cost to upstream, which means "
                "waiting forever for someone else to fix it: " + repr(self.summary)
            )
        if not self.summary.strip():
            raise BuildFailure(
                "the attribution to " + repr(self.reference) + " states no summary: "
                "section 2 makes the attribution answer WHY the document does not state "
                "the fact, where it is read"
            )

    @property
    def attribution(self) -> str:
        """The one-line spelling of this entry: the reference, then the summary.

        **IT NO LONGER REACHES THE ARTIFACT, and that is the point of the change that
        emptied this sentence.**  It used to say "ONE spelling, read by two halves" -- the
        walk wrote it onto every declaration at an attributed site
        (``lower.approximate.attribution_for``) and the verifier recomputed it to check the
        artifact against the registry (``harness.unattributed``).  Both of those are gone:
        an :class:`adcp.types._base.Approximation` now carries a typed
        :class:`adcp.types._base.Reason`, which answers WHY A FACT COULD NOT BE CARRIED and
        is a different question from WHOSE DEFECT THE SITE IS.

        So this registry keeps its own subject and loses its route into the emitted tree.
        Its readers are the ours/upstream split of ``python -m codegen``'s report, which
        asks :func:`issue_for` directly rather than matching a prefix on a string, and
        ``tests_emit/test_decision_set.py``, which grades that every reference is real and
        every one has a recorded sighting.  Those are claims about the REGISTRY and survive
        the field's deletion intact.
        """
        return ": ".join((self.reference, self.summary))


#: A site: the document, the JSON pointer of the node, and the keyword whose fact the
#: annotation does not carry.  The same three fields :class:`adcp.types._base.Approximation`
#: carries, because the key of this registry IS the approximation's own address.
Site = tuple[str, str, str]

#: **The registry: site -> upstream issue.**  Empty, and the module docstring says why
#: that is a READING and not a gap: an attribution is OURS until an issue exists, so an
#: empty registry means every declared approximation is ours and none is claimed as
#: upstream without a filed reference.
REGISTRY: Mapping[Site, Issue] = {}


def issue_for(document: str, pointer: str, keyword: str) -> Issue | None:
    """The upstream issue for this site, or ``None`` where the widening is OURS.

    **ONE lookup and no precedence to get wrong** (section 3): "the attribution is
    ``Ours`` at the cell's own address unless ``attribution.py`` holds an entry for this
    document, pointer and keyword, in which case it is that entry's issue.  One lookup,
    no precedence to get wrong: a site-level entry is more specific than a keyword-level
    one."

    So ``None`` is not an absence to repair: it is the answer that the design decided
    this widening and the cell that decided it is the attribution.
    """
    return REGISTRY.get((document, pointer, keyword))


def malformed(registry: Mapping[Site, object] | None = None) -> tuple[Site, ...]:
    """Every site in ``registry`` whose entry is not a well-formed :class:`Issue`.

    The registry-level half of the no-issue rule, so section 9's named grader for it --
    "an upstream attribution's issue | ``attribution.py``'s own test | an entry with no
    issue is a ``BuildFailure``" -- can ask the question of the whole registry.

    :meth:`Issue.__post_init__` already makes a malformed entry unconstructable, so over
    :data:`REGISTRY` this is empty by construction; it is not redundant, because a
    registry assembled from anything but a literal -- a later row generating entries from
    a filed-issue list, say -- can hold a value this module never constructed.  Asked of
    an arbitrary mapping for exactly that reason.
    """
    registry = REGISTRY if registry is None else registry
    return tuple(
        sorted(
            site
            for site, entry in registry.items()
            if not isinstance(entry, Issue) or not entry.reference.strip() or not entry.summary.strip()
        )
    )


#: The three things a look at upstream's tracker can find, and no fourth.
#:
#: ``ABSENT`` is a state and not a missing entry, which is the whole reason this is an
#: enumeration: a reference that does not resolve is a FACT somebody measured, and
#: recording it is what tells a reader "this was checked and there is nothing there" apart
#: from "nobody has looked".  :func:`absent` is the gate over it.
STATES = ("OPEN", "CLOSED", "ABSENT")


@dataclass(frozen=True)
class Sighting:
    """What was seen when somebody looked at one upstream reference, and when.

    ``state`` is one of :data:`STATES`, ``title`` is the issue's own title as the tracker
    prints it -- so a reader can tell whether the issue is about what the citation claims
    without following the link -- and ``seen`` is the date of the look.

    ``title`` is required for ``OPEN`` and ``CLOSED`` and must be empty for ``ABSENT``:
    there is no title to quote for an issue that does not exist, and a sentence invented
    for one would be the record claiming to have seen something it did not.

    Frozen, so an entry cannot be re-pointed after import.  ``survey/upstream_issues.py``
    is what regenerates this registry from the tracker, which is what makes "somebody
    looked" reproducible rather than asserted.
    """

    reference: str
    state: str
    title: str
    seen: str

    def __post_init__(self) -> None:
        if self.state not in STATES:
            raise BuildFailure(
                f"{self.reference!r} is recorded as {self.state!r}, which is not one of "
                f"{STATES}: a sighting records what a look at the tracker found, and a "
                "fourth state would be a reading nobody made"
            )
        if self.state == "ABSENT" and self.title.strip():
            raise BuildFailure(
                f"{self.reference!r} is recorded ABSENT and carries the title "
                f"{self.title!r}: there is no title to quote for an issue that does not "
                "exist, so this record claims to have seen something it did not"
            )
        if self.state != "ABSENT" and not self.title.strip():
            raise BuildFailure(
                f"{self.reference!r} is recorded {self.state} with no title: the title is "
                "how a reader tells whether the issue is about what the citation claims, "
                "without following the link"
            )
        if not self.seen.strip():
            raise BuildFailure(
                f"{self.reference!r} carries no date: a sighting with no date cannot go "
                "stale, which makes it an assertion rather than a measurement"
            )


#: **Every upstream reference THIS REPOSITORY CITES, with what was seen when somebody
#: looked.**  Compared against the citations in both directions.
#:
#: ``docs/plan/final-state.md`` reading 9: "Each declared fact is ours with a decision
#: recorded, or **upstream with an issue that exists**", decided by "every ``upstream``
#: attribution naming a live issue".  :class:`Issue` already refuses an entry with no
#: REFERENCE -- an empty string is not a value this module can hold -- and that is a
#: different claim: a reference is a well-formed spelling, and existence is a fact about
#: upstream's tracker.  No offline check can derive it and this package has no network in a
#: test, so what is checkable is that somebody LOOKED and recorded what they saw.
#:
#: **WHY IT RANGES OVER THE CITATIONS AND NOT OVER :data:`REGISTRY`, which is the one
#: decision in this block.**  :data:`REGISTRY` is empty, so a sighting registry keyed on it
#: is empty too and reading 9's existence clause is answered by a gate with nothing in it.
#: Meanwhile the repository makes the claim in other places: ``codegen/catalogue.py`` rests
#: a decision on ``adcontextprotocol/adcp#8735``, ``codegen/dump_exemptions.py`` on
#: ``#8398``, and ``src/adcp/types/envelopes.py`` -- which SHIPS IN THE WHEEL -- tells a
#: consumer "Upstream: adcontextprotocol/adcp#8516".  Those are the same kind of claim as
#: an attribution: a sentence of ours that rests on somebody else's backlog.  So the
#: population is every reference the repository cites, and an attribution is one way to
#: cite one.
#:
#: **WHAT IS NOT A CITATION OF OURS**: a reference inside a BUNDLE DOCUMENT.  Upstream's
#: own documents cite upstream's own issues, and those references arrive here twice -- in
#: ``schemas/cache/`` and again in the records under ``src/adcp/types/_schemas/`` -- plus a
#: third time in ``patches/``, whose payloads are candidate bundle text.  Measured: eight
#: references (2511, 3075, 3078, 3666, 3823, 3844, 3961, 7440) appear ONLY in that text and
#: are nobody's claim of ours.  ``tests/test_decision_set.py`` does not take that on trust:
#: it requires every reference it excludes to appear in the bundle, so the exclusion can
#: only ever hide upstream's own words.
#:
#: **BOTH DIRECTIONS.**  Forward: a reference the repository cites with no sighting is a
#: claim on someone else's backlog that nobody has checked (:func:`unsighted`).  Backward: a
#: sighting no citation names is a list of issues doing nothing (:func:`unnamed`).  So this
#: cannot grow ahead of a citation and cannot stay behind one -- and neither direction is
#: vacuous, which is the change: there are NINE references here where there were none.
#:
#: **THIS MODULE IS NOT IN THE POPULATION, and it cannot be.**  A sighting's entry spells
#: its own reference twice, so a census that read this file would find every entry citing
#: itself and the backward direction could never fail -- an entry nobody needs certifying
#: its own necessity.  ``tests/test_decision_set.py``'s ``REGISTRY_MODULE`` is the
#: exclusion and carries the measurement that forced it.
#:
#: **ONE WAS ABSENT AND IT WAS IN THE TREE, not planted.**  Issue number ONE of the
#: ``adcontextprotocol/adcp`` tracker was cited three times -- twice in
#: ``tests/test_approximation.py`` and once in ``tests/test_decision_set.py``, every one an
#: injected fixture meaning "a reference only has to be a non-empty string" -- and
#: ``gh issue view 1 --repo adcontextprotocol/adcp`` answers "Could not resolve to an issue
#: or pull request".  So the repository cited a non-existent upstream issue, which is
#: exactly what reading 9 forbids, and the fixtures now spell a reference that does not name
#: a real tracker at all (``example/schema#1``).  That is the rule they broke and the reason
#: this registry found it.
#:
#: **AND THAT NUMBER IS NOT SPELLED AS A REFERENCE ANYWHERE, INCLUDING HERE.**  The census
#: in ``tests/test_decision_set.py`` matches the spelling a citation uses, so a sentence
#: EXPLAINING an absent reference that spells it out is reported as the thing it explains --
#: the same failure as a suppression detector matching the prose about a suppression, which
#: ``tests/test_type_checker.py`` solves by anchoring to a comment's start.  Here the
#: explanation names the repository and the number apart, which no citation does.
#:
#: **ONE IS CLOSED**: ``adcontextprotocol/adcp#7959``, a 3.1.x backport ask, cited in
#: ``docs/schema-patterns-brief.md``.  :func:`closed` reports it, and the rule its test
#: applies is about the ATTRIBUTIONS and not about which file names a number -- a path rule
#: reddens on the sighting that records the closure and on the sentence explaining it.
#:
#: **ONE IS A PULL REQUEST AND THAT IS NOT A SECOND KIND OF THING**:
#: ``adcontextprotocol/adcp#8753``, opened for ``#8735``'s title ask.  Issues and pull
#: requests share one numbering space and ``gh issue view`` resolves either, so a citation
#: naming a PR names something that exists; ``survey/upstream_issues.py`` records a MERGED
#: PR as ``CLOSED``, because what this registry needs to know is whether the ask is live.
VERIFIED: Mapping[str, Sighting] = {
    'adcontextprotocol/adcp#2308': Sighting(
        reference='adcontextprotocol/adcp#2308',
        state='CLOSED',
        title='Make idempotency_key required on all mutating request schemas',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#2478': Sighting(
        reference='adcontextprotocol/adcp#2478',
        state='CLOSED',
        title='spec(webhook-signing): pin on-wire JSON form for HMAC signature (closes #2464)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3057': Sighting(
        reference='adcontextprotocol/adcp#3057',
        state='CLOSED',
        title='Spec: standardize a `get_schema` capability tool for transport-symmetric '
        'schema discovery',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3064': Sighting(
        reference='adcontextprotocol/adcp#3064',
        state='CLOSED',
        title='docs: add RFC 9421 request signing guide',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3121': Sighting(
        reference='adcontextprotocol/adcp#3121',
        state='CLOSED',
        title='Triage agent: PR ownership signaling + iteration loop on review comments',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3307': Sighting(
        reference='adcontextprotocol/adcp#3307',
        state='CLOSED',
        title='feat(canonical-formats): AdCP 3.1 — 12 canonicals + publisher catalog + '
        'projection-ref + size flexibility',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3329': Sighting(
        reference='adcontextprotocol/adcp#3329',
        state='OPEN',
        title='Governance taxonomy cleanup — consolidate, reclassify, and fill the '
        'creative-review gap',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3666': Sighting(
        reference='adcontextprotocol/adcp#3666',
        state='OPEN',
        title='Tracking: format_shape registry → canonical promotion queue (multi-placement '
        'takeover, roadblock, branded content, etc.)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3690': Sighting(
        reference='adcontextprotocol/adcp#3690',
        state='CLOSED',
        title='spec: brand_url on get_adcp_capabilities for keys-from-agent-URL discovery',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3851': Sighting(
        reference='adcontextprotocol/adcp#3851',
        state='CLOSED',
        title='feat(training-agent): implement BILLING_NOT_SUPPORTED + '
        'BILLING_NOT_PERMITTED_FOR_AGENT gates',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#3906': Sighting(
        reference='adcontextprotocol/adcp#3906',
        state='CLOSED',
        title='spec(errors): register AGENT_SUSPENDED / AGENT_BLOCKED + consolidate 3.0.5 '
        'details.status placeholder (closes #3871)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#4043': Sighting(
        reference='adcontextprotocol/adcp#4043',
        state='CLOSED',
        title='spec(errors): add PROPOSAL_EXPIRED and PROPOSAL_NOT_FOUND to canonical error '
        'catalog',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#4347': Sighting(
        reference='adcontextprotocol/adcp#4347',
        state='OPEN',
        title='spec: rename context-specific schema variants (Creative, Package, MediaBuy, '
        'Deployment, Geo*Exclude*) to disambiguate',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#5555': Sighting(
        reference='adcontextprotocol/adcp#5555',
        state='OPEN',
        title='Deprecation follow-up: remove adcp_use "webhook-signing" + sweep non-normative '
        'docs (from #5552)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#6674': Sighting(
        reference='adcontextprotocol/adcp#6674',
        state='CLOSED',
        title='Add language-neutral universal-macro translation compliance vectors',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7439': Sighting(
        reference='adcontextprotocol/adcp#7439',
        state='CLOSED',
        title='test(sdk): add schema-driven request and response conformance probes',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7440': Sighting(
        reference='adcontextprotocol/adcp#7440',
        state='OPEN',
        title='RFC: unify Reliable Reporting with billing authority — reserve '
        'authoritative_party now, buyer-deposited billing revisions in 3.3',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7465': Sighting(
        reference='adcontextprotocol/adcp#7465',
        state='CLOSED',
        title='feat(reporting): harden consumer-status loop for rc.3',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7485': Sighting(
        reference='adcontextprotocol/adcp#7485',
        state='CLOSED',
        title='Version Packages (rc)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7565': Sighting(
        reference='adcontextprotocol/adcp#7565',
        state='CLOSED',
        title='Unspecified: may a signed request body carry batched JSON-RPC messages? '
        'required_for / protocol_methods_* membership is undecidable for a batch',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7814': Sighting(
        reference='adcontextprotocol/adcp#7814',
        state='OPEN',
        title="Sellers can't identify an unknown signing agent; clarify buyer-agent identity "
        'and the operator for buyer-declared accounts',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7882': Sighting(
        reference='adcontextprotocol/adcp#7882',
        state='CLOSED',
        title='docs(security): one agent-resolution algorithm for every signing surface',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7885': Sighting(
        reference='adcontextprotocol/adcp#7885',
        state='CLOSED',
        title='reporting_webhook cannot carry the operation_id that media_buy_delivery '
        'webhooks require (3.2.1)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7894': Sighting(
        reference='adcontextprotocol/adcp#7894',
        state='CLOSED',
        title='docs(security): add the Web Bot Auth request-signing profile',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7895': Sighting(
        reference='adcontextprotocol/adcp#7895',
        state='CLOSED',
        title='feat(schema): add operation_id to reporting-webhook for delivery correlation',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7913': Sighting(
        reference='adcontextprotocol/adcp#7913',
        state='OPEN',
        title='Both oneOf arms of get-content-standards-response carry no title, so '
        'generators name them by position',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7929': Sighting(
        reference='adcontextprotocol/adcp#7929',
        state='CLOSED',
        title='format_kind is a closed enum while its siblings use governed vocabularies, so '
        'openness has to be solved per consumer',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7959': Sighting(
        reference='adcontextprotocol/adcp#7959',
        state='CLOSED',
        title='Backport #7580, #7583 and #7617 to 3.1.x: 3.1.25 still ships the defective '
        'signing vectors and webhook_emission storyboard',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7963': Sighting(
        reference='adcontextprotocol/adcp#7963',
        state='CLOSED',
        title='feat(compliance): add sales-fixed-rate specialism for fixed-price, '
        'non-guaranteed sellers',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#7996': Sighting(
        reference='adcontextprotocol/adcp#7996',
        state='CLOSED',
        title='docs: specify shared reporting persistence layout and pluggable row storage',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8085': Sighting(
        reference='adcontextprotocol/adcp#8085',
        state='CLOSED',
        title='fix(reporting): use the standard revision-reference error in docs and training '
        'seller',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8100': Sighting(
        reference='adcontextprotocol/adcp#8100',
        state='CLOSED',
        title='feat(reporting): define superseded snapshot content retention',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8118': Sighting(
        reference='adcontextprotocol/adcp#8118',
        state='CLOSED',
        title='RFC: agent identity and buyer self-onboarding (3.3 umbrella)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8162': Sighting(
        reference='adcontextprotocol/adcp#8162',
        state='CLOSED',
        title='docs(security): Web Bot Auth identities and RFC 9421 deprecation (agent '
        'identity P3)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8190': Sighting(
        reference='adcontextprotocol/adcp#8190',
        state='CLOSED',
        title='Spec: clients SHOULD bound agent response size (memory DoS)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8200': Sighting(
        reference='adcontextprotocol/adcp#8200',
        state='CLOSED',
        title='docs(security): default agent response cap to 4 MiB and keep discovery '
        'responses small',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8298': Sighting(
        reference='adcontextprotocol/adcp#8298',
        state='CLOSED',
        title="test(wba): grade Web Bot Auth conformance with Cloudflare's web-bot-auth as "
        'the judge',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8299': Sighting(
        reference='adcontextprotocol/adcp#8299',
        state='CLOSED',
        title='spec(identity): erratum to ratified R4 that moves JWS artifacts to WBA keys, '
        'and DR-0026',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8373': Sighting(
        reference='adcontextprotocol/adcp#8373',
        state='OPEN',
        title='SDKs should let application code speak only the latest AdCP version, '
        'translating to and from whatever version the other side supports',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8375': Sighting(
        reference='adcontextprotocol/adcp#8375',
        state='CLOSED',
        title='RFC: declare supported match keys (uid_type × vendor × scope × use) in '
        'capabilities and Product.identity',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8398': Sighting(
        reference='adcontextprotocol/adcp#8398',
        state='CLOSED',
        title='URL validation is over-specified: eight patterns where ^https:// is enough',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8409': Sighting(
        reference='adcontextprotocol/adcp#8409',
        state='CLOSED',
        title='Name the Public Suffix List snapshot verifiers pin, and publish it with each '
        'release',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8472': Sighting(
        reference='adcontextprotocol/adcp#8472',
        state='OPEN',
        title='x-adcp-validation has 380 invented key names and 54% prose: no SDK can enforce '
        'it',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8473': Sighting(
        reference='adcontextprotocol/adcp#8473',
        state='CLOSED',
        title='spec(identity): one delegation-chain rule for demand-side grants, with vectors '
        '(erratum to ratified R6)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8501': Sighting(
        reference='adcontextprotocol/adcp#8501',
        state='CLOSED',
        title='Minor releases sometimes break older buyers, and our versioning rules disagree '
        "about whether that's allowed",
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8512': Sighting(
        reference='adcontextprotocol/adcp#8512',
        state='CLOSED',
        title='feat(schema): bound new and experimental lists and strings, inventory the rest',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8516': Sighting(
        reference='adcontextprotocol/adcp#8516',
        state='OPEN',
        title='Failed-response envelope {context, errors, ext} has 12 spellings across 26 '
        'documents; 5 omit errors.minItems',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8525': Sighting(
        reference='adcontextprotocol/adcp#8525',
        state='OPEN',
        title='The bundle repeats shapes it never names: 110 patterns over 830 sites, 10 '
        'titled — extract and $ref instead of repairing in place',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8537': Sighting(
        reference='adcontextprotocol/adcp#8537',
        state='CLOSED',
        title='feat(schemas): withdraw definition pins, purchase rights, and installment '
        'selection from 3.3 (planned for 4.0)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8547': Sighting(
        reference='adcontextprotocol/adcp#8547',
        state='CLOSED',
        title='fix(schemas): compose the protocol envelope on every task response (#8518)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8585': Sighting(
        reference='adcontextprotocol/adcp#8585',
        state='CLOSED',
        title='feat(reporting): settle reporting-subscription ambiguities found by the SDK '
        'implementations',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8607': Sighting(
        reference='adcontextprotocol/adcp#8607',
        state='CLOSED',
        title='feat(reporting): revocation means no access; wind down with a reduced grant',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8613': Sighting(
        reference='adcontextprotocol/adcp#8613',
        state='CLOSED',
        title='feat(reporting): deactivated subscriptions read inactive in coverage',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8625': Sighting(
        reference='adcontextprotocol/adcp#8625',
        state='CLOSED',
        title='creative-manifests.mdx § Validation: state that format_option_ref is required '
        'whenever a product repeats a format_kind, even when the assets fit one '
        'declaration',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8664': Sighting(
        reference='adcontextprotocol/adcp#8664',
        state='OPEN',
        title='4.0: remove the RFC 9421 brand.json signing profile, brand.json trust fields '
        'and identity.brand_json_url',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8718': Sighting(
        reference='adcontextprotocol/adcp#8718',
        state='CLOSED',
        title='feat(reporting): beta.4 coverage fixes — per-package added_at, schema-enforced '
        'durations, full tzdata, reduced-grant authority',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8735': Sighting(
        reference='adcontextprotocol/adcp#8735',
        state='OPEN',
        title='The bundle restates 95 object shapes it never titles, over 255 positions in '
        '131 documents — give each one a `title`',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8753': Sighting(
        reference='adcontextprotocol/adcp#8753',
        state='CLOSED',
        title='schemas(brand): title data_subject_contestation (#8735)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8767': Sighting(
        reference='adcontextprotocol/adcp#8767',
        state='CLOSED',
        title='fix(schema): keep 3.3 additions off the deprecated create_media_buy and '
        'update_media_buy (#8501)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8791': Sighting(
        reference='adcontextprotocol/adcp#8791',
        state='OPEN',
        title="Enum values collide with SDK target languages' reserved words and enum "
        'protocol — 16 positions, two of them unexpressable in Go and Java',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8797': Sighting(
        reference='adcontextprotocol/adcp#8797',
        state='OPEN',
        title='feat(reporting): beta.5 coverage — package_ids exceptions compose; billing '
        'stub at timezone cutovers',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8854': Sighting(
        reference='adcontextprotocol/adcp#8854',
        state='CLOSED',
        title='schemas: withdraw metric_id and restore evaluator as deprecated (#8501 entries '
        '6, 26)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8862': Sighting(
        reference='adcontextprotocol/adcp#8862',
        state='CLOSED',
        title='`authorized_agents[].url`: an origin-only entry should authorize the agent at '
        'that origin, whatever its path',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8900': Sighting(
        reference='adcontextprotocol/adcp#8900',
        state='OPEN',
        title='4.0: one URL convention: named URL schemas, one suffix, one bound, checked by '
        'the build',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8901': Sighting(
        reference='adcontextprotocol/adcp#8901',
        state='OPEN',
        title='4.0: enum-value lint (case-fold collisions, reserved words) and one spelling '
        'for the five tokens spelled two ways',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8913': Sighting(
        reference='adcontextprotocol/adcp#8913',
        state='CLOSED',
        title='Say "registrable domain" for the operator in the account schema and '
        '`authorized_operators`',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8922': Sighting(
        reference='adcontextprotocol/adcp#8922',
        state='OPEN',
        title='3.2: it seems core/creative-representation.json makes the named-format branch '
        'of the referenced manifest unsatisfiable — intended narrowing, or too broad a '
        '`not`?',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8933': Sighting(
        reference='adcontextprotocol/adcp#8933',
        state='CLOSED',
        title='sync_creatives: let a seller declare which assignment_operations it accepts, '
        'and only advise a replace it accepts',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8943': Sighting(
        reference='adcontextprotocol/adcp#8943',
        state='CLOSED',
        title='Origin-only authorized_agents matching in the server validator and registry '
        '(follow-up to #8939 / #8862)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8962': Sighting(
        reference='adcontextprotocol/adcp#8962',
        state='OPEN',
        title='3.2: list_creative_formats answers only in v1, and the response document never '
        'mentions the v1_format_ref projection it depends on',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8964': Sighting(
        reference='adcontextprotocol/adcp#8964',
        state='CLOSED',
        title='3.2: core/async-response-data.json admits every object — 15 of its 42 anyOf '
        'branches admit {}',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#8983': Sighting(
        reference='adcontextprotocol/adcp#8983',
        state='CLOSED',
        title='spec(reporting): report definitions at contract_version 1.2 require a '
        'package_id dimension (#8971)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9049': Sighting(
        reference='adcontextprotocol/adcp#9049',
        state='CLOSED',
        title='feat(schema): reporting subscriptions name geography systems and carry geo '
        'codes',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9168': Sighting(
        reference='adcontextprotocol/adcp#9168',
        state='CLOSED',
        title="`accept_proposal`: no error code for a `proposal_terms_digest` that doesn't "
        'match the committed proposal',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9200': Sighting(
        reference='adcontextprotocol/adcp#9200',
        state='OPEN',
        title='brand tone: two incompatible contracts in one bundle (localized vs plain, '
        'closed vs open)',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9223': Sighting(
        reference='adcontextprotocol/adcp#9223',
        state='OPEN',
        title='Moving between release candidates forces both sides to switch at the same '
        'moment: let SDK sellers serve two prereleases at once, and mark which RCs only '
        'add to the last',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9267': Sighting(
        reference='adcontextprotocol/adcp#9267',
        state='OPEN',
        title='get-reporting-status-response: the root declares 21 success-path fields that '
        'its failure branches exclude',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9302': Sighting(
        reference='adcontextprotocol/adcp#9302',
        state='OPEN',
        title="async-response-data.json's 42-branch anyOf cannot discriminate a failed "
        'webhook result -- the if/then/else is unenforceable and structural first-match '
        'picks a branch whose document refuses the payload',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9353': Sighting(
        reference='adcontextprotocol/adcp#9353',
        state='CLOSED',
        title='A paused `get_products` response cannot validate against its own response '
        'schema: `reason` and `suggestions` are forbidden on every status but '
        '`rejected`',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9354': Sighting(
        reference='adcontextprotocol/adcp#9354',
        state='CLOSED',
        title='feat(reporting): skip ledger_changed for empty first snapshot revisions',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9370': Sighting(
        reference='adcontextprotocol/adcp#9370',
        state='CLOSED',
        title='Specify when a response echoes the served adcp_version',
        seen='2026-12-13',
    ),
    'adcontextprotocol/adcp#9500': Sighting(
        reference='adcontextprotocol/adcp#9500',
        state='OPEN',
        title='Standardise identifiers and domain names on shared types, and drop the regex '
        'lookaheads',
        seen='2026-12-13',
    ),
}


def unverified(
    registry: Mapping[Site, Issue] | None = None,
    verified: Mapping[str, Sighting] | None = None,
) -> tuple[tuple[Site, str], ...]:
    """Every SITE whose upstream issue has no recorded sighting.

    Reading 9's second clause at the site level, which is where an attribution lives.  The
    site AND the reference, because the question a reader of a failure asks is "which issue
    am I being asked to believe in".

    Vacuous while :data:`REGISTRY` is empty, and :func:`unsighted` is the direction that is
    not: an attribution is one way to cite an upstream issue and the repository has others.
    """
    rows = REGISTRY if registry is None else registry
    seen = VERIFIED if verified is None else verified
    return tuple(sorted((site, entry.reference) for site, entry in rows.items() if entry.reference not in seen))


def unsighted(cited: Iterable[str], verified: Mapping[str, Sighting] | None = None) -> tuple[str, ...]:
    """Every reference ``cited`` for which nobody has recorded a look at the tracker.

    The forward direction over the whole population: a reference this repository prints is
    a claim on someone else's backlog, and a claim nobody has checked is the thing reading
    9's "an issue that exists" is about.  ``cited`` is a MEASUREMENT over the tree and is
    never written down here, which is what keeps this from being an allowlist.
    """
    seen = VERIFIED if verified is None else verified
    return tuple(sorted({one for one in cited if one not in seen}))


def unnamed(cited: Iterable[str], verified: Mapping[str, Sighting] | None = None) -> tuple[str, ...]:
    """Every sighting that no citation in ``cited`` names.

    The backward direction, and the reason :data:`VERIFIED` is a registry rather than a
    list: it holds what a citation needs and nothing else, so an entry leaves by this door
    on the day the last sentence that cited it is deleted.
    """
    seen = VERIFIED if verified is None else verified
    names = set(cited)
    return tuple(sorted(ref for ref in seen if ref not in names))


def absent(verified: Mapping[str, Sighting] | None = None) -> tuple[str, ...]:
    """Every reference whose sighting records that the issue DOES NOT EXIST.

    Reading 9's "upstream with an issue that **exists**", read off the record.  A sighting
    is not an admission: ``ABSENT`` is how a look says there is nothing there, and this
    function is what makes recording one a failure rather than a note.
    """
    seen = VERIFIED if verified is None else verified
    return tuple(sorted(ref for ref, one in seen.items() if one.state == "ABSENT"))


def closed(verified: Mapping[str, Sighting] | None = None) -> tuple[str, ...]:
    """Every reference whose sighting records a CLOSED issue.

    Reading 9's decided-by says "a **live** issue", and closed is not absent: an issue
    upstream has settled still exists and a sentence recording what was asked and answered
    is worth keeping.  What may not happen is a DECISION of ours resting on one, so the
    rule its test applies is about which kind of file cites it.
    """
    seen = VERIFIED if verified is None else verified
    return tuple(sorted(ref for ref, one in seen.items() if one.state == "CLOSED"))
