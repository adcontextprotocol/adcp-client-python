# `adcp.types.registry` is 155 classes, and the standing-course figure is 8

> **RE-TITLED 2026-11-24, TWICE REFUTED BY THIS DOCUMENT'S OWN BODY.** This read "155
> classes, 25 duplicates, and 11 contested public words". Both figures moved under later
> sections of this same file and neither moved the heading, which is the failure
> `CLAUDE.md` §"A BEAD'S TITLE IS WHAT GETS READ" names: nobody reads to the end of a
> document before quoting its first line. **The 25 became 20 and then 12** when the join
> switched from field names to member sets and then to the per-kind rule; **the 11 became
> 14 and then 8** — the public words that still resolve into `adcp.types.registry` while a
> core document states the subject. The 8 are 4 HELD with the owner and 4 CLOSED, with no
> MAP IT, no ONE-TO-MANY and no EMITTER DEFECT outstanding.
>
> **AND "MEASUREMENT ONLY" IS NO LONGER TRUE EITHER.** It was true for the first two
> sections. §"THE RENAMED-COUNTERPART TABLE" shipped `codegen/facade.py`'s
> `_RENAMED_COUNTERPARTS` and the regenerated `src/adcp/types/__init__.py`, and seven
> vendored words now resolve into the emitted tree. Each section below says what it
> measured and what it changed; this heading no longer speaks for all of them.

`python -m survey registry_projection`
writes `test-results/registry-projection/projection.json`, one row per class with all three
joins and the verdict derived from them.

**THE VERDICT FIRST: this is neither one name nor a whole module.** It is a module whose
public surface is wrong and whose contents are mostly its own: **25 of 155 classes duplicate a
core-schema subject, 41 are registry-only, 89 are undecidable by structure alone** — and **11
duplicates hold a public word**. Retiring the module would delete 41 shapes nothing else
states; repairing one name would leave 10 more words resolving to the wrong tree.

## THE COUNTS

| | | |
|---|---|---|
| **(a) DUPLICATE** of a core-schema subject | **25** | 23 on the adapter table's own evidence, 2 on a unique subset match |
| **(b) REGISTRY-ONLY** | **41** | 38 registry-internal, 3 reached from an HTTP endpoint |
| **(c) UNDECIDABLE** by this instrument | **89** | structure cannot say which subject — see below |

**(c) at 57 % is a limit of the join and is reported as one.** The dominant sub-reasons are
partial overlaps on small shapes — "best core overlap is 2 of 3", "a subset of 7 core classes
and matches none exactly". A field-NAME set with no type comparison cannot separate
`{type, value}` on a registry identifier from `{type, value}` on seven core nodes. **Closing
(c) needs the TYPES, which means lowering both sides to a comparable key** — the decided key
(`catalogue.Admitted.of`) does that for core nodes and there is no equivalent for the OpenAPI
side. That is a second instrument, not a tightening of this one.

## THE PUBLIC-WORD HALF, WHICH IS THE DEFECT

| | |
|---|---|
| classes in `adcp.types.__all__` | **155 — all of them** |
| reachable as `adcp.types.<Name>` | **155** |
| ... where the word resolves to the REGISTRY class | **134** |
| ... and that class is a duplicate (a) | **11** |

The eleven: `AdagentsAuthorizationType`, `AdagentsDiscoveryMethod`, `AdagentsValidationIssue`,
`AuthorizedAgent`, `Code`, `FeedPage`, `Mode`, `PolicyEnforcement`, `Reason`, `Role`,
`VerifiedRole`. **Each is a word whose core-schema subject is emitted and whose public
binding points at the OpenAPI projection instead.** That is a correctness defect and not a
cleanup: a consumer writing `adcp.types.Role` gets the registry's enum, and nothing tells them
a core-schema `Role` exists.

The other 21 of the 155 resolve to something that is NOT the registry class — the word is
already taken by another tree, so those bindings are dead weight rather than contested.

## THE BRIEF'S WORKED EXAMPLE IS A MIS-JOIN, AND THE REAL MECHANISM IS WORSE

The brief reads *"`AuthorizedAgent` keeping 2 of the OpenAPI node's own 18 properties"*. The
generator is **not** narrowing anything. Measured:

