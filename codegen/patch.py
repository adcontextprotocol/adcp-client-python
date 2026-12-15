"""A PATCH SET, and the patched bundle applying one produces.

``docs/plan/rebuild-plan.md`` §1, "A patched bundle is a legitimate input, and the test
is the RECORD": the bundle handed to the compiler may be a patched copy of the published
one, and **a patch is admissible exactly when every patched document's record is
byte-identical to the published document's record.**  That is this module's whole reason
to exist in the SOURCE layer beside :mod:`codegen.bundle`: a patched bundle is an INPUT,
not a compiler decision, so nothing downstream of here learns that a patch was applied.

**What a patch set is.**  New documents, plus a manifest naming the node in each new
document that the sites come to reference.  It is not a forked bundle: the 1,054 published
documents stay where they are and the patch is the upstream diff, literally -- for #8525,
six files and a rewrite rule, reviewable in one sitting.

**MEASURED, and the measurement is this module's own finding.**  Byte-identity does NOT
hold for the extraction #8525 asks upstream for, and the reason is structural rather than a
defect in the patch: ``record`` inlines a reference's target WHOLE, so a site that comes to
reference a TITLED document also takes that document's ``title`` and ``$schema`` into the
record, where the published site had neither.  §1 asks for byte-identity in one sentence
and for a titled document in the next, and the two cannot both hold.  What DOES hold, over
all 1,054 documents, is the condition byte-identity was reached for: no keyword that
decides acceptance differs at any pointer (:func:`seen_by_a_validator`).  Both figures are
reported; which of the two is the admissibility line is the plan's call and not this
module's.

**The one rewrite.**  :func:`rewritten` replaces a subschema with a ``$ref`` to the node
the manifest names, and leaves every other key of that subschema where it was.  It is the
INVERSE of :func:`codegen.bundle.record`, which inlines a reference's target and keeps the
referring node's keys beside it, and the two descend and rebuild by the same pair of
functions (:func:`codegen.bundle.subschemas`, :func:`codegen.bundle.rebuilt`) so they
cannot disagree about which node a pointer names.

**Why the match is so narrow.**  A site is rewritten only when the manifest's node accounts
for every key of it that is not an ANNOTATION, and ``is_an_annotation`` is
:func:`codegen.bundle.record`'s own predicate rather than a list of key names.  Draft-07
IGNORES every sibling of a ``$ref``, so a CONSTRAINING key left beside one is a key the
patched document no longer asserts -- the record would still show it, because ``_beside``
keeps it, and the check would pass over a patch that had quietly widened the protocol.
Requiring the node to account for all of them closes that gap at the only place it can be
closed, which is the match.

**EVERY ENTRY NAMES THE DEFECT IT COMPENSATES FOR AND THE ASK FILED AGAINST IT**, and
:func:`load` and :func:`additions` REFUSE one that does not.
``docs/plan/architecture.md``, "THE JUDGMENT IS DATA, NEVER CODE": *"an entry with no named
defect is not a judgment, it is a preference, and it does not belong in the table"*.  Two
strings per entry rather than one, because they answer different questions -- the defect is
what the bundle does, the ask is where we said so -- and a table whose rows carry only the
second is a list of issue numbers nobody can check against the schema.

**THE ADDITIVE KIND, and its failure clause is the part that is easy to drop.**  An
:class:`Addition` is one published document, one pointer and one keyword: *"where extraction
is wrong -- a structure stated once that merely wants naming -- the override adds the
keyword in place"*.  It inherits every property of the extraction and replaces exactly one,
because it has no document of its own for :func:`load`'s refusal to range over:

* an extraction FAILS the day its ask lands because the published bundle comes to hold the
  document the manifest names;
* an addition fails the day its ask lands because **the node comes to carry the keyword
  itself**, and :func:`additions` raises there rather than overwriting.  An additive
  override that silently won over a published value is the one form of this mechanism that
  could outlive its cause invisibly, and it would do so while looking like success.

**AN ADDITION THAT ADDS AN ANNOTATION IS ADMISSIBLE BECAUSE ITS PROOF IS FREE**, by the
same predicate the record check reads.  §1's admissibility line is byte-identity and an
addition moves the record by exactly the annotation it adds, so what holds for it is the
condition byte-identity was reached for (:func:`seen_by_a_validator`) -- and for an
annotation that condition is empty BY CONSTRUCTION, because the keyword decides no
acceptance anywhere.  That path is unchanged and it keeps its cheaper proof.

**AND AN ADDITION MAY ALSO ASSERT, IN WHICH CASE THE EVIDENCE IS DIRECTION AND NOT
IDENTITY** (``docs/plan/rebuild-plan.md`` §8, "AN OVERRIDE MAY ASSERT, AND WHAT MAKES IT
ADMISSIBLE IS THE DIRECTION").  An asserting entry changes what the document accepts, which
is the whole reason to write one, so byte-identity of the validator's view is not available
to it and the refusal that used to read *"this keyword decides acceptance, so adding it
forks the protocol"* was refusing the kind rather than the direction.  What replaces it:

* **it may only NARROW**, and the set it removes must be one the emitted class already
  refuses, so the patch closes the gap in the DOCUMENT's favour;
* **the proof is a VALUE** the entry carries (``narrows``), admitted by the published
  document and refused by the patched one -- *"an asserting entry is a schema defect written
  down with a value attached, and the value is what distinguishes it from an opinion"*;
* **a widening assertion is refused outright** and the refusal names the value that proves
  it widens (:func:`_direction`), because a compiler that cannot represent a constraint
  could otherwise delete the constraint and report agreement.

The expiry clause is untouched by all of it, with ONE exception that strengthens it rather
than weakening it: the published node already stating the keyword is an entry to DELETE and
never a value to overwrite, and an entry APPENDING a conjunct to an ``allOf`` is graded by
the WITNESS's admission instead (:data:`APPENDABLE`, :func:`appends`, :func:`additions`).
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

from codegen import bundle, keywords, store

#: The manifest's filename inside a patch set directory.
MANIFEST = "manifest.json"
#: The directory inside a patch set holding the new documents, laid out at the paths they
#: take in the bundle.
DOCUMENTS = "documents"

#: **THE SUFFIX OF THE RECORD THAT STANDS BESIDE A BUNDLE DIRECTORY**, published or patched.
#:
#: ``docs/plan/architecture.md``, under "AND A BUNDLE DIRECTORY MUST SAY WHETHER IT IS
#: PATCHED, BECAUSE A CALLER CANNOT TELL": *the patched directory carries its own record of
#: what was applied, and applying the same set again is a no-op that says so.*
#:
#: **BESIDE THE DIRECTORY AND NEVER INSIDE IT.**  ``bundle.portable`` enumerates
#: ``bundle.rglob("*.json")``, so a record written under the bundle root would be a
#: DOCUMENT -- compiled, graded and counted among the 1,625.  The published bundles already
#: spell it this way (``schemas/cache/3.2.provenance.json``), and ``tests/provenance.py``
#: takes this constant rather than restating it: a convention spelled twice is tested by how
#: many readers obey it, which is a count that only ever goes down.
RECORD_SUFFIX = ".provenance.json"

#: **AN ADDITION'S DECLARATION THAT ITS DOCUMENT IS NEWER THAN SOME BUNDLE THE BUILD IS
#: APPLIED TO**, and the keyword that document states it with.
#:
#: ``BUILD`` is ONE table and this repository pins TWO bundles, so an entry against a
#: document only the newer one holds has to say so or :func:`additions` reads it as a
#: manifest naming a node that is not there.  The value is the DOCUMENT's own
#: ``x-added-in`` -- the bundle version that introduced it -- so the declaration is a fact
#: about the schema and not a switch about which bundles to skip, and it is COMPARED
#: against the document at every bundle that holds it (:func:`additions`).
#:
#: ``trust/v1/trust.json`` is the first and the reason it exists: ``x-added-in: 3.3.0``,
#: ``x-status: experimental``, held by ``schemas/cache/3.3`` and by no 3.2 release, while
#: ``tests_emit/fresh.py``, ``./verify`` and ``./check`` all still read 3.2.  An entry
#: declaring NOTHING is refused exactly as it always was, which is every entry of every set
#: written before this one.
ADDED_IN = "added_in"
ADDED_IN_KEYWORD = "x-added-in"

#: **A REPLACEMENT'S DECLARATION OF THE PUBLISHED DOCUMENT IT WAS AUTHORED AGAINST**, as the
#: digest :func:`published_digest` takes of that document.
#:
#: **THE DISCIPLINE THIS NAME IS, AND WHAT ITS ABSENCE COST, MEASURED 2026-12-09 ON THE
#: 3.2 -> 3.3 BUMP.**  A replacement is a WHOLE FILE that :func:`apply` copies over the
#: published document, and each of this repository's was made by taking the published text
#: of bundle 3.2, editing the part the entry's ``defect`` names, and saving the result.  The
#: build then moved to 3.3, where upstream had improved the same documents -- so the copy
#: put 3.2's text back and **discarded upstream's 3.3 work along with the bit we meant to
#: change**.  :func:`survey.patch_acceptance`, over both bundles, counted the witnesses each
#: replacement MOVED:
#:
#: ========================================================= ============ ==============
#: document                                                   on 3.2       on 3.3
#: ========================================================= ============ ==============
#: ``media-buy/get-reporting-status-response.json``           0 of 13,109  1,635 of 15,999
#: ``core/assets/asset-union.json``                           0 of 44,722  321 of 38,497
#: ``core/reporting-reliability-statistics.json``             0 of 354     1 of 356
#: ========================================================= ============ ==============
#:
#: Every one of those movements is upstream's own edit being reverted: 3.3 opened five closed
#: objects, added a ``maxItems`` and two ``maxLength``, relaxed an ``attestation_uri``
#: pattern, and added a whole ``video_brief`` asset branch, and our files said none of it.
#:
#: **AND :func:`replacements`' EXPIRY CLAUSE COULD NOT SEE IT, which is why this is a second
#: declaration and not a tightening of the first.**  That clause fires on BYTE EQUALITY
#: between the carried file and the published one, so a file differing for the WRONG reasons
#: is indistinguishable from one differing for the right ones -- both simply differ.  The
#: digest is the missing half: it says WHICH published text the difference was computed
#: against, so a bundle bump fails the build by name instead of silently reverting.
#:
#: **A LIST, because one carried file can be the authored text of SEVERAL published
#: documents.**  Where two bundles' copies of a document differ only in the publication base
#: -- ``core/app-item.json`` between 3.2 and 3.3 is exactly that, and
#: :func:`rebased` re-spells it automatically -- the same file is authored against both, and
#: the entry names both digests.  Where they differ in a STATEMENT, the file is authored
#: against one of them and the other is a re-authoring owed.
AUTHORED_AGAINST = "authored_against"

#: **THE PATCH SETS THE BUILD APPLIES, in the order they are applied** -- paths relative to
#: the checkout, which is where a patch set lives.
#:
#: This is the one declaration of it, and :func:`for_build` is the one way to the bundle a
#: run reads.  **Measured before this existed: ``grep 'patch.apply\\|patch.additions'
#: codegen/*.py`` matched NOTHING** -- this module was read by two test files and by no
#: compile path, ``codegen/__main__`` read the published bundle raw, and the override table
#: was therefore measured, written, reviewed and consumed by nothing.  An override the
#: emitter never sees compensates for no defect.
#:
#: **A TUPLE AND NOT A PATH, because the two kinds compose**: ``patches/8525`` extracts and
#: ``patches/8735`` annotates, each is applied to the output of the one before it, and
#: :func:`load`'s and :func:`additions`' refusals then range over the bundle as the previous
#: set left it -- so a set whose ask has landed upstream breaks the BUILD and not a test.
#:
#: **THE EXTRACTIONS ARE FIRST AND THEY ARE WHERE A CLASS MOVES.**  An addition adds an
#: annotation, so it can move a NAME; an extraction adds a document and rewrites each
#: matching site to ``$ref`` it, so it moves a class from the site to the new document and
#: turns every other site into an import.  ``patches/8525`` carries five such documents and
#: none of them was in the bundle any run read: the whole point of the set -- "extraction
#: gives the structure a document path, which IS its name" -- had never reached the tree.
#:
#: **AND ``patches/ejmg`` IS LAST BECAUSE IT ASSERTS, which is the one ordering constraint
#: its kind has.**  It is the first set of the table whose entries change what a document
#: accepts (``adcp-client-python-ejmg``: pin the task-level ``status`` on every branch of a
#: response union that already pins it on another branch), so each entry's direction is
#: proved against the bundle the two sets BEFORE it produce -- which is what ``additions``
#: reads and what the 18 entries were screened against. Moving it earlier would prove the
#: direction against a bundle no run reads.
#: ``patches/renders-untitled-branch`` is LAST for the reason the paragraph above gives about
#: ``ejmg``: it states a keyword at a node the three sets before it do not touch, so its
#: entry is proved against the bundle those produce. It is one ``title``, and the owner's
#: ruling of 2026-11-23 -- "NO ordinal names, period" -- is what makes it the only available
#: repair for ``core/format.json``'s unresolvable collision rather than one of two.
#: **A REPLACEMENT'S CONSTRAINT IS "AFTER EVERY SET THAT EDITS ITS OWN DOCUMENT", AND
#: "LAST" WAS ONLY EVER A PROXY FOR IT.**  A replacement states the document's whole text,
#: so an entry of ANOTHER set landing on a pointer of that document before it would be
#: discarded without a word -- the file is copied over, not merged.  That is the hazard, and
#: it is about ONE DOCUMENT rather than about position.
#:
#: **THE PROXY BROKE BECAUSE FOUR SETS NOW CARRY REPLACEMENTS AND ONLY ONE CAN BE LAST.**
#: ``patches/9267``, ``patches/9302``, ``patches/9354`` and
#: ``patches/reliability-evidence-example`` each replace a document; the three paragraphs
#: above assert in turn that ``ejmg``, ``renders-untitled-branch`` and ``9267`` are each
#: "LAST", which cannot all be true and stopped being true of ``9267`` the moment ``9302``
#: was appended.  ``tests_emit/test_patch_9267.py`` read the proxy literally
#: (``PATCH_SET.name in patch.BUILD[-1]``) and went red on a position that costs nothing.
#:
#: **MEASURED 2026-12-06, over ``patches/*/manifest.json`` and :func:`codegen.bundle.read`:
#: THE FOUR REPLACED DOCUMENTS ARE PAIRWISE DISJOINT, and no set of the BUILD edits a
#: document another set replaces.**  So the order below satisfies the real constraint at all
#: four, every replacement's text is the published text it was proved against whatever its
#: position, and moving ``9267`` to the end would change no byte of the patched bundle --
#: churn in place of the gate, which is why the clause was re-stated as the constraint
#: instead.  The replaced documents:
#:
#: ===================================== =========================================
#: set                                   the document it states whole
#: ===================================== =========================================
#: ``patches/9267``                      ``media-buy/get-reporting-status-response.json``
#: ``patches/9302``                      ``core/assets/asset-union.json``,
#:                                       ``media-buy/get-products-response.json``
#: ``patches/9354``                      ``core/app-item.json``
#: ``patches/reliability-evidence-example`` ``core/reporting-reliability-statistics.json``
#: ===================================== =========================================
#:
#: ``patches/ejmg``'s manifest mentions ``media-buy/get-reporting-status-response.json`` in
#: **34** entries, which reads as a collision and is not one: all 34 are prose in
#: ``why_this_value`` and every one of them targets a DIFFERENT document -- the entries whose
#: own ``document`` is this one number **zero**.  And the sets before ``9267`` leave the
#: document byte-identical to the published one, so the replacement's text is the published
#: text transposed, which is the configuration its proof was taken in
#: (``survey/patch_acceptance.py``, 13,109 instances put to both texts, 0 verdict changes).
BUILD = (
    "patches/8525",
    "patches/8735",
    "patches/ejmg",
    "patches/renders-untitled-branch",
    "patches/9267",
    "patches/9302",
    "patches/9354",
    "patches/reliability-evidence-example",
    "patches/branch-status-const",
    #: **`patches/trust-untitled-enum-branches` WAS HERE AND IS DELETED, because its ask
    #: cannot be satisfied by a title.**  Its three entries titled
    #: ``trust/v1/trust.json#/definitions/{role,scope,grant_source}/anyOf/N`` so that "the
    #: public word is the document's and not a fall-back derived from its ``type``".  There is
    #: no word either way: each node is a SCALAR branch (``type`` + ``enum``) of an ``anyOf``,
    #: so ``union.states_a_scalar_instance`` holds, D2 gives the root a module-level
    #: ``Annotated`` alias, and no branch class is declared for a title to name.  The set
    #: applied cleanly and changed nothing in the emitted tree --
    #: ``tests_emit/test_a_patch_set_reaches_the_tree.py`` is the gate that says so, and an
    #: inert set is the defect that file exists for.
    #:
    #: **The subject is real and the repair is a different one.**
    #: ``#/definitions/role`` is already ``anyOf: [namespaced token NOT ``^adcp:``,
    #: enum of eight ``adcp:`` values]`` -- the protocol's own open-vocabulary shape, and the
    #: model `patches/extensible-enums-oneof` follows.  Naming its halves is the
    #: collect-define-compose work of giving that union named member TYPES, not an annotation
    #: at a position that declares nothing.
    #: **ONE `title`, ON A SUBJECT THAT OTHERWISE HAS ONLY A KEY.**
    #: `protocol/get-adcp-capabilities-response.json#/properties/account` is an untitled
    #: inline object -- NOT a `$ref` to `core/account.json` -- describing "Account
    #: management capabilities", and its properties are capability declarations
    #: (`supported_billing`, `required_for_products`, `agent_onboarding`) that no account
    #: record carries.  Upstream's generator resolves the collision the other way and spells
    #: this block `Account`, which is also its word for the account itself: one word, two
    #: subjects.
    #:
    #: **AN ADDITION AND NOT AN EXTRACTION, and the difference is what MOVES.**  Extracting
    #: the block into its own titled document also works and was measured -- but it relocates
    #: the subject, and the compatibility join keys on `(document, pointer)`, so 22 of
    #: upstream's words went `BOUND -> DOCUMENT-NO-WORD-NO-IDENTITY` and two needed mapping
    #: rows no key could write.  An addition leaves the address alone: the node keeps its
    #: pointer, every word bound there keeps its key, and what changes is one annotation.
    #: `lower.names.Property` reading its own `title` is what makes that enough.
    "patches/capabilities-account-title",
    #: **AN OPEN VOCABULARY, SAID IN DRAFT-07 INSTEAD OF IN A NAMESPACE A VALIDATOR IGNORES.**
    #: Three documents state `enum` beside `x-extensible: true` and an `x-pattern`, and their
    #: own descriptions require the open half -- two of them normatively: *"Receivers MUST
    #: accept unknown values and fall back to message and url"*.  Both extension keys are
    #: ignored by every draft-07 validator, so the accepted set was the closed `enum` alone
    #: and a receiver obeying the MUST violated the schema.  Each root becomes
    #: `oneOf: [{enum: [...]}, {pattern: ..., not: {enum: [...]}}]`.
    #:
    #: **THE `not` IS LOAD-BEARING:** every `x-pattern` in this bundle also matches its own
    #: enum's members, so without it a KNOWN value satisfies both branches and `oneOf`'s
    #: exactly-one rule refuses it.  With it the branches are disjoint, which is also what the
    #: union contract needs for a payload to select one branch.
    #:
    #: **AND IT IS THE ONE SET OF THIS TABLE THAT IS NOT ACCEPTANCE-PRESERVING, BY DESIGN** --
    #: the widening IS the repair.  Measured 2026-12-10,
    #: `python -m survey patch_acceptance --set patches/extensible-enums-oneof`: 509 instances
    #: put to both texts, **9 changed verdict, every one `refused on enum -> admitted`, and 0
    #: in the narrowing direction**.  Witnesses through `jsonschema` itself: `automotive` and
    #: `media_entertainment.podcasts` admitted by both, `spotify_custom_x` refused by the
    #: published text and admitted by the patched one, `Bad Value!` / `CAPS` / `9bad` refused
    #: by both.
    #:
    #: `enums/agent-onboarding-requirement-kind.json` and `enums/media-buy-action-mode.json`
    #: state `x-extensible` with NO `x-pattern`, so nothing bounds their open half and there is
    #: no second branch to write until the protocol states one.  They stay closed.
    "patches/extensible-enums-oneof",
    #: **THREE UNTITLED `setup` OBJECTS, AND UPSTREAM SPELLS ALL THREE `Setup`.**  Measured:
    #: `core/account.json#/properties/setup` and
    #: `account/sync-accounts-response.json#/oneOf/0/properties/accounts/items/properties/setup`
    #: state the SAME shape (`url, message, expires_at, waiting_on, kind`) -- an account's
    #: activation posture, stated inline twice rather than referenced -- while
    #: `media-buy/sync-event-sources-response.json#/.../event_sources/items/properties/setup`
    #: states `snippet, snippet_type, instructions`, which is an implementation snippet and a
    #: different subject sharing only the key.  None carries a `title`, so §4 names each from
    #: its key and `adcp.types.Setup` had several claimants: the writer refused to choose and
    #: the word went unpublished, which is why `tests/test_account_v3_wire.py` could not import
    #: it.  Each title is the node's own description's words.
    #:
    #: **THE TWO ACCOUNT NODES REMAIN TWO CLASSES, and a title cannot change that** -- they are
    #: one subject stated at two positions, so the dedup is an EXTRACTION into one document and
    #: not a naming question.  Titling them distinctly is what stops the collision; collapsing
    #: them to one entity is the separate repair.
    "patches/setup-untitled-objects",
    #: **AN UNTITLED OBJECT WHOSE KEY CHAIN IS A WORD THE ENCLOSING UNION ALSO DERIVES.**
    #: `core/targeting.json#/properties/geo_proximity/items/properties/geometry` is a GeoJSON
    #: geometry (`type: Polygon|MultiPolygon`, `coordinates`) and states no `title`, so §4
    #: names it from its chain -- and `geo_proximity/items` is a `oneOf` one of whose branches
    #: derives the same `TargetingOverlayGeoProximityItemGeometry`.  Two declarations of one
    #: domain wanted one word, which `tests_emit/test_the_domain_surface.py` refuses on §1's
    #: behalf ("ONCE means one name on the whole surface, not one per domain").  The title is
    #: the node's own description's words and gives it a one-segment chain of its own.
    "patches/proximity-geometry-title",
    #: **THREE LOOKAHEADS DROPPED AND THE CANONICAL DOMAIN TYPE REUSED.**  Each lookahead
    #: states what a keyword beside it already states, compensates for one language's regex
    #: runtime, or puts PATH semantics on an identifier -- and each makes its own value
    #: undrawable, which is how the harness found them: it could build no instance of
    #: `core/identifier.json`, `trust/v1/trust.json#/definitions/{grant,acknowledgement}`,
    #: `core/reporting-subscription.json` or its state document, and 11 of the 15 documents
    #: behind the harness's 17 reds reached the first of those by reference.
    #:
    #: * `subscription_id`'s `(?!\.{1,2}$)` forbids the value being `.` or `..` -- a weaker
    #:   copy of a rule the SAME document states properly on `destination.path_template`,
    #:   which excludes those as path SEGMENTS anywhere. An ID is not a path;
    #: * `core/identifier.json`'s `$(?![\s\S])` compensates for Python's `re`, where `$`
    #:   matches before a trailing newline. ECMA-262 -- which JSON Schema nominates for
    #:   `pattern` -- already means absolute end, so the protocol was carrying one runtime's
    #:   defect;
    #: * `trust/v1/trust.json#/definitions/domain`'s `(?=.{1,253}$)` restates the
    #:   `maxLength: 253` on the same node.
    #:
    #: **AND THE DOMAIN REUSE IS ACCEPTANCE-PRESERVING BY MEASUREMENT, not by assertion.**
    #: `core/domain-name.json` exists (`patches/8525` extracted it, 48 sites reference it) and
    #: five sites restate it anyway, with FIVE DIFFERENT accepted sets -- one admits a bare
    #: `localhost`, one admits `a..b`, two require an alphabetic TLD, one admits a `*.`
    #: wildcard. Over 40,000 generated strings plus hand cases, four of them admit a STRICT
    #: SUBSET of the canonical type, so each becomes that type conjoined with its own
    #: narrowing and no accepted value moves. The wildcard site is left alone: `*.example.com`
    #: is outside the canonical type, so referencing it there NARROWS the document.
    #:
    #: Three sites that merely look like domains are left alone too, because they are other
    #: subjects: `core/account.json`'s `reporting_bucket` (which admits `a..b`),
    #: `core/experimental-feature-id.json` (underscores) and `enums/advertiser-industry.json`
    #: (the extension vocabulary `patches/extensible-enums-oneof` states).
    "patches/standard-string-types",
)


def record_path(bundle_dir: Path) -> Path:
    """The record that stands beside ``bundle_dir``: ``<bundle_dir><RECORD_SUFFIX>``.

    One spelling of the convention, for both kinds of bundle.  ``tests/provenance.py``
    reads the published bundles' records through this function and :func:`for_build`
    materialises the patched one's beside the directory it names.
    """
    return bundle_dir.with_name(f"{bundle_dir.name}{RECORD_SUFFIX}")


def record_beside(bundle_dir: Path) -> dict | None:
    """The record beside ``bundle_dir``, parsed, or ``None`` where there is none.

    ``None`` and not a raise, because a bundle with no record is the ordinary case for
    every bundle assembled in a test: the suite builds two-document directories in
    ``tmp_path`` and patches them, and requiring a record of those would make this
    mechanism a tax on every fixture rather than a reading of the two bundles that are
    shipped.  What a missing record costs is stated at :func:`sets_applied`.
    """
    path = record_path(bundle_dir)
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def sets_applied(bundle_dir: Path) -> tuple[str, ...] | None:
    """**The patch sets ``bundle_dir`` ALREADY HOLDS, read off the record beside it**, or
    ``None`` where no record says.

    This is the reading the architecture rule exists for.  A published bundle and the
    directory :func:`for_build` materialises are both *a directory of documents*: before
    this function there was nothing to ask, so :func:`for_build` applied the table to
    whatever it was handed and the second application raised :func:`load`'s *"the published
    bundle already holds it"* -- **the expiry refusal, firing for a reason that is not
    expiry.**  Three readers got that wrong in one day (``adcp-client-python-ywff``,
    ``adcp-client-python-qzx.17``, and a re-emit of my own), which is an interface inviting
    the error rather than three careless callers.

    ``None`` is *"no record says"* and is treated as a published bundle, which is what it
    was before this existed.  A published bundle's own record (``schemas/cache/3.2.
    provenance.json``) states no ``applied`` key and reads ``None`` here too -- the key's
    ABSENCE is the statement, so the two shipped records needed no edit and a bundle that
    has been patched cannot be mistaken for one that has not.
    """
    record = record_beside(bundle_dir)
    if record is None or "applied" not in record:
        return None
    return tuple(str(name) for name in record["applied"])


def _ground_of(source: Path) -> dict | None:
    """The PUBLISHED bundle's own record, as reached from ``source`` -- which may itself be a
    patched step of the same build, in which case it already carries the answer forward.

    ``None`` is *"not groundable"*: ``source`` is a bundle with no record of its own, or a
    patched copy of one.  Said once here because both writers of a patched record need it and
    the two must not disagree about what grounds a bundle.
    """
    beside = record_beside(source)
    if sets_applied(source) is None:
        return beside
    beside = beside or {}
    if not beside.get("grounded"):
        return None
    return {
        "bundle": beside.get("published"),
        "digest": beside.get("published_digest"),
        "upstream": beside.get("upstream"),
    }


def _a_patched_record(ground: dict | None, applied: Sequence[str]) -> dict:
    """What the record beside a patched directory says, as a function of its inputs alone.

    **ONE RECORD, BOTH JOBS**, which is the rule's last clause: *"the reading that makes a
    bundle groundable -- the record beside it naming its upstream state -- is the same
    record doing both jobs."*  So this states what was applied AND carries the published
    bundle's own upstream state forward, by REFERENCE to the record beside it rather than by
    re-deriving it: the ``digest`` here is the digest that record states, and
    ``tests/test_a_bundle_states_which_upstream_it_is.py`` is what keeps that claim a fact
    about the bytes rather than a decoration.  Re-digesting 125 MB to copy a gated figure
    would buy nothing and would be paid on every cold build.

    **A FUNCTION OF ITS INPUTS AND NOT OF THE DIRECTORY IT SITS BESIDE**, which is what makes
    it safe to rename: :func:`for_build` stages a patched bundle under a temporary name and
    ``os.replace``\\ s it onto its key, and a record naming its own directory would be wrong
    for half of that. The directory's name is already a digest of these same inputs, so
    stating it here would be a second, staler copy of the answer.

    **AND THE PUBLISHED BUNDLE IS NAMED THE WAY ITS OWN RECORD NAMES IT**, which is the
    checkout-relative spelling ``store.key`` normalises to -- taken from the record rather
    than re-derived, so the two cannot drift and this module needs no second normalisation
    of a path.  ``grounded`` is false where the published bundle carries no record at all --
    a patched copy of a fixture, which is groundable in nothing and says so rather than
    reading as upstream-less.

    **``applied`` IS CUMULATIVE, because the sets compose.**  ``apply`` is called once per set
    over the output of the one before it, so each step's record states every set applied so
    far and the LAST step's record is the whole BUILD's.  ``patch_set_digest`` ranges over
    that cumulative list, which is exactly the digest :func:`for_build` keys the directory
    on, so the record and the directory's name are a function of one thing.

    **TWO WRITERS AND ONE DERIVATION**, which is why ``ground`` is an argument rather than a
    path to read: :func:`apply` writes a step's record and :func:`for_build` writes a missing
    one back beside a directory it finds already built, and the two reach the published
    bundle differently (:func:`_ground_of`) while owing the same answer.
    """
    named = (ground or {}).get("bundle")
    return {
        "patched": True,
        "applied": list(applied),
        "patch_set_digest": _patch_set_digest([Path(name) for name in applied]),
        "published": named,
        "grounded": ground is not None,
        "published_digest": (ground or {}).get("digest"),
        "upstream": (ground or {}).get("upstream"),
        "says": (
            f"This directory is {named or 'a bundle carrying no provenance record'} with "
            f"{', '.join(applied)} already applied. Applying the same sets again is a "
            "no-op; applying one of them again is a DOUBLE APPLICATION and is refused "
            "here, not by the expiry rule -- which means only that an override's defect "
            "is gone."
        ),
    }


def _patch_set_digest(sets: Sequence[Path]) -> str:
    """A digest over every file of every patch set, path and bytes alike.

    The patched bundle is a function of the published bundle, these files, and the code that
    applies them; :func:`for_build` keys on all three and this is the middle one.  The PATH
    is in the digest beside the bytes, so adding an empty file changes the answer and
    renaming one does too -- ``store.compiler_digest``'s own rule, for the same reason.
    """
    h = hashlib.sha256()
    for patch_set in sets:
        for path in sorted(patch_set.rglob("*")):
            if not path.is_file():
                continue
            h.update(path.relative_to(patch_set).as_posix().encode())
            h.update(path.read_bytes())
    return h.hexdigest()


def crossable(sets: Sequence[str] = BUILD) -> tuple[str, ...]:
    """The sets of ``sets`` that can reach a bundle OTHER than the one they were authored
    against: the ones carrying no whole-file replacement.

    **A REPLACEMENT CANNOT CROSS A BUNDLE, AND THAT REFUSAL IS THE POINT.** A replacement
    is a whole file computed from ONE published text, so :func:`_authored_against` refuses
    it by digest against any other -- which means ``for_build(<another bundle>)`` with the
    whole :data:`BUILD` raises before its caller does anything. That is correct when the
    caller is building the SDK and an obstacle only when it is MATERIALISING A SECOND
    BUNDLE for a census, where what is wanted is every set that still applies.

    Derived from each manifest rather than listed, so a set that gains or loses a
    replacement moves itself. ``tests_emit.fresh.CROSSABLE`` is this, and
    ``survey/census_rounds.py`` asked for the whole ``BUILD`` against ``schemas/cache/3.2``
    and so could not be imported at all -- which
    ``tests/test_every_instrument_imports.py`` reports as "an instrument nobody can import
    is a question nobody can answer".
    """
    return tuple(
        name
        for name in sets
        if not json.loads((Path(name) / MANIFEST).read_text()).get("replacements")
    )


def for_build(published: Path, sets: Sequence[str] = BUILD) -> Path:
    """**The bundle a RUN reads: ``published`` with every patch set of ``sets`` applied.**

    ``docs/plan/rebuild-plan.md`` §1, "A patched bundle is a legitimate input": the patch is
    an INPUT and not a compiler decision, so this is the one seam between the published
    bundle and everything downstream, and nothing downstream learns a patch was applied.
    Every entry point goes through it -- ``codegen.__main__``, ``./check``,
    ``tests/fresh.py`` and ``tests/test_emit.py`` -- so **there is one patched bundle and
    not one per reader.**  Two readers of two bundles would report two sets of figures over
    two different inputs, which is exactly the defect of a patch set applied only in a test.

    **MATERIALISED ON DISK AND KEYED ON WHAT IT IS A FUNCTION OF**, because every reader
    downstream takes a bundle DIRECTORY -- ``bundle.read`` opens files, ``bundle.portable``
    walks them -- and an in-memory overlay would be a second reading of the bundle that the
    record check could not range over.  The key is ``store.key``'s, which already covers the
    compiler's own source and the published bundle's name, plus a digest of the patch set's
    files (:func:`_patch_set_digest`); so an edit to the override table moves the directory,
    there is nothing to invalidate by hand, and the compile store beneath keys on this
    directory's own path and cannot be handed a compile of the other bundle.

    **An EMPTY ``sets`` is ``published`` itself**, unmaterialised: a caller that applies no
    patch is reading the published bundle, and copying it to say so would be 125 MB of
    answer to a question nobody asked.

    **AND THE SAME SETS APPLIED TO AN ALREADY-PATCHED DIRECTORY IS A NO-OP THAT SAYS SO**
    (``docs/plan/architecture.md``, "AND A BUNDLE DIRECTORY MUST SAY WHETHER IT IS PATCHED,
    BECAUSE A CALLER CANNOT TELL"; ``adcp-client-python-ywff``, ``adcp-client-python-qzx.17``).
    ``sets`` is part of the BUILD and the bundle is an ARGUMENT, so this function applied the
    table to whatever it was handed -- and handed its own OUTPUT it applied the table twice
    and raised :func:`load`'s *"the published bundle already holds it"*, which is the EXPIRY
    rule's sentence about a defect upstream has fixed.  One refusal with two meanings means
    neither, and three readers decided it wrong in one day.  So the question is now asked of
    the VALUE: :func:`sets_applied` reads the record beside the directory, and a directory
    that already holds exactly these sets is returned unchanged.

    **A DIFFERENT set against a patched directory RAISES, and the message is about the
    double application.**  There is no reading under which stacking a second table onto a
    materialisation is what a caller meant -- ``sets`` composes HERE, in one derivation, so
    a caller wanting both names both -- and a refusal that stays silent about the real cause
    is how this defect lasted.

    Written to a staging directory and renamed, because two xdist workers race for the same
    key and a half-copied bundle read by a sibling would be a document set with holes rather
    than a miss.  A rename onto an existing directory is not atomic, so the loser of the
    race keeps its own copy and discards it -- the worst a race costs is 0.8 s and 125 MB,
    never a different answer.

    **THE RECORD TRAVELS BEFORE THE DIRECTORY IT DESCRIBES**, which is the one ordering that
    makes the reading above safe under that race: a sibling worker polls ``at.is_dir()``, so
    a directory that arrived before its record would be read as PUBLISHED for as long as the
    gap lasted, and that is the exact state this function exists to make unobservable.  The
    record is a file, so ``os.replace`` of it IS atomic, and it is a function of the inputs
    alone (:func:`_a_patched_record`) -- so the loser of the race overwrites the
    winner's with identical bytes.
    """
    held = [Path(name) for name in sets]
    done = sets_applied(published)
    if done is not None:
        if done == tuple(str(name) for name in sets):
            return published
        raise ValueError(
            f"{published} is already a patched bundle: the record beside it says "
            f"{', '.join(done) or '(nothing)'} was applied to "
            f"{(record_beside(published) or {}).get('published')}, and this asks for "
            f"{', '.join(str(name) for name in sets) or '(nothing)'}. Applying a set to a "
            "patched directory is a DOUBLE APPLICATION, not an expiry -- name the PUBLISHED "
            "bundle, which is what a --bundle argument is, and let one derivation apply the "
            "whole BUILD"
        )
    if not held:
        return published
    key = store.key(published, (_patch_set_digest(held),))
    at = store.CACHE_ROOT / "patched-bundle" / key
    at.parent.mkdir(parents=True, exist_ok=True)
    if not at.is_dir():
        # Asked only on a MISS, where a 25-minute patch is about to run, so the cost of one
        # `iterdir` is not worth measuring beside it.
        reclaim(at.parent)
        staged = at.with_name(f"{key}.{os.getpid()}.tmp")
        source = published
        for index, patch_set in enumerate(held):
            step = staged if index == len(held) - 1 else Path(f"{staged}.{index}")
            apply(source, patch_set, step)
            source = step
        os.replace(record_path(staged), record_path(at))
        try:
            os.replace(staged, at)
        except OSError:
            shutil.rmtree(staged, ignore_errors=True)
        for index in range(len(held) - 1):
            shutil.rmtree(f"{staged}.{index}", ignore_errors=True)
            record_path(Path(f"{staged}.{index}")).unlink(missing_ok=True)
    elif not record_path(at).is_file():
        # **THE RECORD IS WRITTEN BACK RATHER THAN MISSED**, because the invariant this
        # function now rests on is *"the directory exists, so the record does"* -- and a
        # directory built here is the only thing that can be at this key, so what it holds is
        # known without reading it.  Without this line a record deleted by hand would leave
        # the directory indistinguishable from a published bundle again, which is one
        # ``rm`` between here and the defect.  The derivation is the same one.
        record_path(at).write_text(
            json.dumps(
                _a_patched_record(_ground_of(published), [str(name) for name in sets]), indent=2
            )
            + "\n"
        )
    return at


#: A staged entry of the patched-bundle store, as ``<key>.<pid>.tmp`` with an optional
#: ``.<step>`` for an intermediate set and an optional record suffix.
_STAGED = re.compile(r"^[0-9a-f]{64}\.(\d+)\.tmp(\.\d+)?(\..*)?$")


def reclaim(where: Path) -> int:
    """Remove staged entries of ``where`` whose writing process is gone, and say how many.

    **AN INTERRUPTED PATCH LEAVES EVERY STEP IT HAD BUILT.**  :func:`BUILD` stages
    ``<key>.<pid>.tmp`` plus one directory per intermediate set, and removes the
    intermediates only after the final ``os.replace``. A killed suite, a timeout or a crash
    skips all of that, and nothing else reclaims it. Measured 2026-12-12 over
    ``.adcp-cache/patched-bundle``: **1,718 of 1,941 entries were abandoned, 106.0 GiB**,
    against 223 real ones -- and the root filesystem filling is what makes an unrelated test
    fail with `No space left on device`, three times in one day.

    THE PID IN THE NAME IS THE TEST, which is why this needs no scheduled job and no age
    rule. An age rule is wrong here: a legitimate emission holds a staged entry for 25
    minutes. A process that is gone cannot be holding one, and PID reuse only ever makes
    this KEEP an entry, never remove a live one.

    Swept over the whole directory and not this key's siblings alone, because the key moves
    whenever the compiler does (``store.compiler_digest``) and the abandoned entries are
    therefore under keys no run asks for again.

    Every failure is swallowed: reclaiming is housekeeping, and a store that cannot be tidied
    must still serve the build.
    """
    freed = 0
    try:
        entries = sorted(where.iterdir())
    except OSError:
        return 0
    for entry in entries:
        found = _STAGED.match(entry.name)
        if not found or Path(f"/proc/{int(found.group(1))}").exists():
            continue
        try:
            if entry.is_dir():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
            freed += 1
        except OSError:
            continue
    return freed


class Extraction(NamedTuple):
    """One repeated subschema, the document it moves into, and where the sites point.

    ``subschema`` is READ from the new document at ``pointer`` and is never written in the
    manifest, so the thing the sites must match and the thing they resolve to are one
    object.  A manifest that stated it separately would be a second copy of the patch, and
    a patch whose two copies drifted would pass the record check at the sites it still
    matched and silently skip the rest.

    ``apart`` is the one thing a walk cannot decide: a site whose SHAPE matches and whose
    MEANING does not.  ``^[A-Z]{3}$`` is a currency code at 83 sites and an IATA airport
    code at two, and a document named for one of those asserts, at the other, something
    the bundle never said.  So the exclusions are written down, each with the reason the
    reviewer needs, and :func:`load` refuses one that matches nothing -- a stale exclusion
    would silently widen the patch the day the site it named moved.
    """

    #: Bundle-relative path of the new document.
    document: str
    #: JSON Pointer into that document naming the node the sites reference; ``""`` is its
    #: root.
    pointer: str
    #: The ``$ref`` URI the sites are given, in the published bundle's own spelling.
    uri: str
    #: The node at ``pointer``.
    subschema: dict
    #: ``(document, pointer)`` of each shape-matching site that means something else.
    apart: frozenset[tuple[str, str]]
    #: **What the BUNDLE does that this entry compensates for**, as a sentence about the
    #: published documents.  The module docstring's rule, and :func:`load` refuses an entry
    #: stating none.
    defect: str = ""
    #: **Where we said so**: the ask filed against the defect.
    ask: str = ""


class Dissent(NamedTuple):
    """One absolute reference whose base URI is not the one its bundle publishes under.

    Named rather than counted, because a count is a majority vote and a majority vote is
    exactly how the SECOND such reference would arrive unseen.  Each of these is an
    upstream defect with a document, a pointer and a one-line change: a cross-version
    absolute ``$ref`` either names a frozen schema the bundle does not carry -- in which
    case the bundle is incomplete -- or it names the bundle's OWN document and should be
    spelled as such, which is what ``bundle.document_for`` resolves it to today.
    """

    #: Bundle-relative path of the referring document.
    document: str
    #: JSON Pointer of the referring node.
    pointer: str
    #: The reference, as the document spells it.
    uri: str
    #: The base URI it states, which is not :attr:`Base.prefix`.
    prefix: str

    def __str__(self) -> str:
        return (
            f"{self.document}#{self.pointer or '/'} states base {self.prefix!r} and its "
            f"bundle publishes under another: {self.uri}"
        )


#: **THE SHARE OF A BUNDLE'S RESOLVING ABSOLUTE REFERENCES THAT HAVE TO AGREE** for a
#: prefix to be the bundle's own (:func:`bases`).
#:
#: **Why a threshold at all, and why this one.**  The prefix exists to spell a NEW
#: reference the bundle would recognise as its own, and a bundle publishes under ONE base.
#: So the question a share answers is not "which prefix wins" -- ``max()`` answers that and
#: answers it for a bundle assembled out of two publications, where the new reference would
#: be right for one half and wrong for the other.  It is "does this bundle have ONE
#: publication base, with the disagreements being defects in individual references".
#:
#: At ``0.99`` a prefix is the bundle's own when all but a hundredth of its references
#: spell it, and the rest are named (:class:`Dissent`).  Not ``1.0``, which is what this
#: refused at before and is **measured wrong on bundle 3.3**: 4,163 of its 4,164 resolving
#: absolute references spell ``.../schemas/3.3.0-beta.0/`` (99.976%) and ONE spells
#: ``.../schemas/3.2.1/``, so the whole bundle was unpatchable over a single stale literal
#: in upstream's own source.  And not a bare majority, because a 51/49 split is precisely
#: the two-publication bundle this refusal exists for -- a line drawn at "more than half"
#: would admit it and hand a new reference a prefix two-fifths of the bundle disowns.
#:
#: **The share is over EDGES and not documents**, because an edge is what a new reference
#: is one more of.  Bundle 3.2 states 3,795 resolving references over 677 documents and
#: dissents nowhere; bundle 3.3 states 4,164 over 732 and dissents once.  On a bundle of
#: 3.3's size the line admits up to 41 dissenting references -- a list a reviewer reads one
#: by one, which is the condition under which calling them defects is honest -- and refuses
#: any split a reviewer would have to call a second base.
BASE_URI_AGREEMENT = 0.99


class Base(NamedTuple):
    """The prefix a bundle's absolute references AGREE on, and every reference that does not.

    Two fields and not one, because the disagreement is a FINDING and the prefix is an
    answer: :func:`load` needs the string, and the run needs the names
    (``codegen.__main__``, which prints one line per dissent exactly as section 5's
    ``default`` row is "dropped and REPORTED").
    """

    #: The bundle's own base URI.
    prefix: str
    #: Every resolving absolute reference stating a different one, in document order.
    dissenting: tuple[Dissent, ...]

    def report(self) -> str:
        """One line per dissenting reference, or ``""`` where the bundle agrees with itself."""
        return "\n".join(str(d) for d in self.dissenting)


def bases(bundle_dir: Path) -> Base:
    """The prefix the bundle's own absolute ``$ref``\\ s put before a document path, and
    every reference of it that states a different one.

    DERIVED from the published bundle rather than written down, for ``bundle.document_for``'s
    reason: every reference in 3.2 is spelled ``.../schemas/3.2.4/<path>``, and a literal
    here would be a version in ``codegen/`` (D9) and would be wrong for a bundle publishing
    under a different base.  Read off the references that already resolve: the prefix a URI
    has left once the document path it names is taken off its end.

    **A DISAGREEMENT IS REPORTED AND NOT FATAL**, which is the whole of this function's
    revision, and :data:`BASE_URI_AGREEMENT` carries the reason and the measurement.  It
    refused a bundle whose references stated more than one prefix, full stop; that refusal
    ranges over the bundle rather than over a patch entry, so **one stale literal made
    bundle 3.3 unpatchable in full** -- ``apply`` calls :func:`load`, :func:`load` asked for
    the prefix, and ``python -m codegen --bundle schemas/cache/3.3`` raised with it.

    Raises ``ValueError`` still, and for the two cases that leave a new reference with no
    spelling to take:

    * the bundle states NO resolving absolute reference, so there is no prefix to read;
    * no prefix reaches :data:`BASE_URI_AGREEMENT`, so the bundle does not have one
      publication base -- the refusal names every prefix with its share, because "which two
      are they" is the first thing a reader of that refusal needs.
    """
    documents = set(bundle.portable(bundle_dir))
    found: dict[str, list[Dissent]] = {}
    for edge in bundle.edges(bundle_dir):
        head, _ = bundle.split_ref(edge.uri)
        if not head:
            continue
        named = bundle.document_for(head, documents)
        if named is not None and head.endswith(named):
            prefix = head[: len(head) - len(named)]
            found.setdefault(prefix, []).append(
                Dissent(edge.document, edge.pointer, edge.uri, prefix)
            )
    if not found:
        raise ValueError(
            f"{bundle_dir}: it states no absolute reference that resolves to a document of "
            "its own, so a new reference has no spelling to take"
        )
    total = sum(len(one) for one in found.values())
    # **A PRE-RELEASE SUFFIX IS THE SAME PUBLICATION LINE, NOT A SECOND BASE**, so the
    # agreement is tested over RELEASE LINES and not over raw prefixes.
    #
    # :data:`BASE_URI_AGREEMENT`'s question is "does this bundle have ONE publication base,
    # with the disagreements being defects in individual references".
    # ``.../schemas/3.3.0-beta.0/`` and ``.../schemas/3.3.0/`` are one base at two points of
    # one release, so a reference spelling the earlier one is a STALE LITERAL and not a claim
    # about another publication -- counting them apart answered the wrong question and put a
    # bundle that does agree with itself below the line.
    #
    # MEASURED on upstream adcp 10.2.1's bundle 3.3 (4,266 resolving references over 1,770
    # documents), which is what forced this:
    #
    #     raw           4204 .../3.3.0/   61 .../3.3.0-beta.0/   1 .../3.2.1/  -> 98.547% REFUSED
    #     release line  4265 .../3.3.0/                          1 .../3.2.1/  -> 99.977% agrees
    #
    # The 61 are ten documents of upstream's own source still naming the beta they were
    # authored against (``media-buy/package-forecast-input.json`` alone states 34), and the
    # single ``3.2.1`` is the very literal this constant was calibrated on when 3.3 was a
    # 1,141-document beta snapshot. The constant's reasoning was right and its POPULATION
    # grew: 0.99 allows 42 dissents where the raw reading needed 62.
    #
    # **NOTHING IS HIDDEN.** The chosen prefix is still a RAW spelling the bundle publishes
    # under, and :attr:`Base.dissenting` still names every reference whose own prefix differs
    # from it -- all 62 here, the 61 stale betas included -- because ``codegen.__main__``
    # prints one line per dissent and a stale literal is worth a reader's eye even when it
    # does not refuse the bundle.
    def _release_line(one: str) -> str:
        """``one`` with any pre-release suffix taken off its version segment."""
        return re.sub(r"(/\d+\.\d+\.\d+)-[0-9A-Za-z.-]+/$", r"\1/", one)

    lines: dict[str, list[str]] = {}
    for one in found:
        lines.setdefault(_release_line(one), []).append(one)
    line = max(lines, key=lambda k: (sum(len(found[o]) for o in lines[k]), k))
    agreeing = [d for one in lines[line] for d in found[one]]
    # The PREFIX is the most-stated raw spelling within the agreeing line, never the
    # normalised key: a new reference has to be a string the bundle actually publishes under.
    prefix = max(lines[line], key=lambda o: (len(found[o]), o))
    if len(agreeing) < BASE_URI_AGREEMENT * total:
        shares = ", ".join(
            f"{one} ({len(found[one])}/{total})"
            for one in sorted(found, key=lambda p: -len(found[p]))
        )
        raise ValueError(
            f"{bundle_dir}: no base URI is stated by {BASE_URI_AGREEMENT:.0%} of its "
            f"{total} resolving absolute references, so it does not publish under one base "
            f"and a new reference has no spelling to take -- {shares}"
        )
    dissenting = sorted(
        (d for one in found.values() for d in one if d.prefix != prefix),
        key=lambda d: (d.document, d.pointer),
    )
    return Base(prefix, tuple(dissenting))


def base_uri(bundle_dir: Path) -> str:
    """The prefix alone: :attr:`Base.prefix` of :func:`bases`.

    Kept as its own name because a caller spelling a URI wants the string and has nothing
    to do with the dissent -- :func:`load` is that caller.  The reporting side takes
    :func:`bases` and reads both fields, so neither reader has to know the other's business
    and there is one derivation of the prefix.
    """
    return bases(bundle_dir).prefix


def _judged(entry: Mapping, at: str) -> tuple[str, str]:
    """The ``defect`` and the ``ask`` of one manifest entry, or raise.

    The module docstring's rule, enforced at the one door every entry comes through: an
    entry with no named defect is a preference and not a judgment, and an entry with no ask
    is a fork nobody upstream has been told about.  Blank counts as absent -- a key present
    with an empty string is the same preference with a key over it.
    """
    defect = str(entry.get("defect") or "").strip()
    ask = str(entry.get("ask") or "").strip()
    if not defect:
        raise ValueError(f"{at}: the entry names no upstream defect, so it is a preference")
    if not ask:
        raise ValueError(f"{at}: the entry names no ask filed against its defect")
    return defect, ask


def published_digest(published: Path, document: str) -> str:
    """``sha256:<hex>`` over one PUBLISHED document's own statements.

    **THE PARSED DOCUMENT AND NOT ITS BYTES**, which is this module's idiom and not a
    preference: :func:`replacements`' expiry clause already compares
    ``json.loads(carried) == bundle.read(published, document)``, so the two clauses that
    grade the same pair ask the same question.  A re-serialisation that moves whitespace or
    key order changes nothing a reader of the document can observe and must not fire a gate
    whose subject is what the document SAYS.

    Reproducible without this repository's code, which is the property that lets a manifest
    carry the value as evidence::

        python -c 'import hashlib,json,sys;print("sha256:"+hashlib.sha256(
            json.dumps(json.load(open(sys.argv[1])),sort_keys=True,
            separators=(",",":")).encode()).hexdigest())' schemas/cache/3.3/<document>
    """
    canonical = json.dumps(bundle.read(published, document), sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


def _authored_against(entry: Mapping[str, Any], document: str, published: Path) -> tuple[str, ...]:
    """The digests one replacement entry declares, checked against ``published``, or raise.

    **THE SECOND PER-ENTRY OBLIGATION, CHECKED AT THE SAME DOOR AS THE FIRST**
    (:func:`_judged`, :data:`AUTHORED_AGAINST`).  ``_judged`` refuses an entry that names no
    defect and no ask because such an entry is a preference; this refuses an entry whose
    carried file was computed from a DIFFERENT published text than the one it is about to be
    copied over, because such a copy discards every statement the two published texts differ
    in -- in both directions and in silence.

    **THE REFUSAL NAMES THE DOCUMENT, BOTH DIGESTS AND WHAT TO DO**, and the instruction is
    the one thing about it that is easy to get wrong: re-author from the PUBLISHED text, do
    not edit the carried file towards it.  A file edited towards the published one keeps
    whatever the author did not happen to notice, which is exactly how 1,957 witnesses'
    verdicts moved on one bundle bump.

    An entry declaring nothing is NOT refused here, and that is a scope boundary rather than
    a reading of the mechanism: ``patches/9354``'s entry carries no declaration and belongs
    to another lane.  ``tests_emit/test_a_replacement_names_its_base.py`` is where the
    obligation to declare one is asserted, with that entry named as the one outstanding.
    """
    declared = entry.get(AUTHORED_AGAINST)
    if declared is None:
        return ()
    want = (declared,) if isinstance(declared, str) else tuple(declared)
    if not want or not all(isinstance(one, str) and one.strip() for one in want):
        raise ValueError(
            f"{document}: {AUTHORED_AGAINST} must be a sha256 digest or a list of them, "
            f"not {declared!r} -- see codegen.patch.published_digest for the value"
        )
    got = published_digest(published, document)
    if got not in want:
        raise ValueError(
            f"{document}: this replacement was authored against the published document "
            f"{' or '.join(want)} and {published} publishes {got}, so copying the carried "
            "file over it would DISCARD whatever that bundle states differently -- in both "
            "directions and in silence. RE-AUTHOR: take the published text as the BASE, "
            "re-apply the edit this entry's `defect`/`ask` names to it (never edit the "
            "carried file towards the published one -- what you do not notice is lost by "
            "omission), re-measure with `python -m survey patch_acceptance --set "
            f"<this set> --published {published}`, and replace {AUTHORED_AGAINST} with "
            f"{got} and `measured` with the new figure. If the carried file is right for "
            f"BOTH texts -- they differ only in the publication base, which `rebased` "
            f"re-spells -- add {got} to the list instead. AND IF YOU ARE MATERIALISING A "
            "SECOND BUNDLE FOR A CENSUS rather than building the SDK, this refusal is the "
            "answer and not an obstacle: a replacement is a whole file computed from ONE "
            "published text, so `BUILD` applied to two bundles cannot be right at both. "
            "Ask for the sets that do not replace this document -- "
            "`for_build(<bundle>, [s for s in BUILD if ...])` -- or read the published "
            "bundle unpatched, which is what `tests_emit.fresh.SECOND` is declared to be."
        )
    return want


def load(patch_set: Path, published: Path) -> tuple[Extraction, ...]:
    """The patch set's extractions, in manifest order, with each subschema read.

    Raises ``ValueError`` for a manifest entry naming a document the patch set does not
    carry, a pointer naming no node of it, a document path the published bundle already
    holds -- a patch REPLACING a published document is a different operation from this one
    and the record check could not tell the two apart -- or an entry naming no upstream
    defect and no ask (:func:`_judged`).

    **THE BASE URI IS READ ONLY WHERE AN EXTRACTION NEEDS ONE**, and that is a property of
    the mechanism rather than a saved call.  An extraction's :attr:`Extraction.uri` is the
    one thing here that has to be spelled in the BUNDLE's own idiom, so a manifest holding
    extractions is gated on the bundle having a base and a manifest holding none is gated on
    nothing.  Read eagerly, ``patches/8735`` -- thirteen additions and **zero** extractions,
    which add a keyword at a published pointer and reference nothing -- was refused on
    bundle 3.3 for a spelling it never asks the bundle for.
    """
    manifest = json.loads((patch_set / MANIFEST).read_text())
    entries = tuple(manifest.get("extractions", ()))
    prefix = bases(published).prefix if entries else ""
    held = set(bundle.portable(published))
    out = []
    for entry in entries:
        document, pointer = entry["document"], entry["pointer"]
        defect, ask = _judged(entry, f"{document}#{pointer}")
        if document in held:
            raise ValueError(f"{document}: the published bundle already holds it")
        path = patch_set / DOCUMENTS / document
        if not path.is_file():
            raise ValueError(f"{document}: the patch set carries no such document")
        node = bundle.node_at(json.loads(path.read_text()), pointer)
        if not isinstance(node, dict):
            raise ValueError(f"{document}#{pointer} names no schema node")
        apart = frozenset((a["document"], a["pointer"]) for a in entry.get("apart", ()))
        # The bundle spells a WHOLE-DOCUMENT reference with no ``#`` at all -- 738 of its
        # 814 absolute references -- and the trailing ``#`` is not cosmetic: ``split_ref``
        # reads the delimiter, so the two spellings put the reference down different rows,
        # and the fragment row binds a SYMBOL where the document row binds the target's
        # whole shape.  Spell it the way the bundle does, or the patch is not the diff.
        uri = f"{prefix}{document}" + (f"#{pointer}" if pointer else "")
        out.append(Extraction(document, pointer, uri, node, apart, defect, ask))
    return tuple(out)


class Addition(NamedTuple):
    """One PUBLISHED node, one keyword it does not state, and the value to add there.

    The second kind of override and the smaller one: where extraction is wrong -- a
    structure stated once that merely wants naming -- there is no new document and no
    rewrite, only a keyword the bundle omits at a node it already has a path and a pointer
    for.  Extracting such a node would give the structure a SECOND name, which is the one
    thing naming it was for.

    **Its failure clause is :attr:`keyword` carried by the node itself**, which is
    :func:`load`'s "the published bundle already holds it" read for a kind that adds no
    document.  See :func:`additions`.
    """

    #: Bundle-relative path of the PUBLISHED document the keyword is added to.
    document: str
    #: JSON Pointer naming the node; ``""`` is the document's root.
    pointer: str
    #: The keyword added there.  Either an ANNOTATION by ``bundle.is_an_annotation`` at
    #: that node's position -- whose proof is :func:`seen_by_a_validator` being empty by
    #: construction -- or an ASSERTION, whose proof is :attr:`narrows` and whose direction
    #: is checked by :func:`_direction`.
    keyword: str
    #: Its value.
    value: object
    #: **What the BUNDLE does that this entry compensates for.**
    defect: str
    #: **Where we said so**: the ask filed against the defect.
    ask: str
    #: **THE PROVING VALUE OF AN ASSERTING ENTRY**, and ``None`` for an annotation.
    #:
    #: A value the PUBLISHED document admits and the PATCHED document refuses, stated at
    #: the node's own pointer.  :func:`additions` checks both halves against a draft-07
    #: validator before the entry is returned, so this is a measurement the manifest
    #: carries rather than a claim it makes.  The third half -- *the emitted class refuses
    #: it too* -- is the grader's, because this module is the SOURCE layer and has no class
    #: to ask.
    narrows: object = None
    #: **Does this entry change what the document accepts?**
    #:
    #: A STATED field and not a read off :attr:`narrows`, because a manifest stating
    #: ``"narrows": null`` is a proving value of JSON null and absence is not: one sentinel
    #: standing for both is how a kind comes to be decided by a value's spelling.  It is
    #: also not a read off the keyword -- the keyword's kind is exactly what the refusal
    #: this replaced mistook for the question -- so the manifest DECLARES which of the two
    #: proofs it offers and :func:`additions` refuses a mismatch in either direction.
    asserts: bool = False


#: The property key and the string filler :func:`_carriers` and :func:`_an_instance` reach
#: for where a document leaves them free.
#:
#: Spelled to collide with nothing a schema author writes, for ``harness._ALIEN_KEY``'s
#: reason: a probe key that happened to BE a declared property would be screened by the
#: document as that property and the carrier would stop reaching the pointer.
_PROBE_KEY = "__adcp_direction_probe__"

#: How deep :func:`_an_instance` descends a node's own ``properties`` and ``items``.
#:
#: **A BUDGET, and it is the only place this search can fail to terminate.**  A document
#: whose ``properties`` cycle through a ``$ref`` is not reached at all (see
#: :func:`_carriers`' limits), but a deeply nested object is, and filling its ``required``
#: keys is recursive.  Past the budget the fill is ``None`` -- a carrier the published
#: document then refuses, which costs a finding and can never manufacture one, because
#: every candidate is screened against BOTH documents and a widening needs the published
#: one to refuse while the patched one admits.
_FILL_DEPTH = 6

#: How many (carrier, candidate) pairs :func:`_direction` screens for one entry.
#:
#: Reported in the refusal when it is reached, so an entry admitted after the budget ran
#: out is not read as an entry proved inside it.  Measured on the two shapes the suite
#: builds: a widening under a ``not`` is found at pair 2 of 14 and a narrowing at a
#: ``properties`` leaf is proved at pair 1 of 11, so the budget is far above the shapes and
#: is not tuned to them.
_DIRECTION_BUDGET = 4000


def _screen() -> tuple[Callable[..., bool | None], Any]:
    """The run's own reading of *"the document admits this value"*, and its witnesses.

    ``harness.conforms`` and ``harness.refused_witnesses``, reached by a FUNCTION-LOCAL
    import, which is a layering statement and not a saved millisecond.  A patch is an
    INPUT (§1), so this module sits in the SOURCE layer beside :mod:`codegen.bundle` and
    nothing in the compile path may depend on the grader at module scope.  What the
    direction test needs, though, is exactly the grader's reading: ``conforms`` runs the
    draft the document declares WITH that draft's own format checker
    (``harness._validating``), which is the same screen ``check_accepts`` puts every
    instance through.  A second validator spelled here would be a second answer to *"does
    the document admit it"*, and this epic has already paid for one of those.
    """
    from codegen import harness

    return harness.conforms, harness


def _an_instance(node: object, depth: int = 0) -> object:
    """A value ``node`` plausibly admits, built from the node's own keywords.

    **Plausibly, and the word is load-bearing**: nothing here claims the document admits
    the result.  The claim is made by ``conforms`` in :func:`_direction`, which is
    ``harness.refused_witnesses``' own split -- *"a keyword whose far side this cannot
    build contributes no witness and costs no verdict"*.  A fill this gets wrong produces a
    carrier the published document refuses, and a carrier the published document refuses
    cannot produce a false widening: a widening needs the published document to refuse and
    the patched one to ADMIT, and the patched document refuses everything the published one
    does except at the node this entry touches.

    The node's own statements come first -- a ``const``, an ``enum`` member, a ``default``,
    an ``examples`` entry -- because those are values the AUTHOR says the node admits.  A
    ``format`` takes the first of ``harness.FORMAT_SHAPES``' shapes for it and a ``pattern``
    is drawn from with ``harness.matching_a_pattern``, so neither is a witness written down
    here: this module states no value per format and no value per regex.
    """
    if not isinstance(node, Mapping):
        return 0
    if "const" in node:
        return copy.deepcopy(node["const"])
    for key in ("enum", "examples"):
        stated = node.get(key)
        if isinstance(stated, list) and stated:
            return copy.deepcopy(stated[0])
    if "default" in node:
        return copy.deepcopy(node["default"])
    word = node.get("type")
    if isinstance(word, list):
        word = next((w for w in word if isinstance(w, str)), None)
    if word is None:
        word = _implied_word(node)
    if word == "boolean":
        return True
    if word == "null":
        return None
    if word in ("integer", "number"):
        return _a_number(node, word)
    if word == "array":
        return _a_list(node, depth)
    if word == "object":
        return _an_object(node, depth)
    if word == "string":
        return _a_string(node)
    return 0


def _implied_word(node: Mapping) -> str | None:
    """The ``type`` word a typeless node's own constraint keywords imply, or ``None``.

    A node stating ``maxLength`` and no ``type`` admits an instance of every type, so any
    word is a correct answer to "build a value this admits"; the STRING word is the useful
    one, because it is the only type the stated keyword can be crossed on.  This is a
    reading of §5's typeless row from the other side and it decides nothing about
    acceptance -- ``conforms`` still does that.
    """
    for keyword, implied in (
        ("minLength", "string"),
        ("maxLength", "string"),
        ("pattern", "string"),
        ("format", "string"),
        ("properties", "object"),
        ("required", "object"),
        ("minProperties", "object"),
        ("maxProperties", "object"),
        ("items", "array"),
        ("minItems", "array"),
        ("maxItems", "array"),
        ("minimum", "number"),
        ("maximum", "number"),
    ):
        if keyword in node:
            return implied
    return None


def _a_string(node: Mapping) -> str:
    """A string the node's ``format``, ``pattern`` and length bounds point at."""
    _, harness = _screen()
    fmt = node.get("format")
    shapes = harness.FORMAT_SHAPES.get(fmt) if isinstance(fmt, str) else None
    if shapes:
        return str(shapes[0][1])
    pattern = node.get("pattern")
    if isinstance(pattern, str):
        drawn = harness.matching_a_pattern(pattern, 1)
        if drawn:
            return str(drawn[0])
    least = node.get("minLength")
    length = int(least) if isinstance(least, int) else 1
    most = node.get("maxLength")
    if isinstance(most, int):
        length = min(length, most)
    return "a" * max(length, 1)


