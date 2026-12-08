# Reliable Reporting upgrade and release notes

## AdCP 3.3 reporting rules

AdCP 3.3 changes several reporting rules
([#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)).
Here is what the SDK does for each, and what stays with the code that produces
delivery.

- **Delivery rows may omit `impressions`.** The generated delivery row types make
  the field optional. Absence means "not measured", never zero. Only
  `aggregated_totals` still requires it. `InlineReportingSource` stages such a
  row without an `impressions` key. It publishes no `impressions` control total
  unless every staged row carries the metric, so an unmeasured row is never
  summed as zero. No SDK reader derives `cpm`, `ctr`, `completion_rate` or
  `viewable_rate` from delivery rows. A seller that has no impression count for
  a row omits the field, along with that row's impression-denominated rates. In a
  response served below 3.3, it omits the row instead of sending
  `impressions: 0`.
- **Multi-qualifier metrics omit flat totals.** The SDK builds no buy or window
  `totals`. A seller whose packages report one `metric_id` under more than one
  qualifier set omits that metric's flat carrier, such as `viewability`, from
  buy totals, window totals and per-buy webhook totals. Buyers read the package
  rows instead.
- **Receivers ignore `aggregated_totals` in delivery webhooks.** `WebhookReceiver`
  and `ADCPClient.handle_webhook` accept a `media_buy_delivery` result that
  carries it. Nothing in the SDK reads it. On `WebhookReceiver`'s typed result
  it is an unmodelled extra; `handle_webhook` returns the result mapping as
  received. Do not treat it as authoritative. Reconcile from
  `get_media_buy_delivery` or the per-buy rows. Senders still must not include it.
- **Property-grain rollups.** Under the `property_delivery_reporting` and
  `installment_property_delivery_reporting` storyboards, a seller builds
  `by_property`, `by_installment` and `by_installment_property` only from the
  rows that `simulate_delivery` injects. The test-controller dispatcher rejects
  these arrays with `INVALID_PARAMS` when they come with `delivery_date`,
  because the arrays are undated. It also rejects them when the store's
  `simulate_delivery` override does not declare the parameter: dropping the rows
  would report success for rows the seller never received. The store rejects
  multi-package buys itself.
- **`source.custody` on report definitions.** A definition's `source` may claim
  `system_of_record` or `upstream_derived`. The SDK hashes installed definition
  bytes exactly as given, so `report_definition_sha256` covers the claim.
  Adding the claim to a published definition therefore needs a new digest.
  `ReportingRevisionVerifier.custody` returns the claim, or `None` when the
  definition makes none. A value outside the enum fails construction with
  `UNSUPPORTED_VERIFICATION`. The buyer-side `ManifestReportingInspector`
  validates definitions with the generated `ReportingReportDefinition`, which
  models the field.
- **Superseded snapshot compaction is not permitted under 3.3.** The notice
  takes effect no earlier than the first minor after November 20, 2026. The
  ledger keeps every revision's content for its full retention window, which
  stays conformant. When compaction becomes permitted, an exact read of a
  compacted revision must return the same nondisclosing `REFERENCE_NOT_FOUND`
  as an unknown ID, with `field: "reporting_revision_id"`. The SDK's not-found
  answers do not set `field` yet. A revision still owed whose content cannot be
  served stays a `REVISION_UNREADABLE` issue, served as `SERVICE_UNAVAILABLE`,
  never a not-found. Buyers that need a superseded snapshot's rows should
  persist them when read, or record a receipt or status statement naming the
  revision.

## Reporting scope `all_media_buys` and zero-buy snapshots

- **Zero-buy snapshot obligations now publish a zero-row snapshot.** An
  obligation with an empty buy set, full coverage and
  `required_finality: snapshot` used to fail acquisition with
  `EMPTY_DENOMINATOR` every turn. The producer now commits a zero-row snapshot
  revision for it without calling the source. This covers an adopter-built
  configuration with explicit `media_buy_ids=()` and an empty period of a
  reporting subscription's owed set, including obligations already open when
  you upgrade: their first turn on the new release publishes the zero-row
  snapshot. At `required_finality: official` nothing changes; the obligation
  still fails closed with `EMPTY_DENOMINATOR`.
- **`all_media_buys` generations.** `ReportingConfiguration.media_buy_scope`
  can be `all_media_buys`; the producer freezes each period's buys at close
  through `media_buy_scope_resolver`. `ReliableReportingService` admits such a
  generation only with a resolver, at snapshot finality, and with
  `admit_all_media_buys=True`. Production admission refuses it. Set the opt-in
  only after every reporting process reads storage contract 3 (see the
  [ledger migration notes](reporting-ledger-migration.md#all-media-buys-scope-migration-0009)).
- **Per-buy coverage.** A package roster resolver may return
  `PerMediaBuyPackageRoster`. Its incomplete coverage is reported per buy, and
  an account obligation with such coverage publishes no revision. An exact
  scope with a whole-configuration roster, or none, behaves as before.

## Reporting status issues stay within the protocol limit

`ReportingStatusHandler` returns at most 100 `issues` in summary and periods
responses and in each period projection, matching the AdCP response schema.
`action_required` issues are retained before `delayed` issues, with the existing
deterministic issue order preserved within each severity. Obligation counts still
cover the complete selected scope and are not reduced when the issue projection is
truncated. Adopters using the seller-side Reliable Reporting handler should upgrade
before serving scopes that can contain more than 100 concurrent reporting issues.

## Served AdCP version on reporting responses

Seller task responses now echo the negotiated `adcp_version` when the served
response schema accepts it. Raised errors carry the same echo beside
`adcp_error`, and asynchronous task-result webhooks carry it inside their
`result`. The value is the release served to the request, not the SDK's latest
release. Accepted wire aliases keep their alias echo for client compatibility.
Reporting event notifications such as
`reporting.ledger_changed` are unchanged.

## Protocol-shape control totals

New Core revisions bind `{name, value, value_type[, unit]}` control totals in
`revision_content_sha256`, exactly as `get_reporting_status` and exact reads serve
them, so a buyer can recompute the digest from the wire. Earlier releases hashed
`{name, value}` pairs and served typed totals, which a buyer could not recompute
whenever totals were non-empty.

Retained revisions are never rehashed. A revision with non-empty totals and no
typed evidence is a legacy pair-hashed revision;
`adcp.reporting.ledger.producer.revision_binding_algorithm` reports it as
`legacy_py_core_pairs_v0`, an import-only algorithm that new revisions never use.
Revisions without totals hash identically under both encodings. The producer
replays a retained pair-hashed publication with its original binding, so a
restart across the upgrade does not turn a replay into a conflict. This is part of
the shared layout in adcontextprotocol/adcp#7996 (Stage 2, tracked in
[#1457](https://github.com/adcontextprotocol/adcp-client-python/issues/1457)).

## Account change feed orders by `(xid, seq)`

The account change feed (`changes_after(account_id=...)`) now orders by `(xid, seq)` behind
`xid < pg_snapshot_xmin(pg_current_snapshot())`, as the deployment-wide feed already did, matching the JavaScript SDK
([adcp-client#3289](https://github.com/adcontextprotocol/adcp-client/pull/3289)). It replaces the page truncation at
the first in-flight change from #1483, and no longer depends on the account lock for its order: a lower `seq` that
commits late is returned on a later page, never skipped. Account cursors now carry `xid`. A seq-only account cursor
saved by an earlier release is still accepted and mapped to a position that skips nothing, at the cost of redelivering
a few changes, and it still expires exactly (`pruned_through_seq` is kept). `reporting_changes.sql` is re-applied by
`create_schema` and is idempotent: it adds the account horizon's xid columns, replaces the consumer check constraint,
and creates `adcp_reporting_changes_account_xid`. Create that index with `CREATE INDEX CONCURRENTLY` first on a large
changes table, stop older hosts' change maintenance before the new reader runs, and do not roll back after a consumer
saved a new-format account cursor. Not affected: deployment-wide cursors, the buyer-facing `changes_after` projection and
anyone who never enabled `change_feed`. See
[host change feed and consumers](reporting-row-storage.md#host-change-feed-and-consumers)
([#1825](https://github.com/adcontextprotocol/adcp-client-python/issues/1825)).

## Feed consumer checkpoints are forward-only

`save_feed_consumer_cursor` used to replace the saved position unconditionally. It now ignores a cursor behind the
saved one within the same feed scope, matching the JavaScript SDK, so a delayed or repeated acknowledgment cannot move
a consumer or its retention hold backward. It returns `True` when the checkpoint was written and `False` when it was
ignored, where it used to return `None`. A caller that relied on saving an earlier cursor to replay changes must now
pass `rewind=True`. Callers that only save the cursor of the page they just processed are unaffected. See
[host change feed and consumers](reporting-row-storage.md#host-change-feed-and-consumers)
([#1509](https://github.com/adcontextprotocol/adcp-client-python/issues/1509)).

## Chunked row storage (opt-in)

`PgReportingLedgerStore(row_storage=...)` stores new revisions' rows as verified canonical JSONL chunks in the shared
`adcp_reporting_row_*` tables, the same tables and bytes the JavaScript SDK uses. Nothing changes unless you opt in.
Reads handle both forms. `migrate_inline_rows` moves legacy rows with verification, quarantining any revision whose
rows do not reproduce its binding, and `retire_legacy_inline_rows` then renames the legacy table so older binaries fail
closed. See [row storage](reporting-row-storage.md).

## The per-object lock is kept only where it pairs

Retirement, the intent sweep and a commit that adopts an object its own intent recorded no longer take the per-object
advisory lock, and no longer hold a transaction or pooled connection across the provider delete. The lock stays in the
two places that pair with each other: the orphan collector's delete, which locks every binding's key for the object, and
a commit that adopts an object its intent did not record. The lock text is unchanged, so a Python deleter and a
JavaScript adopter still agree, and rolling upgrades between a version that locks everywhere and this one are safe (every
pair that needs exclusion keeps the lock on both sides). A commit now closes its intent with `RETURNING created_objects`
to know which adopted objects it recorded. No schema or wire change. See
[the object lock contract](reporting-row-storage.md#the-object-lock-contract)
([#1492](https://github.com/adcontextprotocol/adcp-client-python/issues/1492), adcp-client#3606).

## Opt-in orphaned-object collector, fenced against clones

`PgReportingLedgerStore(orphan_collection=ReportingOrphanCollectionOptionsV1(...))` and
`collect_orphaned_row_objects` list each object binding under its owned prefix and delete the objects no ledger record
or open upload names, which the write-intent sweep cannot see (an upload that succeeded before its intent recorded it,
intents for a binding no host configures, intents lost to a restore). It mirrors the JavaScript SDK
([adcp-client#3291](https://github.com/adcontextprotocol/adcp-client/pull/3291) and the clone fence in
[#3593](https://github.com/adcontextprotocol/adcp-client/pull/3593)). Nothing changes unless you opt in. An object is
deleted only when it is a well-formed row key under `{prefix}/{namespace_key}/`, older than `min_age_seconds` (default
7 days, minimum 1 day), named by no record or upload at any version under any binding, and unreferenced under the
per-object lock of every binding. A real pass first claims the namespace in a create-only fence in the bucket and
refuses to delete while another database holds a newer claim, so a clone or restore of the ledger database that shares
its namespace key and its opt-in cannot delete the live database's newer objects; `take_over_orphan_collector_fence`
is the deliberate step after a restore.

Providers gain an optional `list`. The provider conformance suite checks it when present, so its result now ends with a
`list` entry for providers that implement it; compare accordingly. A provider without `list` keeps working and is
reported `unsupported`. `create_schema` adds the shared `adcp_reporting_orphan_collector_fences` table, additively and
outside the required-schema manifest. The production worker reports `fenced` bindings as stalled work and `unsupported`
bindings as pending work. **Roll out:** start with `dry_run=True`, claim from the live database first, and never enable
the collector on a copy of the deployment. See [the listing collector](reporting-row-storage.md#orphaned-objects-the-opt-in-listing-collector)
([#1829](https://github.com/adcontextprotocol/adcp-client-python/issues/1829)).

## Row binding IDs and credential references accept 255 characters

`row_binding_id` and a binding's `credential_ref` were capped at 128 characters. Every comparable AdCP identifier
(`reporting_revision_id`, `resource_ref`, `destination_ref`) allows 255, so an ID derived from an AdCP destination
reference could be refused for no protocol reason. Both now accept 1 to 255 characters of `A-Za-z0-9_.:-`, matching the
JavaScript SDK ([adcp-client#3595](https://github.com/adcontextprotocol/adcp-client/pull/3595)). The configuration
check, the `adcp_reporting_row_bindings` `CHECK` and the provider `clients` map share the bound, which is exported as
`REPORTING_ROW_BINDING_ID_MAX_LENGTH` and `REPORTING_ROW_CREDENTIAL_REF_MAX_LENGTH`. A malformed value that the old
check let through (a trailing newline) is now refused too. `create_schema` replaces the original unnamed 128-character
`CHECK` with `adcp_reporting_row_bindings_row_binding_id_bounds` in place, idempotently, with no data migration; stop
older writers first, because an older binary requires the original constraint and fails closed against an upgraded
database. Nothing that was valid before is refused. See
[stored names follow AdCP](reporting-row-storage.md#stored-names-follow-adcp)
([#1498](https://github.com/adcontextprotocol/adcp-client-python/issues/1498)).

## Row storage field alignment (breaking for row storage adopters)

Row storage stores every value in the format AdCP defines for it, matching the JavaScript SDK byte for byte:
`object_ref` and `native_version_ref` (1 to 1024 characters), `size_bytes` (stored size), `canonical_size_bytes`,
`content_size_bytes`, and `format` plus `algorithm` instead of `encoding`; `{period_date}` is the period start's
calendar date in its `source_timezone` as `YYYY-MM-DD`; and an adopted object is proven by a version-pinned `stat`
instead of a re-download inside the commit transaction. Every writable object binding's key template must now include
`{revision_key}` (validated at configuration and readiness); keep an older template as a `read_only=True` binding, which
stays readable at its recorded `object_ref`. No digest changed. `create_schema` migrates an existing
database in place and idempotently; stop older writers first. Not affected: the wire, PostgreSQL-kind row storage
behaviour and anyone who never enabled row storage. See [row storage](reporting-row-storage.md#stored-names-follow-adcp).

## Caller ownership: breaking API and storage release

Reporting generations now include the authenticated caller: `(account_id,
consumer_id, delivery_config_id, delivery_config_version)`. Constructors,
custom stores, generation bindings and caller-scoped lookup APIs must be upgraded
together. Buyers sharing an account can independently configure `daily@1`.

Stop all reporting readers, admission endpoints and workers during upgrade;
mixed-version operation is unsupported. The explicit operator migration retains
legacy rows and artifacts unchanged in a private read-only archive. Unknown
owners and pending work remain quarantined. A validated authoritative mapping
imports only Core read evidence; new delivery requires manual reconciliation
and a fresh owned generation with destination/signing admission. Old cursors
require a correctable restart of pagination. See the
[upgrade and recovery contract](reporting-caller-ownership-migration.md).

The sections below describe prior release guarantees. Their earlier additive or
rolling upgrade promises do not apply across this ownership boundary.

## 8.0.0

`adcp` 8.0.0 is the first stable SDK 8 release. It targets AdCP 3.2.1, the
AdCP 3.2 general-availability release (`3.2` on the wire), and ships the
AdCP 3.0, 3.1 and 3.2.1 schema bundles. The 3.2 release-candidate bundles
are no longer shipped. AdCP 3.2.0 was withdrawn and is not a supported
target.

Buyer receipt submission plans stored under `3.2-rc.6` or `3.2-rc.7` keep
their exact request bytes and idempotency keys. A completed plan still
replays for the same receipt list, and a new `3.2` reservation can follow it.
A pending release-candidate plan remains readable, but the SDK refuses to send
it (`INVALID_SUBMISSION_PLAN`) and never rewrites it as a `3.2` request.

## PostgreSQL worker contention

Producer account and lease operations now cap lock waits at five seconds per
lock, using transaction-local settings and respecting shorter adopter limits.
The admitted producer skips locked configuration rows after acquiring the
account lock, including when the materializer trigger is installed.
Standalone `ReportingProducer.run_worker()` retries only PostgreSQL deadlock
and lock-timeout failures, with at most three attempts and 50/100 ms backoff.
Every retry follows rollback and fenced lease release, then reacquires a lease;
it does not reuse a cancelled lease or bypass immutable-content validation.
An adopter-owned outer transaction is not retried. Persistent failures still
reach the existing worker failure boundary.

These are internal worker retries, not transport request retries. They do not
change request idempotency keys or make unpinned `sync_reporting_status` calls
share an idempotency-cache entry. See the
[production recovery rules](reporting-production.md#recovery-and-operational-boundaries).

## Account-qualified configuration identity

`ReportingConfiguration.generation_key` now returns the frozen
`ReportingConfigurationGenerationKey(account_id, delivery_config_id,
delivery_config_version)` value instead of the beta.15 two-tuple. Replace tuple
unpacking and positional indexing with named attributes. Include the account
when indexing configurations or resolving leased work.

Older workers do not use the account-qualified key safely when accounts reuse
a configuration ID. Drain them before upgrading the PostgreSQL ledger, run
the upgraded store's `create_schema()`, and restart every participant on the
upgraded SDK. The [ledger migration guide](reporting-ledger-migration.md)
describes preserved records, locking and adopter-managed migrations.

## Rolling upgrade boundaries

The compatibility controls use the following exact integrated Git snapshots.
They are comparison inputs, not released package versions or a promise that
all operating modes can run together. Earlier snapshots of each component are
untested and unclaimed by these comparisons, even if they share ancestry.

| Component | Integrated comparison snapshot | Excluded earlier snapshots |
| --- | --- | --- |
| A: durable notification outbox | `17ee407ae3978c8a2bb54437287afbf9dafb8130` | Pre-`17ee407a`; the older `21bf443e` schema fingerprints depend on database collation. |
| B: webhook activity | `0f34c666ac1961e9832fce43ef0ef6937b3c1dde` | Pre-`0f34c666`, including the original `198d50e6` feature snapshot. |
| C: status notifications and rc.6 | `967b6e286301d7e5d089aea6fdbb90bea8ee5a16` | Pre-`967b6e28`, including `ea150fab`. |
| B1: strict selection and destination contracts | `5487f2bdef23c5102118b305be9e868228f6ce61` | Pre-`5487f2bd`, including `1c91311e`. |
| B2.1: durable materializer | `3fd62121c96a074e3ea458c30c5224d6a586f169` | Pre-`3fd62121`; the older `8e18ca12` scheduler can sort `served_at` as text. |
| B2.2: authenticated receipt ingress | `09fd87f79a746665d828dea66b3a1dd9d1fc189e` | Pre-`09fd87f7`, including `74b338d8`. |
| B2.3: frozen authorized feed | `2d777ace7b4bf8be519ce0abd4fd0a25ed4f1da7` | Pre-`2d777ace`, including `50e35f0a`. |
| Schema-proof and receipt-diagnostic hardening | `e16eb8cf3074cabd45aab42840950f05ad6d2b43` | Pre-`e16eb8cf`. |
| Production composition | `34c8f6d929aeac3407e2f595104a8e903e572623` | Pre-`34c8f6d9`. |

An older A outbox's aggregate notification readiness remains false on the C
schema, both before and after later migrations. These controls do not establish
whole-trigger startup support for A after C. Supported historical reads and
writes do not authorize concurrent incompatible autonomous materializers,
status projectors or clock sweepers. Follow the component-specific migration
procedures before starting those workers.

## Source authorization (D5 Option A)

The adopter's existing `ReportingProductionSource.configuration_binding(configuration)`
is the authority for source work. Returning `None` withdraws authorization.
The SDK calls it immediately before each source dispatch and again under the
account lock before sealing or publishing the result. If authorization has been
withdrawn, the result is discarded without publication or a success checkpoint,
and the account gets no further source work during that turn. A restored
binding resumes work on the next turn. Recovery and replay after a restart make
fresh checks; an earlier successful check grants no authority to publish later.

An in-flight fetch is allowed to finish: revocation takes effect at the next dispatch or publish.
Adopters own any caching or latency inside their callback. There is no additional
authorization adapter, persisted authorization grant, freshness budget, epoch,
compare-and-swap protocol, or settlement-only mode; the proposed F/L/P values
are not part of this contract. Existing frozen generation mappings still protect
historical scope. Buyer exposure retains the existing per-request feed
reauthorization and per-session destination authorization.

## Current and historical protocol versions

Live reporting mounts and callers use AdCP `3.2`, whose bundle spelling is
`3.2.1`. Omit an explicit pin to use the packaged default, or configure the
current supported reporting version consistently across the composition and
its mounts. Cross-cohort reporting requests are rejected even when optional
request validation is disabled.

Historical beta.6, rc.3, rc.6 and rc.7 schema bundles support offline validation and
retained historical walks. Their presence does not enable a historical live
mount or client pin. In rc.6, an exactly scoped bilateral waiver can retire
the public mismatch and project underlying seller health while retaining the
consumer evidence; rc.3 forbids waiver alone from clearing that health. The
current implementation therefore cannot advertise the historical live contract.

The rc.6 feature minimum does not remove a previously accepted
configuration from the integrated SDK: its shared version resolver already
rejected older prerelease pins before the mount's minimum-version check.
See [rc.7 adoption](protocol-3.2-rc7.md) and
[signed rc.6 inputs and history boundaries](protocol-3.2-rc6.md)
for bundle identity, versioned status and continuation rules.

## Choose the installed feature tier

Capabilities describe the actual mounted composition and its readiness.
Installing the package or adding a capability flag does not activate a tier.

| Surface | Required composition |
| --- | --- |
| Core polling | A configured producer and source, retained immutable reporting records, and the applicable authenticated status/exact-read routes. |
| Core notifications | An eligible Core composition with durable queues, trusted subscriptions, the matching running notification workers and signing configuration. The frozen-feed store alone does not enable advertisement. |
| Managed delivery | Trusted source and destination contracts, a durable materializer with verified readback, complete status/exact reads, and the production configuration route. Polling does not require receipt ingress or HTTP notification workers. |
| Reconciled billing | Managed delivery plus official finality, canonical verification, and mounted revision/adjustment receipt ingress. |

Use the [production composition guide](reporting-production.md) for lower-level
durable wiring and activation. The [service guide](reliable-reporting-service.md)
and [source adapter contract](reporting-source-adapters.md) describe adapter
registration and lifecycle. The service's PostgreSQL factory makes the ledger
durable; default adapter staging and replay seals remain in memory. Supply
durable implementations for acquisition and sealed-replay recovery across a
restart. Committed revision rows remain in the durable ledger. Multiple service schedulers still need a single account/configuration
lease owner until that integration is enabled.

## Migration and activation

1. Choose the intended tier and review the relevant historical comparison
   boundary above. Keep a maintenance window for schema migration and draining
   incompatible workers.
2. Drain older ledger writers and autonomous materializers, status projectors
   and clock sweepers. Reconcile uncertain external effects using the
   [materializer recovery procedure](reporting-durable-materializer.md#recovery-and-retention).
   Preserve the original external idempotency identities of pending attempts.
3. Run the upgraded stores' `create_schema()` methods before starting reporting
   workers. Follow the [ledger migration guide](reporting-ledger-migration.md)
   and [production migration sequence](reporting-production.md#migration-drain-and-activation).
4. Construct the actual source/provider/verifier and durable worker components,
   mount the support's authenticated handler, then start and activate the
   production support as described in that sequence. A schema-only upgrade
   does not establish readiness.
5. Check the advertised tier and exact reads, then exercise polling, enabled
   notifications and receipts as applicable. Validate restart and recovery
   using the intended installed package and the adopter's configuration before
   enabling production traffic.

Activation preserves epoch-zero work identities and permanently quarantined
readiness events. It does not promote old work or backfill an external
idempotency history. Only new qualified work enters the production epoch.

## Release commit-policy rollout

The #1201 guard validates conventional messages for main integrations after
published beta.15, including the conventional message and footer stored in a
normal two-parent GitHub merge. Future breaking commits require a
`BREAKING CHANGE:` footer. Historical IPR checks retain the same beta.15 floor.

The only historical footer exceptions are bound to these exact commits and
committed conventional subjects:

- #1174 squash `6c5ee7b29ef9d548ae2bb3665032e0c53a8146ac`:
  `fix(reporting)!: scope configuration generations by account (#1174)`.
- #1192 merge `34c8f6d929aeac3407e2f595104a8e903e572623`:
  `feat(reporting)!: enable production tier status and ownership` in its merge body.

Their breaking titles and PR migration notes retain the release signals; no
date-based or moving-history exemption applies. The account-qualified generation
migration and production drain/migrate/activate sequence above still apply.
New commits with either subject still require a breaking footer.

## Operational limits

- Positive schema-proof caches reduce repeated catalog discovery. They do not
  cache authorization or replace live topology checks, and they do not
  establish performance under load. Stop and drain the support for later DDL,
  migrate, construct fresh support and validate before restarting.
- Sampling hints can race between concurrent calls on one store and repeat
  candidate scans. Account locks, row locks and rechecked lease predicates
  still govern acquisition. No concurrent fairness guarantee is added.
- A changed snapshot boundary can invalidate a cursor and fail closed. These
  changes add no snapshot-retention or continuous-write pagination-liveness
  promise. Follow the [frozen feed contract](reporting-frozen-feed.md) for
  authorization, checkpoints and retained-walk behavior.
- Configure authentication and network access deliberately. The generic
  server's wildcard bind default and optional authentication do not provide
  a private deployment boundary. Production reporting routes require trusted
  account and consumer resolution.

Complete adapter-first service acceptance and the installed Python/TypeScript
stable/candidate interoperability matrix remain required for the full rollout
([#1172](https://github.com/adcontextprotocol/adcp-client-python/issues/1172),
[#1199](https://github.com/adcontextprotocol/adcp-client-python/issues/1199)).
Partial storyboard results, component comparisons and source integration do
not establish that acceptance. Publication and subsequent registry-install
verification follow the [guarded release runbook](releasing.md).
