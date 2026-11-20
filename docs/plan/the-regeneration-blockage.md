# The regeneration blockage: one change of five moves no public name, and it is the stuck one

`tests/conformance/test_schema_model_parity.py::test_schema_and_model_agree[context_match]`
is the twelfth SDK failure and the only one with no owner. It is stuck because the fix is
merged and inert: `WireUuid` is at **zero** emitted sites, and only a regeneration moves it
into the tree — which waits on the naming ruling.

**A safe partial regeneration exists, and it is exactly the change that is stuck.** The uuid
lowering touches 18 field annotations in 7 documents, mints no class, and `WireUuid` is
already on the public surface. The other four changes each move public names.

Population is `catalogue.stating(BUNDLE)` — 1,020 documents, 21,091 nodes — walked by
`bundle.nodes_at` through `survey/query.py`, so `examples` and `default` are data and are
never descended into. Node-to-class is `__adcp_schema__`. **Nothing was regenerated:** every
figure is derived from the bundle, the compiler source and the emitted tree as they stand.

Artifacts: `test-results/blockage/` (`sites.py`, `sites.json`).

## 1. The five merged-but-inert changes

| change | commit | alters the tree | sites | **moves a public name** |
|---|---|---|---|---|
| **uuid lowering** | `8c8203ba5` | yes, inert today | **18** nodes, **7** documents | **NO** |
| base screen | `d68c283e4`, `511219598` | yes | **37** dispatching unions | **YES** — mints 37 bases |
| ir importables repair | `7537e249d` | **no** | **0** | no — it changes nothing |
| restatement walk | `9f3e68220`, `f14a7e70d` | yes | **4** of 164 restating positions | **YES** — removes 4 |
| title entry | kept by `f9835aa56` | yes | 1 keyword, cascading | **YES** — 27 lost / 183 gained |

### uuid lowering — 18 sites, 7 documents, no name moves

`format: uuid` is stated at 18 nodes:

| sites | document |
|---|---|
| 10 | `core/registry-event.json` |
| 3 | `core/wholesale-feed-event.json` |
| 1 each | `core/registry-feed-response.json`, `core/wholesale-feed-webhook.json`, `media-buy/legacy-purchase-continuation-input.json`, `trusted-match/context-match-request.json`, `trusted-match/provider-registration.json` |

`WireUuid` is **already a public name**: declared at `src/adcp/types/base.py:59` and `:63`,
exported at `src/adcp/types/__init__.py:4591`. So the change rewrites an annotation at 18
field positions and mints nothing. **No name enters or leaves the surface.**

**And the stuck test is one of those 18 sites.** Its divergence is five mutations at one
node:

```
context_match/property_rid = 'yes' | 'true' | '' | 'AAAA…' | '!!NOT-VALID!!'
  the model accepts a document the bundled schema refuses
  (value does not match required format ('uuid'))
  schema_path: #/properties/property_rid/format
```

`trusted-match/context-match-request.json#/properties/property_rid` carries `format: uuid`,
the model carries a plain string, and the lowering is what closes the gap.

### base screen — 37 sites, and every one is a new name

Measured: **37** `oneOf`/`anyOf` nodes have two or more branches carrying a class and nothing
of ours at the union's own pointer — `content-standards/artifact.json#/$defs/asset_access`,
`core/attestation-reference.json#/properties/locator`, `adagents.json#/oneOf/1/allOf/0` among
them. This is `adcp-client-python-ycfa`'s figure. A base at each is 37 public names the
surface does not carry, so it cannot precede the ruling.

### ir importables repair — 0 sites

`7537e249d` makes a re-used inherited field import the symbols its base borrowed rather than
only those it declared. Its sibling `90a4fbd49` records that *"the guard was on no path"*.
Checked against the tree: **no emitted module names an upper-case symbol it does not
import**, over every file under `_schemas/`. So the repair is correct and would change
nothing today. It is latent, not pending.

### restatement walk — 4 sites, and two of them are collision names

Four restating positions emit a class that differs from the restated document's root:

| position | emits | against the restated root |
|---|---|---|
| `core/committed-metric.json#/oneOf/1/properties/qualifier` | `Qualifier` | `CanonicalMetricQualifier` |
| `core/forecast-point.json#/properties/metrics/properties/coverage_rate` | `CoverageRate` | `ForecastRateRange` |
| `core/forecast-point.json#/properties/viewability/properties/viewable_rate` | `ViewableRate` | `ForecastRateRange` |
| `creative/get-creative-features-response.json#/oneOf/2` | `GetCreativeFeaturesResponseSubmitted` | `GetCreativeFeaturesSubmitted` |

Collapsing each removes a published name, so this also waits.

**But it bears on the ruling, and this is the finding worth carrying across.**
`CoverageRate` and `ViewableRate` are two of the **five collision names** in
`docs/plan/the-27-lengthened-names.md`. The two readings give opposite answers about the same
words: the collision reading lengthens them because two positions in two documents claim each,
and the restatement walk says one of those two positions is a restatement that should mint no
name at all. **If the restatement walk lands first, those collisions stop existing** — the
second claimant stops claiming. That is the open sub-question the naming document already
flagged about `core/forecast-point.json` against `core/canonical-forecast-point.json`, now
answered from the other side: the compiler already has a reading that collapses it.

So the ruling has an order effect. Deciding the naming cascade over a surface the restatement
walk has not yet touched decides it over two words that may not be colliders.

## 2. The safe partial regeneration, and its file set

**It exists.** The uuid lowering is the only one of the five that moves no public name, and
the seven documents it touches declare **zero** names in the lengthened set — checked by
intersecting each module's `ClassDef` names against the 23-name union from the naming
measurement. So regenerating only these seven moves nothing the ruling governs:

```
src/adcp/types/_schemas/core/registry_event.py                            881 lines
src/adcp/types/_schemas/core/wholesale_feed_event.py                      441
src/adcp/types/_schemas/core/registry_feed_response.py                     43
src/adcp/types/_schemas/core/wholesale_feed_webhook.py                     59
src/adcp/types/_schemas/media_buy/legacy_purchase_continuation_input.py     36
src/adcp/types/_schemas/trusted_match/context_match_request.py            157
src/adcp/types/_schemas/trusted_match/provider_registration.py            107
```

`trusted_match/context_match_request.py` is the one the stuck test grades.

**One hazard, and it is recorded rather than hypothetical.** A one-document run with
`--package src/adcp/types` **deleted 210 lines from `constraints.py`** on 2026-11-14: the
package flag rewrites shared modules from the single document's own needs, so the shared
constraint layer comes back holding only what that document used. A partial regeneration must
therefore write the seven `_schemas` modules and leave every shared module —
`constraints.py`, `_surface/**`, `aliases.py`, the facade `__init__.py` — untouched, and the
check on it is that `git diff --stat` names those seven files and nothing else.

Whether the compiler can be driven that narrowly is a question for whoever owns the emitter;
this document establishes only that the SURFACE permits it.

## 3. What this does not claim

* **No regeneration was run**, so no figure here is a diff of emitted text. Each is derived
  from the bundle's nodes, the compiler's source, or the tree as committed.
* The 18 uuid sites are nodes stating `format: uuid` in the published bundle. How many
  distinct FIELDS the emitter writes from them was not derived, and may be fewer if a node
  is reached through more than one pointer.
* The base screen's 37 is the count of union pointers lacking a base, not the count of
  classes a regeneration would add, which could differ if two pointers share one subject.
* The ir importables repair is read as 0 sites from the absence of its symptom. A latent
  defect with no current instance is not the same as a change with no effect, and if a
  future document creates an instance the repair is what handles it.