def _a_number(node: Mapping, word: str) -> int | float:
    """A number inside whatever bounds the node states."""
    low = node.get("minimum", node.get("exclusiveMinimum"))
    high = node.get("maximum", node.get("exclusiveMaximum"))
    value: int | float = 0
    if isinstance(low, (int, float)) and not isinstance(low, bool):
        value = low + 1 if "exclusiveMinimum" in node else low
    if isinstance(high, (int, float)) and not isinstance(high, bool) and value > high:
        value = high - 1 if "exclusiveMaximum" in node else high
    factor = node.get("multipleOf")
    if isinstance(factor, (int, float)) and not isinstance(factor, bool) and factor:
        value = factor * max(round(value / factor), 1)
    return int(value) if word == "integer" else float(value)


def _a_list(node: Mapping, depth: int) -> list:
    """A list of the node's ``minItems`` elements, each built from its ``items`` node."""
    least = node.get("minItems")
    want = max(int(least) if isinstance(least, int) else 1, 1)
    items = node.get("items")
    if isinstance(items, list):
        return [_an_instance(one, depth + 1) for one in items[:want]] or [0]
    one = _an_instance(items if isinstance(items, Mapping) else {}, depth + 1)
    return [copy.deepcopy(one) for _ in range(want)]


def _an_object(node: Mapping, depth: int) -> dict:
    """An object carrying every key the node REQUIRES and nothing else.

    Nothing else, because an undeclared key is what an ``additionalProperties: false``
    refuses -- the carrier has to be the object the document is least likely to refuse for
    a reason this entry says nothing about.
    """
    return _required_fill(node, depth)


