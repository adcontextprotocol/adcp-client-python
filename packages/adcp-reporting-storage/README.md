# adcp-reporting-storage

PostgreSQL and object-storage implementations of the AdCP Reliable Reporting
stores, maintained in the [adcp-client-python](https://github.com/adcontextprotocol/adcp-client-python)
repository and versioned on its own line.

[`adcp`](https://pypi.org/project/adcp/) defines the store protocols, the
in-memory stores, the producer, the `get_reporting_status` handlers, the
reconciliation logic and the row encoding. This distribution implements those
protocols durably:

| What | Where |
| --- | --- |
| Core ledger, reconciliation, materializer, receipt, feed, projection and production stores over PostgreSQL | `adcp_reporting_storage.ledger.pg`, `.ledger.delivery_pg`, `.materializer.pg`, `.receipts.pg`, `.feed.pg`, `.projection.pg`, `.production.pg` |
| Notification, status and activity queues over PostgreSQL | `adcp_reporting_storage.outbox.pg`, `.outbox.status_pg`, `.outbox.status_activity_pg` |
| Chunked revision row storage, with filesystem, Google Cloud Storage, Amazon S3 and Azure Blob providers | `adcp_reporting_storage.ledger.row_storage*` |
| The host change feed, period retirement, row migration and retention | `adcp_reporting_storage.ledger.change_feed`, `.period_retirement`, `.row_migration`, `.row_retention` |
| Durable inline source staging and seals, buyer submission intents | `adcp_reporting_storage.inline_storage`, `.submissions.pg` |
| Caller-ownership migration helpers | `adcp_reporting_storage.migration` |
| The adapter-first `ReliableReportingService` over a borrowed pool | `adcp_reporting_storage.service` |

Every public name is also importable from the top-level package, lazily:

```python
from psycopg_pool import AsyncConnectionPool

from adcp.reporting.ledger import ProducerOfferings, ReportingProducer
from adcp_reporting_storage import PgReportingLedgerStore, ReportingRowStorageOptionsV1

async with AsyncConnectionPool(dsn, min_size=2, max_size=10) as pool:
    store = PgReportingLedgerStore(
        pool=pool,
        row_storage=ReportingRowStorageOptionsV1(deployment_namespace="prod-us"),
    )
    await store.create_schema()
    producer = ReportingProducer(source=..., offerings=ProducerOfferings(...), store=store)
    await producer.run_worker()
```

Consumer status ingests share an admission limit per PostgreSQL pool. With a
pool of at least two connections, the default permits at most `max_size - 1`
ingest chunks at once, leaving one connection available for status reads. Set
`consumer_status_ingest_limit` on `PgReportingLedgerStore` to use a smaller
limit, and `consumer_status_admission_timeout` to control how long a queued
chunk waits before returning the retryable `REPORTING_STATUS_UNAVAILABLE` code.
Stores sharing a pool must use the same ingest limit. The default admission
timeout is 3 seconds; the request processing deadline still applies while a
chunk waits. A size one pool cannot reserve a read connection.

The host change feed exposes a snapshot hold on `ReportingChangesPageV1.stalled_by_snapshot`
when committed changes are waiting behind PostgreSQL's cluster-wide snapshot
`xmin`. The state includes `xmin`, `xmin_age` in transaction IDs, the withheld
count and oldest change age, and the holder's transaction age and backend
details when `pg_stat_activity` exposes them. The page's cursor stays at its
safe position until the hold clears. A page reports `stalled_by_snapshot` only
when its diagnostic confirms a withheld change. Each account or deployment
scope and normalized kind set has a one-minute cooldown measured from probe
completion, including failed probes. The store tracks at most 1,024 scopes in
the order they last completed a probe. A short page refreshes its scope's last
poll time, even when it cannot probe. A scope without a slot probes only when
fewer eligible scopes precede it than there are free slots among the 64. A
probe takes its slot before awaiting and moves the scope to the end when it
completes. Scopes without a slot expire after more than ten minutes without a
short-page poll. A new scope beyond the tracking limit returns immediately and
emits `reporting_change_feed_snapshot_scope_untracked` through the metric hook.
A skipped probe returns no cached stall state, so `None` does not by itself
prove the feed is caught up. For N scopes, admission is best effort, about
`ceil(N/64) × (60.25 s + P)` for a scope that stays continuously tracked and
keeps returning short pages. P bounds the wait to the next short page or expiry
among competing scopes. Expiry loses queue position. With more than 64 scopes
polled in the same quick order more than 10 minutes apart, later scopes may
never be probed.
The count examines at most 1,000 changes. `withheld_count_at_least=True` means
the reported count is a lower bound.

`PgReportingLedgerStore(snapshot_stall_threshold_milliseconds=60_000)` emits
the `reporting_change_feed_snapshot_stalled` warning after the hold reaches
the threshold. Pass `on_snapshot_stall_metric=record_metric` to receive an
event with the same name. Signals are rate limited once per store per minute
or threshold interval, whichever is longer, without an account label. If the
app role cannot see the holder's transaction start, the warning threshold uses
the oldest withheld change age. A failed diagnostic preserves the page and
emits the rate-limited `reporting_change_feed_snapshot_check_failed` warning.
The whole probe has a 250 ms deadline, its statements have a 100 ms timeout,
and an uncertain connection is discarded. The diagnostic uses one read-only repeatable-read
snapshot for xmin, existence, oldest age, and the bounded count.

## Install

```bash
pip install "adcp-reporting-storage[pg]"            # PostgreSQL stores (psycopg)
pip install "adcp-reporting-storage[pg,gcs]"        # + rows on Google Cloud Storage
pip install "adcp-reporting-storage[pg,s3]"         # + rows on Amazon S3
pip install "adcp-reporting-storage[pg,azure]"      # + rows on Azure Blob Storage
```

`adcp` is a dependency and is installed with it. The cloud providers take a
client you build; the extras only pin the client libraries.

## Compatibility

This package implements the protocols of one `adcp` major and imports a few
private helpers of `adcp.reporting` to do so (`adcp.reporting.ledger._record_rows`,
`_delivery_state`, `status_snapshot`). The column lists those helpers read are
the **storage contract**, numbered on both sides
(`adcp_reporting_storage.STORAGE_CONTRACT`,
`adcp.reporting.ledger.storage_contract.REPORTING_STORAGE_CONTRACT`) and bumped
together whenever the shared layout changes. The dependency floor is the first
`adcp` release of the contract this package implements, so this release
cannot be installed beside an older `adcp`. Forcing it anyway fails at import.
From adcp 10.0.0b7, building a PostgreSQL store also refuses a package of another
contract at startup (`REPORTING_SCHEMA_BEHIND`), naming both versions and the
release to install.

That check is in `adcp`, so it cannot cover releases that predate it:
`adcp` 10.0.0b4 and 10.0.0b5 still resolve beside 0.2.0b0 and fail every
reporting turn with `column "offering_id" does not exist`
([#1763](https://github.com/adcontextprotocol/adcp-client-python/issues/1763)).
Install `adcp>=10.0.0b7` with this release.

| adcp-reporting-storage | storage contract | adcp |
|---|---|---|
| 0.1.0b4+ (SDK 9 line) | 1 | `>=9.0.0,<10` |
| 0.2.0b0 | 1 | `>=9.0.0,<11` (**do not pair with 10.0.0b4+**: 10.0.0b4 and b5 install beside it and fail, b7+ refuse it, [#1763](https://github.com/adcontextprotocol/adcp-client-python/issues/1763)) |
| 0.2.0b1–0.2.0b4 | 2 | `>=10.0.0b4,<11` |
| 0.2.0b5–0.2.0b9 | 3 | first adcp of contract 3 (10.0.0b24) |
| 0.2.0b11–0.2.0b12 | 4 | first adcp of contract 4 (10.2.0); 0.2.0b10 was never published |
| 0.2.0b13+ | 5 | `adcp>=10.3.1,<11` |

`adcp` never imports this package; a test in the main repository enforces that.

### Upgrading a ledger created by 0.1.0b4 or 0.2.0b0

Both `PgReportingLedgerStore.create_schema()` (what `ReliableReportingService`
runs at startup when given `store=`) and `python -m adcp migrate` upgrade an
existing ledger, and **a default rolling update works for the ledger, the
notification outbox and status notifications** (the materializer, production
and status projection extensions still need their earlier-release workers
stopped first, below). The upgrade is an
expand/contract pair:

- **Expand** (migrations `0002` and `0006`, online-safe): `offering_id` is
  added to `reporting_configurations`, `reporting_obligations`,
  `reporting_consumer_statuses` and the managed-delivery tables, with `''` for
  every existing account-level generation and `CHECK (offering_id = '')`. The
  keys and references the earlier release uses keep their names, and the
  widened ones are added beside them. Processes of the earlier release keep
  starting, reading and writing account-level generations (with status
  notifications too) while the new release rolls out, and a rollback works.
  No evidence row is rewritten or dropped. The applied schema versions are
  recorded in `adcp_schema_migrations` (`create_schema()` applies and records
  the ledger's own `0001`–`0003`; `python -m adcp migrate` also applies the
  later ones, which only `postgres_storage` and the notification stores need).
  Each step is transactional, serialized under the reporting schema advisory
  lock, and a no-op when re-run.
- **Contract** (migration `0007`, stopped-worker): run `python -m adcp migrate
  --contract` once every earlier-release reporting process has stopped. Plain
  `python -m adcp migrate` and `create_schema()` never contract, so the former
  is safe as a pre-deploy job. The contracted ledger is exactly a new ledger's
  catalog. Reporting subscriptions need it: before it, recording a
  subscription's generation raises `ReportingUpgradeNotContractedError` (code
  `REPORTING_UPGRADE_NOT_CONTRACTED`). After it, the earlier release cannot
  start against the ledger, so rolling back means restoring the backup.
- **Issue events** (migration `0008`, additive): `python -m adcp migrate` adds
  `reporting_issue_events`, the outbox the issue observer reads (#1258), even
  while the contract step waits. It is one new table and its indexes, so
  earlier-release processes keep running beside it; they record no issue
  events for their own transitions.
- **All-media-buys scope** (migration `0009`, additive): adds
  `reporting_configurations.media_buy_scope` (default `media_buy_ids`) and the
  nullable `reporting_obligations.coverage` (the per-buy coverage partition).
  The columns live in the idempotent ledger DDL, so `create_schema()` installs
  them too. Storage contract 3. Earlier-release processes keep running beside
  the columns for exact-scope generations only. **Do not admit any
  `all_media_buys` generation until every reporting process is on storage
  contract 3**: an earlier-release process reads such a generation as an exact
  empty scope and permanently commits zero-buy obligations for it.
  `ReliableReportingService` refuses `all_media_buys` until you pass
  `admit_all_media_buys=True`; set it only after the fleet is upgraded.

`postgres_storage(...)` starts on a ledger whose only pending migration is the
contract step. A new ledger is created contracted. A ledger that 0.2.0b1 or
0.2.0b2 already widened in place counts as contracted. The materializer,
production and status projection extensions still widen their own tables when
the new release starts: stop their earlier-release workers first. See
[Deploying the upgrade](https://github.com/adcontextprotocol/adcp-client-python/blob/next/docs/reporting-ledger-migration.md#deploying-the-upgrade).

A ledger written by 0.1.0b5 (the `(xid, seq)` account change feed, 255-character
row binding IDs, the orphan collector fence) upgrades the same way, with no
further migration: `create_schema()` re-applies the change-feed and row-storage
DDL when those options are on. See
[Upgrading a ledger that 0.1.0b5 wrote](https://github.com/adcontextprotocol/adcp-client-python/blob/next/docs/reporting-ledger-migration.md#upgrading-a-ledger-that-adcp-reporting-storage-010b5-wrote)
for the account horizon a 0.2.0b0–b2 interlude leaves behind.

### Booting beside running workers

Every store's `create_schema()` first reads the catalog under the reporting
schema advisory lock in shared mode. No worker takes that lock, so the check
never waits on or blocks a worker; it only waits out an install, migration or
empty-ledger replacement in progress. When the schema already holds exactly
what the store's DDL installs (on a ledger created by any of these installers,
or upgraded by `python -m adcp migrate`), no DDL runs and no table lock beyond
ACCESS SHARE is requested. A no-op `CREATE INDEX IF NOT EXISTS` still takes
SHARE and `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` still takes ACCESS
EXCLUSIVE, so a boot can run beside workers that are serving traffic.

Otherwise the store takes the schema lock exclusively and then every reporting
table lock before any DDL, status tables first (the order account writers
already use). That acquisition is bounded to half of `deadlock_timeout`, and
the DDL then runs with a `lock_timeout` of at most 5 seconds, so no request
waits in a lock queue that readers would form behind. On contention it
releases everything and retries with jittered backoff, for up to 60 seconds,
and then raises `LockNotAvailable`. `python -m adcp migrate` and the
empty-ledger replacements take their table locks in the same order, also
under a short `lock_timeout`. If you add your own index or other object to a
reporting table, boots take the locking path again.

## Versioning

0.x: breaking changes may land in a minor release, each with a migration note in
[CHANGELOG.md](CHANGELOG.md). The package reaches 1.0 when the storage layout
shared with the JavaScript SDK (`@adcp/reporting-storage`) is declared stable.

## Unpublished tags

`adcp-reporting-storage-v0.1.0-beta.2` and `-beta.3` exist on GitHub but were
never published to PyPI: their release commits failed `main` CI, which the
publish workflow requires. 0.1.0b4 contains both. Install 0.1.0b4 or later.

## Documentation

The guides live in the repository: [Reliable Reporting service](../../docs/reliable-reporting-service.md),
[row storage](../../docs/reporting-row-storage.md), [ledger migrations](../../docs/reporting-ledger-migration.md),
[caller-ownership migration](../../docs/reporting-caller-ownership-migration.md),
and the [migration note for the 9.0 split](../../docs/reporting-storage-package-migration.md).
