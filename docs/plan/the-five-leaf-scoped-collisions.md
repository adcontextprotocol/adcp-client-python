# The five collisions the leaf-scoped rename cost

Five clauses went red that are **not** stale pins. They are a real cost of the owner's DX
ruling of 2026-11-23 — naming a position by its LEAF WORD makes names short enough to collide
across a domain and across documents — and each is a SUBJECT question rather than a spelling
one. Re-pinning any of them would write a collision down as though it were a name.

Two are answered here with node evidence. One is answered as "not the thing it looked like".
Two need the same depth and are stated with what is known.

## 1. `ProposalStatus` — TWO SUBJECTS, and the enum document owns the word

**Answered. The repair is a longer name for ours, and it is not an ordinal.**

| | |
|---|---|
| `enums/proposal-status.json#` | titled "Proposal Status", `enum: ["draft", "committed", "accepted"]` |
| `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/2/properties/status` | inline, `enum: ["applied", "partial", "unable"]` |

Disjoint value sets, different documents, different meanings: one is a proposal's lifecycle
state, the other is whether an ask was fulfilled. **Two subjects.**

What the tree emits:

```
enums/proposal_status.py:10              class ProposalStatus(StrEnum)        draft|committed|accepted
media_buy/get_products_response.py:91    ProposalStatus = RequestStatus       applied|partial|unable
```

So the word means two things in two modules, which `CLAUDE.md` calls the worst available
outcome — "a public word that changes meaning while staying importable".