def _required_fill(node: Mapping, depth: int, *, besides: str | None = None) -> dict:
    """``node``'s ``required`` keys, each filled from its own declaration."""
    if depth >= _FILL_DEPTH:
        return {}
    declared = node.get("properties") if isinstance(node.get("properties"), Mapping) else {}
    out: dict[str, object] = {}
    for key in node.get("required") or []:
        if not isinstance(key, str) or key == besides:
            continue
        out[key] = _an_instance(declared.get(key, {}), depth + 1)
    return out


def _route(
    root: Mapping, pointer: str
) -> tuple[tuple[tuple[str, str, Mapping], ...], Mapping] | None:
    """Each ``(keyword, suffix, parent)`` step from ``root`` down to ``pointer``, and the node.

    A DESCENT and never a parse of the pointer's text, which is :func:`_position_of`'s own
    rule read one level further: ``bundle.subschemas`` is what says that ``/properties/x``
    is a step through ``properties`` at all, and it is the function :func:`added_at` and
    :func:`rewritten` descend by -- so the direction test and the rewrite cannot disagree
    about which node a pointer names.

    ``None`` where the pointer names no node, which :func:`additions` already refuses on.
    """
    steps: list[tuple[str, str, Mapping]] = []
    node: object = root
    rest = pointer
    while rest:
        if not isinstance(node, Mapping):
            return None
        for keyword, suffix, sub, _ in bundle.subschemas(node):
            if rest == suffix or rest.startswith(f"{suffix}/"):
                steps.append((keyword, suffix, node))
                node, rest = sub, rest[len(suffix) :]
                break
        else:
            return None
    if not isinstance(node, Mapping):
        return None
    return tuple(steps), node


