# `test_lazy_types`' ten pairs are two causes, and four of them are one word meaning two things

**MEASURED on 2026-11-24 at trunk `a9dcd0310`.**
`tests/test_lazy_types.py::test_partial_module_names_all_resolve_via_adcp_types` asserts that
for every partial module, each word of its `__all__` is **the same object** as the flat
`adcp.types.<word>`. It fails on **ten pairs across three modules**, and they split two ways.

## Cause 1: the word raises flat (six pairs)

| module | word |
|---|---|
| `media_buy` | `AccountSetup`, `Completed`, `Custom` |
| `creative` | `Completed`, `Url` |
| `protocol` | `ControlMediaBuy` |

The partial module advertises a word `adcp.types` does not bind. `AccountSetup` is one of the
four pre-leaf-scoped imports already recorded in
[`the-pre-leaf-scoped-imports.md`](the-pre-leaf-scoped-imports.md): the subject is emitted as
`error_details.account_setup_required.AccountSetupRequiredDetails`, which is the only class in
the tree whose name contains `AccountSetup`, and the flat namespace carries that longer word
and not the short one. So these six are MAP IT — a word, not a type.

## Cause 2: one word, two objects (four pairs) — and this is the one worth reading

| word | the DOMAIN module binds | the FLAT namespace binds |
|---|---|---|
| `media_buy.Metric` | `media_buy.outcome_target.Metric` | `protocol.get_adcp_capabilities_response.MetricsItem` |
| `media_buy.Results` | `media_buy.decline_proposals_response.Results` | `media_buy.get_media_buy_delivery_response.GetMediaBuyDeliveryResponse` |
| `creative.FormatKind` | `creative.sync_creatives_request.FormatKind` | `core.canonical_format_option.FormatKind` |
| `media_buy.BuyProductsResponse` | an `Annotated` alias | `media_buy.media_buy_commitment_response.MediaBuyCommitmentResponse` |

**These are not failures to bind. They are two different subjects reached by one word**, and
the flat namespace can only bind one of them. `Metric` is stated by
`media_buy/outcome-target.json` and by `protocol/get-adcp-capabilities-response.json`;
`FormatKind` by `creative/sync-creatives-request.json` and by
`core/canonical-format-option.json`. Both are real, both are emitted, and the domain path is
how a consumer reaches the one the flat word does not get — which is exactly what
`CLAUDE.md`'s import architecture says a domain path is for: *"A domain path is a supported
import — reach for it when the flat `adcp.types` namespace cannot bind the name you need,
because several schemas declare it."*

**So the test's assumption is wrong for a colliding word.** "Every word of a partial module's
`__all__` is the same object as the flat word" cannot hold where two documents state the word,
and holding it would require the flat namespace to bind both — which is the duplication the
rebuild removed.

## What each cause is owed

* the six: bind the word, or correct the partial module's `__all__` to the word §4 derives.
  `AccountSetup` -> `AccountSetupRequiredDetails` is the worked case and the other five want
  the same per-node reading.
* the four: **the clause needs a third outcome.** Same object is right; a different object is
  right where the word collides and the domain path is the documented way to reach it; and a
  word that RAISES flat is the only real defect. A collision has to be asserted as a
  collision — both documents named — rather than counted as a mismatch.

The second half is a change to what the test asserts, which is a judgement about the
contract and not a repair, so it is recorded here rather than taken.