| class in `registry.py` | fields | the YAML node it projects |
|---|---|---|
| `AuthorizedAgent` | 2 | `.../ResolvedProperty/properties/authorized_agents/items` — which states exactly `{url, authorized_for}`, `required: [url]` |
| `DomainAuthorizedAgent` | 3 | a three-property node |
| `AdagentsAuthorizedAgent` | **18** | `/components/schemas/AdagentsAuthorizedAgent` |
| `AuthorizedAgent2` | — | a fourth position |

**The spec states the subject at four positions with four different property sets and the
generator emits each faithfully.** Across all 155 classes, exactly **1** is narrower than a
same-named YAML node (`AdagentsJson`, over the 65 rows where that join exists) — so faithful
projection is the rule, not the exception.

**What is actually wrong is which of the four the public word binds.** `adcp.types.AuthorizedAgent`
resolves to the 2-field one, while the adapter table's asserted row names the core union base
`_schemas.adagents.AuthorizedAgentsItem` for the same word (`adcp-client-python-eld1`). The
narrowing is in the BINDING, not the generator — and **29 of the 155 are a proper subset of a
sibling in their own module**, so the same ambiguity is available 29 times over.

## WHY NO EXISTING INSTRUMENT ANSWERED THIS

Checked against CLAUDE.md's map before writing anything, as instructed. `duplicates` ranges
over the emitted tree's own decided keys and mentions `registry` nowhere. `published_structures`
and `collapse` range over upstream's 9.6.1 wheel against our surface. `structural_signature`
maps upstream's classes onto ours and names `adcp.types.registry.*` only as a tree it does
**not** reach. All four are upstream-versus-us; this is one of our own modules against the core
bundle, and the deliverable was therefore a new instrument rather than a smaller reading.

## WHAT THIS INSTRUMENT GOT WRONG BEFORE IT GOT IT RIGHT

Four readings, each a confident wrong number the next pass refuted:

1. **`components.schemas` only** left 88 of 155 classes unmatched. `datamodel-code-generator`
   names a class after the POSITION of an inline object, so most of this module projects a node
   with no `components` entry. It now walks every node of the spec.
2. **NARROWER measured against the shape-matched node** read 1, then 0, and both were
   meaningless: a unique shape match has the same property count by construction. It is now
   asked only where a same-NAMED node exists — a join the shape did not choose — and the
   sibling column carries what the brief was reaching for.
3. **A multi-candidate exact match counted as a duplicate.** `FeedEvent`'s seven field names
   matched 21 emitted classes exactly and `PropertyIdentifier`'s `{type, value}` matched seven;
   the first run called all of those (a). They are (c): a shape many nodes share identifies no
   subject. This moved (a) from 35 to 25.
4. **Enum member sets compared against model field sets** reported a one-member enum as
   "narrower than" three unrelated models. Sibling comparison is now same-kind only, which
   took that column from 31 to 29.

## THE REPAIRS THIS LANE CANNOT MAKE

All are in `src/` or `scripts/` and outside the write scope:

* **the 11 contested public words** — the flat surface should bind the core-schema subject and
  the registry class should be reachable only at `adcp.types.registry.<Name>`. This is §4's
  mapping question per word, and the adapter table already asserts the core target for them;
* **`adcp.types.registry`'s `__all__` exporting all 155** into the flat namespace, which is
  what makes a second schema source' projections indistinguishable from the emission;
* **the 25 duplicates**, once the words are settled: the owner's principle is that one subject
  is emitted once, so each should become a re-export of the core class or be dropped;
* **the 41 registry-only shapes have no core document and are not candidates for deletion** —
  retiring the module wholesale would lose them.

---

# THE 11 CONTESTED WORDS: 7 MAP IT, 4 CLOSED — AND THE BINDING NEEDS `codegen/facade.py`

**No `src/` file is changed. The repair is out of this lane's write scope and is named below.**

## THE FOUR-WAY VERDICT, PER WORD

Graded on the SUBJECT and not on the word: enums by member-value set, models by field set
plus `strict_validate`.