def _carriers(root: Mapping, pointer: str) -> tuple[tuple[str, Callable[[object], object]], ...]:
    """Ways to build an instance of the WHOLE document that reaches ``pointer``.

    **THE DIRECTION TEST IS AT THE DOCUMENT AND NOT AT THE NODE, and this function is why
    that distinction is the whole test rather than a nicety.**  Adding a keyword to a
    schema OBJECT cannot widen that object: draft-07 holds every keyword of a node against
    the same instance, so the node's keywords are a conjunction and one more conjunct
    refuses a subset of what the node refused before.  A direction test asked at the node
    would therefore pass every entry ever written -- *a test that cannot find a widening is
    not a test*.  What CAN widen is the DOCUMENT, because the node may sit in a position
    draft-07 reads negatively:

    * under a ``not``, where refusing more at the node admits more at the document;
    * as the ``if`` of a conditional with an ``else``, where moving the condition moves
      which arm an instance is held to;
    * as a branch of a ``oneOf``, which asserts that EXACTLY one branch matches -- so a
      narrowed branch can take an instance from two matches to one and the document comes
      to admit it.

    All three are reachable only by validating a whole instance against both documents,
    which is what this builds the instance for.

    **ITS LIMITS, because a search that does not state them is a declaration.**  Each is a
    lost finding and never a false pass, since every candidate is screened against both
    documents and a widening needs the published one to REFUSE:

    * **a pointer reached only through a ``$ref``** -- anything under ``definitions`` or
      ``$defs`` -- has no carrier at all, because the instance that reaches it is the
      REFERRER's and this walks one document's own structure.  :func:`_direction` refuses
      such an entry as unprovable rather than admitting it unchecked;
    * **a ``patternProperties`` key is drawn from the regex** (``harness.matching_a_pattern``)
      and a regex it cannot draw from loses the step;
    * **a ``propertyNames`` step is reached only by a string candidate**, since the
      candidate IS the key there;
    * **the fill is per-node and not a solver** (:func:`_an_instance`): a document whose
      acceptance couples two properties -- an ``if``/``then`` across them, a
      ``dependencies`` -- may refuse every carrier this builds, and the entry is then
      unprovable and refused.

    Two variants per route and not one: with every level's ``required`` keys filled and
    with none of them, because a level stating ``additionalProperties: false`` beside a
    ``required`` it does not declare in ``properties`` is refused with the fill and admitted
    without it, and neither variant is right for both.
    """
    routed = _route(root, pointer)
    if routed is None:
        return ()
    steps, _ = routed
    return tuple(
        (f"required {'filled' if fill else 'left out'}", _placing(steps, fill=fill))
        for fill in (True, False)
    )


