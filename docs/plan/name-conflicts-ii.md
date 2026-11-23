# Bucket (ii) is 34 shares, not 122 — and the rule is a LOOKUP, not a judgement

**Proposal only. No speller changed, no name moved.** The deliverable is this document,
`survey/conflict_scope.py`, and `test-results/conflict-scope/scope.json`.

The ask was one rule for step 3 (ii)'s 122 conflicts. The answer has three parts, and the
first one changes the size of the question:

1. **`_lengthened` did not fail. It was never asked** — **0 of 122** shares are in its scope.
2. **The population that needs a decision is 34, not 122.** 88 of the 122 are shares that no
   namespace has to resolve.
3. **A rule that is a table lookup settles 29 of the 34** and names the **2** it cannot.

---

## 1. WHY `_lengthened` DID NOT SEPARATE THESE — answered first, because it is the gate

It is the scope, and it is **not** the per-`Module` registry hypothesis. Measured:

| the share spans | count | is it in the speller's scope? |
|---|---|---|
| ONE module | **0** | yes — and there are none |
| cross-module, ONE domain | 49 | only via §1's arm, and only `if any(p in exports for p in ps)` |
| cross-DOMAIN | 73 | **no** — §1 is per domain by design |

`names.COLLISION_SCOPE` states the scope in its own words: *"one module for every position,
and the DOMAIN for a position the surface exports."* A share needs two positions in one
module, or one domain with a position EXPORTED, to reach `_lengthened` at all. **Zero of the
122 are two positions in one module.** So the speller's "0 of 221 lengthened positions
overspend" and "it stops exactly at the point of divergence" are both still true and neither
is contradicted here: it never saw these groups.

**Which of the two alternatives in the brief is it? The second — the share arises in the
surface fold.** And the sharper form of that: a shared `__name__` across two modules is not a
collision at all until some namespace must bind one word to one object.
`test-results/conflict-scope/scope.json` records, per member, whether the live surface binds
the word and **what it resolves to by identity** — and:

> **122 of 122 shares have EVERY member reachable at
> `adcp.types.domains.<domain>.<schema>.<Name>`.** No class is unreachable, in any share.

That is the architecture working as CLAUDE.md states it: *"a domain path is a supported
import — reach for it when the flat `adcp.types` namespace cannot bind the name you need,
**because several schemas declare it**."* The import architecture already contemplates
several schemas declaring one name.

**So the brief's own conclusion holds, with one correction to its direction.** It is a scope
question, not a naming rule — but the scope that is wrong is not the speller's registry. The
speller is right to be silent about two distinct addresses; what is missing is that **nothing
asks the question at the scope where the word is actually contested**, which is the fold.
That makes candidates 1–3 moot *as the primary rule*: they answer "which member moves", and
for 29 of the 34 the table already answers it. They still have a job, below.

## 2. THE POPULATION: 122 → 34

Per share, which live namespace must choose, read by `getattr` and object identity:

| | shares | |
|---|---|---|
| **no namespace binds the word** | **55** | nothing has to choose; every member reachable at its own address |
| **bound to one member, others reachable at their own address** | **23** | already decided; the others lost nothing |
| **contested in the FLAT surface** | **29** | `adcp.types.<Name>` resolves to one member, others want it |
| **the flat word is a THIRD subject's** | **10** | it resolves to no member at all, so no member may keep it |
| **contested in a DOMAIN** | **5** | §1's own scope: `adcp.types.<domain>.<Name>` naming two declarations |

**The 88 in the first two rows need no rule.** `Item` is the extreme case and worth seeing: it
is shared by **86 classes across 15 domains**, it is bound at neither `adcp.types` nor `adcp`
nor any domain, and all 86 are reachable at their own addresses. Counted as "a conflict" it is
the single largest row in the bucket; measured against the surface it costs nothing and a
rename of 85 classes would buy nothing.

**The population a rule is owed for is the last three rows: 34 shares** (29 + 5), of which
**33 carry a word upstream publishes** — so the word cannot move and an emitted name must.
The 10 "third subject" shares are reported beside them because they need the same clause
arriving from the other direction.

