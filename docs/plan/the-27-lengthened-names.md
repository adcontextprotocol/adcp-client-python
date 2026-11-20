# The lengthened names: 6 churn, 5 collision, and the four cited examples are all churn

The regeneration at `940636b25` moved public names out of the surface and added many more,
and `f9835aa56` reverted it pending a ruling on whether the lengthening is **correct** or
**churn**. This is the evidence, from the documents.

**It is both, and the split is measurable.** Of the eleven short names that were lost and
that any document node claims, **six are claimed by exactly one minting position** — those
lengthened for no reason — and **five are claimed by several positions in several
documents**, where the short name was hiding a real ambiguity and §4 is working.

**And the four names cited as illustrative of the cascade are all in the churn column.**
`ClaimEntry`, `AssetAccess`, `Goal` and `Idempotency` are each claimed by one position in
one document.

Artifacts: `test-results/27-names/` (`claims.py`, `claims.json`, `wanted.json`,
`surface-diff.json`).

## 1. Method, and the population I could and could not reproduce

The population is `catalogue.stating(BUNDLE)` — **1,020 documents, 21,091 nodes** — walked by
`bundle.nodes_at` through `survey/query.py`, so `examples` and `default` are data and are
never descended into. The word a node claims is `tests_emit/judgment.py`'s `name_at`, which
is §4's step 1 read at the last naming segment. Node-to-class is `__adcp_schema__`, so no
name's origin is inferred.

**I could not reproduce 27 lost / 183 gained, and say so rather than pick the closest.** Four
readings of "a public name", each over the same two commits:

| reading | lost | gained |
|---|---|---|
| `__all__` entries across `src/adcp/types/**` | 1 | 92 |
| declarations under `_surface/**` | 18 | 97 |
| declarations under `_schemas/**` | 12 | 82 |
| declarations under all of `types/**` | 10 | 108 |

The union of lost names across all four is **23**. Twelve of those are already-composite or
numbered names that no single node claims — `AuthorizedAgentsItem*DelegationType` (3),
`ForecastPointMetricsCoverageRate`, `ForecastPointViewabilityViewableRate`,
`Verify{Parent,Property,Subsidiary,Trademark}Claim`, and `OptimizationGoal8/9/10`. Those are
the *long* side of the cascade, and the three `OptimizationGoal` variants are the unstable
variant numbering `CLAUDE.md` already rules is churn.

That leaves **eleven short names**, which is the population below. The ruling is sound over
these eleven whatever the exact surface count is, because each row is a statement about the
documents rather than about the diff.

## 2. The split

**Churn — one minting position claims the word, so nothing was ambiguous:**

| name | the one position that claims it |
|---|---|
| `AssetAccess` | `content-standards/artifact.json#/$defs/asset_access` |
| `ChangeFeed` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/change_feed` |
| `ClaimEntry` | `brand/verify-brand-claims-request.json#/definitions/claim_entry` |
| `Goal` | `media-buy/outcome-target.json#/properties/goal` |
| `Idempotency` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/idempotency` |
| `IdentityUpdates` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/identity_updates` |

**Collision — several positions in several documents claim one word:**

| name | positions | documents | two of them |
|---|---|---|---|
| `AppliesTo` | **15** | 5 | `brand.json#/definitions/color_constraint/properties/applies_to`, `core/wholesale-feed-event.json#/$defs/appliesTo` |
| `ViewableRate` | 3 | 3 | `core/delivery-metrics.json#/properties/viewability/properties/viewable_rate`, `core/forecast-point.json#/...` |
| `Locator` | 3 | 3 | `core/attestation-reference.json#/properties/locator`, `core/audience-source.json#/oneOf/0/properties/locator` |
| `CoverageRate` | 2 | 2 | `core/canonical-forecast-point.json#/...`, `core/forecast-point.json#/...` |
| `Execution` | 2 | 2 | `core/demographic-targeting-resolution.json#/properties/execution`, `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution` |

`AppliesTo` is the clearest case for the CORRECT reading: a colour constraint's
`applies_to`, a wholesale feed event's `appliesTo`, and that event's per-branch payload
`applies_to` are not one subject, and no developer reading `AppliesTo` could tell which they
had. `Execution` likewise spans a demographic targeting resolution and a media-buy
capability.

`CoverageRate` and `ViewableRate` are a narrower kind: the colliders are a forecast point and
its CANONICAL twin, plus delivery metrics. Whether `core/forecast-point.json` and
`core/canonical-forecast-point.json` are two subjects or one subject stated twice is a
question about those two documents, and if they are one, two of the five move to churn.

## 3. What the split means for the ruling

* **The six churn rows are a cost with no buyer.** One position claims the word, so
  lengthening it buys no disambiguation and breaks an import. `Goal` becoming
  `OutcomeTargetGoal` renames a name whose only claimant is
  `media-buy/outcome-target.json#/properties/goal`.
* **The five collision rows are §4 working.** The short name was understating a real
  ambiguity, and a developer could not have told the colliders apart.
* **So neither whole reading is right.** Accepting the regeneration carries six renames that
  buy nothing; refusing it keeps five words that name several subjects each.

The decision this evidence supports is narrower than either: lengthen where more than one
minting position claims the word, and leave the word alone where only one does. That is §4's
own rule applied at the minting position rather than at the node — which is the distinction
§4's content dedup already draws, and the reason the cascade over-fired.

## 4. The error this measurement made first, recorded because it nearly shipped

The first run counted **nodes** that claim a word and reported **11 of 11 as collisions**,
with `Goal` at "5 nodes, 5 distinct subjects". That was wrong. `name_at` reads the last
naming segment, so every node *beneath* `properties/goal` — its `oneOf` branches and their
`if`/`then` — answers "goal" as well, and its own docstring says so: *"An `items` or a
combinator index after the name does not change it."* A parent and its own descendants were
being reported as competing subjects, and their content hashes differ precisely because a
branch body is not its parent's.

A spot check of the positions behind four names caught it: all five `Goal` rows were
`media-buy/outcome-target.json#/properties/goal` and four pointers under it. Keying on the
**minting position** — the pointer up to and including the last naming segment — is what
makes the count a count of colliders. The corrected run turns 11 collisions into 5, and the
difference is the whole of the ruling.

## 5. What is not claimed

* **No surface count is claimed.** 27/183 is not reproduced here, and the four readings that
  disagree with it are listed rather than averaged.
* **The eleven are the names I can identify as short and lost.** If the true 27 holds names
  outside this union, their rows are not in this document.
* The `OptimizationGoal8/9/10` disappearance is variant renumbering, which `CLAUDE.md`
  already rules is churn, and it is excluded from the eleven rather than counted as either.
* Whether `core/forecast-point.json` and `core/canonical-forecast-point.json` are one subject
  is left open above; it moves `CoverageRate` and `ViewableRate` if answered.