def _placing(
    steps: Sequence[tuple[str, str, Mapping]], *, fill: bool
) -> Callable[[object], object]:
    """One carrier: the composition of :func:`_wrapped` over ``steps``, innermost first.

    Answers :data:`_UNREACHED` for a candidate no step of this route can carry -- a
    ``definitions`` step, which carries nothing at all, or a ``propertyNames`` step handed
    a candidate that is not a string.  The decision is PER CANDIDATE and not per route
    because the second of those depends on the candidate: a route pre-tested with one value
    would discard every ``propertyNames`` pointer in the bundle.
    """

    def place(value: object) -> object:
        carried = value
        for keyword, suffix, parent in reversed(steps):
            if carried is _UNREACHED:
                return _UNREACHED
            carried = _wrapped(keyword, suffix, parent, carried, fill=fill)
        return carried

    return place


#: What :func:`_wrapped` answers where a step has no instance form at all.  A sentinel and
#: not ``None``, because ``None`` IS an instance -- a ``type: null`` node's only one -- and
#: a carrier that read the JSON null as "unreachable" would silently skip every pointer
#: under one.
_UNREACHED: Any = object()


def _wrapped(
    keyword: str, suffix: str, parent: Mapping, child: object, *, fill: bool
) -> Any:
    """``child`` as the instance its PARENT sees, for one step of a pointer.

    Draft-07's applicator-to-instance relation, which is the one thing the keyword table
    does not state: it says where a keyword holds a subschema and at what POSITION, and
    this says what an instance of that subschema is an instance OF.  Six of the twelve
    cases are the identity, because a combinator's branch describes the same instance the
    combinator does -- which is §8's own union-branch pairing rule arriving here.
    """
    segments = [bundle.unescape_key(s) for s in suffix.split("/")[1:]]
    tail = segments[1] if len(segments) > 1 else None
    if keyword in ("allOf", "anyOf", "oneOf", "not", "if", "then", "else"):
        return child
    if keyword == "properties" and tail is not None:
        return {tail: child, **(_required_fill(parent, 0, besides=tail) if fill else {})}
    if keyword == "additionalProperties":
        return {_PROBE_KEY: child, **(_required_fill(parent, 0) if fill else {})}
    if keyword == "patternProperties" and tail is not None:
        _, harness = _screen()
        drawn = harness.matching_a_pattern(tail, 1)
        if not drawn:
            return _UNREACHED
        return {drawn[0]: child, **(_required_fill(parent, 0) if fill else {})}
    if keyword == "propertyNames":
        return {child: 1} if isinstance(child, str) else _UNREACHED
    if keyword == "dependencies" and tail is not None:
        return {**child, tail: 1} if isinstance(child, dict) else _UNREACHED
    if keyword == "contains":
        return [child]
    if keyword == "items":
        held = parent.get("items")
        if isinstance(held, list) and tail is not None and tail.isdigit():
            index = int(tail)
            return [*(_an_instance(one, 1) for one in held[:index]), child]
        return [child]
    if keyword == "additionalItems":
        held = parent.get("items")
        prefix = [_an_instance(one, 1) for one in held] if isinstance(held, list) else []
        return [*prefix, child]
    return _UNREACHED


def _candidates(
    published: Mapping, patched: Mapping, witness: object, registry: Any = None
) -> tuple[object, ...]:
    """The values :func:`_direction` offers at the pointer, nearest cause first.

    **Derived from the two nodes and from the entry, and nothing is listed per keyword
    here.**  ``harness.refused_witnesses`` is §8's own witness derivation -- *"both sides
    of each bound and the bound itself, every member of an enum, the value no enum member
    is"* -- and it is asked TWICE, once of each node, because the two directions want
    opposite halves:

    * the values the PATCHED node refuses are the ones a narrowing removes, so they are
      where the entry's own proof lives and, under a ``not``, where a widening does;
    * the values the PUBLISHED node refuses are the complement, and a widening is by
      definition one of them -- the search is for one the patched document then admits.

    Each is a perturbation of :func:`_an_instance`'s value for the node, which is the same
    *"reduce an instance the node admits"* shape ``refused_witnesses`` is built on, so no
    value here is written down per format or per regex.  The entry's declared ``narrows``
    goes first because it is the value a reader of a refusal is owed.
    """
    _, harness = _screen()
    base = _an_instance(published)
    seen: list[object] = []
    for candidate in (
        witness,
        base,
        *(v for v, _, _ in harness.refused_witnesses(dict(patched), base, registry=registry)),
        *(v for v, _, _ in harness.refused_witnesses(dict(published), base, registry=registry)),
        *(
            v
            for v, _, _ in harness.refused_witnesses(
                dict(patched), _an_instance(patched), registry=registry
            )
        ),
    ):
        if not any(_same(candidate, held) for held in seen):
            seen.append(candidate)
    return tuple(seen)


def _same(one: object, other: object) -> bool:
    """Two candidates that are the same JSON value, compared as text."""
    try:
        return _canonical(one) == _canonical(other)
    except TypeError:
        return one is other


class Widening(NamedTuple):
    """A value proving a patched document admits what the published one refuses."""

    #: The value at the entry's own pointer.
    value: object
    #: The whole instance it was offered inside.
    instance: object
    #: How the carrier reached the pointer.
    how: str


def _registry(harness: Any, bundle_dir: Path | None) -> Any:
    """The bundle's documents as a registry, or ``None`` where there is nothing to resolve.

    Two bundles need none and neither is a failure. A caller with no ``bundle_dir`` holds a
    document and not a bundle -- a fixture, a probe -- and a bundle whose references are
    all LOCAL has no absolute URI for a registry to key on, which is what
    :func:`base_uri` refuses to invent. Both answer ``None``, and a validator with no
    registry resolves a local pointer by itself.
    """
    if bundle_dir is None:
        return None
    try:
        prefix = base_uri(bundle_dir)
    except ValueError:
        return None
    return harness.registry_for(bundle_dir, prefix)