## 3. THE RULE, as the speller would apply it

**WHO KEEPS THE WORD is a lookup in `survey/adapter-surface-9.6.1.tsv`, never a judgement.**
The table is the N:1 join between upstream's published classes and ours, so for a word
upstream publishes it already records WHICH of our classes that word means — and where two of
our classes derive one name, that column is **the only reader that knows which one upstream
was naming**. CLAUDE.md §4: *"it is impossible that we have old names that do not map
anywhere."*

| clause | shares | what happens |
|---|---|---|
| the table's `target` NAMES a member | **27** | that member keeps the word; every other member renames |
| the `target` names a NON-member | **2** | no member keeps it; all of them rename |
| the `target` is EMPTY and the verdict says why | 4 | our tree does not serve the word at all; nothing is owed it |
| the word is not in the table | 1 | nobody published it: stop binding it flat — bucket (iii)'s repair, one scope out |

**SETTLED WITHOUT JUDGEMENT: 29 of 34.**

**WHAT THE MOVER MOVES TO needs no new rule.** A member that must yield takes one more
segment of its own chain — `_lengthened`'s existing axis, doing the job it already does, and
0 of 221 lengthened positions overspend today. The only change is that it must be ASKED at
the contested scope; §1's `exports` narrowing is what currently keeps 29 of these from
reaching it.

**STILL OWED A DECISION: 2**, named rather than counted:

| share | why the table cannot answer |
|---|---|
| `Tone` | verdict `DOCUMENT-WE-DO-NOT-COMPILE` — upstream publishes the word for a document this tree does not compile, so no emitted class is its target; and two `brand` declarations contest it, so §1 forces a choice anyway |
| `Media` | not in the table at all — nobody published it — and two `core` declarations contest it, so dropping the flat binding does not settle §1 |

Both are the same shape: **no upstream claim on the word, and two declarations inside one
domain**, which is the one case where §1 forces a pick with nothing external to decide it.
That is the decision to take to the owner, and it is two shares.

## 4. EACH CANDIDATE, AND THE COUNT IT LEAVES

Measured over the 34 that need deciding, with "settles" meaning **it singles out exactly one
member** — a rule that names two movers has named none:

| candidate | settles | leaves |
|---|---|---|
| **the table names the keeper** (proposed) | **29 of 34** | 2 after the unserved/unpublished clauses, 5 before them |
| the one with MORE unspent pointer segments moves | 22 of 34 | 12 — `Colors`, `DeclaredBy`, `Exemplars`, `Media`, `Parameters`, `QuerySummary`, `Range`, `Result`, … |
| TITLE first, then KIND | 12 of 34 | 22 |
| the INNER declaration moves, a root/branch/defs keeps it | 10 of 34 | 24 |
| the node that states a TITLE keeps the word | **3 of 34** | 31 |

**The title candidate is the §4 precedence one would reach for first and it is the weakest
by a wide margin**, for a reason the artifact makes plain: these are overwhelmingly untitled
inner nodes. Of the 34, exactly 3 have precisely one member whose node states a `title`. A
rule built on §4's title precedence would decide a tenth of the population and leave the
rest.

**Candidate 1 is the strongest of the four shapes in the brief (22 of 34) and is still the
wrong primary rule**, because its 22 are not a subset of a correctness argument: "more
segments" says who has room to move, not who is entitled to the word. Where it disagrees with
the table, the table is right by construction — it is upstream's own meaning. Its proper job
is the one named in §3: the mover's new spelling.

## 5. WORKED EXAMPLES, including the hardest I found

### `Item` — 86 classes, 15 domains, and nothing to decide

```
account/get-account-financials-response.json#/oneOf/0/properties/invoices/items
account/list-account-changes-response.json#/properties/source_coverage/items
brand/search-brands-response.json#/definitions/SearchBrandResult/properties/logos/items
... 83 more, across account, brand, collection, content_standards, core, creative,
    error_details, formats, governance, media_buy, pricing_options, property, protocol,
    sponsored_intelligence, trusted_match
```