| word | verdict | core target | wire |
|---|---|---|---|
| `AdagentsAuthorizationType` | **MAP IT** | `core.registry_event.AuthorizationType` | 6 members identical |
| `AdagentsDiscoveryMethod` | **MAP IT** | `aao.agent_publishers.DiscoveryMethod` | 4 identical |
| `PolicyEnforcement` | **MAP IT** | `enums.policy_enforcement.PolicyEnforcementLevel` | 3 identical |
| `Role` | **MAP IT** | `enums.adcp_protocol.AdCPProtocol` | 7 identical |
| `VerifiedRole` | **MAP IT** | `enums.adcp_protocol.AdCPProtocol` | 7 identical |
| `AuthorizedAgent` | **MAP IT** | `adagents.AuthorizedAgentsItem` (union base) | **NARROWS** |
| `FeedPage` | **MAP IT** | `core.registry_feed_response.RegistryFeedResponse` | **NARROWS** |
| `Code` | **CLOSED** | none — the registry's 7 members are adagents *validation* codes | — |
| `Mode` | **CLOSED** | none — `aao_hosted`/`self`/`self_redirected` is an adagents *hosting* mode | — |
| `Reason` | **CLOSED** | none — the single member `tier_required` | — |
| `AdagentsValidationIssue` | **CLOSED** | none — see below | — |

**None is ONE-TO-MANY and none is an EMITTER DEFECT.** Every MAP IT target already exists in
the emitted tree.

**`Role` was found by MEMBER SET, not by word.** The adapter table offers three same-word
candidates — `content_standards.artifact.Role`, `core.provenance.Role`,
`si_sponsored_context.Role` — and all three are **disjoint** from the registry's members. The
class whose members match exactly is `AdCPProtocol`, the same target as `VerifiedRole`: two
words, one core subject.

**The four CLOSED words are the measured answer to "is any of the 11 a (b)".** For `Code`,
`Mode` and `Reason` the table's "one word, two trees" is a **word collision**: registry `Code`
is `{field_too_long, invalid_url, missing_field, …}` against core enums about representation
rejections, property errors and trusted-match failures — zero members shared. For
`AdagentsValidationIssue` the only structural candidate is `creative/audit-observation.json#`,
which **requires six fields** (`code`, `details`, `recovery` among them) and is a creative
audit, not an adagents validation; retargeting would refuse every payload the registry class
accepts.

## THE WIRE, THROUGH `strict_validate` — TWO RETARGETS NARROW

The registry classes derive from `RegistryBaseModel` and have **no `strict_validate`**, so the
comparison is the registry class's own surface against `strict_validate` on the core side:

```
AuthorizedAgent  {"url": …, "authorized_for": "display"}
    registry  ACCEPTS                core  REFUSES: 'authorization_type' is a required property
             + "authorization_type": "property_ids"    core  ACCEPTS -> PropertyIds
FeedPage         {"cursor": …, "events": [], "has_more": false}
    registry  ACCEPTS                core  REFUSES: 'freshness' is a required property
             + "freshness": {…}      core  REFUSES: freshness requires generated_at, latest_event_created_at
```

**A consumer parsing through either word today feels both narrowings.** The five enum
retargets narrow nothing — identical member sets, which is the right instrument for an enum.

## THE REPAIR IS IN `codegen/facade.py`, WHICH IS OUT OF SCOPE

`src/adcp/types/__init__.py` is **generated**: `scripts/regenerate_facade.py` states that
*"`codegen/facade.py` owns every literal in that file"*, and the screen that would do this
work — `_decided` — lives there. Hand-editing the generated facade would be reverted by the
next `make regenerate-facade`, which is the drift this repository records costing a false
escalation.

**And the screen cannot see these 11 by construction.** `_decided` demotes a vendored class
only where `_domain_subjects((name,))` finds **the same word** at a domain path — which is how
the ten words of `FINDINGS-sixwords.md` were fixed. All seven MAP IT words have a core
counterpart under a **different spelling** (`AuthorizationType`, `DiscoveryMethod`,
`PolicyEnforcementLevel`, `AdCPProtocol`, `AuthorizedAgentsItem`, `RegistryFeedResponse`), so
there is no same-word competitor and the screen correctly finds nothing. **`_decided` needs a
declared RENAMED-counterpart table, not a reordering** — and by its own docstring the screen
must stay said at every layer rather than become an ordering.

Two in-scope routes were considered and rejected rather than taken quietly: emitting
re-exports from `scripts/generate_registry_types.py` inverts the vendored generator's
dependency and **cannot work for `AuthorizedAgent` or `FeedPage`**, whose field sets differ;
and binding in `aliases.py` would be exactly the layer-ordering fix the facade forbids.