def _direction(
    at: str,
    root: Mapping,
    pointer: str,
    keyword: str,
    value: object,
    witness: object,
    ask: str,
    bundle_dir: Path | None = None,
) -> None:
    """**THE ADMISSIBILITY OF AN ASSERTING ENTRY: it may only NARROW, proved by value.**

    ``docs/plan/rebuild-plan.md`` §8: *"``load`` refuses an entry whose patched node admits
    any value the published node refuses, and the refusal names the value."*  Three
    refusals, and each one is a property of the mechanism rather than input validation:

    * **the pointer is unreachable**, so no value can prove anything about it.  An asserting
      entry nothing can place is an opinion with a pointer on it, and :func:`_carriers`
      names which pointers those are;
    * **the entry WIDENS**, named by the value -- the one refusal §8 calls the back door
      this ordering exists to close: *"a compiler that cannot represent a constraint could
      otherwise delete the constraint and report agreement"*;
    * **the entry's own value does not narrow**, i.e. the published document does not admit
      it or the patched one does not refuse it.  That is the stale-declaration rule from
      §9 arriving for a patch: a proof the measurement cannot reproduce is deleted rather
      than carried.

    The search is :func:`_carriers` crossed with :func:`_candidates`, every pair screened
    against BOTH documents by ``harness.conforms``, and it is bounded by
    :data:`_DIRECTION_BUDGET`.  What it cannot find is stated at :func:`_carriers`; what it
    cannot do at all is decide the THIRD half of §8's proof -- *the emitted class refuses
    the value too* -- because that half needs a class and this module is the source layer.
    The grader owns it and
    ``tests/test_an_asserting_override_may_only_narrow.py`` is where it is read.
    """
    conforms, harness = _screen()
    #: **THE BUNDLE'S OWN DOCUMENTS, REACHED AS A REGISTRY AND NOT AS A WEBSITE**
    #: (``harness.registry_for``, which carries the measurement). The search screens every
    #: (carrier, candidate) pair against BOTH documents, and a validator built with no
    #: registry retrieves each absolute ``$ref`` it meets -- 66 retrievals and 57.5 s of
    #: 57.6 s for one entry of ``patches/ejmg``, all 66 for one url already on disk. The
    #: registry is memoized per bundle directory, so sixteen entries build it once.
    #:
    #: ``bundle_dir`` is optional so a caller holding a document and no bundle -- a
    #: fixture, a probe -- still gets a verdict. Without it the references stay absolute
    #: and jsonschema reaches for the network, which is the behaviour
    #: ``tests_emit/test_the_direction_proof_reads_no_network.py`` uses as its own
    #: mutation check.
    registry = _registry(harness, bundle_dir)
    patched_root = added_at(dict(root), pointer, keyword, value)
    routed = _route(root, pointer)
    published_node = routed[1] if routed else {}
    patched_node = {**published_node, keyword: stated_after(published_node, keyword, value)}
    carriers = _carriers(root, pointer)
    candidates = _candidates(published_node, patched_node, witness, registry)
    widening: Widening | None = None
    proved = False
    screened = 0
    for how, place in carriers:
        for candidate in candidates:
            if screened >= _DIRECTION_BUDGET:
                break
            instance = place(copy.deepcopy(candidate))
            if instance is _UNREACHED:
                continue
            screened += 1
            before = conforms(dict(root), instance, registry=registry)
            after = conforms(patched_root, instance, registry=registry)
            if after is True and before is False and widening is None:
                widening = Widening(candidate, instance, how)
            if before is True and after is False and _same(candidate, witness):
                proved = True
    if not screened:
        raise ValueError(
            f"{at}: {keyword!r} ASSERTS, so its evidence is a value -- and no instance of "
            f"this document reaches {pointer or '/'}, so no value can prove the direction. "
            f"An asserting entry nothing can place is an opinion with a pointer on it ({ask})"
        )
    if widening is not None:
        raise ValueError(
            f"{at}: adding {keyword!r} here WIDENS the document, so it is refused outright "
            f"-- the published document REFUSES {_canonical(widening.value)} at "
            f"{pointer or '/'} and the patched one ADMITS it, inside "
            f"{_canonical(widening.instance)} ({widening.how}). An override may only "
            f"narrow: a widening would let a class be called faithful by loosening the "
            f"schema under it ({ask})"
        )
    if not proved:
        raise ValueError(
            f"{at}: the entry's own 'narrows' value {_canonical(witness)} does not prove a "
            f"narrowing -- the published document must ADMIT it at {pointer or '/'} and the "
            f"patched document must REFUSE it, and over {screened} screened candidates it "
            f"does not. A proof the measurement cannot reproduce is deleted, not carried "
            f"({ask})"
        )


def additions(patch_set: Path, published: Path) -> tuple[Addition, ...]:
    """The patch set's additions, in manifest order, each checked against the published node.

    Raises ``ValueError``, and each refusal is one of the mechanism's declared properties
    rather than input validation:

    * **the node already carries the keyword.**  THE REMOVABILITY GUARANTEE, and the reason
      this kind needs one of its own: an extraction fails the day the published bundle holds
      the document it names, and an addition has no document, so what fails is the keyword
      arriving at the node.  The instruction is then to DELETE the entry -- never to prefer
      our value to the protocol's, which is the one way an override here could outlive its
      cause while looking like success.

      **AN APPENDING ENTRY IS THE ONE EXCEPTION, AND THE GUARANTEE MOVES RATHER THAN
      GOING AWAY: from the keyword's PRESENCE to the witness's ADMISSION, which covers
      more spellings than the clause it replaces.**  ``allOf``'s presence never meant the
      entry's own conjunct was there -- :data:`APPENDABLE` carries why that one keyword
      may append and the two disjunctive ones may not -- so the syntactic clause cannot do
      this job for it.  The EFFECT clause already does and is strictly stronger: the day
      upstream pins the same fact at that node, HOWEVER they spell it -- in
      ``properties``,
      in a conjunct of their own, in an ``if``/``then`` -- the published document comes to
      REFUSE the entry's ``narrows`` witness, ``proved`` stays False, and
      :func:`_direction`'s third refusal raises with the instruction to delete.  One shape
      the effect clause cannot phrase readably is kept as a clause of its own: **an
      existing conjunct EQUAL to one the entry carries** is upstream landing our exact
      text, and it raises naming the conjunct, because the direction refusal's own message
      would send a reader to re-check a witness that is fine.

      **AND NO ENTRY OF THIS SET HAS EARNED THAT INSTRUCTION YET**: the only bundle the
      clause fires on is ``schemas/cache/3.3``, built at ``9c32fa997`` -- a commit on the
      FORK's branch ``schemas/title-data-subject-contestation-8735``, OUR ask #8735, which
      upstream has
      not landed.  Against the three bundles that ARE upstream's (3.2.4, 3.2.8 and
      3.3.0-beta.4) all 18 entries APPLY and 0 are already-landed, so a reader meeting this
      refusal today is meeting our own ask reflected back and not a protocol fix;
    * **the entry's declared kind and its keyword's kind disagree.**  An ANNOTATION entry
      (no ``narrows`` key) whose keyword decides acceptance at that position is the old
      refusal, unweakened: by :func:`codegen.bundle.is_an_annotation`, the predicate
      ``record`` itself reads, so there is no second list of which keyword matters, and
      such an entry's only available admissibility line is :func:`seen_by_a_validator` --
      which is unreachable for a keyword a validator acts on.  An ASSERTING entry (a
      ``narrows`` key) whose keyword is an annotation EVERYWHERE is refused the other way
      round: it is claiming a direction nothing can move, so the value it carries proves
      nothing and the cheaper proof is the one it should be taking;
    * **the entry WIDENS, or its own value does not narrow** (:func:`_direction`), which is
      the whole of an asserting entry's admissibility;
    * **the document or the pointer names nothing**, which for this kind is the published
      bundle's own document set and not the patch set's;
    * **the entry names no defect or no ask** (:func:`_judged`).

    **WHAT THE REFUSAL IS NOW CONDITIONAL ON IS THE DIRECTION AND NO LONGER THE KEYWORD'S
    KIND**, which is ``docs/plan/rebuild-plan.md`` §8's new subsection and the one change
    here.  The annotation path is byte-for-byte what it was, because it has a cheaper proof
    and should keep using it.

    **AND A DOCUMENT A LATER BUNDLE INTRODUCES IS A THIRD CASE THE FIRST REFUSAL USED TO
    CONFLATE WITH "THE MANIFEST NAMES NOTHING"** (:data:`ADDED_IN`).  ``BUILD`` is one table
    and this repository pins TWO bundles, so an entry against ``trust/v1/trust.json`` --
    ``x-added-in: 3.3.0``, held by ``schemas/cache/3.3`` and by no 3.2 release -- made
    ``for_build(schemas/cache/3.2)`` raise *"the published bundle holds no such document"*,
    which is that clause's sentence about a manifest naming a node that is not there.  One
    refusal with two meanings means neither, which is the lesson :func:`for_build`'s own
    double-application paragraph already records.

    So an entry may DECLARE the version its document states for itself, and the declaration
    is checked wherever it can be: where the bundle holds the document the entry applies as
    before AND ``x-added-in`` must EQUAL what the entry declares, so a stale or mistaken
    claim raises instead of skipping forever; where the bundle does not hold it the entry is
    SKIPPED.  An entry declaring nothing is refused exactly as it always was, which is every
    entry of every set written before this one.
    """
    manifest = json.loads((patch_set / MANIFEST).read_text())
    held = set(bundle.portable(published))
    out = []
    for entry in manifest.get("additions", ()):
        document, pointer = entry["document"], entry["pointer"]
        keyword = entry["keyword"]
        at = f"{document}#{pointer or '/'}"
        defect, ask = _judged(entry, at)
        declared = str(entry.get(ADDED_IN) or "").strip() or None
        if document not in held:
            if declared is not None:
                continue
            raise ValueError(f"{document}: the published bundle holds no such document")
        root = bundle.read(published, document)
        #: **THE DECLARATION IS CHECKED AT EVERY BUNDLE THAT CAN CHECK IT**, which is what
        #: keeps the skip above from being a way to misspell a document path quietly: the
        #: entry states a fact about the document and the document states it too, so the
        #: one bundle holding it is where the two are compared.  A stale claim raises here
        #: rather than skipping in every bundle forever.
        if declared is not None and root.get(ADDED_IN_KEYWORD) != declared:
            raise ValueError(
                f"{at}: the entry declares {ADDED_IN} {declared!r} and the document states "
                f"{ADDED_IN_KEYWORD} {root.get(ADDED_IN_KEYWORD)!r}, so the declaration the "
                f"skip rests on is not this document's own ({ask})"
            )
        node = bundle.node_at(root, pointer)
        if not isinstance(node, dict):
            raise ValueError(f"{at} names no schema node")
        if keyword in node and not appends(node, entry["keyword"], entry["value"]):
            raise ValueError(
                f"{at}: the published node already states {keyword!r}, so this entry's "
                f"defect is gone -- delete it rather than overwrite {node[keyword]!r} "
                f"({ask})"
            )
        if appends(node, keyword, entry["value"]):
            #: **NAMED ``conjuncts`` AND NEVER ``held``**, which is not a style choice: the
            #: first spelling of this clause rebound the OUTER ``held`` -- the bundle's
            #: portable document set -- to a list of conjunct JSON, so every entry after
            #: the first appending one tested its document NAME against conjunct TEXT and
            #: was refused with "the published bundle holds no such document". Measured:
            #: a set of 18 entries whose two appending members both applied refused the
            #: entry that FOLLOWED them, the refusal named whichever document sat at that
            #: index, and reversing the list named a different one. 17 entries passed and
            #: 18 failed, which read as a count threshold and was a shadowed name.
            conjuncts = [_canonical(one) for one in node[keyword]]
            landed = [one for one in entry["value"] if _canonical(one) in conjuncts]
            if landed:
                raise ValueError(
                    f"{at}: the published node already states this conjunct, so this "
                    f"entry's defect is gone -- delete it rather than state "
                    f"{_canonical(landed[0])} twice ({ask})"
                )
        asserts = "narrows" in entry
        position = _position_of(root, pointer)
        annotates = position is not None and bundle.is_an_annotation(keyword, position)
        if not asserts and not annotates:
            raise ValueError(
                f"{at}: {keyword!r} decides acceptance at a {position} position, so adding "
                "it forks the protocol rather than annotating it -- an entry that means to "
                "fork it ON PURPOSE declares a 'narrows' value and is graded by direction "
                f"instead ({ask})"
            )
        if asserts and all(
            bundle.is_an_annotation(keyword, every) for every in keywords.Position
        ):
            raise ValueError(
                f"{at}: {keyword!r} states nothing about acceptance at any position, so "
                f"this entry's 'narrows' value cannot be the thing that proves it -- drop "
                f"the key and take the annotation's own proof ({ask})"
            )
        if asserts:
            _direction(
                at,
                root,
                pointer,
                keyword,
                entry["value"],
                entry["narrows"],
                ask,
                bundle_dir=published,
            )
        out.append(
            Addition(
                document, pointer, keyword, entry["value"], defect, ask,
                entry.get("narrows"), asserts,
            )
        )
    return tuple(out)


#: **THE ONE KEYWORD AN ENTRY MAY APPEND TO, and the reason is what the keyword MEANS.**
#:
#: ``allOf``'s list is a CONJUNCTION, so appending a conjunct is the same act as adding the
#: keyword to a node that states none: every conjunct already there keeps its meaning and
#: the instance must satisfy one more thing. That is why the presence refusal may stand
#: aside for it and for nothing else.
#:
#: ``anyOf`` and ``oneOf`` hold a DISJUNCTION and appending to one is a different act -- it
#: changes what the existing branches mean. Under ``oneOf`` it can even NARROW by double
#: match: an instance matching two branches is refused on the count, and a third branch it
#: also matches does not rescue it. So those two keep the refusal, and every keyword whose
#: value is not a list keeps it by construction.
APPENDABLE = "allOf"


class Replacement(NamedTuple):
    """One PUBLISHED document, replaced whole by the patch set's own copy of it.

    **THE THIRD KIND, and the one :func:`load` used to refuse by name.**  Its message --
    *"a patch REPLACING a published document is a different operation from this one and the
    record check could not tell the two apart"* -- was right about both halves, and the
    second half is why this kind exists rather than being bolted onto that one: a
    replacement's evidence is NOT :func:`differing`.

    **WHAT IT IS FOR, which is narrower than "editing a document".**  An extraction moves a
    subschema into a document of its own and leaves the accepted set alone by construction,
    because the site comes to ``$ref`` the thing it used to state.  An addition states one
    keyword at one node.  Neither can express a statement moving BETWEEN two nodes of one
    document -- a transposition -- because that is a removal at one pointer and an addition
    at another, and the addition kind refuses a node that already states the keyword
    (``#/oneOf/0`` already states ``properties``).  ``patches/9200``'s own summary records
    the gap: *"A REMOVAL entry is a FOURTH kind and has no instance but this one."*

    **AND ITS PROOF OBLIGATION IS ACCEPTANCE AND NOT IDENTITY.**  ``differing`` asks whether
    the patched record is byte-identical to the published one at every pointer.  A
    transposition differs at both pointers BY CONSTRUCTION and ``properties`` is not an
    annotation, so :func:`seen_by_a_validator` is non-empty too -- and a GREEN result there
    would mean the patch changed nothing.  Grading this kind by that check would therefore
    refuse every instance of it, correctly by the check's own terms and wrongly as evidence.

    What stands in its place is a two-sided draw: ``survey/patch_acceptance.py`` takes the
    harness's own witnesses at every node of the document that constrains the WHOLE instance
    -- draft-07 applies ``allOf``, ``oneOf``, ``if``/``then``/``else`` and ``not`` to the
    same instance, so a value drawn at an arm is a candidate payload for the root and needs
    no lifting -- pools the draws from BOTH texts, and puts every one to both roots.  Zero
    verdict changes is the admissibility line, and the artifact is
    ``test-results/patch-acceptance/``.  It is a STRONGER obligation than
    ``seen_by_a_validator``'s and a weaker one than byte-identity, and it is the only one of
    the three this kind can have.

    **The expiry clause, which every kind owes.**  An extraction retires when the published
    bundle comes to hold its document; an addition retires when the node comes to state its
    keyword.  A replacement retires when **the published document is already what the patch
    set carries**, and :func:`replacements` raises there rather than copying identical bytes
    -- the day upstream lands the transposition, the entry is deleted and nothing changes.

    **AND THE EXPIRY CLAUSE IS HALF THE DISCIPLINE THIS KIND NEEDS, which the 3.2 -> 3.3
    bump proved by costing 1,957 witnesses.**  It fires on byte EQUALITY, so a carried file
    that differs for the WRONG reason -- it was computed from an older release of the same
    document, and copying it puts that release's text back -- is indistinguishable from one
    that differs for the right one.  :data:`AUTHORED_AGAINST` is the other half: the entry
    records WHICH published text the difference was taken against, and
    :func:`_authored_against` refuses the copy when the published document is not that one.
    """

    #: The bundle-relative path, which the published bundle MUST already hold -- the exact
    #: inverse of an extraction's, and the reason the two cannot share a loader.
    document: str
    #: What the upstream bundle does, in the manifest's own words (:func:`_judged`).
    defect: str
    #: Where we said so.  An entry with neither is a preference and is refused.
    ask: str
    #: The PUBLISHED document this file was authored against, as the digests the entry
    #: declares (:data:`AUTHORED_AGAINST`, :func:`_authored_against`).  Empty where the entry
    #: declares none, which is the obligation
    #: ``tests_emit/test_a_replacement_names_its_base.py`` gates.
    authored_against: tuple[str, ...] = ()