**The defect is the ALIAS and not the declaration.** The class is `RequestStatus`, correctly
named for its node and correctly deduped across the three branches whose status property
states the same three values. Line 91 is a restated-title alias (§3a: "a restated title that
a consumer needs is an alias at its position"), and its word collides with a document root.

**Upstream does not want it either**: the adapter table binds upstream's `ProposalStatus` to
`enums.proposal_status.ProposalStatus` at both of its rows, BOUND. So nothing is served by our
alias carrying that word.

**The repair.** `names.alias_for` must respect `SUBJECT_SCOPE` — the rule already written for
DECLARATIONS, that "a name the bundle gave a document root is that subject's, so a position
that would declare a second type under it lengthens". An alias mints a public word exactly as
a declaration does, so the same scope applies and the alias lengthens to its position's next
word. That is `_lengthened` earning a segment on a real collision, which is what it is for.

## 2. `EmailAddress` — NOT a digest and NOT an ordinal

**Answered, and it is the question the clause's name invites rather than the one it failed
on.** `test_catalogue::test_no_symbol_this_compiler_mints_carries_a_digest_or_an_index` has
three assertions. The digest one PASSES — nothing in this tree mints a trailing hexadecimal
run. The index one passes. The failing one is the third:

```python
assert patterned <= minted, sorted(patterned - minted)   # ['EmailAddress']
```

`patterned` is every symbol a fresh run declares in `constraints.py` whose value carries a
`pattern=`; `minted` is every name the L1 catalogue layer derived. The clause's own reason:
*"the gate cannot go green because a second path minted a name without consulting it."*

And there is such a path, stated once and by hand:

```
codegen/constraints.py:207       EMAIL = "EmailAddress"
src/adcp/types/constraints.py:126   EmailAddress = Annotated[str, Field(pattern=r"@")]
```

So **no ordinal and no digest is being minted** — the answer to the question put. What the
clause has found is a hand-written constraint name that carries a `pattern` and therefore
joins a population the clause expects the layer to own. Either that name goes through the
layer, or the clause's subset admits the hand-written constants by name. That is a design
call for whoever owns `codegen/constraints.py`, and it is unrelated to the rename except in
when it surfaced.

## 3 and 4. `TargetingOverlayGeoProximityItemGeometry` — one name, two claimants

**Not answered. Both halves of one collision, and the subject question is open.**

```
test_every_name_the_surface_exports_resolves_at_exactly_one_domain_name
    core.TargetingOverlayGeoProximityItemGeometry
        branch TargetingOverlayGeoProximityItemGeometry in core.targeting
        inner  ObjTypeCoordinates in core...

test_every_class_the_tree_declares_is_reachable_at_one_domain_path
    core/targeting.TargetingOverlayGeoProximityItemGeometry   reachable at NO domain path
```

The two readings are one fact: two declarations of one domain want the export, so the domain
surface can give it to neither, and the class is then reachable nowhere. What is NOT yet
established is whether the branch and the inner `ObjTypeCoordinates` are **one** subject —
in which case the dedup should have collapsed them and the clause's expectation moves — or
**two**, in which case one lengthens. The name is long, so this is not leaf-scoping shortening
a word into a clash; it is more likely two positions whose chains converge. It needs the node
pair read the way §1 was.

## 5. SHAPE 2 — ANSWERED: not the overlay twins, not a `$ref`, and a BUNDLE defect

**It is NOT the same repair at a second call site, and three measured facts say so.**

1. **The two classes carry different NODES in different DOCUMENTS.**
   `ObjScopeProductIdActionAsk` is at
   `media-buy/get-products-request.json#/properties/refine/items/oneOf/1`;
   `ProductRefinementRequestsItemProduct` is at
   `media-buy/product-refinement.json#/items/oneOf/1`. The adagents twins were two pointers
   in ONE document, one of which the document did not hold.
2. **The screen could not fire here even if the predicate matched.** Its registry is
   per-Module (`compiler.Module.composed_declared`) and its adoption is a LOCAL reference
   (`ir.TypeRef(twin, local=True)`). Neither can reach another module's class by
   construction — that was deliberate, so that "no other position can collapse onto a branch
   class".
3. **The predicate is false for both.** `mod.stated` holds a pointer the document's own text
   states, and BOTH of these pointers are stated by their own documents. The adagents case
   was precisely a pointer no document holds.

**AND `same_node` IS NOT ANSWERING DIFFERENTLY — IT IS NEVER ASKED.** `mod.collapsed` is
per-Module too, so §4's content dedup has no cross-document reading at all. That is the
finding in its own right: **this tree has no mechanism by which one structure stated in two
documents becomes one class.** Nothing is malfunctioning; nothing is looking.

**THE PREMISE THAT IT IS `$ref`-ED IS FALSE, and it is the load-bearing correction.**
`get-products-request.json`'s `refine` property states `type`, `description`, `minItems` and
its own `items` — no `$ref` anywhere. And measured over the whole bundle, **zero documents
mention `product-refinement.json`**: nothing references it, so no inlining is involved and no
import was missed.

**WHAT IT IS: ONE STRUCTURE STATED TWICE, IDENTICAL MODULO PROSE.** Dropping annotation
keywords (`description`, `title`, `examples`, `$comment`, `deprecated`) the two `items` nodes
are EQUAL — same `discriminator: {propertyName: scope}`, three arms each, same field sets
(`{ask, scope}`, `{action, ask, product_id, scope}`, `{action, ask, proposal_id, scope}`),
same `required`, same `const` pins. Only the descriptions differ.

That is `patches/8735`'s own sentence — *"the bundle states this structure at two positions in
two documents"* — and CLAUDE.md §2's rule: *"Where the bundle is internally inconsistent,
`patches/` is the answer and making the documents consistent is preferred over carrying the
inconsistency into the types."*

**So the repair is an EXTRACTION**, which is the patch kind whose definition is *"gives a
repeated structure a document path"*: `get-products-request.json#/properties/refine/items`
becomes a `$ref` to `product-refinement.json`, §5's `$ref` row makes it an IMPORT, and the
referring module stops declaring. **Four classes go and nothing renames** — the cheap answer,
reached by a different mechanism than the composed-address screen.

**THE COST TO NAME BEFORE APPLYING IT: the prose.** An extraction replaces a restatement with
a reference, so the extracted document's descriptions win. `get-products-request.json`'s are
the richer ones — *"Change scoped to the overall request — direction for the selection as a
whole"* against *"Change scoped to the overall request."* — so the patch must carry them onto
`product-refinement.json` or they are lost.

**AND THE FOUR ROWS ARE NOT ONE SHAPE.** Two are cross-document duplicate DECLARATIONS, both
confirmed as real classes in two modules: the pair above, and
`core/attestation-issuer.json#/oneOf/2` (`AttestationOriginIssuer`) against
`core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items/oneOf/2`
(`Origin`). The other two are different: **no class named `VerifyTrademarkClaim` or
`VerifyPropertyClaim` exists anywhere in the tree** — those rows name a catalogue STRUCTURE
whose only definition is `ClaimEntryTrademark`, so the fact being reported is about the
canonical name and not about a duplicate class. They need their own reading.

## 6. `ObjScope*` — and it is FIVE structures, not one

**Not answered, and the population is larger than reported.**
`test_catalogue::test_no_object_structure_emits_more_than_one_definition` names at least five:

```
ObjScopeProductIdActionAsk  @ media-buy/product-refinement.json/items/oneOf/1   -> ProductRefinementRequestsItemProduct
ObjScopeAsk                 @ media-buy/product-refinement.json/items/oneOf/0   -> ProductRefinementRequestsItemRequest
ObjScopeMetricIdQualifier   @ media-buy/package-request.json/.../oneOf/0        -> Standard
VerifyTrademarkClaim        @ brand/verify-brand-claims-request.json/definitions/claim_entry/oneOf/3 -> ClaimEntryTrademark
VerifyPropertyClaim         @ brand/verify-brand-claims-request.json/definitions/claim_entry/oneOf/2 -> ...
```

Each row is ONE object structure emitting TWO definitions: the `Obj…`/`Verify…` structural
name and a position-derived one. The subject question per row is whether the two definitions
are the same structure reached twice — in which case §4's content dedup should have collapsed
them and did not — or two structures the catalogue keys alike. Five rows, one shape, and the
answer is probably one decision rather than five.

## 7. THE OWNER'S THREE STEPS, MEASURED OVER THE WHOLE SURFACE

`survey/name_conflicts.py` runs his algorithm as a reading. Step 2's test is "upstream
publishes the word", read off the adapter table's own `name` column — that table IS the join
between what upstream published and what this tree emits, so no second census is needed.

```
step 1 -- emitted classes (per CLASS)                          2395
step 1 -- distinct emitted names                               2133
step 2 -- aliases the flat surface binds                       2392
step 2 --   OWED, upstream publishes the word                  1058
step 2 --   MINTED by us, nobody published it                  1334
step 3 (iii) MINTED alias on an emitted name -- DROP THE ALIAS     4
step 3 (i)  OWED alias on an emitted name -- RENAME THE EMITTED   18
step 3 (ii) two emitted names collide -- next-nearest word       122
```

**THE EXPECTATION THAT (iii) IS MOST OF IT DOES NOT HOLD.** It is the SMALLEST bucket at 4.
The nine words of the five clauses did not generalise, which is why they were measured.

**(ii) IS THE WORK, at 122.** 2,395 classes carry only 2,133 distinct emitted names, so 262
names are shared by two or more classes and 122 of those are collisions on a name the surface
has to resolve. The five clauses caught only the ones that reached a surface or domain
boundary; this is the population at full scope.

**(iii)'s FOUR, and the one the owner predicted is in it.** Each is a word nobody published
standing where an emitted class already answers to that exact name, so the alias is dropped
and no subject moves:

```
Location                                 -> core.destination_item.ObjLatLng
Payload                                  -> core.wholesale_feed_event.ProductPricedProductPayload
TargetingOverlayGeoProximityItemGeometry -> core.targeting.ObjTypeCoordinates
VendorMetricTarget                       -> core.canonical_optimization_goal.MetricTarget
```

So his reading of the Geometry conflict is confirmed by the instrument: 0 occurrences
upstream, a minted alias, and the conflict dissolves by not emitting it.

**(i)'s EIGHTEEN INCLUDE FIVE I CREATED THIS CYCLE, which is worth saying plainly.**
`Creative`, `Metric`, `PublisherProperties`, `Setup` and `AuthorizedAgents` are all words
upstream publishes, and three of them are `ASSERTED` rows added earlier in this cycle to bind
an upstream word to the right subject. Under the algorithm they are OWED and win, so the
EMITTED class yields:

```
Creative            owed alias -> creative.list_creatives_response.CreativesItem
                    emitted at protocol/get-adcp-capabilities-response.json#/properties/creative
PublisherProperties owed alias -> core.publisher_property_selector.PublisherPropertySelector
                    emitted at adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/3
Setup               owed alias -> core.account.ObjUrlMessageExpiresAt
                    emitted at core/account-status-changed-webhook.json#/properties/setup
```

The `PublisherProperties` row is the one to notice: the emitted class at that pointer is the
class the overlay-twin screen produced, so the screen's own name is now standing on an
upstream-owed word. That is not a defect in either change — it is exactly what step 3 exists
to settle, and the answer is that the emitted class takes its document's next-nearest word.

## 8. THE EXTRACTION PATCH CANNOT BE WRITTEN -- both mechanisms refuse it, each by design

Re-verified after the brief. `media-buy/product-refinement.json` IS in `bundle.portable()`
(1,054 documents), which is what decides the first refusal.

* **`extractions` refuses it.** `patch.load`: `if document in held: raise ValueError(f"{document}:
  the published bundle already holds it")`, and its docstring gives the reason -- *"a patch
  REPLACING a published document is a different operation from this one and the record check
  could not tell the two apart"*. Extractions ADD a document and repoint shape-matching sites
  to it; `patches/8525` supplies its five under `documents/`. Ours is already published.
* **`additions` refuses it too.** A `$ref` is not an annotation, so an entry carrying one is an
  ASSERTING entry, and `_direction`'s first line is *"THE ADMISSIBILITY OF AN ASSERTING ENTRY:
  it may only NARROW, proved by value"* -- the proof being an instance the published node
  admits and the patched node refuses. The whole point here is that the two statements are
  EQUIVALENT: identical once annotations are dropped. An equivalence narrows nothing, so no
  `narrows` witness exists and none can be written.

**SO THE MISSING KIND IS PRECISELY CHARACTERISED, and it is a third one rather than a flag on
either.** A `reference` entry: at a PUBLISHED pointer, replace the statement with a `$ref` to
another PUBLISHED document. Its proof obligation is the mirror of an addition's -- an addition
proves NARROWING by a witness value, a reference proves EQUIVALENCE, and the proof is exactly
the structural equality modulo annotations that both this lane and the other measured
independently. Nothing in `patches/` can express that today, which is why the four classes
stay.

## 9. `Tone` — MY "DELIBERATE" READING IS OVERRULED; the extra-keys premise is still backwards

> **RE-TITLED 2026-11-23, because the owner ruled against this section's original headline
> ("`Tone` IS DELIBERATE, and nothing is owed") and a note that refutes a heading must move the
> heading.** His ruling: *"Sure that the tone is just a bundle inconsistency ... for us, I
> believe in patches is the way."* So the record/projection reading below is **not** what
> decided it. What survives this section is the CORRECTION in its first paragraph — the
> extra-keys premise is false in both documents — which is independent of the ruling and still
> holds. §10 carries what happened next, and the direction turns out to be neither the one
> argued here nor the one the ruling implied.

First the correction. The premise was that "one allows extra keys while the other does not".
**Neither closes the object.** `brand.json#/definitions/brand/properties/tone`'s object arm
states exactly three keys -- `type`, `properties`, `description` -- and no
`additionalProperties`, `propertyNames` or `unevaluatedProperties`, so draft-07's default
leaves it open. The response states `additionalProperties: true`, which is the same thing said
out loud. They AGREE about extra keys; one is explicit.

The real differences are two, and both are the record/projection split:

| | `brand.json` (the record) | `get-brand-identity-response.json` (the projection) |
|---|---|---|
| whole `tone` | `oneOf`: a plain string OR the object | the object only |
| `voice` | `$ref: #/definitions/localized_scalar` | `type: string` |

**The sentences that decide it:**

* the response document's own description -- *"Core identity (house, names, description,
  logos) is always public. Authorized callers receive richer data (high-res assets, voice
  synthesis, **tone guidelines**, rights availability)"*. The response is a PROJECTION of the
  record, gated by authorization. Its tone is what a caller is handed, not what is stored.
