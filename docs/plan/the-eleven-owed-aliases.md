# Eleven names the deleted `compat.py` served, and where they fell through

**MEASURED on 2026-11-24 at trunk `851081255`.** The owner, same day, on the two dead-layer
clusters in the emit suite: *"I hope you are not reintroducing those. These are the names
that we have to alias, pointing to the new classes."*  Correct, and the measurement names
them. Nothing here recreates `compat.py` or `_restored.py`; both stay deleted.

## The eleven, with their targets

`src/adcp/types/compat.py` was generated from `survey/alias-surface-9.6.1.tsv` and deleted
at `ea2a58cf1`. Of that table's **1,067** rows carrying a live target
(`RELOCATED`/`RENAMED`/`PRESENT`), **1,056 resolve today** through `aliases.py`,
`_adapter.py` and `legacy_names.py`. These eleven do not:

| old word | the class it means today | target resolves |
|---|---|---|
| `BrandRef` | `adcp.types.core.BrandReference` | yes |
| `C2paWatermarkAction` | `adcp.types.enums.C2PAWatermarkAction` | yes |
| `Ext` | `adcp.types.core.ExtensionObject` | yes |
| `LocaleTag` | `adcp.types.core.LanguageTag` | yes |
| `MacroDialect` | `adcp.types.enums.MacroDialectFamily` | yes |
| `MacroResolutionCapability` | `adcp.types.core.MacroProcessingCapability` | yes |
| `MacroResolver` | `adcp.types.enums.MacroProcessingActor` | yes |
| `PlatformExtensionRef` | `adcp.types.core.PlatformExtensionReference` | yes |
| `ProviderIdentityMatchResponse` | `adcp.types.trusted_match.IdentityMatchResponseProviderRouter` | yes |
| `StaleResponse` | `adcp.types.error_details.StaleResponseDetails` | yes |
| `Token` | `adcp.types.constraints.Token` | yes |

**All eleven targets resolve**, so every one is a MAP IT with a known destination. No
emitter gap and no decision: eleven rows nobody wrote.

## Why they fell through, and it is not one gap but two

**THERE ARE TWO TABLES AND ONLY ONE KEPT ITS WRITER.**

| table | writer | output | state |
|---|---|---|---|
| `survey/adapter-surface-9.6.1.tsv` | `survey/adapter_surface.py` | `aliases.py`, `_adapter.py`, `legacy_names.py` | live |
| `survey/alias-surface-9.6.1.tsv` | `survey/alias_surface.py` | `compat.py` | **output deleted, never repointed** |

So the second table's rows are served only where the first table happens to cover the same
word. These eleven are where it does not — and the adapter table shows two different reasons:

* **four have NO adapter row at all** — `MacroResolutionCapability`,
  `ProviderIdentityMatchResponse`, `StaleResponse`, `Token`. The join never saw the word.
* **seven have adapter rows at a DOMAIN namespace and none at `adcp.types`** — every row
  sits under `adcp.types.domains.brand_discovery`, `...domains.core` or
  `...domains.core.assets.asset_union`. Three are `BOUND` there (`BrandRef`,
  `C2paWatermarkAction`, `MacroDialect`, `MacroResolver`, `PlatformExtensionRef`) and two
  carry `DOCUMENT-WE-DO-NOT-COMPILE` or `DOCUMENT-NO-WORD-NO-IDENTITY` (`Ext`, `LocaleTag`).

`brand_discovery` is one of the modules the projection decision CLOSES — it has no portable
document — which is why a word whose only adapter row sits there reaches nothing flat.

## What the repair is NOT

**Not a new module.** Repointing `survey/alias_surface.py` at a freshly-named file would
re-create the layer under another spelling, which is the thing the owner's note rules out.
The eleven belong in a layer that already exists: `legacy_names.py` is the generated file
whose stated job is *"one alias per name of theirs"*, and none of the eleven is in it today.

**And not a guess at the mechanism.** Whether these eleven should be bound flat turns on
whether a word whose only adapter row sits at a closed domain namespace is owed a flat
binding at all — which is the same question the `brand_discovery` rows raise and is not
answered here. Four of the eleven have no row anywhere, so for those the join is the gap.