def replacements(patch_set: Path, published: Path) -> tuple[Replacement, ...]:
    """The patch set's replacements, in manifest order, checked against the published bundle.

    Raises ``ValueError``, and each refusal is one of the kind's declared properties:

    * **the published bundle holds no such document.**  The inverse of
      :func:`load`'s refusal, and it is what tells a replacement from an extraction: a
      document the bundle does not hold is an ADDED document, whose proof is the record
      check, and routing it here would give it the weaker obligation;
    * **the patch set carries no file at that path**, so there is nothing to replace with;
    * **the published document is already what the patch set carries** -- THE EXPIRY
      CLAUSE.  The instruction is to delete the entry, never to copy identical bytes:
      ``apply`` skipping the write would make a landed ask indistinguishable from a live
      one, which is the failure mode ``additions``' own guarantee exists to stop;
    * **the entry names no defect or no ask** (:func:`_judged`);
    * **the published document is not the one the carried file was authored against**
      (:data:`AUTHORED_AGAINST`, :func:`_authored_against`) -- THE BUMP CLAUSE, and the one
      the expiry clause above structurally cannot be.  Expiry fires on byte EQUALITY, so all
      it can read is "differs" and it cannot ask WHY; a file authored against an older
      release of the same document differs for a reason that REVERTS upstream's work, and on
      the 3.2 -> 3.3 bump three entries of this repository did exactly that over 1,957
      witnesses.  Re-authoring an entry is then two lines of its manifest: the new digest
      and the new ``measured`` figure.

    The replacement TEXT is read by :func:`apply` and never carried here, for
    :class:`Extraction`'s stated reason: the thing checked and the thing written must be one
    file and not a manifest copy of it.
    """
    manifest = json.loads((patch_set / MANIFEST).read_text())
    held = set(bundle.portable(published))
    out: list[Replacement] = []
    for entry in manifest.get("replacements", ()):
        document = entry["document"]
        defect, ask = _judged(entry, document)
        if document not in held:
            raise ValueError(
                f"{document}: the published bundle holds no such document, so this is an "
                "ADDED document and not a replacement -- an added document's proof is the "
                "record check and belongs in `extractions`"
            )
        path = patch_set / DOCUMENTS / document
        if not path.is_file():
            raise ValueError(f"{document}: the patch set carries no such document")
        if json.loads(path.read_text()) == bundle.read(published, document):
            raise ValueError(
                f"{document}: the published document is ALREADY what this patch set "
                "carries, so the ask has landed upstream -- DELETE the entry; do not copy "
                "identical bytes, which would make a landed ask look like a live one"
            )
        against = _authored_against(entry, document, published)
        out.append(Replacement(document, defect, ask, against))
    return tuple(out)


def stated_after(node: Mapping, keyword: str, value: object) -> object:
    """What ``node`` states at ``keyword`` once an entry carrying ``value`` applies.

    **ONE ANSWER FOR THREE READERS**, which is :func:`added_at`'s own requirement read one
    keyword wider: *"the two kinds of override cannot disagree about which node a pointer
    names"*. :func:`additions` asks it to decide whether the entry is an append or a
    collision, :func:`added_at` asks it to write the node, and :func:`_direction` asks it to
    build the patched node it screens candidates against. Three places computing a merge
    separately is three chances for the checker to admit what the rewriter then writes
    differently.

    An append where :data:`APPENDABLE` is the keyword and both sides are lists; a REPLACE
    everywhere else, which is what every entry did before and what every non-``allOf``
    entry still does.
    """
    if not appends(node, keyword, value):
        return copy.deepcopy(value)
    return [*copy.deepcopy(node[keyword]), *copy.deepcopy(value)]


def appends(node: Mapping, keyword: str, value: object) -> bool:
    """Does an entry carrying ``value`` APPEND at ``keyword``, rather than add or collide?

    Three conditions and each one is load-bearing: the keyword is :data:`APPENDABLE`, the
    node already states it, and both the published value and the entry's are lists. A node
    whose ``allOf`` is not a list is malformed for draft-07, and such an entry falls back to
    the presence refusal rather than to a merge this function would have to invent.
    """
    return (
        keyword == APPENDABLE
        and keyword in node
        and isinstance(node[keyword], list)
        and isinstance(value, list)
    )


def added_at(node: dict, pointer: str, keyword: str, value: object) -> dict:
    """``node`` with ``keyword`` added at ``pointer``, and nothing else moved.

    Rebuilt rather than mutated, by the same pair of functions
    (:func:`codegen.bundle.subschemas`, :func:`codegen.bundle.rebuilt`) that
    :func:`rewritten` descends and that :func:`codegen.bundle.record` inlines along, so the
    two kinds of override cannot disagree about which node a pointer names.

    The keyword lands LAST in the node's key order, which is the one latitude RFC 8259
    gives an object's members and the latitude :func:`differing` already takes over the
    canonical serialisation.
    """
    if pointer == "":
        return {**copy.deepcopy(node), keyword: stated_after(node, keyword, value)}
    done: dict[str, object] = {}
    for _, suffix, sub, _ in bundle.subschemas(node):
        if isinstance(sub, dict) and (pointer == suffix or pointer.startswith(f"{suffix}/")):
            done[suffix] = added_at(sub, pointer[len(suffix) :], keyword, value)
    descended = {keyword_ for keyword_, _, _, _ in bundle.subschemas(node)}
    return {
        key: bundle.rebuilt(key, value_, done) if key in descended else copy.deepcopy(value_)
        for key, value_ in node.items()
    }


def _matches(node: Mapping, position: keywords.Position, held: Extraction) -> bool:
    """Does ``held``'s node account for every ACCEPTANCE keyword ``node`` states?

    Both halves are draft-07's, read through the one predicate ``record`` itself reads
    (:func:`codegen.bundle.is_an_annotation`), so there is no second list of which keyword
    decides acceptance:

    * every constraining keyword of the TARGET is already stated at the site, with the same
      value.  A target stating one the site does not would narrow the site;
    * every key of the SITE that the target does not state is an annotation.  Draft-07
      IGNORES a ``$ref``'s siblings, so a constraining key left beside one is a key the
      patched document stops asserting -- and ``_beside`` keeps it in the record, so the
      record check alone would pass over exactly that widening.

    An ANNOTATION on either side is free in both directions: the target's reaches the
    record only where the site states none, and the site's always wins.  That asymmetry is
    the one difference between the patched record and the published one, and it is
    reported rather than hidden -- see :func:`differing`.
    """
    if "$ref" in node:
        return False
    for key, value in held.subschema.items():
        if bundle.is_an_annotation(key, position):
            continue
        if key not in node or node[key] != value:
            return False
    return all(key in held.subschema or bundle.is_an_annotation(key, position) for key in node)


def rewritten(
    document: str,
    node: dict,
    extractions: Sequence[Extraction],
    pointer: str = "",
    position: keywords.Position = keywords.Position.ROOT,
) -> dict:
    """``node`` with every subschema an extraction accounts for replaced by a ``$ref``.

    The ROOT is never rewritten, at any depth: a document whose whole text became a
    reference would stop being the document the bundle publishes under that path, and no
    site this patch set extracts is a root.
    """
    done: dict[str, object] = {}
    for _, suffix, sub, at in bundle.subschemas(node):
        if not isinstance(sub, dict):
            continue
        here = f"{pointer}{suffix}"
        held = next(
            (
                e
                for e in extractions
                if (document, here) not in e.apart and _matches(sub, at, e)
            ),
            None,
        )
        if held is None:
            done[suffix] = rewritten(document, sub, extractions, here, at)
        else:
            # Every key the target does not ALREADY STATE IDENTICALLY stays at the site.
            # Dropping a key merely because the target also spells it would hand the
            # record the TARGET's value -- and a site's own ``description`` is the whole
            # reason the site is worth reading, so a rewrite that silently replaced 307
            # of them with one generic sentence would be a worse document than the one it
            # patched.  Keeping it is also what ``_beside`` expects: an annotation
            # sibling's value wins, so the site's text comes back out of the record.
            rest = {
                key: copy.deepcopy(value)
                for key, value in sub.items()
                if key not in held.subschema or held.subschema[key] != value
            }
            done[suffix] = {"$ref": held.uri, **rest}
    descended = {keyword for keyword, _, _, _ in bundle.subschemas(node)}
    return {
        key: bundle.rebuilt(key, value, done) if key in descended else copy.deepcopy(value)
        for key, value in node.items()
    }


def _absolute_prefixes(node: object, documents: Collection[str]) -> set[str]:
    """Every PUBLICATION BASE the ``$ref``/``$id`` literals under ``node`` spell.

    A prefix is counted only where what follows it names a document of the bundle, which
    is :func:`bases`' own reading -- so an external reference to another authority is not
    mistaken for this bundle's base.
    """
    found: set[str] = set()
    if isinstance(node, Mapping):
        for key, value in node.items():
            if key in ("$ref", "$id") and isinstance(value, str):
                head, _ = bundle.split_ref(value)
                named = bundle.document_for(head, documents) if head else None
                if named is not None and head.endswith(named):
                    found.add(head[: len(head) - len(named)])
            else:
                found |= _absolute_prefixes(value, documents)
    elif isinstance(node, list):
        for value in node:
            found |= _absolute_prefixes(value, documents)
    return found


def rebased(text: str, carried: Path, published: Path) -> str:
    """``text`` with every publication base it spells replaced by ``published``'s own.

    **A PATCH SET'S DOCUMENT IS AUTHORED AGAINST ONE BUNDLE AND APPLIED TO ANOTHER, AND AN
    ABSOLUTE ``$ref`` CANNOT BE RIGHT FOR BOTH.**  The seven sets of :data:`BUILD` were
    written against 3.2 and spell ``https://adcontextprotocol.org/schemas/3.2.7/``; copied
    unchanged into a 3.3 bundle they inject that literal into a bundle published under
    ``.../3.3.0/``, and :func:`bases` then reports a bundle that does not agree with itself.

    **MEASURED, and it is the whole of the remaining disagreement.**  Over
    ``for_build(schemas/cache/3.3)``: 4,485 references spell ``.../3.3.0/``, 61 the beta of
    the same release line, **67 spell ``.../3.2.7/`` and all 67 are in the four documents
    this BUILD REPLACES** -- ``media-buy/get-reporting-status-response.json`` (26),
    ``core/assets/asset-union.json`` (25), ``media-buy/get-products-response.json`` (13),
    ``core/app-item.json`` (3).  Not one is upstream's.  With them re-based the agreement is
    4,613 of 4,614 and the single dissent left is upstream's own stale ``.../3.2.1/`` in
    ``extensions/adcp.json``.

    **ACCEPTANCE CANNOT MOVE, which is what makes this a spelling and not a patch.**
    ``bundle.document_for`` resolves an absolute head by the document path it ENDS WITH, so
    both spellings already named the same document and every reader of either resolved it
    identically.  What changes is which base the bundle is seen to publish under.

    **A TEXT EDIT AND NOT A ROUND TRIP**, for :func:`apply`'s own measured reason: the
    prefixes are COLLECTED from the parsed document and then substituted in the file's
    bytes, so nothing else about the file moves.  ``json.dumps`` here would re-serialise the
    document and drag its source identity -- and every referrer's -- with it.

    A prefix is replaced only where it already resolves to a document of ``published``;
    an external reference to another authority is left alone.
    """
    target = bases(published).prefix
    documents = set(bundle.portable(published))
    for prefix in sorted(
        _absolute_prefixes(json.loads(carried.read_text()), documents), key=len, reverse=True
    ):
        if prefix != target:
            text = text.replace(prefix, target)
    return text


def sites(published: Path, extractions: Sequence[Extraction]) -> list[tuple[str, str, str]]:
    """Every ``(document, pointer, uri)`` the patch turns into a reference, sorted.

    A function of the published bundle and the manifest, which is what makes the patch a
    handful of files rather than an 800-line list of pointers: the sites are DERIVED by the
    same match that rewrites them, so the manifest cannot name a site the rewrite misses or
    miss one it rewrites.
    """
    out = []
    for document in bundle.portable(published):
        doc = bundle.read(published, document)
        after_doc = rewritten(document, doc, extractions)
        for pointer, before in bundle.nodes(doc):
            after = bundle.node_at(after_doc, pointer)
            if isinstance(after, dict) and after.get("$ref") != before.get("$ref"):
                out.append((document, pointer, after["$ref"]))
    return sorted(out)


def stale(published: Path, extractions: Sequence[Extraction]) -> list[tuple[str, str]]:
    """Exclusions naming a site the shape no longer matches, sorted.

    A stale exclusion is the one way this manifest can rot silently: the day the site it
    names loses the shape, the entry stops excluding anything, and the next site to GAIN
    the shape at that pointer is rewritten with no one having looked at what it means.
    So the check asks for exactly what the exclusion claims -- that there IS a
    shape-matching site here and that it means something else.
    """
    out = []
    for held in extractions:
        bare = Extraction(held.document, held.pointer, held.uri, held.subschema, frozenset())
        for document, pointer in sorted(held.apart):
            doc = bundle.read(published, document) if (published / document).is_file() else None
            node = None if doc is None else bundle.node_at(doc, pointer)
            at = _position_of(doc, pointer) if isinstance(node, dict) else None
            if at is None or not isinstance(node, dict) or not _matches(node, at, bare):
                out.append((document, pointer))
    return sorted(out)


def _position_of(root: dict | None, pointer: str) -> keywords.Position | None:
    """The position the node at ``pointer`` occupies, by the one descent.

    A walk and not a reading of the pointer's text: the table decides what position a
    keyword holds its subschemas at, and ``/properties/x`` spells a PROP only because the
    table's row for ``properties`` says so.
    """
    if root is None:
        return None
    found: dict[str, keywords.Position] = {"": keywords.Position.ROOT}

    def walk(node: dict, at: str) -> None:
        for _, suffix, sub, position in bundle.subschemas(node):
            if isinstance(sub, dict):
                found[f"{at}{suffix}"] = position
                walk(sub, f"{at}{suffix}")

    walk(root, "")
    return found.get(pointer)