* `localized_scalar`'s own normative prose -- *"A legacy plain string or an ordered set of
  one-locale string maps. **Producers MUST NOT** repeat a locale after replacing '_' with '-'
  ... **Readers resolve** ..."*. Those are PRODUCER and READER obligations about storage. A
  response that has already resolved a locale for its caller has no use for them.
* the response's `voice` names the resolved wire form and gives an example -- *"Brand
  personality described as comma-separated adjectives (e.g., 'enthusiastic, warm,
  competitive')"*. That is one resolved string, which is precisely what a reader HAS after
  resolving a localized scalar.
* and `brand.json`'s string arm says why it exists -- *"Simple tone descriptors for
  **backwards compatibility**"*. A legacy allowance on the record is not a shape a new
  response is obliged to echo.

**And the containment runs one way, which is the structural evidence.** The record's type is a
SUPERSET of the response's: a plain-string `voice` is admitted by `localized_scalar`, and the
response's object is admitted by the record's object arm. A projection strictly narrower than
its record is what a projection should be, and a ONE-DIRECTIONAL relationship is what
distinguishes this from drift -- two documents drifting apart diverge in both directions, and
these do not.

So two subjects, two classes, correct as they stand. Not patched, as asked.

## 10. `Tone` — THE DOCUMENTED DIRECTION IS REMOVAL, AND THE SCHEMA'S OWN CLOSED LIST REFUSES IT

**The direction was handed down rather than read**, and it is a third option neither §9 nor the
ruling anticipated. `brand.json`'s specification, 3.3.0-beta.0, on `tone`:

> *"It is **not yet returned** by `get_brand_identity`, whose `fields` list is **closed**; read
> it from `brand.json`."*

So the repair is not a widening of the response's `tone` toward the record (§9's reading) and
not a narrowing of it either — it is the **REMOVAL** of a property the task does not return.
That is expressible in principle and would have been the smallest patch yet.