`Item` is in no `__all__` — not `adcp.types`, not `adcp`, not any domain — and all 86 are
reachable at `adcp.types.domains.<domain>.<schema>.Item`. **It is the largest row in the
bucket and it is not a conflict.** Any rule that ranges over "shares" rather than over
"contested namespaces" has to rename 85 classes here for no consumer-visible gain.

### `Geo` — four members, three domains, two inside one, and the table settles it

```
[core]          branch  seg=3  core/forecast-point-dimensions.json#/items/oneOf/0
[core]          inner   seg=2  core/planned-delivery.json#/properties/geo
[media_buy]     inner   seg=4  media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/geo
[trusted_match] inner   seg=2  trusted-match/context-match-request.json#/properties/geo
```

No member states a `title`, so the title candidate is silent. The deepest is unique
(`media_buy`, 4 segments) so candidate 1 fires — and it moves the **wrong** one: the table's
verdict is `BOUND` with
`target = adcp.types._schemas.trusted_match.context_match_request.Geo`, so the word is
upstream's name for the trusted-match declaration. Under the proposed rule that member keeps
`Geo`, the other three rename, and the `core` pair — which is the §1 violation — is resolved
by the same clause that resolves the rest. One lookup, four positions, no judgement.

### `Origin` — the table names a class that is not in the share

```
[core] inner   seg=2  core/account-change.json#/properties/origin
[core] inner   seg=2  core/flight-item.json#/properties/origin
[core] branch  seg=5  core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items/oneOf/2
```

`target = adcp.types._schemas.error_details.policy_violation.Origin`, verdict `BOUND`.
Upstream's `Origin` — 38 occurrences in 9.6.1, per `name_conflicts`' own header — means the
policy-violation class, which is **none of the three**. So no member may keep the word and all
three rename. Note what this costs the other candidates: candidate 1 would hand `Origin` to
one of the two 2-segment members, and the title candidate cannot speak. Only the table knows
the word is already spoken for.

### `Media` and `Tone` — the hardest, and the two the rule cannot settle

```
Media  [core]  inner  seg=2  core/assets/card-asset.json#/properties/media
       [core]  branch seg=2  core/creative-item.json#/oneOf/0           not in the table at all
Tone   [brand] branch seg=5  brand.json#/definitions/brand/properties/tone/oneOf/1
       [brand] inner  seg=4  brand/get-brand-identity-response.json#/oneOf/0/properties/tone
                                                        verdict DOCUMENT-WE-DO-NOT-COMPILE
```

Both are contested **inside one domain**, so §1 forces a pick; and for both the table has no
answer — `Media` because nobody published the word, `Tone` because the word belongs to a
document this tree does not compile. Every external source of truth is silent, which is
exactly why these are the two that need the owner. For each, the candidates that remain are
`inner` vs `branch` (candidate 3 fires on both: `Media`'s branch and `Tone`'s branch would
keep the word) and segments (silent on `Media`, which ties at 2). **If a tie-break is wanted
for the residue rather than a decision, candidate 3 is the one that answers both** — stated
as a fallback, not as the rule, because a fallback applied to 2 shares is cheap and a fallback
applied to 122 is a policy nobody measured.

## 6. WHAT WOULD INVALIDATE THIS

* **The scope reading.** Everything rests on "0 of 122 are two positions in one module". It is
  one column of `scope.json` and re-derivable by `python -m survey conflict_scope`. If a later
  emission puts two colliding declarations in one module, that share IS the speller's and this
  document does not cover it.
* **`pointer_segments` is NOT the speller's chain, and is not reported as one.** The chain is
  built inside the emitter's walk from titles and keys by §4's own rules; this column counts
  ancestor hops in the JSON Pointer, which is an upper bound on what a position could spend.
  Candidate 1's 22 of 34 is therefore a measurement of **availability**, not of what
  `_lengthened` would actually do. Any rule that turned on it would need the real chain, which
  means asking the emitter rather than the pointer.