def apply(published: Path, patch_set: Path, out: Path) -> tuple[Extraction, ...]:
    """Write the patched bundle to ``out``: every published file, rewritten, plus the new ones.

    ``bundled/`` and ``mcp/`` are copied as they stand.  They are PROJECTIONS of the
    documents this rewrites, regenerated upstream from the same sources, so patching them
    here would state a second answer to a question the published bundle answers once --
    and nothing reads them (``bundle.portable`` excludes them, which is the population the
    record check ranges over).

    **The ADDITIONS land after the rewrite**, on the node the rewrite left at that pointer.
    Both orders are defensible and this one is checkable: a keyword added before the
    rewrite would be a sibling the match reads as an annotation, so the entry that asked for
    it would silently decide whether its own site still matched an extraction.

    **A DOCUMENT THE PATCH DOES NOT REWRITE KEEPS THE PUBLISHED BYTES, and the write is
    skipped rather than made identical.**  ``copytree`` above has already put the published
    file there, so a document the rewrite and the additions both leave alone is already
    correct on disk and re-serialising it can only change it.  Measured over the BUILD's
    1,625 files before this line existed: 571 identical (``bundled/`` and ``mcp/``, which
    this loop never visits), **854 differing by a trailing newline alone** -- re-serialised,
    semantically untouched -- and 200 differing in content.

    **AND THE TRAILING NEWLINE WAS NOT COSMETIC**, which is the whole reason this is a
    decision and not a tidy-up.  ``bundle.source_identities`` digests a document's own RAW
    BYTES and its reference closure's, so each of those 854 moved its own key and dragged
    every referrer's with it: source identity moved for 1,054 of 1,054 documents, every
    accepts-corpus entry in the repository missed, and the whole graded population drew cold
    -- for one byte of whitespace in documents the patch says nothing about.  With the write
    skipped the moved set is 434 of 1,054 and 873 of 2,598 graded pairs keep their committed
    floor entry.

    It is the class ``docs/plan/rebuild-plan.md`` §9 already names -- *"I re-serialised
    brand.json with json.dumps to insert one key"* -- arriving inside the build instead of
    inside a review: **edit, or copy, the text; never round-trip the parsed object for its
    own sake.**  The gate is
    ``tests/test_patch_8525.py::test_a_document_the_patch_leaves_alone_keeps_the_published_bytes``,
    which equates the set that moved by BYTES with the set that moved by CONTENT --
    ``test_the_measurement_8525_argues_from_is_reproducible`` compares parsed objects and is
    blind to this by construction.

    **AND APPLYING A SET THIS DIRECTORY ALREADY HOLDS IS REFUSED HERE, BY A MESSAGE ABOUT THE
    DOUBLE APPLICATION** (``docs/plan/architecture.md``, "AND A BUNDLE DIRECTORY MUST SAY
    WHETHER IT IS PATCHED").  This is the exact line where the defect used to raise
    :func:`load`'s *"the published bundle already holds it"* -- the EXPIRY sentence, which
    means an override's defect is gone upstream and the entry should be deleted.  The
    mechanism was right and the message was about the wrong thing, and the two readings carry
    opposite instructions.  :func:`sets_applied` makes the state a property of the VALUE, so
    the refusal arrives before :func:`load` is asked a question it would answer ambiguously.

    **THE EXPIRY REFUSAL IS NOT WEAKENED BY IT, and must not be.**  This one ranges over
    *"this set is in the record beside ``published``"* and nothing else: a set NOT in that
    record still reaches :func:`load` and :func:`additions`, which still raise where the
    published bundle already holds an extraction's document or already states an addition's
    keyword.  That is how an override retires itself when upstream fixes the schema, and it
    still fires -- against ``schemas/cache/3.3``'s ``brand.json#/definitions/
    data_subject_contestation``.

    **AND THAT ONE FIRING IS NOT AN UPSTREAM FIX, which is the opposite reading and the one
    this sentence used to carry.**  ``schemas/cache/3.3`` was built at ``9c32fa997``, a
    commit on the FORK's branch ``schemas/title-data-subject-contestation-8735`` -- OUR OWN
    ASK #8735, authored by us, on no upstream branch and under no tag.  So the ``title`` the
    refusal reads is one WE wrote, and **upstream has never published it.**  Measured over
    all four pinned bundles: 18 of 18 entries APPLY on ``schemas/cache/3.2`` (3.2.4), on
    ``schemas/cache/3.2.8`` and on ``schemas/cache/3.3.0-beta.4`` -- upstream's newest 3.3 --
    with **0 already-landed**, and ``schemas/cache/3.3`` alone reads 17 APPLIES + 1 expired.
    Five 3.3 releases (beta.0 through beta.4) and four 3.2.x releases fixed NONE of the 18.
    The clause is therefore exercised against our own fork's bytes, and the day it fires
    because a defect went away upstream is still ahead.

    **The output carries a record of what it holds** (:func:`_a_patched_record`),
    written beside the directory and never inside it -- ``bundle.portable`` enumerates
    ``rglob("*.json")`` under the bundle root, so a record written there would be a 1,626th
    document, compiled and graded like a schema.
    """
    done = sets_applied(published)
    if done is not None and str(patch_set) in done:
        raise ValueError(
            f"{patch_set} is already applied to {published}: the record beside it says "
            f"{', '.join(done)}. This is a DOUBLE APPLICATION and NOT an expiry -- the "
            "entry's defect is not gone upstream, the table has simply been applied twice, "
            "so do not delete anything; hand the PUBLISHED bundle to one derivation "
            "(`for_build`) instead"
        )
    extractions = load(patch_set, published)
    grown = additions(patch_set, published)
    #: **READ BEFORE THE COPY, so a refused entry refuses the whole application** and never
    #: leaves half a bundle: :func:`replacements`' expiry clause is the one that fires when
    #: an ask lands upstream, and a run that had already written files before meeting it
    #: would present a materialised directory beside a traceback.
    swapped = replacements(patch_set, published)
    if out.exists():
        shutil.rmtree(out)
        # The record goes with the directory it describes.  A record outliving its bundle
        # would be read as a statement about whatever is written there next, which is the
        # ambiguity this whole mechanism exists to remove, one level up.
        record_path(out).unlink(missing_ok=True)
    shutil.copytree(published, out)
    for document in bundle.portable(published):
        before = bundle.read(published, document)
        doc = rewritten(document, before, extractions)
        for grows in grown:
            if grows.document == document:
                doc = added_at(doc, grows.pointer, grows.keyword, grows.value)
        if doc == before:
            continue
        (out / document).write_text(json.dumps(doc, indent=2) + "\n")
    for held in extractions:
        destination = out / held.document
        destination.parent.mkdir(parents=True, exist_ok=True)
        carried = patch_set / DOCUMENTS / held.document
        # **RE-BASED ONTO THE TARGET BUNDLE'S PUBLICATION BASE** (:func:`rebased`): the set
        # was authored against one bundle and an absolute ``$ref`` cannot be right for two.
        # A text edit over the bytes, so the copy is still the diff a reviewer reads.
        destination.write_text(rebased(carried.read_text(), carried, published))
    #: **AFTER the rewrite and the additions, and the file is COPIED rather than
    #: re-serialised** -- the same two decisions an extraction's write makes, for the same
    #: two reasons.  Last, because a replacement states the document whole: an addition
    #: landing on top of it would be stating a keyword at a node the replacement has already
    #: decided, and the entry that asked for it could not say which text it was added to.
    #: Copied, because ``apply``'s own measurement is that round-tripping a document for its
    #: own sake moves 854 files by a trailing newline and drags every referrer's source
    #: identity with it; the patch set's file IS the diff a reviewer reads.
    for swap in swapped:
        destination = out / swap.document
        destination.parent.mkdir(parents=True, exist_ok=True)
        carried = patch_set / DOCUMENTS / swap.document
        destination.write_text(rebased(carried.read_text(), carried, published))
    record_path(out).write_text(
        json.dumps(
            _a_patched_record(_ground_of(published), [*(done or ()), str(patch_set)]),
            indent=2,
        )
        + "\n"
    )
    return extractions


def census(published: Path, keyword: str = "pattern") -> dict[object, list[tuple[str, str]]]:
    """Every node stating ``keyword``, grouped by the value it states, over ``portable``.

    The measurement #8525 is built on, kept beside the patch it argues for so the figures
    in the issue are reproducible from the same walk the rewrite uses rather than from a
    script that no longer exists.
    """
    out: dict[object, list[tuple[str, str]]] = {}
    for document in bundle.portable(published):
        doc = bundle.read(published, document)
        for pointer, node in bundle.nodes(doc):
            if keyword in node:
                value = node[keyword]
                if isinstance(value, (str, int, float, bool)) or value is None:
                    out.setdefault(value, []).append((document, pointer))
    return out


class Difference(NamedTuple):
    """One pointer at which the published record and the patched one disagree.

    ``keys`` is what the disagreement IS ABOUT -- the keys one side states and the other
    does not, or the single key whose value changed -- and ``position`` is the position the
    node holding them occupies.  Together they are what :func:`seen_by_a_validator` reads,
    so classifying a difference needs no second list of which keyword decides acceptance.
    """

    document: str
    pointer: str
    keys: tuple[str, ...]
    position: keywords.Position | None
    detail: str

    def __str__(self) -> str:
        return f"{self.document}#{self.pointer or '/'}: {self.detail}"


def differing(published: Path, patched: Path) -> Iterator[Difference]:
    """Every pointer at which the two bundles' records disagree.

    THE ADMISSIBILITY CHECK of §1, and it is the patch's whole evidence.  Empty means the
    patch is byte-identical where it matters most: ``record`` inlines every cross-document
    reference, so resolving the patch returns the published document or this names the
    pointer at which it does not.

    Over ``bundle.portable(published)`` and never a written list (§9: a generic check does
    not hand-write the set it ranges over), so a document the patch touches and the author
    forgot cannot escape it.

    Byte-identity is taken over the CANONICAL serialisation -- object keys sorted, which is
    exactly the latitude RFC 8259 gives an object's members, and the one difference a
    rewrite is entitled to: an inlined target's keys arrive before the referring node's,
    where the published document wrote them in its own order.  Every other difference,
    including a list's order, is reported.

    **AND THE RECORD'S OWN STORAGE IS PUT BACK BEFORE THE COMPARISON**
    (:func:`codegen.bundle.expanded`), because the hoisting is NUMBERED IN WALK ORDER and a
    patch that adds a keyword at one node changes which subtrees are identical.
    ``docs/plan/architecture.md``, "THE RECORD'S TEXT IS A DAG; ITS POINTERS ARE NOT": *"The
    hoisting is a storage representation and the readers dereference through it; it is not a
    renaming."*  So a comparison made THROUGH it is comparing two different nodes wherever an
    index has shifted.

    **Measured, and it is why this line exists.**  The first run of this check over an
    override table of 162 additions reported **2,648 differences** in
    ``compliance/comply-test-controller-request.json`` alone -- ``#/definitions/Shared479``
    gaining an ``enum`` and losing its ``properties``, ``Shared512`` becoming ``Shared511``
    at every referrer -- and :func:`seen_by_a_validator` was non-empty on every one of them.
    Not one was a keyword the patch moved: one more distinct subtree shifted the whole
    numbering by one, and the check compared each stored entry against its neighbour.  A
    check that reddens on a storage index is a check that cannot be read.

    KNOWN COST: :func:`codegen.bundle.record` is O(paths through the reference graph) and
    this takes 2,108 of them, which is minutes rather than seconds.  The population is the
    whole bundle and the check is the deliverable, so the cost is paid rather than sampled.
    What is NOT paid 2,108 times any more is the directory scan each one used to open with:
    the two document sets are read once below and threaded in, which is ``record``'s own
    docstring and ``docs/plan/architecture.md``'s rule.
    """
    # The two document sets, read ONCE each and threaded into every ``record`` below:
    # ``docs/plan/architecture.md``, "a set derived from the directory is also an
    # argument".  TWO of them here and not one, because this check reads two bundles and
    # a reference's head resolves against the bundle it was found in -- which is the
    # second thing threading makes visible that a cache keyed on a path would have to be
    # trusted to get right.
    in_published = set(bundle.portable(published))
    in_patched = set(bundle.portable(patched))
    for document in sorted(in_published):
        # THE EXPANSION IS BOUND TO ITS OWN NAME and does not overwrite the record's.
        # ``bundle.record`` answers ``dict | Refusal`` and ``bundle.expanded`` answers
        # ``object`` -- an HONEST return type for a generic recursive walk and not an
        # imprecision to suppress, because the walk dereferences THROUGH the storage, so
        # what comes back at a storage reference is whatever that root's own section holds,
        # and the walk carries no table of which keys hold a subschema.  Writing the
        # expansion back onto the narrowed name would claim the narrowing survived a call
        # that does not promise it.  So the record is read under ``stored_*`` -- which is
        # the form it arrives in -- the expansion is declared at the type ``expanded``
        # actually states, and the screen below is what establishes mapping-ness from here.
        # That screen is the one the rest of this loop relies on and it CAN still fail: a
        # refused record reaches it and is reported as a difference, unexpanded.
        stored_before = bundle.record(published, document, in_published)
        stored_after = bundle.record(patched, document, in_patched)
        before: object = (
            bundle.expanded(stored_before, stored_before)
            if isinstance(stored_before, Mapping)
            else stored_before
        )
        after: object = (
            bundle.expanded(stored_after, stored_after)
            if isinstance(stored_after, Mapping)
            else stored_after
        )
        if not isinstance(before, Mapping) or not isinstance(after, Mapping):
            if type(before) is not type(after) or before != after:
                yield Difference(
                    document, "", (), None,
                    f"the record is {before!r} published and {after!r} patched",
                )
            continue
        yield from _disagreements(document, "", before, after, _positions(after))


def seen_by_a_validator(found: Iterable[Difference]) -> list[Difference]:
    """Those differences a draft-07 validator can act on.

    The ACCEPTANCE half of the check, and it reads the same predicate ``record`` reads to
    decide a ``$ref``'s sibling (:func:`codegen.bundle.is_an_annotation`): a difference
    confined to keys whose cell compiles to no type, no field and no rule is a difference
    in what the document SAYS ABOUT ITSELF, and a difference at any other key is a
    difference in what it accepts.

    A patch leaving this empty has not forked the protocol.  It is strictly weaker than
    §1's byte-identity and is NOT a substitute for it -- both are reported, because which
    of the two is the admissibility line is a decision for the plan and not for its
    implementation.
    """
    return [
        d
        for d in found
        if d.position is None
        or not d.keys
        or any(not bundle.is_an_annotation(key, d.position) for key in d.keys)
    ]


def _positions(root: Mapping) -> dict[str, keywords.Position]:
    """Every pointer of ``root`` that holds a subschema, and the position it holds it at."""
    found: dict[str, keywords.Position] = {"": keywords.Position.ROOT}

    def walk(node: Mapping, at: str) -> None:
        for _, suffix, sub, position in bundle.subschemas(node):
            if isinstance(sub, dict):
                found[f"{at}{suffix}"] = position
                walk(sub, f"{at}{suffix}")

    walk(root, "")
    return found


def _canonical(node: object) -> str:
    return json.dumps(node, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _disagreements(
    document: str,
    pointer: str,
    before: object,
    after: object,
    at: Mapping[str, keywords.Position],
) -> Iterator[Difference]:
    """The deepest pointers at which two records disagree, and what differs there.

    A whole-record byte compare answers the question, and answers it as one unreadable
    diff; this walks into the mappings that agree on their key set so the failure names a
    POINTER, which is what a reviewer who does not trust us needs in order to check one.
    """
    if _canonical(before) == _canonical(after):
        return
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        gained, lost = sorted(set(after) - set(before)), sorted(set(before) - set(after))
        if gained or lost:
            yield Difference(
                document,
                pointer,
                tuple(gained + lost),
                at.get(pointer),
                f"the patched node gains {gained} and loses {lost}",
            )
        # The SHARED keys are compared whether or not the key sets agreed.  Returning on
        # a key-set difference is how a changed VALUE hides behind an added key: the
        # rewrite that dropped a site's own ``description`` and let the target's stand in
        # its place reported here as a gain of ``$schema`` and ``title``, and the
        # substituted sentence was never looked at.
        for key in before.keys() & after.keys():
            yield from _disagreements(
                document, f"{pointer}/{bundle.escape_key(key)}", before[key], after[key], at
            )
        return
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        for index, (one, other) in enumerate(zip(before, after, strict=True)):
            yield from _disagreements(document, f"{pointer}/{index}", one, other, at)
        return
    head, _, key = pointer.rpartition("/")
    yield Difference(
        document,
        pointer,
        (bundle.unescape_key(key),),
        at.get(head),
        f"{_canonical(before)} becomes {_canonical(after)}",
    )


def added(published: Path, patched: Path) -> list[str]:
    """The documents the patched bundle holds and the published one does not."""
    return sorted(set(bundle.portable(patched)) - set(bundle.portable(published)))


def removed(published: Path, patched: Path) -> list[str]:
    """The documents the published bundle holds and the patched one does not."""
    return sorted(set(bundle.portable(published)) - set(bundle.portable(patched)))


def report(published: Path, extractions: Collection[Extraction]) -> str:
    """One line per extraction: how many sites it takes, over how many documents."""
    found = sites(published, tuple(extractions))
    lines = []
    for held in extractions:
        mine = [s for s in found if s[2] == held.uri]
        lines.append(
            f"{len(mine):4d} sites  {len({d for d, _, _ in mine}):3d} docs  "
            f"{held.document}#{held.pointer}  {_canonical(held.subschema)}"
        )
    return "\n".join(lines)
