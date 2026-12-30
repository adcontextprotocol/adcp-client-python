# AdCP 3.3.0-beta.0: SDK-relevant changes

Inventory of every AdCP 3.3.0-beta.0 change that touches this SDK, for the
SDK 10 workstreams. Sources: the signed `3.3.0-beta.0` bundle (source commit
`a2d7eac350f0325331ae544bc071301afe01d2f2`, pinned in
`schemas/releases/3.3.0-beta.0.json`), its `CHANGELOG.md` section, the
regeneration delta of `src/adcp/types/domains/` against 3.2.4
(`SCHEMA_DELTAS.md` at the adoption commit), the protocol's
[what's new in 3.3](https://docs.adcontextprotocol.org/docs/reference/whats-new-in-3-3)
and the [3.2 to 3.3 migration guide](https://docs.adcontextprotocol.org/docs/reference/migration/3-2-to-3-3).

3.3 is a minor release: it adds optional fields, enum values and capability
declarations. The only removal is the experimental
`build_creative.evaluator.evaluator_id` source form. Beta.0 publishes the
protocol artifacts before SDK support; beta.1 is the SDK-backed cut.

The "SDK status" column records what the foundation workstream (1) did when
it adopted the bundle, and what is left to the codegen/wire-fidelity (2) and
3.3 feature-parity (3) workstreams.

## 1. Version negotiation and wire pin

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `src/adcp/ADCP_VERSION` is `3.3.7` (section 20; was the `3.3.0` GA release, and before that `3.3.0-beta.0`, then `3.3.0-beta.1` through `3.3.0-beta.6`, `3.3.0-rc.0` and `3.3.0-rc.3`; see sections 11 to 19); bundle key `3.3` (a stable release collapses to `MAJOR.MINOR`, `resolve_bundle_key`). The 3.2 cache stays synced from the signed 3.2.4 release as a preview bundle (`PREVIEW_VERSIONS`), beside 3.1.27. | done (1) |
| Advertised versions | `COMPATIBLE_ADCP_VERSIONS = ("3.0", "3.1", "3.2", "3.3")`; `get_supported_adcp_versions()` advertised the exact prerelease while the pin was one, never a stable `3.3`, so buyers opted into the prerelease they validated against (DR-0024). With the GA pin it advertises `3.3`. Full set: `3.0, 3.1, 3.2, 3.3, 3.2-rc.7`. | done (1) |
| Negotiation | `negotiate_version` matches prereleases exactly. The client's outgoing conversion treats the SDK's served prerelease as its line (`is_convertible_version`), so a 3.3-beta.0 buyer still negotiates down to a 3.1 or 3.2 seller. | done (1) |
| Translation | `convert_payload` steps 3.3-beta.0 ↔ 3.2 ↔ 3.1 ↔ 3.0 through the bundled schemas; the 3.3 step uses the `3.3.0-beta.0` bundle. Downgrades go through `_require_target_valid`, so a converted payload the older schema refuses fails as `ADCPVersionConversionError` (#1621 / #1630). | done (1); per-field rules below are (3) |
| Restricted servers | A server that lists `supported_versions` without `adcp_version` now pins to the newest listed release (`version_policy.default_adcp_version`), instead of refusing because the SDK default (3.3-beta.0) is outside the list. | done (1) |
| Handler gate | `PlatformHandler.get_adcp_capabilities` used `startswith("3.2")` for the proposal-manager projection; it is now "3.2 or later". Audit of every other `"3.2"` literal: `dispatch.py` legacy-format gate, `accounts.py` key continuity, `server/principal.py` relationship gate and the `signing/*` profile map (`signing_profile_for_adcp_version` maps 3.3 to the 3.2 RFC 9421 profile) already include 3.3; the remaining `"3.2"` literals in `signing/*` and `governance.py` name the 3.2 signing / JWS profile, not a release floor. Fixed: the capabilities signing gate (`_is_adcp_32_or_newer`) now parses bundle precision (`3.3.0-beta.1` read as pre-3.2); `PrincipalService` accepts `3.3` async payload shapes by default (`("3.2", "3.3")`); account key continuity reduces from the SDK's own release rather than `3.2`. Open: `media_buy_actions._supports_change_term_id` treats `3.3-beta.N` (N < 9) as pre-3.2-beta.9. | done (3), #1668; `media_buy_actions` follow-up |
| `adcp_version` on `list_products` responses | `ListProductsResponse1/2` gained `adcp_version`. | generated |
| `search_brands` | `SearchBrandsRequest` gained `adcp_major_version`. | generated |

## 2. New tasks

| Task | Schemas | Notes | SDK status |
| --- | --- | --- | --- |
| `list_collections` | `media-buy/list-collections-request.json`, `-response.json` | Experimental collection cards (`media_buy.collection_catalog`, which requires `media_buy.collection_cards`): selectors, filters (`kinds`, `genres_include`, `talent`, ...), `if_collections_version`, `cache_scope`, `outcome` `listed` / `unchanged`. `account` optional; never provisions; a seller MUST refuse a caller below 3.3 with `UNSUPPORTED_FEATURE`. | done (#1645): client, multi-agent client, CLI, MCP/A2A adapters and tool list; `CollectionCatalogPlatform` hook on `PlatformHandler`, advertised and boot-validated from `experimental_features`; the dispatcher refuses a caller whose release lacks the task with `UNSUPPORTED_FEATURE` |
| `list_proposals` | `media-buy/list-proposals-request.json`, `-response.json` | Experimental `media_buy.open_opportunities`: snapshots beside `disposition`, `origin`, `later_reason` / `offer_reason`, plus `opportunities[]`; filters `opportunity_ids`, `media_buy_ids`, `proposal_ids`, `dispositions`. Added to `LifecycleTool` and to `account-change.json` `Task`. | done (#1645): client surface as above; `OpenOpportunitiesPlatform` hook, advertised and boot-validated from `lifecycle_tools` or `open_opportunities.list_proposals`. Serving it from a `ProposalStore` is deferred: the store keeps legacy `get_products` proposals, not canonical snapshots with dispositions, and has no account listing |
| `get_property_list` over MCP | existing schema | Property list references resolve through AdCP tasks at `agent_url`, `auth_token` as Bearer, every page fetched and validated before a cached snapshot is replaced. | done: `property_lists` resolves over MCP with the list-scoped Bearer token and fetches every page before replacing a snapshot (verified by 3) |
| `proposal.created` webhook | `core/proposal-created-webhook.json`; `NotificationType` / `EventType` `proposal_created` | Seller-initiated proposals under `open_opportunities`. | done (#1645): `WebhookSender.prepare_proposal_created` / `send_proposal_created` (schema-validated, `notification_id` bound to `proposal_id`); agent-level registrations treat it, `proposal.offered`, `collection_card.*`, `collection_catalog.bulk_change` and `creative.staged_update_changed` as account-anchored |
| `refine_proposals` submitted response | `core/async_response_refs/media_buy/refine_proposals_async_response_submitted.json` | New async `submitted` envelope for refinement with `expected_confirmation_at`. | done (#1640): parsed into `RefineProposalsResponse`; buyer and seller handling as in the `expected_confirmation_at` row |

## 3. Changed tasks and request/response fields

### Media buy lifecycle

| Field | Where | Rule | SDK status |
| --- | --- | --- | --- |
| `expected_confirmation_at` | `submitted` envelopes of `create_media_buy`, `buy_products`, `accept_proposal`, `refine_proposals`; `MediaBuy` on `get_media_buys` | Estimate. Send on `accept_proposal`, `buy_products`, `refine_proposals` only to 3.3 peers (safe on `create_media_buy`). | done (#1640): `TaskResult.expected_confirmation_at`, `adcp.next_status_check_delay` (floor `poll_interval`, ceiling `max_interval`), `wait_for_refinement_verified(max_poll_interval=...)`, `CompatibilityPurchaseOperation.next_refresh_delay`; sellers use `submitted_response(..., expected_confirmation_at=...)` or `ctx.handoff_to_task` / `handoff_to_workflow(..., expected_confirmation_at=...)`. Conversion drops it below 3.3 on the three compact tasks (recorded loss) and keeps it on `create_media_buy` / `get_media_buys` |
| `predecessor_media_buy_id`, `lineage_reason` | `CreateMediaBuyRequest`, `BuyProductsRequest`, `AcceptProposalRequest`, `MediaBuy`, `GetMediaBuysRequest` filter; enum `media-buy-lineage-reason` | Experimental lineage. | generated |
| ~~`commercial_terms.definition_pins[]`~~ (withdrawn in 3.3.0-beta.2, section 12) | `media-buy/commercial-terms.json` via `core/definition-pin.json`; enum `definition-pin-ref-kind` | Required for callers negotiating 3.3. Drift returns `unable` with `definition_changed` and `drifted_pins[]` (`refine_proposals` `Results*`), or `REFERENCE_DEFINITION_CHANGED` before `accept_proposal` mutates. Never sent to callers below 3.3. | generated; pin minting, drift detection, downgrade stripping: not built, #1641 closed as withdrawn (moved to 4.0, adcontextprotocol/adcp#8537) |
| `criteria.outcome_target.goal` `kind: "vendor_metric"` | `media-buy/outcome-target.json` `Goal2`; `vendor_metric_values[]`; capability `VendorMetricOptimization.supported_metrics` | Buyer sends only to 3.3 peers. | generated; gate: (3) |
| `criteria.product_ids_exclusive`, `terms_only` finalize, `committed` proposals | `product-discovery-criteria.json`; capability `media_buy.supports_exclusive_product_ids` | Experimental. | generated |
| `hold_policy`, `extend_hold`, `holds`, `hold_rank`, `hold_placed_at`, `proposal_initiator` | `core/hold-policy.json`; `Product`, `CanonicalProduct`, `Proposal` (`refine_proposals`), `ProposalRefinement.Action.extend_hold`; capabilities `proposal_refinement.hold_extension`, `hold_semantics` | Experimental holds. `hold_extension` has a schema default `false`, so the generated capability model emits it. | generated |
| `include_collections` / `collections[]` | `get_products`, `list_products`, `request_proposals`, `refine_proposals` requests and responses; `GetBrandIdentityResponse.collections`; `Collection` gains `images`, `sample_content`, `url`, `publisher_domain`; `CollectionDistribution.followers` | Experimental collection cards. `include_collections` defaults to `false` and is materialized on dump; the 3.3 → 3.2 downgrade drops it with a recorded loss. | generated |
| `later_proposals` | `request_proposals` responses, `OpportunityContext`, `core/later-proposals-state.json`, enum `later-proposal-reason` | Experimental `open_opportunities`. | generated |
| `mutation_outcome` | `core/error.json` (`not_applied`, `unknown`, `applied`) | Every error can state whether the mutation applied. | generated; `AdcpError(mutation_outcome=...)` projected on MCP, A2A and `errors[]`; the framework sets `not_applied` on pre-dispatch rejections of mutating tools and on `IDEMPOTENCY_CONFLICT`; buyer `TaskResult.mutation_outcome` / `AdcpErrorInfo.mutation_outcome`: done (3), #1642 |
| `operator_fee` | enum `adjustment-kind` | New price adjustment kind; send only to 3.3 peers. | generated; the 3.2 downgrade omits a price breakdown carrying it: done (3), #1667 |
| `change_cutoff` | `core/installment-deadlines.json` | Installment change cutoff. | generated |
| `budget.periods[]`, `budget_period_id` | `governance/sync-plans-request.json` `Period`; `check_governance` request/response; capability `governance.supports_budget_periods`; `x-entity-types` `governance_budget_period` | Experimental budget periods; buyer sends `periods[]` only to 3.3 peers. | generated; governance conversion: (3) |
| `history[].origin` | `get_media_buys` `HistoryItem.origin` (`seller_operator`, `seller_system`, `connected_platform`, `unknown`) | Seller `revision` advances on every committed change (DR-0031); buyers pass the latest revision and expect `CONFLICT`. | generated; `adcp.decisioning.record_media_buy_change` builds the next revision and an `origin`-carrying history entry for the seller's own store: done (3), #1644 |
| `creative_assignments_as_of`, `approval_status_as_of` | `get_media_buys` `Package`, `CreativeApproval`; `list_creatives` `AssignedPackage` | Timestamps. | generated |
| `landing_page_url`, `trackers` on assignments | `core/creative-assignment.json`, `core/assignment-tracker.json`; `sync_creatives` `Assignment` / `AssignmentOperations1`; `list_creatives` `AssignedPackage`; `get_media_buys` `CreativeApproval`; capabilities `creative.supports_assignment_landing_page`, `creative.supports_assignment_trackers` | Per-assignment overrides. | generated |
| `sync_creatives` `merges[]`, `AssignmentOperations4` | `sync_creatives` response `Merge`; error `CREATIVE_MERGE_REJECTED` with `error-details/creative-merge-rejected.json`; enum `creative-merge-rejection-reason`; capability `creative.supports_assignment_merge` | Creative merge. | generated; `CreativeMergeRejectedError` mints schema-valid details (field defaults to the first rejected `assignment_operations` entry) and `creative_merge_rejected_details` narrows them: done (3), #1668 |
| `list_creatives` `platform_id`, `provenance`, `seller_revision`, `status_as_of`; request filter `provenance` | `creative/list-creatives-response.json`; `x-entity-types` `creative_seller_revision`; capability `creative.stable_creative_ids` | `platform_id` is native in 3.3 (adcp#8175). There was no forward-compat patch for it in this SDK; nothing to retire. | generated; `seller_revision` passes through `list_creatives` unharmed and is dropped (loss recorded) when served to a buyer below 3.3; `adcp.account_change_feed.mirror_creative_revision` copies it into a creative change record's `resource_revision` in the same JSON type: done (3), #1647; `stable_creative_ids` seller support and `delete_missing` exclusion: (3), #1638 |
| `validate_input` `Warning.field` | `creative/validate-input-result.json` | `field` is now declared as a string (#8212). | generated |
| `build_creative` `errors` | `BuildCreativeResponse1/3` | Errors array on build responses. | generated |
| `pixel_tracker` events | enum `pixel-tracking-event`: `start`, `first_quartile`, `midpoint`, `third_quartile`, `complete` | Send only to 3.3 peers. Interim form for 3.2 peers: `event: "custom"` with `custom_event_name`; the 3.3 → 3.2 downgrade may rewrite to that form. Downgrade to 3.0 `tracker_pixel` drops them with `PIXEL_TRACKER_LOSSY_DOWNGRADE`, never as `impression_tracker`. | generated; 3.0 downgrade drop (including the `custom` interim form): done (3), #1655; 3.3 → 3.2 rewrite to `custom` in `convert_payload`, buyer requests and seller responses (loss `playback_event_as_custom`): done (3), #1643 |
| `daypart_targets[].start_time` / `end_time`, `time_granularity` | `core/daypart-target.json`; `targeting-overlay-requirements.json` `DaypartRequirement1`; `targeting-overlay-support.json` `DaypartSupport1`; enum `daypart-time-granularity`; capability `media_buy.daypart_granularity` | Minute-level dayparts; `start_hour` / `end_hour` become optional, one complete pair per entry. Send only to 3.3 peers. | generated; 3.2 downgrade refuses clock times, never rounds: done (3), #1667; overlay validation of "one complete pair": (3) |
| `collection_lists`, `collection_lists_exclude` | `TargetingOverlay`, `TargetingOverlayInput`, `TargetingOverlayRequirements`, `TargetingOverlaySupport` (`CollectionListsSupport`) | Experimental. | generated; `_forward_compat._patch_targeting_overlay` still bridges rc.3 inputs: review (2) |
| `dooh_placement_attributes.location`, `dooh_inventory_summary.venue_counts[]` | `core/placement.json`, `placement-definition.json`, `canonical-placement.json` (`*DoohAddress`, `*DoohLocation`); `core/dooh-inventory-summary.json` on `Product` / `CanonicalProduct` | Structured DOOH; strict (`lon`, not `lng`). Seller sends `dooh_inventory_summary` only to 3.3 peers. | generated; the 3.2 downgrade drops it from `Product` (`field_unavailable`): done (3), #1667; canonical product projection: (3) |
| `Talent.brand_ref`, `Brand.prohibited_terms` (`ProhibitedTerm`), `AssetContentType.video_brief`, `core/assets/video-brief-asset.json` | brand discovery, asset unions | New brand and asset shapes; `video_brief` joins the open asset union vocabulary (`scripts/post_generate_fixes.py` `_OPEN_ASSET_UNIONS`). | generated; verify `asset_type` vocabulary derivation picked up `video_brief`: (2) |
| `DisplayTagAsset`, `HtmlAsset`, `ZipAsset` `width`, `height`, `sizes[]` (`Size`) | `core/assets/*` | Dimensions on tag/HTML/zip assets. | generated |
| `FormatKind` `coordinated_placements`, `seller_rendered_stateful_display`; `formats/canonical/coordinated_placements.json` `Container1`, `Loudness`, `Standard` | canonical formats | New canonical format kinds; `is_canonical_format_kind` vocabulary. | generated; canonical format registry: (3) |
| `rights_constraint.channels`, `excluded_channels`; error `RIGHTS_CHANNEL_VIOLATION` | `core/rights-constraint.json`, `enums/error-code.json` | Channel-scoped rights. | generated |
| `x-entity-types` | `+creative_seller_revision`, `+governance_budget_period`, `-evaluator` | Entity vocabulary. | generated |

### Reporting and delivery

| Field | Where | Rule | SDK status |
| --- | --- | --- | --- |
| `impressions` optional | every delivery-metrics row (`DeliveryMetrics` siblings: `by_*`, `CatalogItem`, `Collection*`, `Creative`, `Geo`, `Installment*`, `Keyword`, `Placement*`, `Property`), `get_media_buy_delivery` `By*Item` | Absence means not measured, never zero. `aggregated_totals` still requires it. Receivers must not treat absence as zero. | generated; 3.2 downgrade omits unmeasured rows (`row_omitted_impressions_not_measured`): done (3), #1667; `adcp.reporting` readers and the storage package's row codecs: (3), #1669 |
| `by_spot[]` `spot_status`, `scheduled_at`, `replaces_spot_id`, `break_position` | `get_media_buy_delivery` `BySpotItem`; enum `spot-status`; `SpotReportingCapability.available_statuses`, `supports_break_position` | Experimental spot lifecycle; `aired_at` required only on `aired` / `makegood` rows and rows without `spot_status`. Send `scheduled` / `preempted` rows only to 3.3 peers. | generated; downgrade omits unaired rows (`row_omitted_not_aired`): done (3), #1667 |
| `print_metrics` | `core/delivery-metrics.json` `PrintMetrics`, `CirculationBasis` (`audited`, `seller_modeled`), tearsheet `evidence`; `AvailableMetric.print_metrics`, `.publication` | On `by_installment` rows. | generated |
| `installment_status`, `publication` | `InstallmentDeliveryMetrics`; `core/installment-publication.json`; `ReportingCapabilities.available_installment_statuses` | Experimental. | generated |
| `projection` | `by_package[]` `DeliveryProjection`; enums `delivery-projection-basis`, `delivery-projection-end-state` | Experimental. | generated |
| `by_property`, `by_installment_property` | `MediaBuyFeatures.supports_property_breakdown`, `supports_installment_property_breakdown` | Property-grain rollups. | generated; storage package rollups: (3), #1669 |
| Reliable Reporting `source.custody` | `core/reporting-report-definition.json` `Source.custody`; enum `reporting-custody` (`system_of_record`, `upstream_derived`) | | generated; `adcp.reporting` ledger: (3), #1669 |
| `reporting_webhook.operation_id` | `core/reporting-webhook.json` (`minLength` 1, `maxLength` 255, `^[A-Za-z0-9_.:-]{1,255}$`) | Native in 3.3 (adcp#7895); echoed verbatim; nothing is sent to a registration without it. The 3.2 forward-compat runtime patch in `_forward_compat.py` is retired. | done (1) |
| `reporting_webhook.authentication`, `artifact_webhook.authentication` optional | `core/reporting-webhook.json` `required` is `url`, `reporting_frequency`; `create_media_buy` `ArtifactWebhook` | Required only on requests served below 3.3; buyers pinned to 3.2 keep sending them. The 3.3 → 3.2 downgrade of a request without `authentication` must fail structured (#1621). | generated; downgrade fails structured: done (3), #1667; seller signing when absent: `webhook_signing_profile_for` (also refuses a missing `authentication` below 3.3), and `WebhookSender` refuses before any I/O to send such a registration unsigned or under another profile: done (3), #1644; Web Bot Auth webhook signing (`WebhookSender.from_wba`, `with_web_bot_auth`): done (3), #1859 |
| `signing_profile` | `ReportingWebhook`, `PushNotificationConfig`, `NotificationConfig`, `AgentNotificationConfig`, `ArtifactWebhook`; enum `webhook-signing-profile` | Per-registration webhook signing profile (Web Bot Auth or RFC 9421). | generated; webhook sender profile selection: done (3), #1859 — `WebhookSender` signs under the registration's profile; `PgTaskWebhookOutbox`, `PgNotificationOutbox` and the reporting notification worker (`ReportingNotificationSubscription.signing_profile`, `ReportingWebBotAuthKey`) carry it to every attempt. `NotificationConfig` / `AgentNotificationConfig` registrations: the caller sets `required_signing_profile` on the prepared notification |
| Multi-qualifier metrics omit flat totals | `totals` on buys, windows and webhook per-buy | Receivers ignore `aggregated_totals` in delivery webhooks. | `WebhookReceiver` drops `aggregated_totals` from a `media_buy_delivery` result before parsing; the sender already dropped it: done (3), #1644. The SDK builds no buy or window `totals` (adopters' `get_media_buy_delivery` does), so there is no flat carrier to omit; `adcp.reporting` readers: #1669 |
| `sync_audiences` `audience_size`, `targetable_size`, `match_rate_basis`, `platform_id` | `core/audience-size.json`; enums `audience-size-precision`, `audience-match-rate-basis` | Ranges; `matched_count` / `effective_match_rate` may be absent on `ready` audiences. `platform_id` dual-emitted with deprecated `seller_id`. | generated; dual emission and `adcp.platform_id_of`: done (3), #1639 |
| `sync_event_sources` `platform_id`, `archived` | request/response `EventSource`; capability `media_buy.event_source_archive` | `platform_id` dual-emitted with deprecated `seller_id`. | generated; dual emission and `adcp.platform_id_of`: done (3), #1639 |
| Response size default 4 MiB | client receipt bound (was 1 MiB); SSE per event and cumulative; discovery surfaces small (`tools/list` < 128 KiB, `get_adcp_capabilities` < 64 KiB) | `ADCPClient` default `max_response_bytes` (#1504 capped responses). | done: the 4 MiB default shipped in SDK 9; JSON depth and member bounds after the byte cap, #1656 |
| Inbound body bound | webhook and A2A push receivers reject over-limit bodies with HTTP 413 before signature verification; senders do not retry 413 | | `WebhookReceiver` and `read_inbound_body` / `check_inbound_body`: done (3), #1656; server request-signature middleware: (3), #1636 |

### Signals

| Field | Where | SDK status |
| --- | --- | --- |
| `signal_status`, `source_audience_id`, `age_determination_bases` | `get_signals` request `Field1` and response `Signal`; `SignalDefinition`, `SignalDefinitionEnrichment`, `SignalListing`; enum `signal-status`; capability `signals.features.signal_lifecycle` | generated; interim `ext.adcp.age_determination_bases` for 3.2 peers (top-level wins): done (3), #1667 |
| `signals.data_provider_domains_complete`, `media_buy.portfolio.publisher_domains_complete` | capabilities; byte budgets 8,192 per field / 16,384 combined, 100 entries, 253 chars each; absence is never a denial | `adcp.decisioning.bound_counterparty_domains` cuts a list to the bounds and reports `complete`; `get_adcp_capabilities` projection truncates an oversized declared list and sets `*_complete: false`. The SDK has no buyer-side reader that treats either list as an allowlist: done (3), #1668 |

### Accounts and identity

| Field | Where | Rule | SDK status |
| --- | --- | --- | --- |
| `account.stable_account_id`, `account_id` from `sync_accounts` | capabilities `Account.stable_account_id` | Every seller returns, accepts and never changes `account_id`; natural-key references after provisioning and the flag itself are deprecated. | seller `NaturalKeyAccounts` requires `loader_by_id`, capabilities declare `stable_account_id: true` to 3.3 callers; buyer sends the registry's `account_id` at 3.3+ (`account_reference_mode`): done (3), #1653, #1478 |
| Discovery never provisions | `get_products`, `list_products`, `get_signals`, `request_proposals`, `refine_proposals`, `decline_proposals` MUST NOT create or activate an account; unresolved `account` → `ACCOUNT_NOT_FOUND`; `list_accounts` treats `account` as a filter | Storyboard `media_buy_seller/unprovisioned_account_reference` (advisory until runner 14.1.0). | done: discovery tasks never provision (`ResolveContext.is_provisioning`, #1288) and a supplied unresolved reference is `ACCOUNT_NOT_FOUND`; confirm with the storyboard: (3) |
| `account-change.json` `idempotency_key`; `changed_paths` required for `adcp` / `seller_operator` origins | `AccountChange.idempotency_key` | Echoed to the sending principal only. | generated; `list_account_changes` dispatch refuses a page with an `adcp` / `seller_operator` record lacking non-empty `changed_paths` (`VALIDATION_ERROR` at `/changes/N/changed_paths`, any validation mode, handlers on 3.3 or later) and strips `idempotency_key` from every record except an `adcp` record attributed (`attribute_account_change`, off the wire) to the calling principal; `WebhookSender.prepare_account_change_recorded` accepts the record, checks it, and never carries its key; helpers in `adcp.account_change_feed`: done (3), #1647 |
| `account.agent_onboarding`, `get_principal` `relationship`, `identity.trust_json`, `identity-relying-party` | `core/agent-onboarding.json`, `-tier.json`, `-requirement.json`, `core/buyer-onboarding-posture.json`, `core/principal-relationship.json`, `trust/v1/trust.json`, `trust/v1/trust-acknowledgements.json`; enums `agent-onboarding-mode`, `agent-onboarding-requirement-kind` (x-extensible), `principal-relationship-status`; `PrincipalChangedWebhook.Reason` `relationship_changed`, `relationship_expiring`; `get_principal` `Result.errors` | Experimental. The identity preview (`_identity_preview.py`, vendored `_identity_schemas/`, `generate_identity_preview.py`) is retired: `adcp.types.experimental_identity` binds the generated 3.3 types, `AgentOnboardingRequirement.kind` stays open (`enum | str`), and `adcp.signing.trust` validates against the bundle through `get_named_validator`. | done (1) |
| `adcp.implementation.sdks[]` | capabilities `Adcp.implementation` (`Implementation`, `Sdk`, `Component`) | Vendors move data out of `ext.adcp`. | generated; `serve()` self-reports `{"name": "adcp", "version": <installed>, "components": [...]}` on responses served at 3.3+, with components derived from what the server wires agent-wide (`adcp.server.implementation`); a declared block wins, `serve(report_implementation=False)` opts out: done (3), #1646 |
| `security_profiles` | `GetAdcpCapabilitiesResponse.security_profiles` (`adcp-prod-security-3.3`, experimental) | | generated |
| `request_signing.profiles`, `operation_sources`; `webhook_signing.profiles` | capabilities `RequestSigning.profiles` (`adcp/request-signing/v1`, `web-bot-auth`), `operation_sources` (`mcp_tools_call`, `a2a_invocation_skill`) | `required_for` enforced over A2A with `operation_sources` as the advertisement. | A2A hardening enforcement: done (3), #1659 (33 vectors pass); advertising `operation_sources`: (3), #1637 |
| `ext.adcp` reserved | `extensions/adcp.json` `AdcpOwnedExtensions` | Reserved namespace for the working group. | generated |
| `media_buy.features.catalog_ingestion` | `core/catalog-ingestion-capability.json` (`IngestionMode`, `ItemStatusReporting`); requires `catalog_management: true` | An object: fails 3.2 capability schemas (booleans only); the 3.3 → 3.2 downgrade must coarsen or drop it. `media_buy.features` is no longer boolean-only. | generated; downgrade drops it (`field_unavailable`): done (3), #1667 |
| `error-details/unsupported-targeting-dimension.json` | under `UNSUPPORTED_FEATURE`; adapters minting `UNSUPPORTED_TARGETING_DIMENSION` / `DEPRECATED_TARGETING_DIMENSION` should migrate | | generated; `UnsupportedTargetingDimensionError` and `unsupported_targeting_dimension_details`: done (3), #1642 |
| `error-details/agent-permission-denied.json` `Reason` | new nested enum | | generated |
| `brand.json` fetch cap 2 MiB | all fetch paths; `MAX_JWKS_BYTES`, `MAX_CAPABILITIES_BYTES` unchanged | 3.2 verifiers may reject files between 256 KiB and 2 MiB. | done (3), #1654: 2 MiB, depth 32, 10 s total deadline, bounded concurrent fetches; follow-ups on #1635 |
| Property `domain` / `subdomain` lowercase ASCII hostnames | property schemas; invalid values → `INVALID_REQUEST` | | `PlatformHandler.create_property_list` / `update_property_list` reject invalid `domain` / `subdomain` identifiers with `INVALID_REQUEST` (`validate_property_list_identifiers`); `MCPPropertyListFetcher` rejects a snapshot carrying one instead of canonicalizing it; sender normalizer `adcp.property_lists.normalize_property_list_identifiers`: done (3), #1668 |
| One agent-resolution rule | request signing, webhook signing, governance JWS `iss`, response signing, rights attestations; pinned `signing_keys` published in JWKS; RFC 7638 thumbprints; `key_origins`; `agent_url_match: canonical` | | `adcp.signing` audit: (3) |
| RFC 9421 profile deprecation | `adcp/request-signing/v1`, `adcp/webhook-signing/v1` deprecated (removal no earlier than 4.0) in favour of Web Bot Auth | `rfc9421_deprecation_active()` keys on a 3.3 line in `COMPATIBLE_ADCP_VERSIONS`, so SDK 10 warns by default on legacy `SigningConfig` / `RequestSignatureVerification` construction. | done (1) |

## 4. Capabilities (`get_adcp_capabilities`)

Every new declaration is optional; 3.2 behaviour stands when undeclared.

| Path | Added | SDK status |
| --- | --- | --- |
| `adcp.implementation` | `Implementation` (`sdks[]` of `Sdk` / `Component`) | generated; exported as `Implementation`, `Sdk`, `ImplementationComponent` from `adcp.decisioning.capabilities`; projected from `DecisioningCapabilities.adcp.implementation` and `capabilities_response(implementation=...)`; otherwise `serve()` self-reports it: done (3), #1646 |
| `security_profiles` | `SecurityProfile[]` | generated |
| `account` | `agent_onboarding`, `stable_account_id` | generated |
| `creative` | `stable_creative_ids`, `supports_assignment_landing_page`, `supports_assignment_merge`, `supports_assignment_trackers`, `broadcast_loudness` | generated |
| `governance` | `supports_budget_periods` | generated |
| `media_buy` | `event_source_archive`, `open_opportunities` (`OpenOpportunities`, `LaterProposals`), `supports_exclusive_product_ids`, `collection_lists`, `delegated_composition`, `daypart_granularity`, `features.catalog_ingestion`, `features.supports_property_breakdown`, `features.supports_installment_property_breakdown`, `lifecycle_tools` `list_proposals` | generated |
| `media_buy.proposal_refinement` | `hold_extension` (default `false`), `hold_semantics` (`HoldSemantics`) | generated; the default is materialized on dump (#1613 class) |
| `media_buy.portfolio` | `publisher_domains_complete` | generated |
| `signals` | `data_provider_domains_complete`, `features.signal_lifecycle`, `age_determination_bases` | generated |
| `request_signing` | `operation_sources[]`, `profiles[]` | generated |
| `webhook_signing` | `profiles[]` | generated |
| `vendor_metric_optimization` | `supported_metrics[]` | generated |
| `reporting_capabilities` | `available_installment_statuses[]`; `spot_reporting.available_statuses[]`, `supports_break_position` | generated |
| `supported_indicator_types` / `indicator_type` | `flight_extension_opportunity`, `scale_budget_opportunity` | generated |
| `notification event types` | `collection_card_removed`, `collection_card_updated`, `collection_catalog_bulk_change`, `proposal_created`; wholesale feed `EntityType.collection`, `WholesaleFeedEvent10/11/12`, `Payload26/27/28` | generated |
| specialisms | `sales_fixed_rate` (new specialism for fixed-price, non-guaranteed sellers); `sales-broadcast-tv` 1.1.0 | generated; `sales-fixed-rate` has `REQUIRED_METHODS` / recommended methods / advertised tools and rolls up to `media_buy` in `SPECIALISM_TO_PROTOCOLS`. The packaged compliance assets carry no specialism storyboards, so `sales_fixed_rate` runs from the protocol's compliance tree: done (3), #1668 |
| `canonical_creatives` | still not declared by 3.3 | the `_forward_compat` capability patch stays |

## 5. Error codes and error details

| Code / detail | Schema | Where it fires | SDK status |
| --- | --- | --- | --- |
| ~~`REFERENCE_DEFINITION_CHANGED`~~ (withdrawn in 3.3.0-beta.2, section 12) | `error-details/reference-definition-changed.json` | `accept_proposal` when a pinned definition drifted; send only to 3.3 peers | generated; until then the 3.2 downgrade keeps it, since 3.2 `error.code` is open (#1667); minting and 3.2 downgrade mapping: not built, #1641 closed as withdrawn (moved to 4.0, adcontextprotocol/adcp#8537) |
| `CREATIVE_MERGE_REJECTED` | `error-details/creative-merge-rejected.json` (`Rejection`, reason enum) | `sync_creatives` merges | `CreativeMergeRejectedError`, `creative_merge_rejected_details`: done (3), #1668 |
| `RIGHTS_CHANNEL_VIOLATION` | `enums/error-code.json` | rights constraints `channels` / `excluded_channels` | `RightsChannelViolationError` (details `rights_id`, `channel`, `capability_id`; usable as an advisory `errors[]` entry via `to_wire()`), `rights_channel_violation_details`: done (3), #1668 |
| `UNSUPPORTED_FEATURE` + `unsupported-targeting-dimension` | `error-details/unsupported-targeting-dimension.json` (`SupportedDimension`) | replaces adapter-minted `UNSUPPORTED_TARGETING_DIMENSION` / `DEPRECATED_TARGETING_DIMENSION` | generated; `UnsupportedTargetingDimensionError`: done (3), #1642 |
| `mutation_outcome` | `core/error.json` | every error (`not_applied`, `unknown`, `applied`) | generated; done (3), #1642 |
| ~~`definition_changed`~~ (withdrawn in 3.3.0-beta.2, section 12) | `enums/proposal-refinement-reason.json` | `refine_proposals` `unable` with `drifted_pins[]` | generated |
| `REVISION_UNREADABLE` with `reporting_revision_id` | 3.2.4 | already in SDK 9 | done |
| `request_body_malformed` | A2A hardening (strict unsigned-body parsing, Part shape rules, task-continuation binding) becomes MUST | | done (3), #1659 |
| `request_target_uri_malformed` | conformance vector `negative/026-non-ascii-host` re-coded | adopted with 3.2.4 (#1479) | done |
| `TERMS_REJECTED` | must not fire for replayed advertised measurement terms; windows reference `reporting_capabilities.measurement_windows[].window_id` | | `get_products` / `list_products` refuse a product advertising an undeclared window (`INTERNAL_ERROR`, `check_advertised_measurement_terms`); `TermsRejectedError(proposed_terms=, advertised_terms=)` refuses to reject a replay (`is_advertised_terms_replay`): done (3), #1668 |
| `COMPLIANCE_UNSATISFIED` | `build_creative` refinement that narrows inherited `required_disclosures` / `prohibited_claims` | | not applicable: the SDK passes `build_creative` (including `refine_from_build_variant_id`) to the platform and retains no leaf compliance inputs, #1668 |
| `ACCOUNT_NOT_FOUND` | discovery with an unresolved `account` | | done (#1288); storyboard confirmation: (3) |

## 6. Enum changes

| Enum | Change |
| --- | --- |
| `universal-macro` | Now `anyOf[enum, pattern ^GDPR_CONSENT_[1-9][0-9]*$]`; `ADDTL_CONSENT` added. Generated as `UniversalMacro(RootModel[UniversalMacro3 | UniversalMacro4])`: the closed enum is `UniversalMacro3`, the pattern string `UniversalMacro4`. **Breaking for code that used `UniversalMacro.MEDIA_BUY_ID`**; an alias for the enum belongs in `aliases.py` (2). |
| `demographic-system` | `nmo`, `videoamp` |
| video `Container` | `mxf`; `VideoCodec` `avc_intra`, `mpeg2`, `xavc`; `loudness` object (`Loudness`, `Standard`) on hosted video and coordinated placements |
| `pixel-tracking-event` | `start`, `first_quartile`, `midpoint`, `third_quartile`, `complete` |
| `adjustment-kind` | `operator_fee` |
| `available-metric` | `print_metrics`, `publication` |
| `error-code` | `CREATIVE_MERGE_REJECTED`, `REFERENCE_DEFINITION_CHANGED` (withdrawn in 3.3.0-beta.2), `RIGHTS_CHANNEL_VIOLATION` |
| `indicator-type` | `flight_extension_opportunity`, `scale_budget_opportunity` |
| `notification-type` / event types | `collection_card_removed`, `collection_card_updated`, `collection_catalog_bulk_change`, `proposal_created` |
| `proposal-refinement-reason` | `definition_changed` (withdrawn in 3.3.0-beta.2) |
| `specialism` | `sales_fixed_rate` |
| `asset-content-type` | `video_brief` |
| `format-kind` (canonical) | `coordinated_placements`, `seller_rendered_stateful_display` |
| `product-card-reference-asset` `Role` | `sample_content` |
| `principal-changed-webhook` `Reason` | `relationship_changed`, `relationship_expiring` |
| `x-entity-types` | `+creative_seller_revision`, `+governance_budget_period`, `-evaluator` |
| new enums | `agent-onboarding-mode`, `agent-onboarding-requirement-kind`, `audience-match-rate-basis`, `audience-size-precision`, `creative-merge-rejection-reason`, `daypart-time-granularity`, `definition-pin-ref-kind`, `delivery-projection-basis`, `delivery-projection-end-state`, `later-proposal-reason`, `media-buy-lineage-reason`, `principal-relationship-status`, `proposal-disposition`, `reporting-custody`, `signal-status`, `spot-status`, `webhook-signing-profile` |
| x-extensible enums generated closed | `agent-onboarding-requirement-kind`, `advertiser-industry`, `media-buy-action-mode` carry `x-extensible: true` but generate as closed `StrEnum`s. The identity facade widens `kind` by hand; a generator rule for `x-extensible` is (2). |

## 7. Removals and deprecations

| Item | Detail | SDK status |
| --- | --- | --- |
| `evaluator_id` source form removed | `core/evaluator-spec.json`: `EvaluatorSpec3` gone, `EvaluatorSpec2` gains `agent_url` and loses `evaluator_id`; `list_evaluators` withdrawn; the seller's evaluator goes in `creative_policy.accepted_verifiers[]`. No alias. | generated; no SDK helper mints `evaluator_id` (only the 3.1 / 3.2 versioned views keep it): nothing to remove, #1668; migration note in `MIGRATION_v9_to_v10.md` |
| `seller_id` on event source and audience results | deprecated for `platform_id`; sellers emit both with identical values | server fills the missing twin and refuses a mismatch, `seller_id` only below 3.3; buyer `adcp.platform_id_of`: done (3), #1639 |
| Natural-key `AccountRef` after provisioning | deprecated; send `account_id` (no capability check) | buyer swap at 3.3+: done (3), #1478 |
| RFC 9421 signing profiles | deprecated for Web Bot Auth; verifiers keep accepting through 3.x | warning: done (1) |
| Reporting snapshot compaction | experimental notice: superseded snapshot content may be compacted after retention; reads return `REFERENCE_NOT_FOUND` with `field: "reporting_revision_id"`; unowed revisions surface as `REVISION_UNREADABLE` | `adcp.reporting` / storage package: (3), #1669 |

## 8. Behavioural rules with no schema change

- Provisional buys (`confirmed_at: null`) stay `pending_start` until confirmed. The SDK runs no flight-start scheduler; `provisional=True` on the media-buy transition checks and `media_buy_status_at_flight_start` give sellers the rule (#1644).
- Refinement carries compliance forward (`required_disclosures`, `prohibited_claims`); refined leaves get new `creative_id`s and are not auto-approved.
- Audience identifiers keep their wire form: `uids[].value` for `uid2` / `euid` raw, `hashed_email` agrees with the top-level field, `maid` lowercase hyphenated UUID.
- Responses conform to the served release (DR-0024); sellers stop listing releases they cannot serve; buyers parse tolerantly.
- Signing buyers answer `get_adcp_capabilities` at their agent URL.
- A2A invocation messages with more than one DataPart are rejected; the last-DataPart rule applies to responses only.
- Compliance: `version_negotiation` gains an advisory 3.1-pinned response-shape scenario; new scenarios `media_buy_seller/stable_account_id`, `media_buy_seller/definition_pin_drift` (withdrawn in 3.3.0-beta.2), `governance/budget_periods`, property and outcome-target scenarios. Beta.0 issues no 3.3 badge. The packaged compliance assets are `src/adcp/_compliance/3.3.0-beta.0/` (4443 manifest files, 242 provenance files).

## 9. Feature-parity workstream (3) status

Tracking issue: #1648 (label `sdk-10`). Items not covered by the tables above:

| Item | Detail | SDK status |
| --- | --- | --- |
| Pinned PSL snapshot | `security.mdx` R3a requires eTLD+1 under a pinned, dated snapshot. The SDK vendors `signing/_psl/public_suffix_list.dat` (publicsuffix.org `2025-04-07_15-51-09_UTC`, commit `5fc8d12c`, the list `tldextract` 5.4.0 bundles) and exposes `adcp.signing.PSL_SNAPSHOT`. | done, #1652. DR-0037 (3.3.0-beta.5, adcontextprotocol/adcp#8409) names no reference snapshot: each verifier uses a list bundled with it, refreshed through dependency updates, which is what the vendored list is |
| Web Bot Auth library migration | RFC 9421 on `http-message-signatures`, `http-sf`; deprecation warnings; resolver type check; PSL PRIVATE quota grouping | done; #1511 closed |
| Agent identity remainder | `account.agent_onboarding` declaration, `security_profiles` declaration (after the preview types are retired by #1662) | (3), #1500 |
| A2A hardening follow-ups | strip `adcp_task_binding` from client-visible task metadata; unsigned-server parser; `input` member; discovery bypass parser | (3), #1637 |
| brand.json follow-ups | cheap checks before the fetch in `verify_from_agent_url`; JWKS and capabilities fetch concurrency; `RegistryClient.lookup_brand` cap | (3), #1635 |
| Media-buy and webhook rules | provisional buys, revisions from any origin, optional webhook `authentication`, totals | done (3), #1644; Web Bot Auth webhook signing not built |

Batches: **A** (before regeneration: #1562, #1635, #1636, #1637, #1643 downgrade, #1478 seller) is merged; **B** accounts and creatives (#1478, #1638, #1639), **C** media-buy flow and reporting (#1640, #1641, #1642, #1643, #1644, #1667, #1669), **D** capabilities and identity (#1500, #1637 advertisement, #1646, #1647, #1668), and **E** experimental tasks (#1645) follow the regeneration (#1662).

## 10. Codegen notes (workstream 2 input)

- Regeneration against `schemas/cache/3.3.0-beta.0` changes 181 generated files and adds 44 (1135 total). The delta is semantic, not a renumber: the numbered-class churn it contains (`Action23 → Action25`, `Status22 → Status20`, `Result5 → Result4`, `Assets31 → Assets30/52/53`, `SupportedTarget5 → 6`, `Proposal3 → Proposal4`, `Status51 → 50`, `Status46 → 45`, `Action33 → 35`, `Action9 → 10`, `Action11 → 12`) is a consequence of new sibling schemas and cannot be discarded. No hand-written module referenced a removed numbered name; `aliases.py` resolved cleanly.
- `UniversalMacro` is now a `RootModel` union (above). `error_details.py` gained `UniversalMacro3` and `ReasonFromAgentPermissionDenied`.
- Provenance is hoisted to `#/$defs/Provenance` in bundles; envelope composition goes through `core/version-envelope.json`.
- Schema defaults materialized on dump now include `include_collections: false` on discovery requests and `hold_extension: false` on `proposal_refinement` (the `default_emitted` class, #1613). The wire round-trip conformance suite from #1617 runs against the 3.3 bundle.
- `make validate-generated` (`generate_types.py --check`, versioned stubs) is deterministic on the 3.3 tree. The versioned view modules (`adcp.types.v30/v31/v32`, `versioned_bases`) have no `v33` yet; `scripts/generate_versioned_stubs.VERSIONS` would need `"v33": "3.3-beta.0"`.
- `skills/adcp-media-buy/SKILL.md` and the request-signing conformance vectors (`tests/conformance/vectors/request-signing/`, 130 files, manifest pinned) came from the 3.3 bundle.

## 11. 3.3.0-beta.1 delta

Adopted from the signed `3.3.0-beta.1` bundle (pinned in
`schemas/releases/3.3.0-beta.1.json`). Sources: the bundle and the
adcontextprotocol/adcp changesets released in it.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-beta.1` / `3.3-beta.1`. `3.3-beta.0` is no longer advertised or accepted as a pin (as with the 3.2 candidates); its cache and compliance trees stay in the source tree and leave the wheel. | done |
| `request_account` (new task) | Experimental `account.requests`: open or match an account, or with `account_id` change it (`revision`, `resolution: updated`, `request_id`). `core/account-request-record.json`, `core/pending-action.json`, `core/account-candidate.json`, `error-details/account-ambiguous.json`, `account_request.changed` webhook. | types generated; client, multi-agent client, handler stub, MCP/A2A adapters, MCP tool list, CLI and idempotent-task set wired |
| `list_accounts` reads requests | `include_requests`, `request_ids`, `requests_pagination` → `account_requests[]`, `account_requests_pagination`. The unreleased `get_account_requests` task never shipped in a bundle the SDK pinned. `account.requests.read_task` is `list_accounts`. | generated |
| `sync_accounts` | Stays stable; superseded by `request_account` where the seller supports `account.requests`. Subscription-only entries must name an existing account. | generated; no SDK behavior change |
| `report_media_buy_issue`, `get_media_buy_issue` (new tasks) | Seller-side issue reports with acknowledgement and resolution status; product service commitments (`creative_review_sla`, `escalation_sla`, business calendars). Their responses compose neither envelope (pinned in `tests/test_task_message_lattice.py`). | types generated; client, handler, adapters, MCP tool list, CLI wired |
| Reporting subscriptions | Experimental `media_buy.reporting_subscriptions`: `reporting_subscriptions` on `sync_principal` / `get_principal`, `subscription_coverage[]` on `get_reporting_status`, `configuration_tasks[]` and `subscriptions` on `media_buy.reporting_delivery`, `enums/reporting-dimension.json`, `principal.changed` reason `reporting_subscription_changed`. | generated; no SDK-side subscription engine yet |
| `control_media_buy` responses | The response arms are open (`additionalProperties: true`). `tests/test_discovery_payload_size.py` now proves compaction keeps closed objects closed on the reporting `Limitation`. | generated |
| `start_requires_all_creatives_approved` | `control_media_buy` `packages[]` (`media-buy/package-control.json`); capability `media_buy.features.creative_start_policy`; package action `update_creative_start_policy`; `get_media_buys` readback | Initial-start gate: hold first enablement for serving until every current assignment is approved. A seller that does not declare the capability MUST reject `true` with `UNSUPPORTED_FEATURE` before mutation; `false` is the default. AdCP 3.3 withdraws the field from `create_media_buy` / `update_media_buy` packages (adcontextprotocol/adcp#8767), whose open schemas ignore it. | generated; the dispatcher refuses `true` before the handler runs when the handler is on 3.3 or later and its capabilities (the request-scoped `DecisioningCapabilities`, or the handler's own `get_adcp_capabilities` response) do not declare the feature: done (3), #1869. The client refuses `true` before sending (`dispatched=False`, same `UNSUPPORTED_FEATURE` vocabulary) when its cached capabilities for a 3.3 session lack the feature, and sends when it has not discovered the seller: done (3), #1876. Honoring the gate is the seller's |
| Other beta.1 additions | Canonical product installments, invoice lines on account financials, selection-dependent price adjustments (`pricing-options/price-adjustments.json`, `INVALID_REQUEST` details `error-details/price-adjustments-mismatch.json`), signal delivery methods and pricing groups, portable gender targeting, product execution readiness, audience-evidence targets, purchase-rights scope (withdrawn in 3.3.0-beta.2, section 12). | generated |

## 12. 3.3.0-beta.2 delta

Adopted from the signed `3.3.0-beta.2` bundle (pinned in
`schemas/releases/3.3.0-beta.2.json`, source commit
`53e7677df65ab0abd045b47257c93040952f687d`). Sources: the bundle's
`CHANGELOG.md` and the adcontextprotocol/adcp changesets released in it.
The protocol envelope composition (adcontextprotocol/adcp#8547) merged after
beta.2 and is not in this bundle.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-beta.2` / `3.3-beta.2`. `3.3-beta.1` is no longer advertised or accepted as a pin (as with `3.3-beta.0` and the 3.2 candidates); its cache and compliance trees stay in the source tree and leave the wheel. | done |
| `request_account` separate accounts | Change requests gain `allow_separate_account` (default `false`). A change can resolve as `created` (a new `account_id` carrying the change, only when the request allowed it) or `matched` (an account the caller already holds); the named account is untouched either way. New correctable error code `ACCOUNT_CHANGE_REQUIRES_NEW_ACCOUNT`. A `sync_accounts` settings-update row under review carries the review's `request_id`. | generated; the error code's recovery comes from the pinned `enumMetadata` |
| Reporting subscriptions | `standard_dimensions` / `unmapped_dimensions` on offerings, `inactive_intervals[]` and `prior_versions[].configuration` on the readback, `offering_id` on `gaps[]`, `timezone_cutovers[]` and `excluded[]`, `previous_timezone` on cutovers, plus the clarified period, cutover and authorization rules. | generated. ~~`adcp.types._reporting_subscription_preview` still patches the same fields onto the models~~; removed at 3.3.0-beta.3 (section 13) |
| Seller offers | Experimental `media_buy.seller_offers`: `proposal_initiator` on canonical proposals (`enums/proposal-initiator.json`), `offer_reason` on `list_proposals` rows (`enums/offer-reason.json`), the `proposal.offered` notification (`core/proposal-offered-webhook.json`). | generated |
| Measurement provenance | Experimental `media_buy.measurement_provenance`: `enums/collection-mechanism.json`, `measurement_terms.billing_measurement.counting_mechanisms[]`, `delivery-metrics.vendor_metric_provenance[]` (`core/vendor-metric-provenance.json`). | generated |
| Withdrawn from 3.3 (adcontextprotocol/adcp#8537) | Definition pins (`commercial_terms.definition_pins[]`, `core/definition-pin.json`, `enums/definition-pin-ref-kind.json`, `definition_changed`, `drifted_pins[]`, `REFERENCE_DEFINITION_CHANGED` and its details, the `definition_pin_probe` controller scenario), purchase rights (`purchases[].rights[]`, `brand/rights-scope.json`, `right-use` values `paid_amplification` / `content_reuse`) and installment selection (`purchases[].installments[]`, `installment_changes`, `unsatisfied_installment_changes`, `core/installment-change-set.json`). All return in 4.0. | removed from the generated types; `ReferenceDefinitionChangedDetails` / `DefinitionPinReferenceKind` leave `adcp.types.error_details`; `TestControllerStore.definition_pin_probe` and its scenario are removed |
| Other beta.2 changes | `principal_kind` / `expected_principal_kind` and `enums/principal-kind.json` deprecated; `setup_url` pattern loosened to `^https://`; `notification-config.json` `product_payload_view` loses its schema default (the generated field now defaults to `None`, and `NotificationConfig` no longer emits an unset view on product subscriptions, so absent means `legacy` on the wire); `get_adcp_capabilities` structural bounds are the limit, 64 KiB is a receiver backstop. | generated |

## 13. 3.3.0-beta.3 delta

Adopted from the signed `3.3.0-beta.3` bundle (pinned in
`schemas/releases/3.3.0-beta.3.json`, source commit
`d5f8de383df13525e11721ee3d493ee76352210f`, bundle sha256
`ba61919ca0c9d67874604fbbca8945c133eaceed65da1ac962f78d94d7879f00`). Sources:
the bundle's `CHANGELOG.md` and the adcontextprotocol/adcp changesets released
in it.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-beta.3` / `3.3-beta.3`. `3.3-beta.2` is no longer advertised or accepted as a pin (as with `3.3-beta.0`, `3.3-beta.1` and the 3.2 candidates); its cache and compliance trees stay in the source tree and leave the wheel. | done |
| Protocol envelope composition (adcontextprotocol/adcp#8547) | Every task response and async status payload composes `core/protocol-envelope.json`, which composes `core/version-envelope.json`; submitted, working and input-required bodies compose `core/task-submitted.json` / `task-working.json` / `task-input-required.json`; `task_id` and the task-level `message` have one definition each (`core/task-id.json`, `core/task-message.json`). | generated (the #1741 codegen layout). The response-arm emitter folds the composed task-state schema into each arm, so submitted arms keep `status: submitted` and a required `task_id`; `get_task_status`'s required `task_id` / `status` take the envelope's declarations instead of `Any`; `task_id` / `message` references generate as constrained `str` |
| Live creative updates | Experimental `creative.live_updates`, `staged_update` on `list_creatives` / `sync_creatives`, the `creative.staged_update_changed` notification, `CREATIVE_LIVE_UPDATE_UNSUPPORTED`. | generated; no handler wiring (no new task) |
| Account requests | Money terms on `matched` / `created`, `effective_at` on `updated` money changes, `not_carried_over` on a separate account, consistent `currency` / `timezone` changeability. | generated; `AccountReady` carries `resolution`, the money terms (`billing`, `billing_entity`, `payment_terms`), `effective_at` and `not_carried_over` |
| Reporting subscriptions (adcontextprotocol/adcp#8613, #8617, #8618, #8619, #8622) | `status: "inactive"` with `deactivated_at` on coverage; billing `stub` obligations and `cancellation_effective_at`; `flight_history[]`, `authorization.regranted_at`, `packages[].reporting_delivery_offering_ids`, offering `available_from` / `withdrawn_at`; sticky admission and per-package resolution, `destination_overrides[]`, the paged readback (`*_count`, `reporting_subscription_page`), in-place membership edits, several pacing / analytics feeds per purpose, `SCOPE_INSUFFICIENT` for partial grants, `account_id` in `primary_keys`; the day-start rule and the other period-arithmetic rulings. | generated. `_reporting_subscription_preview` and the beta.1 / beta.2 projections are removed; `serves_subscriptions` is the one version predicate. The coverage rule and the seller engine follow every listed rule, and the parity test runs the spec's 120 beta.3 vectors |
| Extensible `reporting-dimension` | The schema marks the vocabulary `x-extensible`; the generator closes it. | `adcp.types._forward_compat` reopens the five fields that carry it to the vocabulary's `x-pattern` |
| `comply_test_controller` `reporting_subscription_probe` | `revoke_grant`, `regrant`, `reduce_grant` (`allowed_tasks`), `set_account_timezone` (`timezone`), `advance_time` (`target_time`). | `TestControllerStore.reporting_subscription_probe` hook with parameter validation; not implemented by default |
| Generated renames | `PriorVersion` → `ReportingSubscriptionPriorVersion`, `AccountsWithException` → `ReportingSubscriptionAccountExceptions`, `AccountsUnauthorizedItem` → `ReportingSubscriptionUnauthorizedAccount`; numbered names renumber (`Status20` → `Status54`, ...). `adcp.types._generated.AllowedTask` now resolves to the controller's `allowed_tasks` item (both are task-name tokens); `adcp.types.domains.core.AllowedTask` is unchanged. | generated |

## 14. 3.3.0-beta.4 delta

Adopted from the signed `3.3.0-beta.4` bundle (pinned in
`schemas/releases/3.3.0-beta.4.json`, source commit
`8ee1bfa2e9e722449ae836d7aab2f5ba5c037365`, bundle sha256
`3525423d25bce536ccdd1992dbce7fee5bb7642961cda9e68fa03db02a42aabd`). Sources:
adcontextprotocol/adcp#8718, #8717 and #8724.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-beta.4` / `3.3-beta.4`. `3.3-beta.3` is no longer advertised or accepted as a pin; its cache and compliance trees stay in the source tree and leave the wheel. | done |
| Per-package `added_at` (#8718) | `get_media_buys` `packages[].added_at`; each package is owed from the later of the buy's `confirmed_at` and its `added_at` and resolves then; adding a package is never a cutover; reason `before_package_added`. | generated (`Package.added_at`); coverage, explain, the seller engine and the buyer reconcile follow it; the test kit serves it (`buys.add_package`) |
| Reduced grants (#8718, #8724) | A grant reduced without `get_reporting_status` is a loss of reporting authority at the reduction; `get_reporting_status` refuses with `SCOPE_INSUFFICIENT`; adding it back is a re-grant. | done |
| `SUBSCRIPTIONS_REQUIRE_ACCOUNT_ID_KEY` (#8718) | Seller configuration code for the `account_id` key rule, with `offering-checks.json`. | `check_subscription_offerings`; the managed service refuses the offering |
| Durations and `destination_overrides` (#8718) | Local alignments reject mixed date and time durations in the schema; the `destination_overrides[]` item is one `if`/`then`/`else`. | generated; `DestinationOverride` stays one model with `account_ids`, `operator_domains`, `destination_id` and `path_template` |
| Full tzdata 2026f (#8718) | The reference model carries every zone; new vectors in Pacific/Auckland, Pacific/Chatham, Asia/Kolkata and America/Mexico_City. | the parity test runs all 138 vectors under `tzdata==2026.6` |
| Controller (#8717) | `reset_state` (required alongside `reporting_subscription_probe`), `SetAccountTimezoneResult`, the `owed_periods_match` retention window. | `TestControllerStore.reset_state`, checked at registration; probe results nested under `simulated`; the reference seller serves both. No SDK runner implements `owed_periods_match` |
| Generated renames | Numbered names renumber (`Status54` → `Status53`, `Status97` → `Status96`, `Status77` → `Status76`); `create_media_buy_request` drops `Opportunity` / `Status` (#8709). | generated |

## 15. 3.3.0-beta.5 delta

Adopted from the signed `3.3.0-beta.5` bundle (pinned in
`schemas/releases/3.3.0-beta.5.json`, source commit
`5ae065826eaeda7a3d7bc72e228833d9ceea1e32`, bundle sha256
`6c716e67b127cde3c85421e0fe798259187937677ea078ce2b27613d929957e2`). Sources:
the bundle's `CHANGELOG.md` and adcontextprotocol/adcp#8375, #8409.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-beta.5` / `3.3-beta.5`. `3.3-beta.4` is no longer advertised or accepted as a pin; its cache and compliance trees stay in the source tree and leave the wheel. | done |
| Match keys (#8375, experimental `media_buy.match_keys`) | `core/match-key.json` and `enums/match-key-use.json`; `media_buy.supported_match_keys` on `get_adcp_capabilities` (at most 64), `Product.identity.match_keys`, `match_keys` on TMP provider registration. Compatibility, `persistent_identifier` and `vendor` rules are normative prose. | generated (`core.match_key.MatchKey`, `enums.MatchKeyUse`, `ProductIdentity.match_keys`); the SDK enforces none of the prose rules |
| `sales-fixed-rate` promoted to stable (DR-0028) | The specialism leaves `preview`; the storyboard is unchanged. | no change: the SDK already lists it with the other `sales-*` specialisms |
| Public Suffix List (DR-0037, #8409) | Verifiers compute eTLD+1 with a bundled list, ICANN and PRIVATE sections, never fetched at runtime; AdCP names no reference snapshot. | no change: the SDK vendors its list (`adcp.signing.PSL_SNAPSHOT`); the trust.json `grantee` description regenerates |
| Compliance fixtures | `deterministic_testing` storyboard account scoping, the legacy creative asset test-kit catalog. | the packaged `_compliance/3.3.0-beta.5` files are byte-identical to beta.4's; only the manifest and provenance change (4712 manifest files) |
| Reporting subscriptions | No change. The six vendored coverage-vector files are byte-identical to the bundle's. | the parity test passes unchanged; no `REPORTING_STORAGE_CONTRACT` bump |
| Generated names | No renumbering. `adcp.types._generated.MatchKey` now resolves to `core.match_key` (a stem match); the signals `MatchKey` stays under `adcp.types.domains.signals`. The bundled capabilities module's TMP `Surface` enum is now `PropertyType`. | generated |

## 16. 3.3.0-beta.6 delta

Adopted from the signed `3.3.0-beta.6` bundle (pinned in
`schemas/releases/3.3.0-beta.6.json`, source commit
`aa94f361d7cd290f2cb926a0e3f75c62670f5edc`, bundle sha256
`99c0ba47f42ca03a5ac343540d9d60f62ec91d2afb47c5b58f59a096bd33504b`). Sources:
the bundle's `CHANGELOG.md` and adcontextprotocol/adcp#8501, DR-0036, #8793,
#8458, #8862, #8966, #8967, #8968 and #8971.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-beta.6` / `3.3-beta.6`. `3.3-beta.5` is no longer advertised or accepted as a pin; its cache and compliance trees stay in the source tree and leave the wheel. | done |
| Withdrawals from deprecated tasks (#8501) | The 3.3 additions to `get_products`, `create_media_buy` / `update_media_buy` and the `sync_creatives` `assignments[]` row are withdrawn: `include_collections`, `collections`, `execution_readiness` and the refine echo fields on `get_products` (both shapes are 3.2 again), `lineage_reason`, `predecessor_media_buy_id`, the artifact webhook's `signing_profile`, `start_requires_all_creatives_approved` off every package but `PackageControl`, `price_adjustments`, `target_audiences`, `counting_mechanisms`, assignment `landing_page_url` / `trackers`, `PackageForecastInput`. Execution readiness moves to `list_products`. | generated. The `control_media_buy` start-policy gate (#1872, #1878) stays: beta.6 keeps the field on `PackageControl`. The forward-compat bridge for `PackageForecastInput` is removed. Tests that used `get_products` as the 3.3-only example use `list_products` |
| Schemas open within a major (DR-0036) | A schema is closed only for a structural reason; the rest open. | generated: 113 closed models remain. The reporting `scope` fixer keeps an unknown selector as received (never `all_media_buys`, still one key); `prepare_proposal_created` refuses undeclared keys (identifiers only); receipt history accepts only the keys the store writes; unknown keys on reporting adjustments and macro-resolution capabilities are kept |
| Signed terms bind every member | `terms_digest` covers all of `commercial_terms`, unknown members and `ext` included. | already so: `compute_terms_digest` hashes the raw wire mapping (RFC 8785) |
| Installments (#8967, #8968) | Experimental `installment_refs` on `sync_creatives` `assign` / `replace` with readbacks; installment refinement through `refine_proposals` (`installment_changes`, `unsatisfied_installment_changes`, `InstallmentChange`, `InstallmentChangeSet`). | generated. `adcp.negotiation` counts `installment_changes` (and `remove_media_buy_frequency_cap`) as a typed revision, gates it by `supported_dimensions`, takes `unsatisfied_installment_changes` into the `constraint_unsatisfiable` rules, and checks each entry repeats a requested change. Not checked: that a partial result's drafts satisfy the omitted entries. No seller enforcement |
| Hold extension (`media_buy.hold_extension`) | Experimental `extend_hold` on `refine_proposals`: targets a committed, unexpired proposal that holds inventory, carries no revision fields, runs as an all-or-none batch of `extend_hold` entries only, and reports success as `finalized` with a committed successor that keeps the terms, `hold_policy` and `hold_placed_at` and has a later `expires_at`. Gated by `proposal_refinement.hold_extension`. | `adcp.negotiation` preflight accepts it, forbids revision fields, refuses a mixed batch (`mixed_extend_hold_batch`) and a declared capability without `hold_extension` (`unsupported_action`). Verification allows `finalized` / `unable`, `hold_unavailable` and `batch_aborted`, and checks a committed source, lineage, unchanged terms digest, a later `expires_at`, and, where the source declares `hold_policy`, `extendable`, the carried-forward policy and `hold_placed_at`, and `max_total_duration`. The seller helpers treat the batch as atomic (`finalize_transaction`), require `hold_extension` in the seller's own declaration, and reject a non-committed, hold-less (`INVALID_STATE`) or expired (`PROPOSAL_EXPIRED`) source before policy runs (`validate_extend_hold_source_states_or_raise`). Not wired: `ProposalManager` capabilities and its dispatch (#1904) |
| Report definitions at `contract_version` 1.2 (#8971) | A definition whose `dimensions` include `media_buy_id` must include `package_id`; 1.2 keeps the 1.1 `official_correction_mode` rule; new `reporting-report-definition` vectors. | generated (`ContractVersion` gains `1.2`). The manifest inspector now also validates the definition against the pinned schema, so the 1.1 and 1.2 conditionals the model omits are enforced; the vectors run through the SDK's validator. Serving only 1.0 / 1.1 definitions to a caller pinned below 3.3 is the seller's choice of offering; the SDK does not check it |
| Geo labels (#8966) | `geo_value_labels` on targeting and `value_labels` on geo metros: display names that never change targeting. | generated |
| Capabilities | `media_buy.supported_delivery_types` (#8458), `creative.supports_registry_policy_enforcement`. | generated |
| Reporting delivery (#8793) | Experimental `https_put` file-transfer token and the no-buyer-secrets rule; descriptions only, no shape change. | no `REPORTING_STORAGE_CONTRACT` change, no ledger columns |
| Origin-only `authorized_agents[].url` (#8862) | An entry with the root path and no query authorizes every agent at that origin; an entry with a path still matches exactly. | `agent_url_matches_authorized_entry`, used by `find_authorized_agent_entries` (and every adagents verifier through it) and `fetch_publisher_signing_pins`. Applies when the `adcp_version` argument (default the SDK pin) is 3.3 or later; 3.2 and earlier keep exact matching. Both sides are canonicalized per the AdCP URL rules; an entry with a query (even `?`), userinfo, or a host ending in two dots is never origin-only, and every matching entry counts (union, adcp#9011) |
| Other | `image_carousel` `card_image_sizes`, video containers `3gp` / `mpeg` / `m4v`, `UNRECOGNIZED_TERMS`, seventeen URL patterns loosened to `^https://`, `sla-window` back to its 3.2.8 shape. | generated. Numbered names renumber where siblings changed (`Action25` → `Action27`, `Payload19` → `Payload20`, ...) |
| Reporting subscriptions | No change: the six vendored coverage-vector files are byte-identical to the bundle's. | the parity test passes unchanged |

## 17. 3.3.0-rc.0 delta

Adopted from the signed `3.3.0-rc.0` bundle (pinned in
`schemas/releases/3.3.0-rc.0.json`, source commit
`620b161718bedb72cbb3ad7c5240c8ab7ec92090`, bundle sha256
`bdcacb0bb54821bfcad7e64a47cd6446609500a86ba99032f51de5ba638a2055`). Sources:
the bundle's `CHANGELOG.md` and adcontextprotocol/adcp#8901, #8791, #8933,
#8943, #9016, #8936, #8992, #8960, #8856 and #8733.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-rc.0` / `3.3-rc.0`, the first 3.3 release candidate. `3.3-beta.6` is no longer advertised or accepted as a pin; its cache and compliance trees stay in the source tree and leave the wheel. | done. SDK-hosted reporting's default `supported_versions` dropped every `-rc` release, the packaged one included; it now leaves out only the compatibility aliases (`3.2-rc.7`) |
| Renamed experimental values (#8901) | `input_required` → `input-required` (execution readiness), `click_through` → `clickthrough` (creative change kinds), `underdelivery` → `under_delivery` (delivery projection end state); no alias. | generated; no hand-written code used the old spellings |
| Reserved-word-safe replacements (#8791) | `passed`/`pass`, `all`/`global`, `full_name`/`name` in six positions; the originals are deprecated, and a replacement goes only to peers on 3.3 or later. | generated. Version conversion rewrites a replacement to the original it supersedes for an older peer, from the 3.3 schema's `x-superseded-by`; untyped `error.details` (`RATE_LIMITED` `scope`) is not rewritten |
| `authorized_agents` multi-match (#8943, #9016) | Every matching entry authorizes the agent; a `signing_keys` pin holds only if every matching entry pins, as the union of their keys, with the earliest `revoked_at`. | `fetch_publisher_signing_pins` follows it per publisher domain; a message's narrower scope is not evaluated there |
| Assignment operations (#8933) | `creative.assignment_operations` on capabilities; buyers send only listed operations; live updates require `replace`; a compact-buy seller with a creative library lists `assign`. | generated. The SDK does not refuse an unlisted operation before sending, nor check the compact-buy `assign` rule at startup |
| Other | Audience targeting without inline member push (#8936), social distribution identifiers (#8992), `image_carousel` `cta_values` (#8960), aligned inline `submitted` branches (#8856), campaign governance `human_review_required` (#8733). | generated |
| Reporting subscriptions | No change: the six vendored coverage-vector files are byte-identical to the bundle's; adcontextprotocol/adcp#8797 is not in rc.0. | the parity test passes unchanged |

## 18. 3.3.0-rc.3 delta

Adopted from the signed `3.3.0-rc.3` bundle (pinned in
`schemas/releases/3.3.0-rc.3.json`, source commit
`6043df676d2176a19c8d69923a654234c83f70cb`, bundle sha256
`9c0f4b2b61bee902931b68b581c979dab1620d718f5ca16fa0c30dc066520dd7`). `3.3.0-rc.1`
was never published (`3.3.0-rc.2` carried its changes), so this is the whole
rc.0 → rc.3 delta. Sources: the bundle's `CHANGELOG.md` and
adcontextprotocol/adcp#8854, #8736, #9049, #9123, #9168, #9170, #9006 and #9015.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0-rc.3` / `3.3-rc.3`. `3.3-rc.0` is no longer advertised or accepted as a pin; its cache and compliance trees stay in the source tree and leave the wheel. | done |
| `metric_id` withdrawn (#8854, #8501 entries 6 and 26) | Removed from `core/performance-standard.json`, `core/canonical-performance-standard.json` and `required_performance_standards` in `core/product-offer-filters.json`; planned for 4.0. `x-entity-types` restores `evaluator` as deprecated. | generated; no hand-written code read `metric_id` on a performance standard |
| Reporting geography systems (#9049) | `postal_area` joins the dimension vocabulary; `core/reporting-dimension-systems.json` names the metro system and the postal `{country, system}` pairs; an offering with `metro` or `postal_area` in `standard_dimensions` must publish `dimension_systems` (schema `if`/`then`); a selector's `dimension_systems` narrows matching; a `contract_version` 1.2 report definition names geography dimensions by their standard names and fills them with codes. | Selector resolution (`resolve_subscription_offerings`, shared by buyer and seller) matches an offering only when its metro system equals the selector's and its postal pairs include every selector entry; `SUBSCRIPTION_SELECTOR_UNMATCHED` names `dimension_systems` among the failed attributes; `STANDARD_REPORTING_DIMENSIONS` includes `postal_area`; a resend that only reorders `dimension_systems.postal_area` is the same version. The vendored coverage vectors move to rc.3 (three new selector cases) and pass. The 1.2 geography naming rule on report definitions is not checked by the SDK |
| Postal renumber | The `postal_area` change renumbers the generated postal classes: `core.postal_area` `PostalArea11`…`PostalArea121` → `PostalArea401`…`PostalArea4021` and `System1`/`2`/`3`/`9` → `System41`/`42`/`43`/`49`; `core.postal_country_system` `System11`/`12`/`13`/`19` → `System51`/`52`/`53`/`59`. | The union arms stay pinned as `PostalArea1` / `PostalArea2` by `fix_postal_union_arm_order` (#1939); the public API snapshot is refreshed |
| DOOH impression basis (#8736) | `enums/impression-estimation-basis.json` and `core/impression-basis-breakdown-entry.json`; `impression_basis`, `audience_multiplier`, `basis_metric` and `impression_basis_breakdown` on DOOH delivery metrics, `venue_breakdown[]` `plays`, and the same on forecast points and DOOH placement attributes. All optional. | generated |
| `PROPOSAL_TERMS_CHANGED` (#9168) | A seller refuses an `accept_proposal` whose `proposal_terms_digest` does not match the committed terms with this `correctable` code and `error.field: proposal_terms_digest`. | `adcp_error` reads the code and its recovery from the pinned `error-code.json`. The framework does not compare `proposal_terms_digest` itself; the platform does |
| Scalar-or-list deprecation (#9123) | The single-value branch of 17 unions carries `deprecated: true`; senders send a one-item array. No payload validates differently. | generated |
| `oneOf` disambiguation (#9170) | Branches that both matched now refuse each other with `not`: property IDs in `property-feature-result`, content-standards success bodies with `errors`, `adagents.json` with both `authoritative_location` and inline agents, and calibration exemplars. | The generated models ignore `not`, so parsing is unchanged; schema validation follows the bundle |
| Campaign governance (#9006, #9015) | Normative rules settled within the 3.3 prerelease (budget cut below committed spend, `PLAN_NOT_FOUND` for inaccessible plans, human review in every mode); descriptions only on the wire. | descriptions regenerated; the SDK ships no governance agent logic that these change |

## 19. 3.3.0 GA delta

Adopted from the signed `3.3.0` bundle, the AdCP 3.3 GA release (pinned in
`schemas/releases/3.3.0.json`, source commit
`90c34432d990439b3232f4a40c604ccea1b0c900` from the Fulcio certificate; the
`v3.3.0` tag, `77d5bcd5`, is its "Version Packages" descendant through one
training-agent commit; bundle sha256
`4592b26a4467ea7609aee29f4fd6427b6072db49f57accc87db13c386296aa89`). This is
the whole rc.3 → 3.3.0 delta. Sources: the bundle's `CHANGELOG.md` and
adcontextprotocol/adcp#8913 (PR #8951), #8625 (PR #8876), #8512, #8956,
#7929 and #9167.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.0` / `3.3`; bundle key `3.3`. `3.3-rc.3` is served as a deprecated alias of `3.3` until 11.0 (adcontextprotocol/adcp#9223): the rc.3 to 3.3.0 delta only adds bounds, so an rc.3 payload over one fails validation. Its cache and compliance trees stay in the source tree and leave the wheel. | done |
| Bounds on new and experimental fields (#8512) | 657 `maxItems` / `maxLength` keywords on 158 schemas, only on fields absent from 3.2.12 or experimental; `get_adcp_capabilities` and stable fields are untouched. This includes the TMP `targeting_kvs` `key` and `value` (255 characters). | generated: the models enforce the bounds, and constrained string items are `ScalarStr` subclasses (still `str`). No carve-out: the SDK ships no TMP router, so the `targeting_kvs` bounds only reach the generated `TargetingKv` model. `core.reporting_subscription.AccountId7` is folded into `AccountId` |
| Operator is a registrable domain (#8913) | `operator` in `account-ref`, `canonical-account-ref`, `sync_accounts`, `request_account`, brand.json `authorized_operator.domain`, `operator-identity` and the SI `paying_principal` is the eTLD+1 of the operating organization; a seller MAY refuse a subdomain. The patterns are unchanged. | descriptions regenerated; the SDK does not refuse a subdomain operator |
| Repeated `format_kind` needs `format_option_ref` (#8625) | A seller MUST reject a manifest without `format_option_ref` when two or more `format_options` share its `format_kind`, and MUST NOT infer the option. The `canonical_formats` storyboard (1.2.0) checks it for sellers with `inline_creative_management`. | `find_declaration_by_kind` raises `FormatOptionRefRequiredError` (`VALIDATION_ERROR` on `format_option_ref`) instead of returning the first match. The legacy `format_id` projection already sets `format_option_ref` |
| `SIGNAL_NOT_FOUND` scope (#8956) | Covers `signal_id` only; an unresolvable `signal_agent_segment_id` is `REFERENCE_NOT_FOUND`. | `SignalsPlatform.activate_signal`'s docstring names `REFERENCE_NOT_FOUND` |
| `format_kind` projection scope (#7929) | Projection of a newer `format_kind` applies to product format declarations only; elsewhere a newer kind is a tolerated enum value. | description only |
| Bundled enum hoisting (#9167) | `bundled/` schemas keep call-site annotations on hoisted enums and hoist inside `definitions`. | `bundled/protocol/get_adcp_capabilities_response.py` regains field descriptions; no type change |

## 20. 3.3.7 maintenance delta

Adopted from the signed `3.3.7` bundle (pinned in `schemas/releases/3.3.7.json`,
source commit `950ae7c43acf5a7b9481dff99b53f1a784c346c4` from the Fulcio
certificate, signed by `release.yml@refs/heads/3.3.x`; the `v3.3.7` tag,
`d84c3354`, is its "Version Packages" descendant; bundle sha256
`33ae73c3fa3d8b4ca6534cd5809edbd33c77006ebdae31106fe750fd2cef40f1`). This is
the whole 3.3.0 to 3.3.7 schema delta; storyboard changes are not listed.

| Item | Detail | SDK status |
| --- | --- | --- |
| Wire pin | `3.3.7` / `3.3`; bundle key `3.3`. The 3.3.0 compliance tree and release pin stay in the wheel and sdist. | done |
| In-flight `get_products` / `get_signals` responses (3.3.3, #9353) | The response schemas constrain only `completed` and `failed` bodies. | schemas synced; loosening only |
| `display_tag.asset_source` (3.3.5, #9368) | Declared, with `buyer_uploaded` as the only value and the default. Another value is now refused. | generated |
| Empty first snapshot (3.3.4, 3.3.5) | A seller SHOULD NOT fire `reporting.ledger_changed` or `reporting.status_changed` for it. | already implemented; the signed notification vectors now run |
| Not-owed revision coverage (3.3.7) | A revision may list buys and packages outside their flight as not owed. Buyers check coverage and missing IDs over owed constituents only. | seller side already implemented; `classify_content_mismatch` and buyer reconciliation now honour it |
| Account-timezone billing stub vector (3.3.3) | A timezone change on a billing feed owes a stub period. | already implemented; the vector runs |
| Served-release echo and unsigned-seller signing text (3.3.2, 3.3.5) | Clarifications; no schema change. | no change |