**It did not proceed, because "whose `fields` list is closed" is testable and the test refuses
it twice.** The gate was explicit: confirm `tone` is absent from the closed list before
removing the property, and stop if it is present.

**NO INSTRUMENT ANSWERED THE QUESTION, so the deliverable is one** —
`survey/closed_field_lists.py`, artifact `test-results/closed-field-lists/field-lists.json`.
It qualifies a closed field list STRUCTURALLY and not by spelling (an array-of-string-`enum`
property at least two of whose members name a property of the task's response root surface),
which is what let it find the list after the obvious read came back empty. Over the bundle: **93
tasks, 8 qualifying lists, 216 candidates failing the overlap test.**

| the gate asked | the answer |
|---|---|
| is `tone` absent from `get-brand-identity-response.json`'s `fields` list? | **the document states no `fields` property at any node — count 0** |
| then where is the closed list? | `get-brand-identity-request.json#/properties/fields`, and a second copy in the response as `#/oneOf/0/properties/available_fields` ("Values match the request fields enum") |
| is `tone` in it? | **YES, at both** — the same 12 members, and all 12 name a property the response states (`offered_but_absent` is empty) |

The 12: `description`, `industries`, `keller_type`, `logos`, `colors`, `fonts`,
`visual_guidelines`, **`tone`**, `tagline`, `voice_synthesis`, `assets`, `rights`. And the
request's own description says what membership means — *"Optional identity sections to include
in the response. When omitted, all sections the caller is authorized to see are returned."*

**So `tone` is a section a caller may request by name, a section the agent may advertise under
`available_fields` as withheld pending authorization, and a property the response states.
Removing it would make the SDK refuse a value the request's enum invites** — the opposite of
what #9200 asks for.

**THE SECOND FINDING, which is the one to carry upstream.** The documentation and the schema
disagree about the closed list itself, independently of the tone-shape inconsistency #9200 was
filed for: *the schema's own closed list admits the field the documentation says the closed list
excludes.* Three statements, and at most two of them can hold —

1. `brand.json`'s prose: `get_brand_identity` does not return `tone`, and its `fields` list is closed;
2. `get-brand-identity-request.json`: `tone` is a requestable member of `fields`;
3. `get-brand-identity-response.json`: `tone` is a stated property, and a member of `available_fields`.

`patches/9200` therefore still carries **no entry**, now for this reason rather than §9's.
Note that the *third* missing patch kind (`$ref` to a published document, proof obligation
CONTAINMENT — §8's finding and this subject's earlier one) would not have helped here either: a
removal entry is a **fourth** kind, and this is its only instance, so building it on one
unresolved case would be building for a direction upstream has not confirmed.
