# `adcp.types.registry` is 155 classes, 25 duplicates, and 11 contested public words

**Measurement only. Nothing in `src/` is touched.** `python -m survey registry_projection`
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