## THE MODULE-WIDE COUNTS ARE CORRECTED, AND MY OWN PUBLISHED FIGURES MOVE

Two population defects in this instrument, both found by grading the 11 by hand first:

* **J3 was read as subject-level and is word-level.** It now requires the named core class's
  keys to AGREE. This is what moves `Code`, `Mode` and `Reason` out of (a).
* **Emitted enums carry no `__adcp_schema__`**, and requiring one emptied the enum population
  entirely — so every registry *enum* was scored against nothing and could only reach (a)
  through the word-level join. The document is now derived from the module path and the row
  says so. A dispatching union base's keys are taken as the union of its branches', because
  `AuthorizedAgentsItem` declares none of its own.

| | published | corrected |
|---|---|---|
| (a) DUPLICATE | 25 | **20** |
| (b) REGISTRY-ONLY | 41 | **27** |
| (c) UNDECIDABLE | 89 | **108** |
| public words resolving to a duplicate | 11 | **14** |

The brief's 11 are a subset of the 14; the three that join are `AdagentsAuthorizedAgent`,
`AdagentsPublisherProperty` and `VerifiedSpecialism`, with `MemberAgentTypeInput`,
`SpecialismStatus` and `Status4` also now (a). **The work is larger than 11, not smaller.**

## GATES

| gate | result |
|---|---|
| `tests/test_import_layering.py` + `tests/test_instrument_map_is_current.py` + `tests_emit/test_the_published_spelling_is_emitted.py` | **72 passed** |
| `./check` | `emitted 1059 / refused 0; accounted 1059`, 822 facts in 242 documents — unchanged |
| adapter join `BOUND` | **8,205 before and after** — no emitted name moved, so the join is not re-derived |

---

# THE RENAMED-COUNTERPART TABLE, AND THE FIVE THAT NARROW NOTHING

`codegen.facade.RENAMED_COUNTERPARTS` is the declaration, rendered into the generated facade
through a fourth sentinel so the dict is the ONE source the generated file and
`tests/test_the_renamed_counterparts_resolve.py` both read. Five rows:

| word | target | evidence |
|---|---|---|
| `AdagentsAuthorizationType` | `core.registry_event.AuthorizationType` | member sets identical, 6 of 6 |
| `AdagentsDiscoveryMethod` | `aao.agent_publishers.DiscoveryMethod` | identical, 4 of 4 |
| `PolicyEnforcement` | `enums.policy_enforcement.PolicyEnforcementLevel` | identical, 3 of 3 |
| `Role` | `enums.adcp_protocol.AdCPProtocol` | identical, 7 of 7 |
| `VerifiedRole` | `enums.adcp_protocol.AdCPProtocol` | identical, 7 of 7 — the same seven |

Each row's `why` names the **document** and lists the members, so a later reader re-derives it
from the bundle rather than from a generated artifact — the circular verdict CLAUDE.md records
as a deferred failure. `Role` and `VerifiedRole` are one word each to one subject: the bundle
states the seven AdCP protocols once and the vendored spec spells the enumeration twice.

## THE SCREEN WAS NOT SAID AT EVERY LAYER, WHICH IS WHY THE TABLE WAS INERT

`_decided`'s own docstring claims it is *"said at EVERY layer rather than at one"*. It was not:
the `_WHERE` fast path — the generated routing table, **the route a vendored word actually
takes** — returned `getattr(importlib.import_module(owner), ...)` unscreened. Measured:
`_decided('Role', registry.Role)` answered `AdCPProtocol` while `adcp.types.Role` answered the
vendored enum, because the lookup never reached the screen. All five rows were inert for that
reason, and the ten words of `FINDINGS-sixwords.md` were fixed only because their routing
entry already pointed at a domain module. The fast path is now screened like the others.

## MEASURED: 5 OF 5,334 WORDS MOVED, AND NOTHING ELSE

Every word of `adcp.__all__` and `adcp.types.__all__` resolved in both trees and diffed as
TRANSITIONS rather than totals:

```
words whose resolution MOVED: 5 of 5334
  adcp.types.AdagentsAuthorizationType  registry.AdagentsAuthorizationType -> core.registry_event.AuthorizationType
  adcp.types.AdagentsDiscoveryMethod    registry.AdagentsDiscoveryMethod   -> aao.agent_publishers.DiscoveryMethod
  adcp.types.PolicyEnforcement          registry.PolicyEnforcement         -> enums.policy_enforcement.PolicyEnforcementLevel
  adcp.types.Role                       registry.Role                      -> enums.adcp_protocol.AdCPProtocol
  adcp.types.VerifiedRole               registry.VerifiedRole              -> enums.adcp_protocol.AdCPProtocol
raises before: 0    after: 0
```

`adcp.__all__` 745 names / 0 raise and `adcp.types.__all__` 4,589 names / 0 raise, in **both**
trees. Screening the fast path moved nothing beyond the five, which is the proof the fix is
confined: 5,329 words answer exactly as before.

`AuthorizedAgent` and `FeedPage` are HELD and still resolve to `adcp.types.registry`, as
instructed.

## WHAT THE TABLE WOULD NEED IF THE OWNER RULES MAP IT ON THE HELD TWO

A row for either needs a **fourth** field the five do not: the narrowing, stated. `why` cannot
say "member sets identical" because these are models whose field sets are a proper SUBSET of
the target's, which CLAUDE.md records as evidence structure cannot settle alone. Each row would
have to carry the refusal a consumer meets, measured through `strict_validate`:

* `AuthorizedAgent` → `adagents.AuthorizedAgentsItem`: the target is a dispatching union base
  with **0 fields of its own**, so the evidence is the union of its six branches, and the row
  must record `'authorization_type' is a required property` — every payload without it, which
  the vendored class accepts, is refused after the retarget;
* `FeedPage` → `core.registry_feed_response.RegistryFeedResponse`: `'freshness' is a required
  property`, and `freshness` itself requires `generated_at` and `latest_event_created_at`.

The gate would also need a clause the member-set one cannot express: that the documented
narrowing is still exactly the narrowing, so a row cannot quietly widen into a different
refusal set.

## THE GATE

`tests/test_the_renamed_counterparts_resolve.py`, 16 passed, four clauses per row: the target
module imports, the leaf exists and is a class, the vendored module still binds the word (a row
for a word that is gone retargets nothing), and **the claimed member sets are still
identical** with the claimed cardinality. Verified to redden: changing one row's "6 of 6" to
"7 of 7" fails that row by name.

## THE ONE FILE THIS LANE COULD NOT WRITE

**`src/adcp/types/__init__.py`** is the generated facade and is not in the write scope, so the
committed surface does not move yet. The change is in the generator; landing it is one command:

    PYTHONPATH=.:src ./.venv/bin/python scripts/regenerate_facade.py

The measurement above was taken by rendering `facade.module(...)` into a copy of the package
under `test-results/renamed-counterparts/tree/` and importing from there, so the figures are
the real post-regeneration surface and not a projection of one.

**The adapter join is unmoved and no regeneration is owed yet**: `BOUND` is **8,205 before and
after**, and none of the five words has an `adcp.types`-module row in
`survey/adapter-surface-9.6.1.tsv`, so the flat retarget moves no row. The join becomes owed by
whoever regenerates the facade, in that same change.

---

# THE THREE THE RE-PARTITION ADDED: 2 HELD, 1 CLOSED, 0 MAP IT

No new table rows. Each was graded for EQUALITY rather than overlap, which is the trap
`AuthorizedAgent` already cost once.

**`AdagentsAuthorizedAgent` — HELD.** 18 fields, and it equals **no branch** of the core union
(`PropertyIds`/`PropertyTags`/`InlineProperties`/`PublisherProperties` carry 15 each,
`SignalIds`/`SignalTags` 7). It is a proper SUBSET of the union of the six branches (20 fields,
missing `encryption_keys` and `last_updated`) — and that union is my own convenience for a
dispatching base with no fields of its own, which is weaker evidence than any equality. Same
word family as the held `AuthorizedAgent`, same subset shape, so it joins the owner's queue
rather than the table.

**`AdagentsPublisherProperty` — HELD.** Its "exact match" is against
`core/publisher-property-selector.json#`, which is **another dispatching union base with 0
fields**; the registry's five fields equal the UNION of its three branches, so the vendored
generator flattened a three-arm `oneOf` into one model. It equals no single branch (3, 3, 4
fields, each requiring different ones), and the narrowing is measured through
`strict_validate`:

```
{"selection_type": "all"}    registry ACCEPTS   core REFUSES: selection_type: 'by_id' was expected
{"selection_type": "by_id"}  registry ACCEPTS   core REFUSES: selection_type: 'all' was expected
{"selection_type": "by_id", "property_ids": ["x"], "publisher_domain": "a.example"}
                             registry ACCEPTS   core ACCEPTS -> PublisherPropertySelectorById
```

**`VerifiedSpecialism` — CLOSED, with the document named.** 22 members, a strict subset of
`enums/specialism.json`'s `AdCPSpecialism` (32); the ten extra are `buyer-*`,
`orchestrator-multi-agent` and `sales-*`. **Measured: 0 core enums state exactly the 22**, so
no core document states "the specialisms a verified agent may claim" as a vocabulary of its
own, and retargeting would WIDEN the accepted set by ten members.

# THE COMPARABLE KEY: `survey/openapi_decided_key.py`

Both sides keyed by `catalogue.Admitted.of` — the OpenAPI spec as one pseudo-document whose
`$ref`s are all local, which is the case `Admitted.target` already answers. The key is reused,
not re-derived.

**THE PARTITION OF THE 108**, and the transitions against the field-name join:

| | |
|---|---|
| of the 108 (c): now **(b)** | **82** |
| of the 108 (c): now **(a)** | **1** |
| of the 108 (c): still **(c)** | **25** |
| whole module | (a) 4, (b) 114, (c) 37 |

Transitions, not totals: `(c)→(b)` 82, `(c)→(a)` 1, `(a)→(b)` 7, `(a)→(c)` 10, `(b)→(c)` 2,
unchanged 53.

## AND THE KEY IS STRICTER THAN SUBJECT IDENTITY FOR ENUMS, WHICH THE TRANSITIONS EXPOSE

`AdagentsDiscoveryMethod`, `PolicyEnforcement`, `Role` and `VerifiedRole` — **four of the five
already retargeted and live** — are demoted by this join. That is not evidence against the
retargets, and the mechanism is measured:

```
YAML  /components/schemas/AdagentsValidationResult/properties/discovery_method
      enum ['direct', 'authoritative_location', 'ads_txt_managerdomain', 'adagents_authoritative']
core  aao/agent-publishers.json#/properties/publishers/items/properties/discovery_method
      enum ['direct', 'authoritative_location', 'adagents_authoritative', 'ads_txt_managerdomain']
      SAME SET: True    SAME ORDER: False
```

**The decided key keeps enum ORDER in, deliberately** — `value_list`'s own measurement is that
`["closed","open"]` and `["open","closed"]` are two vocabularies the bundle means to keep
apart. Across two schema sources an order difference is not a subject difference, so **(b)
here means "no core node has this exact key" and not "no core document states the subject"**.
The right reading is the one the five that landed used: **enums by member SET, models by
decided KEY.** `Role` and `VerifiedRole` fall to (c) for a different reason again — no YAML
node is located for them, which is 35 of the 37 (c) rows.

## THE DIALECT PASS IS VACUOUS AND SAYS SO

Both passes answer identically because the keywords barely occur: `nullable` **0**,
`discriminator` **0**, `xml` **0**, `externalDocs` **0**, `example` 149 — and `example` is
already dropped by the compiler's own annotation screen. So OpenAPI-versus-JSON-Schema dialect
is **not** what keeps these keys apart; enum order and unlocated YAML nodes are.

**Nothing is retargeted on this evidence**, per the instruction and for the reason CLAUDE.md
gives: a key match is stronger than a field-name overlap and it is still structure.

## GATES

`tests/test_the_renamed_counterparts_resolve.py` 16 passed ·
`tests/test_public_words_resolve.py` 5 passed · `tests/test_instrument_map_is_current.py`
65 passed · `./check` `emitted 1059 / refused 0; accounted 1059`, 822 facts in 242 documents ·
`adcp.__all__` 745 names / 0 raise · `adcp.types.__all__` 4,589 names / 0 raise · adapter
`BOUND` **8,205**, unchanged, over 10,752 rows — no emitted name moved and no verdict
transitioned.

---

# THE KIND-AWARE JOIN, THE (c) SPLIT, AND TWO MORE ROWS

