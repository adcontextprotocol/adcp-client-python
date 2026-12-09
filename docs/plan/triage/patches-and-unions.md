# The owner's structural reading of 3.3, measured: the nine patch sets, and the unions

**The hypothesis, 2026-12-09:** *"I think that 3.3 is basically better structured. That is why
the status is required everywhere, which means that some of our patches may not be required,
which means that the unions should be really disjoint now, right?"*

**The answer is NO on both halves, and the number that decides it is 30 → 34.** That is the
count of union sites whose branches the disjointness derivation CANNOT separate, published 3.2
beside published 3.3. Not one of the nine patch sets has expired: **64 entries, 61 apply
against both bundles, 3 apply against 3.3 and are declared-skipped against 3.2, 0 expired.**

The first half of the premise is true and measured here: 3.3 `$ref`s
`core/protocol-envelope.json` from **138** documents where 3.2 did from **80**, so `status` is
required in 58 more places. What follows from it is the opposite of the expectation — folding
one envelope into every response made the branches of a response union MORE alike, not less,
because every branch now carries the same required key and none of them pins its value.
`core/async-response-data.json#/anyOf` is the clearest single case: 42 branches, **861 of 861
pairs unseparated in 3.3 against 846 of 861 in 3.2** — 3.3 separates fewer.

## What was measured, and with what

Everything below is an artifact under `test-results/patches-and-unions/`. No verdict in this
document is this document's own reading of a schema.

| artifact | what produced it | what it answers |
|---|---|---|
| `expiry.json`, `expiry.tsv` | `expiry.py`, which calls `patch.load`, `patch.additions` and `patch.replacements` on ONE entry at a time | the EXPIRY clause's own verdict per entry, against 3.3 and against 3.2 |
| `replacement-discards.json`, `.tsv` | `replacement_discards.py`, three-way per JSON path over `patch.rebased`'s own output | what a replacement authored against 3.2 does to a 3.3 document it states WHOLE |
| `replacement-diffs/` | `jq -S` + `diff -u` | the same thing a reviewer reads |
| `acceptance-<set>-3.3.txt`, `-3.2.txt` | `python -m survey patch_acceptance --set … --published …` | does the patch preserve the document's accepted set, on each bundle |
| `disjointness-<bundle>.json`, `.tsv` | `disjointness.py`, whose separator is `harness.separates` and whose inseparable set is GATED per document against `harness.inseparable_sites` | every union site, what separates its branches, and which pairs nothing does |
| `union-census-<bundle>.tsv`, `union-summary-<bundle>.json` | `python -m survey union --bundle …` | the whole `oneOf`/`anyOf` population, with the `discriminator` keyword and the const-keyed property per node |
| `test-results/approximation-reasons/` | `python -m survey approximation_reasons --tree src/adcp/types` | what the committed tree declares, by keyword and kind |

**The three drivers live beside their artifacts and are therefore NOT COMMITTED** —
`test-results/` is in `.gitignore`, and this lane's write scope did not include `survey/`.
`expiry.py`, `replacement_discards.py` and `disjointness.py` each carry a usage line, a
docstring stating which of `codegen`'s own functions decide every verdict, and an artifact
path, so promoting them to `survey/patch_expiry.py`, `survey/replacement_discards.py` and
`survey/union_disjointness.py` is a move and an entry in `python -m survey`. Until that
happens the figures below are reproducible only in a worktree that still holds them, which is
the thing CLAUDE.md's "a figure with no artifact is not a measurement" is about — so the move
is owed.

Two cross-checks worth stating, because they are what makes the figures quotable:

* `disjointness.py` counts **81** sites stating a `discriminator` keyword in published 3.2,
  which is CLAUDE.md's own "81 nodes stating a `discriminator` beside a combinator";
* it counts **19** inseparable `oneOf` sites in patched 3.3, and
  `approximation_reasons --tree src/adcp/types` reports **19 `oneOf` approximation sites, all
  WIDENED**. The derivation and the committed emission agree exactly.

## Part 1 — the nine sets, entry by entry

