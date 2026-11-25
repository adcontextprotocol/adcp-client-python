# Three pre-leaf-scoped imports — and three of this document's own six rows were wrong

**RE-MEASURED on 2026-11-25 at trunk `c31fab714`.** This document was titled *"Six SDK
failures are one cause"*. The cause is real and the count is not: **three of the six no longer
reproduce, and of the three that do, two rows named the wrong counterpart.** CLAUDE.md's rule
is that a note refuting a headline must re-title in the same action, so the title above is the
re-measure and the table below is corrected in place rather than annotated.

The cause, unchanged: a test imports a class under the spelling it had before the leaf-scoped
naming landed, and the module raises `ImportError` because §4 derives a shorter word for that
node now. **None of them is an emission defect** — in every case the subject IS emitted, so
each is CLAUDE.md's **MAP IT** and never a question about restoring the old spelling. Same
finding as `V1PatternFormatIdGlob` → `FormatIdGlob`, repaired at `04ba83381`.

## The six rows, re-measured

| the test imports | verdict | the subject today, with its stamp |
|---|---|---|
| `PricingOptionCpa` | **DOES NOT REPRODUCE** | no occurrence of the word anywhere in `tests/`. Closed before this pass |
| `PreviewRenderBoth` | **DOES NOT REPRODUCE** | likewise — no occurrence in `tests/` |
| `AccountSetup` | **DOES NOT REPRODUCE** | `tests/test_lazy_types.py` is 64/64 green; its `DOMAIN_ONLY` row already records the word with its document (`media-buy/acceptance-policy-requirement.json#/oneOf/7`) and its flat spelling `AcceptancePolicyRequirement8`. MAP IT, already applied |
| `SlotsItem` | **REPRODUCES — and this row was wrong** | `Item` in the same module, stamped `formats/canonical/_base.json#/properties/slots/items`, in that module's `__all__`. Flat as `CanonicalFormatBaseSlotsItem` and `Slot`. **MAP IT, one target** |
| `AssetsItemIndividual` | **REPRODUCES — row correct** | `Individual`, stamped `core/format.json#/properties/assets/items/oneOf/0`, 21 `asset_type` branches including `display_tag`. Reachable at `adcp.types.core` and flat as `adcp.types.Individual`. **MAP IT, one target** |
| `PackagesItem` | **REPRODUCES — and this row was wrong** | `Item`, stamped `media-buy/create-media-buy-request.json#/anyOf/0/properties/packages/items`, a subclass of `PackageRequest`. Flat as `ExplicitPackagesWithFixedAllocationPackagesItem`. **MAP IT, ONE target — not one-to-many** |

## The two wrong rows, and they are wrong in two different ways

**`PackagesItem` was filed as MAP IT ONE TO MANY onto `ExplicitPackagesWithFixedAllocation`
and `ExplicitPackagesWithSellerOptimizedAllocation`.** Those two classes are stamped `#/anyOf/0`
and `#/anyOf/1` — they are the REQUEST's own branches, not the packages item. Measured over the
document's three `anyOf` arms, **only arm 0 states `packages.items` at all**; arms 1
("Explicit packages with seller-optimized allocation") and 2 ("Committed proposal execution")
state no `items` under `packages`. So the node has exactly one class, and the row was a
spelling match on the word *Packages* appearing in two branch titles — the precise mistake the
previous version of this document warned against two paragraphs later.

**`SlotsItem` was filed as needing a reading to pick between `CanonicalFormatBase`, `Logo`,
`LogoUsageRule` and the agent-placement formats.** Those carry the `slots` FIELD; the old word
was derived from the `slots/items` NODE, and that node's class sits in the same module with the
pointer on it. There was nothing to pick between.

**What settles both is the stamp and not the shape of the name.** `__adcp_schema__` names the
document and pointer, so the counterpart for an old word is found by matching the node the old
word was derived from — one lookup, no judgement. Where a row cannot name a stamp it has not
done the reading.

## The scheme is mixed, and a row that assumes uniformity is wrong

The owner, on the `PricingOptionCpa` row: it was filed as a simple rename, and the module it
names does not rename uniformly. Measured — `core/pricing_option.py` emits all ten branches,
**eight leaf-scoped and two not**:

* leaf-scoped: `Cpa`, `Cpc`, `Cpcv`, `Cpp`, `Cpv`, `FlatRate`, `RevenueShare`, `Vcpm`;
* `PricingOptionCpm` keeps the long form **because `Cpm` IS declared elsewhere** —
  `media_buy/proposal_refinement.py` — so §4's collision rule lengthened it correctly;
* `PricingOptionTime` keeps the long form with **no class collision at all**: `Time` is
  declared by no module in the tree. The likeliest reason is that it shadows the `time` stdlib
  module, and that is not proven here.

So a counterpart is a per-node lookup every time. Eight of ten short is not a rule that the
ninth and tenth are short.

## The repair, and the one piece that is out of this lane's write scope

Three callers, each moved to the live word with the node named in the comment:

* `tests/test_legacy_asset_helpers.py` — `from adcp.types.core import Individual`;
* `tests/test_type_coercion.py` — `from adcp.types.domains.media_buy.create_media_buy_request
  import Item`;
* `tests/test_domain_roots_import_in_any_order.py` — **NOT DONE: outside this lane's write
  scope.** Two of its `test_the_reported_entry_points_import_first` parametrisations spell
  `from adcp.types.domains.formats.canonical._base import SlotsItem`; the edit is `import Item`
  in both statements, plus the module docstring and the test docstring which name the old word.
  The import-order defect #1784 grades is unaffected — same module, same first-import.

**AND THE MAPPING IS RECORDED WHERE IT OUTLIVES THOSE EDITS.** A test rewritten to the new
word leaves no statement of what the old word meant, which is how a mapping becomes a thing
somebody re-derives. `tests/test_lazy_types.py`'s `PRE_LEAF_SCOPED` table carries all three
rows — old spelling, module, leaf, pointer, every flat spelling — and gates them with three
clauses that each fail on a different kind of rot: the target resolves and is a class; it is
stamped at the pointer the row claims (this is the clause the wrong `PackagesItem` row would
have failed); and the old spelling is reachable at neither the module nor the flat surface,
because a word that stays importable while changing meaning is the worst available outcome.

## Why it is still worth naming as one cause

Three `ImportError`s in three files read as three unrelated defects, and each invites a guess
at a similar-looking name. Named as one cause they are one rule — **find the node the old word
was derived from, then name what §4 derives for that node now** — with the stamp as the check.

**AND NONE OF THEM IS THE EMITTER'S.** The emission is not missing a subject. The harness grade
was green across all 2,641 pairs at the first measurement, and `accepted-set-moved` 0 over
2,256 gradable nodes, so what moved is a WORD and not a type. A repair that changed the
emission to satisfy one of these imports would be the wrong direction.

## What this does not cover

The 2026-11-24 count of fifteen other SDK failures is itself stale and is not re-measured here.
Known then: two are the public-API accountability clause, which waits on a ruling about whether
a declaration must name a word the snapshot records; three are the v3-to-v4 codemod's symbol
map, generated from the adapter join. No full `tests/` run was taken in this pass — a fresh
`make emit-suite` was running in another lane — so every figure above is a targeted node id.
