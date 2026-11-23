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