The rule this instrument's own first run established — **enums join by member SET, models join
by decided KEY** — is now the join rather than a sentence in this file.

**KIND-AWARE AGAINST KEY-ONLY, as transitions over the same 155 rows:**

| | |
|---|---|
| key-only (b) → kind-aware **(a)** | **1** — `AdagentsDiscoveryMethod`, by member set, 4 members, order unread |
| unchanged by the kind switch | 117 |
| never keyed at all, so the switch cannot reach them | 37 |

So **(a) moves 4 → 5**, and the kind switch recovers exactly one of the four words the
key-only join demoted. **The other three were never a kind failure**: `Role`, `VerifiedRole`
and `PolicyEnforcement` fall to (c) because no YAML node is located for them, which no change
to the test can fix.

**THE (c) BUCKET IS 100 % REACH AND 0 % DISAGREEMENT**, which is the separation worth having:

| reason | rows | what it is |
|---|---|---|
| `no-yaml-node-located` | **35** | a gap in the join's REACH |
| `yaml-pointer-names-no-node` | **2** | a gap in the join's REACH |
| keys genuinely differ | **0** | — |

Not one (c) row is a statement about either tree. A row that gets keyed always lands (a) or
(b); (c) is only ever "the join could not reach it". Two different remainders in one bucket is
the shape that produced the 11-that-was-14, and they are separated now.

**AND THE (b) ROWS ARE NOT A DEFECT LIST.** `docs/plan/rebuild-plan.md` §2's index was read
first, as instructed. It carries no row for this, and the decision the (b) enums rest on —
**enum order is IN the decided key** — is stated in `catalogue.value_list`'s own docstring and
nowhere in the index. By CLAUDE.md's rule the missing thing is therefore a **DECLARATION** and
not a defect: an index row saying that the decided key is an intra-bundle admission key whose
order member is deliberate, so a cross-source comparison must join enums on the set.
`docs/plan/rebuild-plan.md` is not in this lane's write scope, so it is named and not written.

## TWO MORE ROWS, ON THE EVIDENCE THE FIVE USED

Over the five (a) rows, each has **exactly one** core enum with the same member set — checked
against every emitted core enum, not against a word:

| word | target | members |
|---|---|---|
| `AgentProtocol` | `protocol.get_adcp_capabilities_response.ProtocolTransportType` | 2: `a2a`, `mcp` |
| `MemberAgentTypeInput` | `enums.brand_agent_type.BrandAgentType` | 8: brand, buying, creative, governance, measurement, rights, sales, signals |

`AgentProtocol` is **the thinnest row in the table** at two members and is weighed on the
UNIQUENESS of the match rather than on cardinality; it is not the SDK's own `Protocol`, which
the facade keeps flat by the owner's ruling of 2026-11-18. `ComplianceStatus` needed no row:
it already resolves to `core.registry_event.ComplianceStatus`, because the core class carries
the SAME word and `_decided`'s original screen reaches it.

**`AuthorizedAgent`, `FeedPage`, `AdagentsAuthorizedAgent` and `AdagentsPublisherProperty`
stay HELD** — all four rest on a proper SUBSET rather than an equality.

## THE GATE CLAUSE THAT WOULD HAVE CAUGHT THE DEMOTION

`test_an_enum_targets_member_sets_are_equal_and_order_is_not_read` asserts, for every row whose
target is an enum, that the member **SETS** are equal **and does not assert order** — and says
so in those words, so a later (b) from the key-based instrument cannot be read as refuting a
row. Where the orders differ it prints both, admitted rather than hidden. Verified to redden:
pointing `AgentProtocol` at `AdCPProtocol` fails two clauses by name.

`tests/test_the_renamed_counterparts_resolve.py` is **29 passed** over 7 rows.

## GATES

`test_the_renamed_counterparts_resolve` 29 passed · `test_public_words_resolve` 5 passed ·
`test_instrument_map_is_current` 65 passed · `./check` `emitted 1059 / refused 0; accounted
1059`, 822 facts in 242 documents · `adcp.__all__` 745 / **0 raise** · `adcp.types.__all__`
4,589 / **0 raise** · adapter `BOUND` **8,205** over 10,752 rows, **no verdict transitioned**
— the retargets move no emitted name, so the join is unmoved.

---

# THE STANDING-COURSE FIGURE: 14 → 8, AND THE REACH GAP CLOSED 37 → 3

