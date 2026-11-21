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

---

# The outcome: the whole tree re-emitted, 28 lost / 183 gained, and the generator cannot finish

The owner overruled the partial framing — *"what's the point of partial generation if we have
full emission fairly quick"* — and he was right twice. The partial run proved it before the
instruction arrived: asked for **seven** documents it wrote **eighteen**, reporting
`emitted 367 / refused 0; 7 named, the rest reached through a $ref`. A `$ref` closure is not
a subset anyone chose, so §2's "safe partial regeneration" was never available as stated.

Committed at `068b30d5c`, 49 files. Run per §10:

```
python -m codegen --bundle schemas/cache/3.2 --tree src/adcp/types/_schemas \
    --package src/adcp/types $(bundle.portable)        # 1,054 documents
```

`--package` is passed because this is a WHOLE-bundle run, which is the case the flag exists
for; the measured 210-line `constraints.py` loss was a NARROWED run carrying it.

## The export delta: 28 lost / 183 gained, and my four readings were all wrong

| `_surface` module | lost | gained |
|---|---|---|
| `_flat` | 18 | 97 |
| `core` | 3 | 45 |
| `brand` | 5 | 9 |
| `media_buy` | 0 | 13 |
| `protocol` | 0 | 8 |
| `adagents` | 0 | 7 |
| `content_standards` | 1 | 2 |
| `creative`, `governance` | 0 | 1 each |
| `_schemas.core.forecast_point` | 1 | 0 |

**This reproduces the owner's 27/183 and corrects me.** Last time I reported four readings —
1/92, 18/97, 12/82, 10/108 — and said his figure was not reproducible. All four read SOURCE
TEXT. A run leaves a `_surface` file byte-identical while changing what it exports, because
`_surface` re-exports with `import *`; the instrument has to import each module and read the
`__all__` the interpreter sees. `test-results/blockage/exports.py` is that reading and
`delta.txt` is the complete list.

## Where each lost name's subject lives now — and none of the six was renamed

**The six no-collision lengthenings all reappear**: `AssetAccess`, `ChangeFeed`,
`ClaimEntry`, `Goal`, `Idempotency`, `IdentityUpdates`. So alias's intersect fix has not
landed and the sequencing is live.

**But they were not renamed.** Every one is still declared under its own name in its
`_schemas` module. What moved is the EXPORTED SPELLING, and `_surface/brand.py`'s own diff
is the mechanism:

```diff
-from .._schemas.brand.verify_brand_claims_request import ClaimEntry as ClaimEntry
+from .._schemas.brand.verify_brand_claims_request import ClaimEntry as VerifyBrandClaimsRequestBulkClaimEntry
+from .._schemas.brand.verify_brand_claims_request import ClaimEntryParent as ClaimEntryParent
+from .._schemas.brand.verify_brand_claims_request import ClaimEntrySubsidiary as ClaimEntrySubsidiary
```

**So the cascade is the BASE SCREEN's, not the title entry's.** The re-emission adds **195
classes** to `_schemas`, and they are branch subclasses under a new dispatch base —
`ClaimEntry` became a base with `ClaimEntryParent` and three siblings, `AssetsItem` became a
base and `AssetsItemText` now derives it. Once those branches are exported, §4 must give the
BASE a distinct spelling, and `ClaimEntry` lengthens to
`VerifyBrandClaimsRequestBulkClaimEntry`. The names the owner's churn ruling governs are
displaced by the change that mints 37 bases, not by the one keyword.

That is an attribution the ruling needs: the six are a §6 EXPORT consequence of the base
screen, not a §4 naming decision about those six words.

## The figures

| measurement | expected | **measured** |
|---|---|---|
| `WireUuid` emitted sites | 18 | **31** |
| `./check` | 1059 / 0 / 1059 | **1059 / 0 / 1059** |
| `./check` approximated | 804 facts / 239 docs | **822 facts / 242 docs** |
| `context_match` | passes, no exemption | **passes**, 1 passed in 9.49 s |
| SDK suite | — | **74 failed, 16,036 passed, 2,823 skipped, 3 errors** |
| `make gate` | 6 failed / 2,641 passed | **no figure — it hangs** |

`WireUuid` is 31 and not 18 because 18 counted nodes stating `format: uuid` in the published
bundle, while 31 counts emitted annotations: the run's own log reports approximated NARROWINGs
that ADD `format: uuid` where the document does not state it, such as
`trusted-match/provider-registration.json#/properties/properties/items`.

The SDK figure reproduces the owner's earlier 74-plus-3 exactly, so the breakage is
deterministic and is the same one he reverted.

## The generator cannot finish, and that is the blocking defect

`write()` completed. The facade step then raised:

```
facade.words() -> importlib.import_module("adcp.types.compat")
compat.py:59   from adcp.types.brand import ClaimEntry as ClaimEntry
ImportError: cannot import name 'ClaimEntry' from 'adcp.types.brand'
```

**The generator reads the previously generated surface, so a name the cascade moves breaks
the generator itself.** `compat.py` is generated by `survey/alias_surface.py`, not by codegen,
and both `survey/` and `codegen/` are outside this lane's scope — so the facade's generated
literals are stale in this commit by necessity.

That also explains the missing gate figure. `tests_emit/test_emit.py:7412`,
`test_the_output_is_a_function_of_its_inputs_and_of_nothing_else`, spawns a whole emission and
waits on it in a thread pool. The child hits the same ImportError, and the wait never returns:
`pytest-timeout` dumps `Stack of ThreadPoolExecutor-0_1 … waiter.acquire()`. **The gate reached
63 tests — 38 passed, 24 failed, 1 xfailed — and then hung**, so 6 failed / 2,641 passed is
neither held nor refuted.

**Nothing is reverted**, per the instruction. The ordered consequence for whoever rules:

1. `compat.py` must be regenerated, or `facade.words()` must stop reading it, before any
   re-emission can complete. This is upstream of the naming decision, not downstream.
2. The naming ruling should be taken knowing the six churn names are displaced by the base
   screen's 195 new classes, not by the title keyword.
3. `WireUuid` and `context_match` are genuinely fixed and are the only part of this that
   nothing else depends on.
