# Six SDK failures are one cause: a test importing a pre-leaf-scoped name

**MEASURED on 2026-11-24 at trunk `04ba83381`.** Of the 21 failures `pytest tests/` reports,
**six are a single cause** — a test imports a class under the spelling it had before the
leaf-scoped naming landed, and the module raises `ImportError` because §4 derives a shorter
word for that node now. None of the six is an emission defect: in every case the subject IS
emitted, so each one is CLAUDE.md's **MAP IT** and never a question about restoring the old
spelling.

This is the same finding as `V1PatternFormatIdGlob` → `FormatIdGlob`, which was repaired at
`04ba83381`. That one surfaced as a missing public word; these surface as a failing import.

## The six, with the live counterpart

| the test imports | from | the subject today | answer |
|---|---|---|---|
| `PricingOptionCpa` | `_schemas.core.pricing_option` | `Cpa`, and `CPAPricingOption` beside it | MAP IT |
| `PreviewRenderBoth` | `_schemas.creative.preview_render` | `Both` (with `BothDimensions`, `BothEmbedding`) | MAP IT |
| `AccountSetup` | `adcp.types` (flat) | `AccountSetupRequiredDetails` | MAP IT |
| `PackagesItem` | `_schemas.media_buy.create_media_buy_request` | `ExplicitPackagesWithFixedAllocation` **and** `ExplicitPackagesWithSellerOptimizedAllocation` | **MAP IT ONE TO MANY** — the row must name both and say which is which |
| `SlotsItem` | `_schemas.formats.canonical._base` | the `slots` field is carried by `CanonicalFormatBase` in that same module, and by `Logo`, `LogoUsageRule` and the agent-placement canonical formats | MAP IT, after a per-node reading picks the one the test means |
| `AssetsItemIndividual` | `adcp.types.core` | `_schemas.core.format.Individual`, with `BaseIndividualAsset` and the `Individual*Asset` family beside it | MAP IT, after the same reading |

Four of the six have one obvious target. `PackagesItem` is one-to-many by construction. Two
need a per-node reading rather than a name match, and **that is the whole of why this is not
a sweep**: picking a counterpart by spelling similarity is the mistake this repository has
paid for repeatedly, so each row is owed the node its old name was derived from and the field
set both classes carry.

## Why it is worth naming as one cause

Six separate `ImportError`s in six files read as six unrelated defects, and each one invites
a guess at a similar-looking name. Named as one cause they are a single mechanical pass with
one rule — **find the node the old word was derived from, then name what §4 derives for that
node now** — and a single gate: the import resolves and the field sets agree.

**AND NONE OF THEM IS THE EMITTER'S.** The emission is not missing a subject. The harness
grade is green across all 2,641 pairs, and `accepted-set-moved` is 0 over 2,256 gradable
nodes, so what moved is a WORD and not a type. A repair that changed the emission to satisfy
one of these imports would be the wrong direction.

## What this does not cover

The other fifteen SDK failures are not this cause. Known: two are the public-API
accountability clause, which waits on a ruling about whether a declaration must name a word
the snapshot records; three are the v3-to-v4 codemod's symbol map, generated from the adapter
join; the rest are untriaged.