* **The surface is read LIVE.** Every binding column is `getattr` plus an identity check
  against the emitted class, so the artifact describes the tree as emitted today. A
  re-emission that moves a name invalidates the row counts — and CLAUDE.md's warning applies
  exactly here: *"a verdict whose evidence is the generated artifact survives until the next
  regeneration, and then fails as something else."* Re-run both instruments in the same change
  that moves an emitted name, and diff the TRANSITIONS.
* **The table is a 2026-11-14 join.** The `target` column is the whole of clause 1, and the
  table is generated. If it is stale, clause 1 is stale with it — which is the same hazard
  §4 records for the alias layer and the same answer: regenerate the join in the change that
  moves a name, and gate on the transitions rather than the totals.

---

## THE FIVE STEP-2 FIGURES, RE-REPORTED AFTER FIXING THE INSTRUMENT

`survey/name_conflicts.py` now prints the flat surface's whole partition before it asks
anything about upstream. **The five figures do not move, and the reason they do not is worth
recording: the instrument was already applying the `__name__` test.**

| | | |
|---|---|---|
| aliases the flat surface binds | **2,392** | unchanged |
| ... OWED, upstream publishes the word | **1,058** | unchanged |
| ... MINTED, nobody published it | **1,334** | unchanged |
| (iii) minted alias on an emitted name | **4** | unchanged |
| (i) owed alias on an emitted name / (ii) two emitted names | **18 / 122** | unchanged |

What was missing was the COMPLEMENT. The instrument printed only the alias population, so a
reader could not tell the emission surface from the aliases and had no way to see that 2,392
was a subset rather than the whole surface. It now prints:

    adcp.types   __all__  4589 = EMITTED 2020 + ALIAS 2392 + annotated 168 + opaque   9
    adcp         __all__   745 = EMITTED  397 + ALIAS  227 + annotated 102 + opaque  19

**AND THE MINTED COLUMN IS NOT THE EMISSION SURFACE.** Asked directly — is a minted word also
some emitted class's own `__name__` anywhere in the tree? — the answer is **4 of 1,334**, and
those 4 are *exactly* bucket (iii)'s 4 (`Location`, `Payload`,
`TargetingOverlayGeoProximityItemGeometry`, `VendorMetricTarget`; same set, verified). The
other 1,330 are words no emitted class declares as its own name under any module. So the
1,334 is a real population of words the facade mints and nobody published, and a report of it
as "our own emitted class names" would be a new error in the other direction.

**WHERE THE 2,036 / 2,544 / 9 READING COMES FROM, since both readings are now printable.** It
classifies every binding on `__name__` alone, without requiring the binding to be a CLASS.
There are 168 bindings that are not classes but carry a `__name__` anyway — `NewType` and
`Annotated` scalar aliases — and splitting those by `__name__` moves 152 into ALIAS and 16
into EMITTED:

    2,020 + 16  = 2,036        2,392 + 152 = 2,544        177 - 168 = 9

Every delta is accounted for. **Neither reading is wrong; they are different populations**,
and the `annotated` column exists so the next reader can see which one a figure came from.
The class test is the one step 2 needs, because only a word standing in front of a class that
answers to something else can be OWED or MINTED.

## THE 22 `arg-type` ERRORS, BASELINED BEFORE THE LOWERING WIDENS

Recorded now so the post-widening run is a DIFF and not a fresh count.
`test-results/type-checks/mypy-baseline-for-lowering.txt` is the artifact; 103 fixture errors,
22 of them `arg-type`, in **four families**:

| the fixture passes | the annotation demands | n | what closes it |
|---|---|---|---|
| `str` — `status="completed"` | `TaskStatus` | **9** | the lowering widening; the schema admits the string |
| `datetime` — `confirmed_at=datetime(...)` | `WireDatetime \| None` | 4 | same defect class, different type family |
| `AnyUrl` — `url=AnyUrl(...)` | `WireAnyUrl` | 4 | same defect class again |
| `list[X]` / `dict[str, X]` / a model | `SchemaVariant` | 5 | **neither** — see below |

**THE ENUM FAMILY IS 9, NOT 15, and the 15 is a real number attached to the wrong
description.** 15 is the error count of ONE FIXTURE FILE,
`tests/type_checks/cross_class_override_with_schema_variant.py` — 5 `type-arg`, 5
`assignment`, 5 `arg-type` — and only a third of them are `arg-type` at all.

