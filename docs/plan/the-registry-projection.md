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