## THE FIGURE, AND EVERY REMAINING WORD WITH ITS FOUR-WAY ANSWER

**Public words that still resolve into `adcp.types.registry` while a core document states the
subject: 8.** It was 14. `adcp.types.registry` classes holding the flat word fell 134 → 127.

| word | answer | the evidence, or the document |
|---|---|---|
| `AuthorizedAgent` | **MAP IT, HELD with the owner** | the target is a dispatching base with 0 fields of its own; `strict_validate`: `'authorization_type' is a required property` |
| `FeedPage` | **MAP IT, HELD** | `strict_validate`: `'freshness' is a required property`, itself requiring `generated_at` and `latest_event_created_at` |
| `AdagentsAuthorizedAgent` | **MAP IT, HELD** | 18 fields, equal to NO branch (15/15/15/15/7/7), a proper subset of their union (20) |
| `AdagentsPublisherProperty` | **MAP IT, HELD** | its 5 fields equal the UNION of a 3-arm `oneOf`'s branches — a flattened union; `{"selection_type":"all"}` is accepted by the vendored class and refused by the core one |
| `AdagentsValidationIssue` | **CLOSED** | `creative/audit-observation.json#` is the only candidate and requires six fields; a creative audit is not an adagents validation |
| `VerifiedSpecialism` | **CLOSED** | `enums/specialism.json` states the 32-member superset; **0** core enums state the 22 |
| `SpecialismStatus` | **CLOSED** | `core/registry-event.json`'s `StoryboardStatus` is the only superset (extra: `not_selected`, `partial`, `skipped`); **0** core enums state the 4 |
| `Status4` | **CLOSED** | the same `StoryboardStatus` (extra: `not_selected`, `skipped`, `unknown`); **0** core enums state the 4 |

**Four HELD and four CLOSED. No MAP IT is outstanding, no ONE-TO-MANY and no EMITTER DEFECT.**
All four HELD rest on a proper SUBSET rather than an equality, which is why they are the
owner's and not this lane's. `SpecialismStatus` and `Status4` are two *different* registry
vocabularies — `unknown` against `partial` — and neither is stated by any core document.

## THE REACH GAP, CLOSED: (c) 37 → 3

The 37 were never a statement about either tree. Measured by cause and fixed per cause:

| cause | rows | the fix |
|---|---|---|
| several nodes of the spec share the class's shape | **32** | every candidate is now KEYED and the row is (a) if any agrees; **0 of the 32 had candidates that disagreed** |
| the pointer could not be re-walked | **2** | RFC 6901 escaping — an OpenAPI path key IS a path (`/api/registry/feed`), so a raw join produced a pointer `node_at` refused |
| no node of the spec has the shape at all | **3** | stays (c), and the reason is now stated: the generator's post-processing moved the class |

**The 37, row by row and not by arithmetic on totals: 7 → (a), 27 → (b), 3 → (c).** The whole
module moves (a) 5 → 12, (b) 113 → 140, (c) 37 → 3.

**And the closure creates NO new retarget candidate, which is the part worth stating.** The
seven that became (a) are `DelegationType`, `KellerType`, `PolicyCategory`,
`PolicyEnforcement`, `Role`, `VerificationMode`, `VerifiedRole` — and **every one already
resolves to its core class**: three through `_RENAMED_COUNTERPARTS` and four through
`_decided`'s original same-word screen, because the core classes carry the same word. So the
reach gap was hiding no duplicate; it was hiding seven repairs that had already happened.

**The 27 that became (b) are not a defect list**, by the row `docs/plan/rebuild-plan.md` §2 now
carries: a (b) under the key means "no core node has this exact key" and never "no core
document states the subject". Nothing is retargeted on it.

## GATES

`test_the_renamed_counterparts_resolve` 29 · `test_public_words_resolve` 5 ·
`test_instrument_map_is_current` 65 — **99 together** · `./check` `emitted 1059 / refused 0;
accounted 1059`, 822 facts in 242 documents · `adcp.__all__` 745 / **0 raise** ·
`adcp.types.__all__` 4,589 / **0 raise** · adapter `BOUND` **8,205** over 10,752 rows, **no
verdict transitioned** — this pass changed two instruments and no emitted name, so the surface
and the join are both unmoved.