**That file cannot pass as written whatever the lowering does, and its own docstring says
why:** *"this fixture proves that `adcp.types.SchemaVariant` plus the mypy plugin
(`adcp.types.mypy_plugin`, **registered in this repo's `pyproject.toml`**) eliminates the
ignore."* It is not registered. `pyproject.toml` says so in capitals — *"NO PLUGIN, BECAUSE
THE TYPE IT EXISTED FOR IS NOT IN THIS SURFACE"* — and without the plugin
`SchemaVariant[list[X]]` is just `SchemaVariant`, so every concrete value assigned to one is
refused. The fixture's premise was removed from under it. **That is a third thing for the
owner — restore the plugin, or retire the pattern and the fixture with it — and it is neither
a lowering widening nor a fixture repair.**

**PREDICTION, stated before the fact so it can be wrong.** If the widening covers enums only,
**9 close and 13 survive** (4 `datetime`, 4 `AnyUrl`, 5 `SchemaVariant`). If it covers every
annotation narrower than its schema — which is what *"does the schema let it? If so, yes"*
reads like to me, since an ISO datetime and a URI string are schema-valid exactly as the enum
member is — then **17 close and 5 survive**, the 5 being the plugin file. No fixture is edited
either way: the owner's rule says the plain value is correct, so editing one to pass the enum
would hide the defect being fixed.

---

## `Tone` IS NOT THE CROSS-DOCUMENT DEDUP HOLE — MEASURED, AND IT IS THE MIRROR OF IT

**The decided keys of the two `Tone` nodes are NOT equal, so §4's content dedup would not
collapse them even with the per-`Module` hole closed.** The field NAMES match; the field
TYPES do not:

| | `voice` | `attributes` / `dos` / `donts` |
|---|---|---|
| `brand.json#/definitions/brand/properties/tone/oneOf/1` | `$ref localized_scalar` | `$ref localized_string_list` |
| `brand/get-brand-identity-response.json#/oneOf/0/properties/tone` | `"type": "string"` | `array` of `string` |

One is the **localized** tone — `localized_scalar` is "either a legacy plain string or
localized values", and the lists are "selected as a whole" — and the other is the **plain**
one. They do not admit the same instances: the localized spelling accepts a per-locale map
where the plain one accepts only a string. Two classes is the correct emission, and merging
them would widen one and narrow the other. The key also differs on
`additionalProperties`: absent in `brand.json`, `true` in the response.

**And the two findings are mirror images, which is why conflating them sends a lane after a
merge the key forbids:**

| | the names | the decided keys | what it is |
|---|---|---|---|
| `ObjScopeAsk` / `ProductRefinementRequestsItemRequest` | **different** | **EQUAL** (verified) | the dedup hole — one type emitted twice, and one class should disappear |
| `Tone` / `Tone` | **same** | **DIFFER** (verified) | a word two subjects want — §1 forces a pick |

`media-buy/get-products-request.json#/properties/refine/items/oneOf/0` and
`media-buy/product-refinement.json#/items/oneOf/0` both state `{ask, scope}` and their keys
are equal, so that pair IS the hole `mod.collapsed`'s per-`Module` scope leaves open. `Tone`
has the opposite shape and is not an instance of it.

**SO `Tone` STAYS IN BUCKET (ii) AS 1 OF THE 2, and the measurement improves the decision
rather than removing it.** Its real finding is upstream's: the bundle states brand tone twice,
once localized and once plain, which is the same family as the duplicate census's *"one
webhook-subscription concept, two contracts"*. The natural answer is that the subject keeps
`Tone` and the other takes a distinguishing word the document already supplies — `localized`
is in both `$ref` names — rather than either class being deleted.

`Media` is unchanged and is a real two-subject conflict, as measured: 4 fields at
`core/creative-item.json#/oneOf/0`, **0 fields and a dispatching base with 2 branches** at
`core/assets/card-asset.json#/properties/media`.

**The two owed a decision are therefore still `Tone` and `Media`** — 2 of 34, not 1.