**The mechanism's verdict first.** `patch.py`'s EXPIRY clause is strict and it fired nowhere:

| set | entries | 3.3 | 3.2 |
|---|---|---|---|
| `patches/8525` | 5 extractions | 5 APPLY | 5 APPLY |
| `patches/8735` | 13 additions (`title`) | 13 APPLY | 13 APPLY |
| `patches/ejmg` | 37 asserting additions (`allOf`) | 37 APPLY | 37 APPLY |
| `patches/renders-untitled-branch` | 1 addition (`title`) | APPLIES | APPLIES |
| `patches/9267` | 1 replacement | APPLIES | APPLIES |
| `patches/9302` | 2 replacements (+1 widening declaration, 1 note) | 2 APPLY | 2 APPLY |
| `patches/9354` | 1 replacement | APPLIES | APPLIES |
| `patches/reliability-evidence-example` | 1 replacement | APPLIES | APPLIES |
| `patches/trust-untitled-enum-branches` | 3 additions (`title`) | 3 APPLY | 3 SKIPPED (`added_in: 3.3.0`) |

So **nothing is deleted by this lane**: a deletion is admissible only where expiry is proved,
and expiry is proved nowhere. What the measurement found instead is a different and larger
problem, invisible to that clause by construction.

### The verdicts, and what each set still buys

**`patches/8525` — 5 extractions — LIVE, and worth MORE on 3.3.** `patch.sites` counts the
positions the rewrite reaches:

| extraction | sites in 3.2 | sites in 3.3 |
|---|---|---|
| `core/currency-code.json` | 83 | **86** |
| `core/country-code.json` | 65 | **72** |
| `core/domain-name.json` | 54 | 48 |
| `core/https-url.json` | 46 | **67** |
| `core/idempotency-key.json` | 59 | **69** |

0 stale exclusions on either bundle. 3.3 states the same five anonymous constraints at 342
sites against 3.2's 307, and titles them at none.

**`patches/8735` — 13 `title` additions — LIVE, and one entry's verdict REVERSED with the
pin.** `codegen/patch.py:1931-1944` and `tests_emit/test_the_second_bundle.py`'s `EXTRACTIONS`
note both state that `schemas/cache/3.3` already holds entry 0's title
(`brand.json#/definitions/data_subject_contestation`) and that `patch.additions` therefore
refuses this set on that bundle — *"17 APPLIES + 1 expired"*. **That is stale as of
`7aaeb36a2`.** `schemas/cache/3.3` is now the real 3.3.0 release (its own record names
upstream `e4af7b081`, `adcp_version 3.3.0`), the node carries no `title`, and the entry
applies. The prose is a documentation defect in two files this lane may not edit; it is
recorded here and nowhere else.

**`patches/ejmg` — 37 asserting additions — LIVE, and 3.3 makes them the LAST missing half of a
dispatch.** Every entry's direction proof reproduces on 3.3: `_direction` screened all 37 and
raised at none, so each published node still ADMITS the `narrows` witness (`status: working` on
a success branch) and the patched one refuses it. Nothing upstream pinned the value.

What changed is the value of the pin. 3.3 now makes `status` required at the root of these
documents — folded in through `allOf: [{$ref: core/protocol-envelope.json}]`, which states
`required: ["status"]`. The first separator of §4 ("one property constrained to disjoint value
sets") needs two things: disjoint sets, and the key PRESENT in every instance of one of the two
branches. **3.3 supplies the presence; `ejmg` supplies the sets.** Measured at
`media-buy/update-media-buy-response.json#/oneOf` — `harness._requires` over the record's root
reads `['status']`, branch 2 requires `status` itself, and the three pairs separate on `status`
the moment the pins are read. See Part 3: they are not read today.

**`patches/renders-untitled-branch` — 1 `title` — LIVE.** Same category as
`trust-untitled-enum-branches`: name quality at an untitled branch, which CLAUDE.md's
"A MISSING TITLE IS PATCHED, NOT ARGUED ABOUT" paragraph already settles.

**`patches/trust-untitled-enum-branches` — 3 `title`s — LIVE on 3.3, SKIPPED on 3.2 as
declared.** The brief's standing question — is this still doing something now that its original
defect was repaired in the compiler? — is answered by the mechanism: all three apply, so 3.3
titles none of the three branches, and the owner's 2026-12-08 decision to keep them on name
quality is undisturbed.

**`patches/9354` — 1 replacement — LIVE, and the only replacement whose PROOF survived the
pin.** `core/app-item.json` moved between 3.2 and 3.3 by three `$ref` base strings and nothing
else; `replacement_discards` finds **0** reverted and **0** dropped paths outside the
publication base, which `patch.rebased` rewrites anyway. Its acceptance figure is the same
measurement its manifest already records: **2 verdict changes of 504 on 3.3, against 2 of 502
on 3.2** — the same single instance, `{"deep_link_url": "urn:ietf:rfc:3986"}`, and the same
accepted narrowing.

### THE FINDING: four replacements state a 3.2 document whole, and 3.3 has moved

A replacement is copied over the published file — `apply` does not merge — and its expiry clause
fires only on EXACT equality. So a 3.3 edit to a replaced document is reverted without a word,
and nothing in the repository can see it. All five replaced documents differ between 3.2 and
3.3. `survey/patch_acceptance` against each bundle is the measurement:

Both columns were re-measured with the same instrument in this lane, so the comparison is
apples to apples and not a quotation:

| set, document | verdict changes on 3.2 | verdict changes on 3.3 | what the manifest claims |
|---|---|---|---|
| `9267` `media-buy/get-reporting-status-response.json` | **0 of 13,109** — "ACCEPTANCE-PRESERVING" | **1,635 of 15,999** | *"13,109 instances put to both texts, 0 verdict changes"* |
| `9302` `core/assets/asset-union.json` | **0 of 44,722** | **321 of 38,497** | *"asset-union is 0 verdict changes over 44,722 instances"* |
| `9302` `media-buy/get-products-response.json` | 9,370 of 30,870 — declared | **12,450 of 36,751** | the 9,246 + 134 are form A's own re-authoring, declared |
| `9354` `core/app-item.json` | 2 of 502 (its manifest's own run; not re-measured here) | 2 of 504 | 2, the accepted narrowing — **intact** |
| `reliability-evidence-example` `core/reporting-reliability-statistics.json` | **0 of 354** — "ACCEPTANCE-PRESERVING" | **1 of 356** | *"`examples` is an annotation … no instance's verdict can change"* — falsified on 3.3 |

Named, per document, from `replacement-discards.json` (the publication-base rewrite excluded,
because `patch.rebased` already handles it):

* **`asset-union` drops one of 3.3's 22 asset branches.** 3.2 has 21 branches, 3.3 has 22, the
  flattened patch text has 25 and pins 21 distinct `asset_type` values — `video_brief` is not
  among them, because `core/assets/video-brief-asset.json` arrived in 3.3. Every one of the 321
  changes is of the shape `{"asset_type": "video_brief", …}`: admitted by 3.3, refused by the
  patched text.
* **`get-products-response` reverts 3.3's repair of the very clause `patches/9302` declares a
  widening against.** 3.2 states `allOf[2].if` as `{"status": {"not": {"const": "rejected"}}}`
  — the complement-keyed guard upstream ask #9353 is about. **3.3 states it as
  `{"status": {"const": "rejected"}}` with `then: {$ref: media-buy/get-products-rejected.json}`:
  the complement is gone and the rejected arm has a document of its own.** The patch text puts
  the complement form back, narrowed to `enum: [completed, failed]`. So the `widenings` entry is
  **EXPIRED IN SUBSTANCE** — its stated defect is not what 3.3 does — while its declared
  direction ("one-way wider, 134 changes") no longer describes what the patch does to 3.3,
  which is wider in one place (a rejected response need not conform to the rejected document)
  and narrower in another. The text also reverts `additionalProperties: true → false` at 5
  nested positions that 3.3 opened.
* **`reporting-reliability-statistics` reverts six 3.3 statements and drops three.**
  `additionalProperties: true → false` at 5 positions (including the document root),
  `evidence.attestation_uri.pattern` from 3.3's `^https://` back to 3.2's long anti-SSRF
  pattern, and 3.3's new `maxItems: 16` and two `maxLength: 32` deleted. The set exists to add
  one annotation (`examples`); on 3.3 it also moves the accepted set, which its own
  `why_the_accepted_set_cannot_move` paragraph says is impossible. The one changed instance
  names the cause: an object carrying an undeclared key, **admitted by 3.3 and refused by the
  patched text on `additionalProperties`**.
* **`get-reporting-status-response` reverts 102 paths** outside the publication base, and the
  tower's own shape: 3.3 has 6 `allOf` conjuncts, 3.2 and the patch text have 7. 3.3 inserted a
  `health: complete → scope_closed, coverage_complete` conjunct and `issues` bounds
  (`minItems`, `maxItems`, a `contains` with a pinned `severity`) that the patch text does not
  carry, and it opened `/oneOf/1/oneOf/0` with `additionalProperties: true`, which the patch
  closes.

**Every one of those four defects is still LIVE.** 3.3 did not repair any of them:
`get-reporting-status-response` still declares 25 success-path properties on the document ROOT
above a two-branch `oneOf` ("Successful lookup" / "Failed lookup"); `get-products-response`
still has the `if`/`then`/`else` tower and no root `oneOf`; `asset-union` still declares
`discriminator: {propertyName: asset_type}` over 22 `$ref` branches whose nested
`delivery_type` unions collide on it; `reporting-reliability-statistics` still states no
`examples`. So the verdict for all four is **LIVE DEFECT, EXPIRED PROOF**, and the repair is to
re-author the four texts against 3.3 and re-run `patch_acceptance` — not to delete anything.

**And the gate that is missing is the one this lane could not add.** `replacements`' expiry
clause asks for byte equality; nothing asks *"is the text you are about to copy derived from THE
BUNDLE YOU ARE COPYING IT INTO"*. The cheapest form of it: a replacement entry records the
published digest it was authored against, and `replacements` refuses where the published
document's digest is not that one. That turns a silent revert into the same kind of refusal the
expiry clause already is.

## Part 2 — are the unions disjoint now?

The population is every union SITE whose branches are all shapes, at a rule-free position, by
§8's identity (one stating site, however many record pointers reach it). The predicate is
`harness.separates`; the inseparable set is gated against `harness.inseparable_sites` per
document.

| | published 3.2 | published 3.3 | patched 3.2 | patched 3.3 |
|---|---|---|---|---|
| union sites | 198 | **209** | 199 | 210 |
| …`oneOf` / `anyOf` | 171 / 27 | 181 / 28 | 172 / 27 | 182 / 28 |
| state a `discriminator` keyword | 81 | **85** | 81 | 85 |
| **provably disjoint** | **168** | **175** | 168 | 175 |
| **NOT disjoint** | **30** | **34** | 31 | **35** |
| branch pairs | 2,856 | 2,993 | 2,961 | 3,077 |
| unseparated pairs | 986 | **1,018** | 989 | 1,021 |
| share of sites disjoint | 84.8 % | **83.7 %** | 84.4 % | 83.3 % |

And the whole `oneOf`/`anyOf` population, from `survey/union`, for the denominator: 656 nodes in
published 3.2 and 744 in published 3.3, of which 549 and 627 are object-ish; the
`discriminator` keyword appears at 82 and 86 occurrences, a shared const-keyed property at 130
and 141.

**What separates the 175 that do separate, by the arm that decides:** 1,861 pairs on a disjoint
VALUE SET, 97 on a `required` name the other branch forbids by name, 17 on a closed map
forbidding every name the other requires, 0 on the pinned-value arm and 0 on a type word
(published 3.3). By the site's ONLY arm: 128 sites separate on value sets alone, 39 on
presence-by-name alone, 2 on presence-by-closure alone, 6 on several.

**The transitions, which is what the hypothesis is actually about.** 3.2 → 3.3, over the
non-disjoint set: **1 site left it, 5 joined it, 29 were in both.**

```
left  (3.3 separates it, 3.2 did not):  media-buy/proposal-refinement.json#/oneOf/1/anyOf
joined (3.3 cannot separate it, 3.2 could):
    media-buy/create-media-buy-response.json#/oneOf
    media-buy/create-media-buy-response.json#/oneOf/0/not/anyOf
    media-buy/proposal-refinement.json#/oneOf/2/anyOf
    media-buy/sync-catalogs-response.json#/oneOf
    media-buy/update-media-buy-response.json#/oneOf
```

**Three of the five that joined are response ROOT unions** — exactly the documents 3.3 folded
the envelope into. That is the hypothesis' own mechanism producing the opposite result: a
required `status` with no pinned value is a key every branch carries and no branch is told apart
by, and `create-media-buy`, `sync-catalogs` and `update-media-buy` each ended up with three
branches of which two are now indistinguishable.

**The three format-addressing unions are unchanged, and CLAUDE.md's reading of them holds on
3.3.** All three state no `discriminator` keyword, all three separate on presence-by-name, in
both bundles:

```
core/creative-asset.json#/oneOf                                      2 branches, disjoint
core/creative-manifest.json#/oneOf                                   2 branches, disjoint
creative/list-creatives-response.json#/properties/creatives/items/oneOf  2 branches, disjoint
```

No presence-decided dispatch became a keyword-decided one in 3.3.

**The 34 that are not disjoint are where `oneOf` is a lie, and they are concentrated.** Four
sites hold 970 of published 3.3's 1,018 unseparated pairs:

| site | branches | unseparated pairs |
|---|---|---|
| `core/async-response-data.json#/anyOf` | 42 | **861 of 861** (3.2: 846) |
| `core/requirements/asset-requirements.json#/anyOf` | 12 | 66 of 66 |
| `media-buy/proposal-refinement.json#/oneOf/2/anyOf` | 8 | 28 of 28 |
| `adagents.json#/oneOf/1/allOf/0/anyOf` | 6 | 15 of 15 |

18 of the 34 are two-branch unions with their single pair unseparated — one each at
`content-standards/*-response`, the `calibration_exemplars` item unions, `core/product.json`,
`core/transformer.json` and so on. By keyword: **18 `oneOf` and 16 `anyOf`**; only the `oneOf`
half owes a declaration, and the committed tree carries exactly the 19 the patched bundle has.

**Our own patches do not improve disjointness, and one of them costs a site.** Over 3.3, the
BUILD separates 0 additional sites and `patches/9302` INTRODUCES one:
`media-buy/get-products-response.json#/oneOf`, 6 branches, 15 pairs, **3 unseparated** — so the
restructure that replaces an unenforceable `if`/`then` tower with the status-keyed `oneOf` it
means produces a `oneOf` the derivation cannot fully separate, and the compiler declares a
WIDENED approximation at it. The same idiom `ejmg` uses would close it: pin `status` on the two
branches that collide.

## Part 3 — what follows for the emitter

**Nothing can be REMOVED. The presence screen in particular must stay:** 124 of published 3.3's
209 union sites state no `discriminator` keyword, 39 sites separate on presence-by-name alone
and 2 on presence-by-closure alone, and all three format unions are among them. Dropping the
presence reading in favour of a keyword would lose 41 sites outright.

What the measurement does name is one thing the derivation could START doing, and it is small,
cheap and 3.3 is what makes it pay.

**(1) The first and fourth separators do not read the `allOf` conjunction; the second and third
do.** `harness._demands`, `_requires`, `_forbids` and `_closed_maps` all range over
`harness._views` — draft-07's `allOf` descent. `harness._value_sets` and `harness._pins` read
`node["properties"]` and nothing else. `patches/ejmg` states all 37 of its pins as an appended
`allOf` conjunct, so the first separator cannot see a single one of them, and `root_required` is
the union node's own `required` list where 3.3 states requiredness one conjunct up.

Measured as a counterfactual, by wrapping those two readers and re-running
(`disjointness-patched-3.3-*.json`):

| mode | union sites | provably disjoint | NOT disjoint | unseparated pairs |
|---|---|---|---|---|
| baseline | 210 | 175 | 35 | 1,021 |
| `root-conjunction` (`root_required` = `harness._requires(node)`) | 210 | 175 | 35 | 1,021 |
| `branch-conjunction` (`_value_sets`/`_pins` through `_views`) | 210 | **177** | **33** | 1,012 |
| `both` | 210 | **177** | **33** | 1,012 |

The two freed sites are `media-buy/update-media-buy-response.json#/oneOf` and
`media-buy/sync-catalogs-response.json#/oneOf` — two of the three that 3.3's envelope folding
cost us. Both are `oneOf`, so the emission would drop 2 of its 19
`THE_UNION_CANNOT_COUNT_ITS_BRANCHES` declarations (1,206 approximation sites → 1,204) and each
base would dispatch on `status` instead of carrying `_BRANCH_DISCRIMINATOR = ""`. On published
3.3 the same counterfactual buys nothing (175 / 34 unchanged) and on patched 3.2 it buys one
site — **so the gain is `ejmg`'s pins times 3.3's required `status`, and neither half is worth
anything without the other.** That is the owner's hypothesis arriving as a two-line change
rather than as a bundle-wide improvement.

`root-conjunction` buys no site alone and should still land with it: 3 pairs move from
presence-by-name to the value-set arm, which is the arm that names the KEY, and 58 more
documents now state requiredness through the conjunct.

Size: `harness._value_sets` and `harness._pins` each read one `properties` map; the mirror on
the compiler side is `lower.union.value_sets`/`pins` reading `Branch.properties`, and
`overlapping`'s `root_required` is `nodes.Union.required`. Four readers, two spellings of the
same widening the second and third separators already have.

**What would prove it safe.** (a) `harness.underdetermined_census` empty in BOTH directions,
which is the equality §8 already gates — a union that becomes separable must lose its
declaration in the same change; (b) the `oneOf` approximation site count falling from 19 to
exactly 17, by `approximation_reasons --tree`, with the two named; (c) a whole-bundle emission
at 1,158 of 1,158 / 0 refused and the harness no worse than 2,897 of 2,918; (d) the two freed
bases carrying `_BRANCH_DISCRIMINATOR = "status"` with the branch children unchanged — the
dispatch must be DERIVED from the pins, not asserted.

**(2) What cannot be fixed by reading harder.** 970 of 1,018 unseparated pairs are at four
nodes, and every one of them is a document defect rather than a derivation gap:
`core/async-response-data.json`'s 42-branch `anyOf` pins no property on any branch — it is
already filed in `patches/9302`'s `notes` as an upstream ask, and 3.3 made it worse (15 pairs
separated in 3.2, 0 in 3.3). No separator can tell apart two branches that state the same keys.
The rule §4 already promises — *"a non-separable `oneOf` carries a rule that counts the branches
an instance satisfies and refuses unless exactly one does"* — is what retires those 19
declarations, and it is independent of everything above.

## The verdict on the hypothesis

| the owner's clause | measured |
|---|---|
| *"3.3 is basically better structured"* | TRUE in the respect he names: `core/protocol-envelope.json` is folded into 138 documents against 80, so `status` is required in 58 more |
| *"some of our patches may not be required"* | **NO.** 64 entries, 0 expired. What DID expire is four replacements' acceptance PROOFS, and they expired because the texts are 3.2's — 1,635, 321, 12,450 and 1 verdict changes against 3.3 where the manifests record 0, 0, 9,380-by-design and "cannot move" |
| *"the unions should be really disjoint now"* | **NO.** Non-disjoint sites 30 → 34 over published 3.2 → 3.3; 1 site gained, 5 lost, and three of the five are the response roots the envelope was folded into |

The useful residue is not a patch to delete. It is that **3.3 supplies the half of the first
separator that `patches/ejmg` cannot supply, and the derivation reads neither half through the
`allOf` conjunct it is stated in** — two readers, two sites, 19 → 17 declared widenings.
