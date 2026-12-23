# Reporting row storage

By default `PgReportingLedgerStore` keeps every revision row in `reporting_revision_rows`, one JSONB value
per row. At pulse cadence that keeps bulk report bytes in the transactional database, and a JSONB value does
not preserve the canonical bytes a digest was computed over.

Row storage is the shared SDK persistence layout from
[adcontextprotocol/adcp#7996](https://github.com/adcontextprotocol/adcp/pull/7996), tracked here in
[#1457](https://github.com/adcontextprotocol/adcp-client-python/issues/1457). The JavaScript SDK reads and
writes the same tables and the same bytes, so chunks written by either SDK verify in the other.

## Enable it

```python
from adcp_reporting_storage import PgReportingLedgerStore, ReportingRowStorageOptionsV1

store = PgReportingLedgerStore(
    pool=pool,
    row_storage=ReportingRowStorageOptionsV1(deployment_namespace="prod-us"),  # or row_storage=True
)
await store.create_schema()  # applies reporting_row_storage.sql and registers the binding
```

If you manage DDL outside the SDK, apply `adcp/reporting/ledger/reporting_row_storage.sql` after the ledger
migration (PostgreSQL 13 or later) and call `await store.ready_row_storage()` on boot. `ready_row_storage` checks
the installed objects against `required_row_storage_schema.json` and refuses drift with
`STATE_UNAVAILABLE`.

Two SDKs sharing one database must use the same `deployment_namespace`; a binding registered under another
namespace is refused with `UNSAFE_BINDING`.

**A ledger database has exactly one writer SDK.** Python and JavaScript can read each other's chunks (that is what the
interop test proves), but mixed-SDK *writers* on one account are not supported. Each SDK serializes an account's commits
under its own advisory lock key, so a Python append and a JavaScript append to one account can interleave: with a reader
that orders by `seq` alone, the slower commit's lower `seq` is skipped for good. Account readers of the shared change
feed now also read only changes older than every in-flight transaction (see the feed section), which removes that skip,
but the two SDKs still keep separate obligations, revisions and tombstones, so the supported topology stays one writer
SDK per database.

To install everything this guide uses while developing: `pip install -e '.[dev,pg,reporting-gcs,reporting-s3,reporting-azure]'`
(the `pg` extra provides psycopg).

## What changes

- New revisions store their rows as canonical JSONL chunks: `JCS(row)` followed by `\n`, in 500-row segments
  and chunks of at most 10,000 rows or 8 MiB. Chunk bodies are `BYTEA` in `adcp_reporting_chunk_bodies`,
  content-addressed per obligation, and the database checks each body's digest.
- `read_revision_rows` verifies every segment it releases against digests committed in PostgreSQL, and verifies
  the chunk manifest against the row set's committed `row_manifest_sha256`. It reads only the segments a page
  needs. A missing body is `ROWS_UNAVAILABLE`, a mismatch is `ROWS_INTEGRITY_FAILED`, and neither is ever
  reported as an empty page. Rows retired by retention read like an unknown revision.
- Reads work on both forms, with or without the write option: a revision with a row set reads from its chunks, and
  one without reads from the legacy table.
- Rows must stay inside the portable number domain: finite numbers and integers within +-(2^53 - 1). Put
  larger integers in strings. Reading accepts any RFC 8785 number.

## Layout notes

`adcp_reporting_row_sets` is the side table that records where a revision's rows live.
Neither Python nor fixed releases of JavaScript `@adcp/reporting-storage` create a foreign key from
`obligation_id` to the JavaScript core ledger. Python obligations live in `reporting_obligations`, not
`adcp_reporting_obligations`. If an older JavaScript migration created the table first, `ready_row_storage`
refuses with the constraint name and a schema-qualified, quoted statement to remove it. Apply JavaScript
migration 0011, or remove the foreign key before running readiness again. For the default constraint name:

```sql
ALTER TABLE adcp_reporting_row_sets
    DROP CONSTRAINT "adcp_reporting_row_sets_obligation_id_fkey";
```

Run this in the ledger schema. Use the exact statement from the refusal if the schema or
constraint has a different name. This removes the cross-SDK foreign key; row integrity
continues to be verified against the stored digests.

A revision written before protocol-shape control totals (see the release notes) has a binding over `{name, value}`
pairs. Its row set records the rows-only digest profile `rows_v1`, and its pair binding is verified against the
stored bytes on a full read.

## Migrating legacy inline rows

Revisions written before you enabled row storage keep their rows in `reporting_revision_rows` and keep reading
through it. To move them into verified chunks, run the resumable migration in bounded batches. Each revision
migrates in its own transaction under the account lock, so a batch never holds the lock longer than one revision.

```python
cursor = None
while True:
    batch = await store.migrate_inline_rows(limit=100, cursor=cursor)
    if batch.quarantined:
        log.warning("unverifiable inline rows: %s", batch.quarantined)
    cursor = batch.cursor
    if cursor is None:
        break
```

A revision is migrated only if its inline rows, re-canonicalized, reproduce its committed
`revision_content_sha256` (a retained pair-hashed revision is proven under the algorithm it was written with), the
ordinals are contiguous and the row count matches. Anything else is **quarantined**: recorded in
`adcp_reporting_row_quarantine`, reported in `batch.quarantined`, never rewritten, and refused by every read with
`ROWS_INTEGRITY_FAILED`. Investigate it as damaged evidence; the inline rows are left exactly as found.
Inline rows are not deleted by migration.

Once a pass finishes with no cursor, stop every writer that predates chunked rows and retire the legacy table:

```python
await store.retire_legacy_inline_rows()  # ROWS_MIGRATION_INCOMPLETE while any revision is unaccounted for
```

This **renames** `reporting_revision_rows` to `adcp_reporting_legacy_revision_rows_v0`. It never truncates the
table, so a binary that predates chunked rows fails closed (its insert hits a missing table) instead of writing rows
nobody reads. `create_schema` does not recreate the retired table, and the schema checks for notifications and the
materializer accept the renamed table. The archive keeps every inline row, including quarantined revisions' rows;
drop it yourself once you no longer need it. Reclaiming the space of the original table needs the drop.

Upgrade note: the pre-ownership `migrate_legacy_reporting` and `backfill_legacy_reporting` operator APIs write to
`reporting_revision_rows`, so run them before retiring it.

## Object storage bindings

Rows can live in object storage instead of PostgreSQL. A binding is defined in host code, which makes the
configuration the allowlist: the database records which binding each revision used and its identity digest, but it
can never point reads or writes at a destination the host did not configure.

```python
from adcp_reporting_storage import (
    PgReportingLedgerStore,
    ReportingObjectRowBindingV1,
    ReportingPostgresRowBindingV1,
    ReportingRowStorageOptionsV1,
    create_filesystem_reporting_row_object_provider_v1,
)

store = PgReportingLedgerStore(
    pool=pool,
    row_storage=ReportingRowStorageOptionsV1(
        deployment_namespace="prod-us",
        bindings={
            "inline": ReportingPostgresRowBindingV1(),
            "reports": ReportingObjectRowBindingV1(
                provider="filesystem", location={"root": "reports"}, prefix="adcp-rows", compression="gzip"
            ),
        },
        providers={
            "filesystem": create_filesystem_reporting_row_object_provider_v1(
                roots={"reports": "/var/lib/adcp/rows"}
            )
        },
        select_row_binding=lambda s: "inline" if s.content_size_bytes < 256 * 1024 else "reports",
    ),
)
await store.create_schema()
```

- Each chunk is one object, written create-only. An object already at a planned key is adopted only when its bytes
  decode to the exact chunk; otherwise the commit fails with `CONTENT_CONFLICT`.
- Keys always start with `{prefix}/{namespace_key}/` and use a hashed account segment, never a raw account ID.
  Templates may use the placeholders in `REPORTING_ROW_KEY_PLACEHOLDERS` and must include `{content_sha256}`,
  `{chunk_index}` **and `{revision_key}`**, so no two row sets name the same object key. This is validated when the
  store is configured and again at readiness, failing closed with `INVALID_INPUT` (`row binding <id>: ...`). A binding's
  identity includes its template, so a custom template without `{revision_key}` must be added under a **new** binding
  ID. Keep the old definition configured with `read_only=True` while rows reference it: a read-only binding is exempt
  from the requirement (its template is otherwise validated), is never selected for new writes (a write through it
  fails with `UNSAFE_BINDING`, never `INVALID_INPUT`, which would read as bad rows), is not part of the binding
  identity, and is still used for reads and retirement. Rows already written stay readable at their recorded
  `object_ref`; reads never re-render a key. Keep a retired binding configured while revisions still reference it.
- **Identifiers you choose are AdCP-bounded.** A binding ID and a binding's `credential_ref` (and the keys of a
  provider's `clients` map) are 1 to 255 characters of `A-Za-z0-9_.:-`, the bound `reporting_revision_id`,
  `resource_ref` and `destination_ref` use (`REPORTING_ROW_BINDING_ID_MAX_LENGTH` and
  `REPORTING_ROW_CREDENTIAL_REF_MAX_LENGTH` in `adcp_reporting_storage.ledger.row_storage_object`). They were capped at
  128, so an ID derived from an AdCP destination reference could be refused for no protocol reason. A longer or
  malformed value fails `INVALID_INPUT` at configuration with the bound named (a long ID is truncated in the message,
  never echoed whole). The `adcp_reporting_row_bindings` `CHECK` is the same bound.
- **`{period_date}` is AdCP's `YYYY-MM-DD`**: the calendar date of the period start in the period's
  `source_timezone`, as one path segment (a period starting `2026-10-01T00:00:00Z` in `America/Los_Angeles` is
  `2026-09-30`). It fails closed (`INVALID_INPUT`) on a missing, unknown or non-IANA timezone and never assumes UTC;
  a period with no start renders `undated`. A rendered key is bounded at AdCP's 1024-character `object_ref`, and a
  provider's native version at the 1024-character `native_version_ref`. The default key template is unchanged, so
  binding identities stay valid.
- **Upload before the ledger transaction.** `ReportingProducer` stages every object-bound revision first
  (`store.stage_revision_rows`), so a slow store never holds the account lock or a transaction. If you call
  `commit_revision` yourself for an object-bound revision, call `stage_revision_rows` first; `commit_revision`
  refuses to upload inside a ledger transaction.
- An upload runs only while the configuration's worker lease outlives `write_deadline_seconds` (default 30) plus five
  seconds, so a producer needs a lease above 35 seconds (the default is 60). A fenced write intent records every
  object the upload created, and the ledger commit closes the intent in the same transaction; if a sweep or another
  writer got there first, the commit fails and no header is written. Objects of an upload that never committed are
  left for the intent sweep. The lease is read from the database, but it is set from the producer's clock, so keep
  clocks in sync.
- Rows that are byte-identical to a live row set in the same obligation are stored once: the new revision gets its
  own header and binding and references the existing chunks (`rows_shared_from_row_set_id`), so an unchanged pulse
  uploads nothing.
- Every read verifies the stored bytes against the recorded physical digest before decompressing, then verifies
  segments and the revision binding. A missing object is `ROWS_UNAVAILABLE`; different bytes are
  `ROWS_INTEGRITY_FAILED`.
- **The filesystem provider is for development and single-host deployments only.** It exists so tests and local runs
  need no cloud account; it has no replication or durability story beyond the host's disk, and its native version
  needs a filesystem with sub-second timestamps. Use a cloud provider in production.
- The filesystem provider records each write as `inode:birth_ns:mtime_ns:size`, the format the JavaScript provider
  uses, stamping a random sub-millisecond mtime on every write. It needs a filesystem with sub-second mtime and,
  ideally, birth time (ext4, XFS, APFS, NTFS). The `write-unique-version` conformance check fails on a coarse
  filesystem, which means the filesystem is wrong, not the code.
- A commit that adopted an object another row set created locks it and proves it unchanged inside the ledger
  transaction without downloading it: a provider's optional `stat(ReportingRowObjectStatInputV1, context)` returns
  the exact native version it resolved and its stored `size_bytes`, or `None`. Native versions are write-unique, so
  the same version at the recorded size is the same bytes, which were verified when the object was uploaded or
  adopted. A provider without `stat` falls back to reading the whole object and comparing its digest. Every bundled
  provider implements `stat`, and the conformance suite checks it (`version-pinned-stat`).
- Custom providers implement `ReportingRowObjectProviderV1`. Run
  `run_reporting_row_object_provider_conformance_v1(provider, location=..., prefix=...)` against a dedicated test
  prefix before using one.

### Cloud providers

Cloud providers wrap official clients that the host constructs with its own credentials, so the extras only need to
be installed where those clients are created: `pip install 'adcp-reporting-storage[gcs]'`, `'adcp-reporting-storage[s3]'` or
`'adcp-reporting-storage[azure]'`. A binding's `location` holds only non-secret coordinates, and its optional
`credential_ref` names one of the clients you injected; an unknown reference fails `UNSAFE_BINDING`. Provider errors
surface only as stable `ReportingRowStoreError` codes. Row buckets are separate from Managed Delivery buckets. A
native version always identifies exactly one write, and every read and delete is pinned to it. An ETag is never
enough, because an identical upload re-created at the same key has the same ETag and a delayed delete would remove
the replacement.

**Google Cloud Storage** (`adcp_reporting_storage.ledger.row_storage_gcs`):

```python
from google.cloud import storage
from adcp_reporting_storage.ledger.row_storage_gcs import create_gcs_reporting_row_object_provider_v1

gcs = create_gcs_reporting_row_object_provider_v1(
    storage=storage.Client(),  # keyless credentials: workload identity or ADC
    clients={"tenant-eu": eu_client},  # optional, selected by credential_ref
)
# ReportingObjectRowBindingV1(provider="gcs", location={"bucket": "acme-adcp-rows"}, prefix="adcp-rows")
# providers={"gcs": gcs}
```

- Writes are single-request uploads with `if_generation_match=0` and a declared MD5. The recorded native version is
  the object generation. Reads request raw stored bytes, so GCS never transcodes them.
- The probe requires uniform bucket-level access and enforced public access prevention. Versioning, soft delete and
  retention policies are allowed. A lifecycle `Delete` rule that can match live objects under the binding prefix
  (no `matchesPrefix`, or one that overlaps it) is refused; rules limited to noncurrent versions are allowed. Keep
  retention-driven deletion in the ledger, not in bucket lifecycle.
- The client needs `storage.buckets.get` for the probe plus object create, get and delete.

**Amazon S3 and S3-compatible stores** (`adcp_reporting_storage.ledger.row_storage_s3`):

```python
import boto3
from adcp_reporting_storage.ledger.row_storage_s3 import create_s3_reporting_row_object_provider_v1

s3 = create_s3_reporting_row_object_provider_v1(client=boto3.client("s3", region_name="us-east-1"))
# ReportingObjectRowBindingV1(provider="s3", location={"bucket": "acme-adcp-rows", "region": "us-east-1"}, ...)
```

- **Bucket versioning is required.** Writes use `put_object` with `IfNoneMatch="*"` (a 409 is retried once). The
  recorded native version is the write-unique `VersionId`; reads pin it, and a delete confirms the exact version
  with `head_object` first, then deletes that version, which removes it permanently without a delete marker. The
  probe refuses any bucket whose versioning status is not `Enabled`, and a write that returns no `VersionId`.
- Endpoint, region, credentials and path style come only from the client you inject; `location` accepts just `bucket`
  and an optional `region`, which the probe checks against the client.
- **Bound the client's own timeouts.** botocore takes timeouts from the client's `Config`, not per call, and the
  call budget cannot stop a thread already blocked on a socket. The probe therefore refuses a client whose
  `connect_timeout` or `read_timeout` is `None` or non-positive. botocore's defaults (60 seconds each) pass; set
  tighter values with `botocore.config.Config(connect_timeout=..., read_timeout=...)`. GCS and Azure carry the budget
  into each call as `timeout=` instead.
- S3-compatible stores may ignore `If-None-Match`, so the probe writes a probe key under the binding prefix twice and
  requires the second write to fail with 412, then deletes it. It also refuses missing or inaccessible buckets, a
  bucket policy reported as public, and enabled lifecycle `Expiration` rules that can match the prefix.
- The client needs `s3:ListBucket`, `s3:GetLifecycleConfiguration`, `s3:GetBucketVersioning`, object put and get,
  `s3:GetObjectVersion` and `s3:DeleteObjectVersion`. `s3:GetBucketPolicyStatus` is optional.

**Azure Blob Storage** (`adcp_reporting_storage.ledger.row_storage_azure`):

```python
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from adcp_reporting_storage.ledger.row_storage_azure import create_azure_blob_reporting_row_object_provider_v1

azure = create_azure_blob_reporting_row_object_provider_v1(
    client=BlobServiceClient("https://acmerows.blob.core.windows.net", credential=DefaultAzureCredential())
)
# ReportingObjectRowBindingV1(provider="azure_blob", location={"account": "acmerows", "container": "rows"}, ...)
```

- **Blob versioning is required** on the storage account. Writes are block-blob uploads with `If-None-Match: *`;
  the recorded native version is the write-unique `version_id`, and a delete removes the base blob when it is still
  that version, then the version itself. The probe refuses containers that allow anonymous read access or that do
  not enforce create-only writes, and a write that returns no `version_id`.
- The client you inject must belong to the binding's `account`.

## Retention

Two maintenance operations keep row storage bounded. Both are safe to run from any worker on a schedule, in bounded
batches; neither runs on its own, so schedule them next to your producer.

```python
await store.sweep_row_write_intents(limit=100)  # abandoned uploads
await store.prune_expired_row_sets(limit=20)  # periods past their retention window
```

**Intent sweeps** resolve uploads whose ledger commit never happened (a crash, a lost lease, a numbering conflict).
An expired write intent moves to `sweeping` under the account lock, so no writer can commit against it. Only the
objects that upload *created* are then deleted, at their recorded native versions. Adopted objects are never recorded
as created, and any object a committed chunk references is skipped. A sweep that cannot delete leaves the intent for
the next pass and reports a stable, secret-free code per failed intent in `causes` (`(row_set_id, code)`), so a
scheduled sweep that keeps failing is diagnosable. Intents of bindings this host does not configure are not this
host's to sweep; they are counted in `skipped_unconfigured` and left for the host that does.

**Row pruning** retires one period's row bytes at a time, in an ordered, resumable sequence:

1. Under the account lock, live row sets become `pruning`. Reads of those revisions now answer `REVISION_NOT_FOUND`,
   exactly like an unknown revision, never as an integrity failure.
2. The period's recorded object versions are deleted outside any transaction. A failure leaves the period `pruning`
   with every locator intact and the next pass resumes.
3. Under the account lock, chunk manifests and PostgreSQL bodies are deleted and the row sets become `pruned`.

A period qualifies once the later of its period end and its newest revision or adjustment is older than
`max(status_retention_days, ledger_record_retention_days)`, and no materializer work is pending for it. The default
`ledger_record_retention_days` is the generation's `status_retention_days`; a shorter value is ignored, because a row
retention shorter than the advertised window is non-conformant.

Python keeps revision headers and their records. Record retirement refuses periods with protected reconciliation
or audit evidence, so production periods carrying those records remain retained; row-byte pruning still runs.
A pruned row set
stays as a small marker that makes reads answer as expired; the records are already outside the status projection,
whose horizon excludes periods past retention. Versioned buckets, soft delete and retention locks are allowed as
backstops, but a `pruned` period is not "erased" while they keep the old bytes.

## The object lock contract

The per-object advisory lock is kept only where nothing else orders the two sides, in the contract the JavaScript SDK
shares ([adcp-client#3606](https://github.com/adcontextprotocol/adcp-client/pull/3606)). The lock text is
`adcp-reporting-object:` + binding ID + `:` + object ref, passed to `pg_advisory_xact_lock(hashtextextended(text, 0))`,
so a Python deleter and a JavaScript adopter agree in one database.

1. **No lock:** retirement, the intent sweep and a commit that adopts an object its own intent recorded. Per object, one
   statement checks that no `live` or `unavailable` row set outside the operation names the same binding, `object_ref`
   and `native_version_ref`, and no `open` intent in the binding lists it in `created_objects` (both the current and the
   pre-alignment `objectKey` / `nativeVersion` spellings are read); then the exact version is deleted. No transaction or
   pooled connection is held across the provider delete.
2. **A commit** takes the account lock and closes its intent with `DELETE ... WHERE owner_token = ... AND state =
   'open' RETURNING created_objects` (no row fails `STATE_UNAVAILABLE`). For each adopted object whose
   `(object_ref, native_version_ref)` is **not** in the returned list it takes its binding's object lock, in object-ref
   order. It then proves every adopted object with a version-pinned `stat` (a full read when the provider has none)
   before inserting the chunk rows.
3. **The orphan collector** locks every binding's key for the object (configured plus registered, sorted by binding
   ID), repeats the reference check across all bindings under those locks, then deletes. It is the only locked delete.
4. Lock order: the account lock, then object locks. Native versions must be write-unique (the conformance suite's
   `write-unique-version`).

Why this is safe without the lock: the account lock orders commits, retirement phase 1, intent takeover and the sweep
claim; `pruning` is committed under it before any delete, and `pruning` row sets neither count as references nor can be
shared; an intent moves `open -> sweeping` against the commit's `DELETE ... WHERE state = 'open'`, in the same transaction
as the chunk insert, so a reader sees the open intent or the chunk rows, never neither; deletes name an exact native
version; and every writable key includes `{revision_key}`, so one row set alone can name it. **Precondition (documented,
not enforced):** two writable bindings must not share one bucket and prefix, because the reference check is per binding
outside the collector.

## Orphaned objects: the opt-in listing collector

The intent sweep deletes only what an intent lists, so it cannot see three cases: an upload whose `PUT` succeeded before
the intent recorded it, intents for a binding no running host configures, and intents lost to a database restore.
`collect_orphaned_row_objects` covers them by listing, and it is **off unless you ask for it**. It mirrors the
JavaScript SDK's collector and fence ([adcp-client#3291](https://github.com/adcontextprotocol/adcp-client/pull/3291),
[#3593](https://github.com/adcontextprotocol/adcp-client/pull/3593)); the design record is
`specs/shared-sdk-persistence-proposal.md` section 4.2.

```python
from adcp_reporting_storage import ReportingOrphanCollectionOptionsV1

store = PgReportingLedgerStore(
    pool=pool,
    row_storage=options,
    # Start with dry_run=True and read the candidates in the task result. A real pass needs the
    # acknowledgement below.
    orphan_collection=ReportingOrphanCollectionOptionsV1(acknowledge_exclusive_namespace=True),
)
# or, from your own scheduler:
result = await store.collect_orphaned_row_objects(dry_run=True)
```

It lists each configured object binding under `{prefix}/{namespace_key}/` and deletes an object only when **all** of
these hold:

1. Its key is a well-formed row object (`.jsonl` or `.jsonl.gz`, the grammar `render_reporting_row_object_key_v1`
   produces, no `.` or `..` segment) under that prefix. Anything else, or anything a provider returns outside the
   prefix, is dropped and counted as `foreign`; `delete_objects` independently refuses keys outside the owned prefix.
2. It was written more than `min_age_seconds` ago (default 7 days, **minimum 1 day**, against a write deadline of at
   most 10 minutes). An unreadable or non-RFC 3339 write time counts as young. Providers report the later of creation
   and modification time.
3. A version- and binding-blind pre-check finds no chunk of a not-yet-`pruned` row set and no write intent (any state,
   old or new JSON keys) naming the key. Two bindings can share a bucket and prefix (a retired `read_only` binding kept
   next to its successor), so the check is not scoped to the collecting binding.
4. Under the per-object advisory lock of **every** binding, taken in a fixed order so the delete is serialized with an
   adoption through any of them (see [the object lock contract](#the-object-lock-contract)), no `live` or `unavailable` row set references that exact version and no open intent
   created it. The provider then deletes that exact version.

`read_only` bindings are skipped unless `include_read_only`. `dry_run` deletes nothing and reports up to 1000
`candidates`. Deleting requires `acknowledge_exclusive_namespace=True` (a dry run does not). `deleted` counts delete
requests that found nothing referenced; an object another host removed first still counts. A delete that fails is
counted and the pass moves on, and is retried on the next full listing; a listing failure retries the same page.

**Providers.** A provider gains an optional `list` (`ReportingRowObjectListInputV1` in, a page of
`ReportingRowObjectListEntryV1` out: `object_ref`, `native_version_ref`, `size_bytes`, `created_at`), implemented by the
filesystem, GCS, S3 and Azure Blob providers (on versioned stores it lists noncurrent versions too and never delete
markers). `run_reporting_row_object_provider_conformance_v1` checks it when present and then returns a `list` entry, so
code that compares the whole list must expect it. A provider without `list` keeps working; its binding is reported
`unsupported`. `list` must be read-after-write consistent for keys `put_if_absent` returned: the fence below reads the
newest claim by listing. The filesystem provider's `list` reads and sorts each directory in full and neither lists nor follows symlinks, so it is
for tests and single hosts.

**Budget and resumability.** `limit` bounds the objects examined per binding per pass; a page cap bounds empty pages; a
repeated page token or an oversized page fails the binding instead of looping; a failure on the first page of a resumed
cursor drops the cursor so it cannot wedge. Pass `result.cursors` back as `cursors` and `result.completed` as
`skip_bindings`. As a store option, `interval_seconds` (default one day) spaces full listings, a listing that does not
finish within `limit` continues on every pass, and the position lives in the process, so a restart begins a new
listing.

### The clone fence

A clone or point-in-time restore of the ledger database shares the live database's installation identity, namespace
key and configuration, **including `acknowledge_exclusive_namespace`**, but sees an older set of references, so its
collector would delete the live database's newer objects once they pass the age threshold. A real pass is therefore
fenced:

- **Fence.** `{prefix}/{namespace_key}/_collector-fence/{epoch:016d}.json`: one create-only object per epoch,
  `{v, namespace_key, epoch, token, previous_token, claimed_at}`, the bytes the JavaScript SDK writes. The highest epoch
  is the current claim. The database records its last `(epoch, token, previous_token)` in
  `adcp_reporting_orphan_collector_fences`, keyed by a hash of provider, location, prefix and namespace key, so
  bindings that reach the same bucket and prefix share one fence.
- **Claim.** A real pass takes a session advisory lock, proceeds only if the bucket's highest epoch is exactly the
  recorded claim, commits the intent for `epoch + 1` under a fresh token, writes that object create-only, verifies the
  token at the key and prunes all but the predecessor. It holds the lock through the write, so a sibling host of the
  same database cannot interleave, and it does this before the first delete. A claim holds one pool connection across
  the object-store reads and write.
- **Check.** The fence is read again before the first delete of every page and every 25 deletes within one. Any
  mismatch stops the pass; `deleted` keeps what went before.
- **Refusal.** A refused binding has `status == "fenced"` and `fence` (`cause`, `detail`, `fence_epoch`,
  `recorded_epoch`); the result lists it in `fenced`. Causes: `claimed_elsewhere`, `fence_advanced`, `token_mismatch`,
  `fence_missing`, `fence_regressed`, `fence_unreadable`, `claim_lost`, `migration_required`. Everything unexpected
  fails closed, including a fence-directory listing in which the provider left out an entry it could not address (it could be
  the newest claim). A provider or database error is `failed`, not `fenced`. `dry_run` reads the fence without claiming it
  and reports fenced bindings too.
- **Crash safety.** The intent commits before the object is written. A crash between the two leaves the database one
  epoch ahead of the bucket with the matching previous token; the next pass finishes the claim under a **fresh** token,
  so a copy taken in that window cannot adopt the same token as the original.
- **Takeover.** After a restore, or when the previous owner is gone, `await store.take_over_orphan_collector_fence(
  acknowledge_previous_owner_gone=True)` claims `max(epoch) + 1` and supersedes every older object and version,
  including a damaged chain. It refuses without the acknowledgement. Stop the previous owner's collector first: a pass
  already running notices the new epoch at its next check, at most 25 deletes later.

Known limits. **First claim wins:** nothing in a database distinguishes a copy from the original until one of them
claims, so a clone that collects before the original has run a pass since the copy claims first and the original is
fenced (and reported). The clone still cannot delete an object the original wrote after the copy until it is
`min_age_seconds` old. **Claim from the live database first** when you roll this out: one real pass, or a takeover.
The fence needs write access to each collected binding (a `read_only` binding collected with `include_read_only`
included), and a lifecycle rule must not expire `_collector-fence/`.

**Rollout.** The fence table is created by `reporting_row_storage.sql` (`create_schema`), outside the required-schema
manifest, so a deployment that never enables the collector needs nothing from it. Until it exists a pass reports every
binding `fenced` with `migration_required`, a dry run included, and deletes nothing. Python supports one writer SDK per
ledger database; if a JavaScript deployment shares the database, claim from one SDK only.

## Stored names follow AdCP

Stored values use the names and bounds AdCP already defines (`reporting-file-manifest.json`,
`reporting-file-entry.json`). `create_schema` (or applying `reporting_row_storage.sql`) migrates a database created
by an earlier release in place, idempotently, under both SDKs' migration advisory locks; stop older writers first.

| Before | After | Meaning |
| --- | --- | --- |
| `adcp_reporting_row_chunks.object_key` | `object_ref` (1 to 1024 characters) | decoded, destination-relative object key |
| `adcp_reporting_row_chunks.native_version` | `native_version_ref` (1 to 1024 characters) | provider-native immutable version |
| `adcp_reporting_row_chunks.physical_byte_count` | `size_bytes` | stored object size, after compression |
| `adcp_reporting_row_chunks.byte_count` | `canonical_size_bytes` | uncompressed canonical bytes; the digest-pinned manifest value |
| `adcp_reporting_row_sets.canonical_byte_count` | `content_size_bytes` | size of the content `content_sha256` covers (a revision's includes the envelope, so it is not the sum of its chunks) |
| `adcp_reporting_row_sets.encoding` | `format` = `jsonl`, `algorithm` = `adcp_jcs_rows_v1` | `adcp_jcs_rows_v1` names the per-row RFC 8785 canonicalization |
| `adcp_reporting_row_bindings.row_binding_id` `CHECK` `{1,128}` (unnamed) | `{1,255}`, named `adcp_reporting_row_bindings_row_binding_id_bounds` | AdCP's identifier bound; `credential_ref` is bounded the same in code (it lives in `operational_config`) |

In Python: `ReportingRowChunkLocatorV1` has `object_ref`, `native_version_ref` and `size_bytes`; provider inputs take
`object_ref` and `native_version_ref`; `ReportingRowBindingSelectionInputV1.content_size_bytes` replaces
`canonical_byte_count`; `REPORTING_ROW_ENCODING_V1` is replaced by `REPORTING_ROW_FORMAT_V1` and
`REPORTING_ROW_ALGORITHM_V1`. Manifest JSON field names (`byte_count`, `byte_offset`) are digest-pinned and did not
change, and no digest changed: the format and algorithm tokens feed none. Open write intents record
`{"object_ref", "native_version_ref"}`; the sweep and the reference check also read the earlier `objectKey` /
`nativeVersion` spelling, for a writer still running during a rolling upgrade.

Widening `row_binding_id` drops the original unnamed `{1,128}` `CHECK` (found through `pg_get_constraintdef`) and adds
the named `{1,255}` one, only when the database still has the old one, so a current schema changes nothing and no data
migrates; the two tables that reference the ID hold it by foreign key only. A host-customised constraint of another
shape is left alone. The startup catalog check requires the new constraint, so an application upgraded before
`create_schema` runs fails closed with `STATE_UNAVAILABLE` naming `adcp_reporting_row_bindings_row_binding_id_bounds`,
and an older binary fails closed against an upgraded database (it requires the original constraint name): stop older
writers first. The JavaScript SDK makes the same change with the same constraint name
([adcp-client#3595](https://github.com/adcontextprotocol/adcp-client/pull/3595)).

The migration does not rewrite recorded object keys. Objects written before the upgrade keep their recorded
`object_ref` (rendered under the old UTC `yyyy/MM/dd` layout), so reads, retention and deletes keep working; new writes
render the new key. It refuses, naming the count and rolling back, a database that already holds a key or version
outside AdCP's 1 to 1024 characters. `ReportingRowBindingMismatchError` (an `INVALID_INPUT`) is the typed signal that
rows do not reproduce their committed binding; callers no longer read the message.

## Interoperability with the JavaScript SDK

Both SDKs read and write the same `adcp_reporting_row_*` tables and the same canonical bytes, so chunks written by
either verify in the other. Three things must match between the two deployments:

- **The same `deployment_namespace`** (and therefore the same installation identity) on both sides, or the binding is
  refused with `UNSAFE_BINDING`.
- **The same binding definitions.** A binding's identity digest is `sha256(JCS([kind, provider, identity_config]))`
  over the names the JavaScript SDK uses (`location`, `prefix`, `keyTemplate`), so an object binding that differs in
  location, prefix or key template is a different binding and is refused rather than silently redirected.
- **No foreign key from shared row sets to the JavaScript core ledger.** Fixed JavaScript `@adcp/reporting-storage`
  releases do not create it, regardless of migration order. On an existing database created by an older release,
  apply JavaScript migration 0011 or run
  `ALTER TABLE adcp_reporting_row_sets DROP CONSTRAINT "adcp_reporting_row_sets_obligation_id_fkey";`
  in the ledger schema. Python obligations cannot satisfy that foreign key. See "Layout notes" for renamed constraints.

Each SDK keeps its own revision headers, so what is shared today
is the row sets: JavaScript-written row sets verify through `ReportingRowStorageV1.find` and `read_all` here, and the
other way around. A shared Core layout is no longer planned; keep one writer SDK per ledger database.

The acceptance test runs both SDKs against one PostgreSQL schema and one filesystem bucket root, in both directions:

```bash
ADCP_JS_SDK_DIR=/path/to/adcp-client ADCP_PG_TEST_URL=postgresql://... \
    pytest tests/conformance/reporting/test_reporting_row_storage_interop_pg.py
```

It needs Node and a built `adcp-client` checkout (`npm ci && npm run build && npm run build --workspace
packages/reporting-storage`, since SDK 16 ships the row storage as `@adcp/reporting-storage`). Locally it skips without
them; CI runs it with `ADCP_REQUIRE_JS_INTEROP=1`, so a missing build fails the lane. The rows each SDK wrote are
committed under `tests/fixtures/reporting-row-storage-interop-v1/` (refresh them with
`scripts/regenerate_row_storage_interop_fixtures.py`), and the replay tests load them into a fresh database and bucket
and verify them here, so Python CI does not need Node. A replay test fails, rather than skips, when a fixture is
missing. The JavaScript SDK has no replay of `python-written.json`; the live test is what proves that direction.

## Host change feed and consumers

`PgReportingLedgerStore(pool=pool, change_feed=True)` also appends one row to the shared `adcp_reporting_changes`
table (PostgreSQL 13 or later, `xid8`) for every obligation, revision and adjustment, in the transaction that writes
the record. The JavaScript SDK writes the same table. It is separate from
`reporting_ledger_changes`, the buyer-facing feed behind `changes_checkpoint` and `changes_after`, until the shared
Core layout.

```python
page = await store.changes_after(account_id="acct_a", kinds=["revision"], limit=500)
for change in page.records:
    ...
await store.save_feed_consumer_cursor("warehouse-sink", page.cursor)  # holds back pruning
await store.changes_after(account_id="acct_a", cursor=page.cursor)
```

- **Every feed orders by `(xid, seq)`**, account-scoped or deployment-wide (no `account_id`), and returns only changes
  whose transaction is older than every transaction still in flight (`xid < pg_snapshot_xmin(pg_current_snapshot())`),
  so a slow commit is never skipped. The order does not depend on the account lock, on the order a writer drew `seq`
  in, or on which lock key a writer took: a change with a lower `seq` and a higher `xid` that commits late is returned
  on a later page, after the cursor. The cost is that `xmin` is cluster-wide, so **any older open transaction anywhere
  in the database holds every feed back until it ends, and an empty page can mean "caught up" or "held back"**; poll
  again rather than concluding nothing is new, and keep transactions short. The account scan is served by the
  `(account_id, xid, seq)` index that `create_schema` creates. One writer SDK per database remains the contract: a
  second SDK can write rows the first SDK's lifecycle, retention and idempotency logic does not know about.
- **Account cursors carry `xid`** (`{"v":1,"account":...,"seq":...,"xid":...}`), the same bytes the JavaScript SDK
  writes. Store the cursor string opaquely. Cursor `seq` and `xid` are range-checked, so a value the database would
  reject raises `ValueError`, never a driver error.
- **Upgrading from account cursors that carry only `seq`.** Account feeds used to order by `seq` and truncate each
  page before the first in-flight change. A cursor saved then has no `xid`. `changes_after` accepts it and maps it to
  the position `(X, S)`, where `X` is the smaller of the oldest `xid` among the account's changes after `S` and the
  reading snapshot's `xmin`. Every change after `S` has an `xid` at or above both (a change that has not committed yet
  belongs to a transaction at or above `xmin`), so nothing is skipped. The cost is redelivery: changes the consumer
  already read can come back (those with a lower `seq` and a higher `xid`, and, if a long transaction was open at that
  moment, every change committed since it began), so treat redelivery as normal, as for any at-least-once consumer.
  The returned cursor is in the new format even on an empty page, so a sink saves it with its next batch. A seq-only
  cursor raises `CURSOR_EXPIRED` when **any** change with a higher `seq` was pruned: `pruned_through_seq` still records
  the highest `seq` pruned, whatever its `xid`, for exactly this check, because a tuple compare alone would miss a
  pruned change with a higher `seq` and a lower `xid`. A consumer registered before the upgrade has a NULL `cursor_xid`
  and holds retention by `seq` until its next `save_feed_consumer_cursor`; saving a seq-only cursor registers the
  mapped position.
- **Rolling out the `(xid, seq)` account feed.** `create_schema` applies `reporting_changes.sql`, which is idempotent:
  it adds `pruned_through_xid` and `pruned_through_xid_seq` to `adcp_reporting_change_account_horizon`, replaces the
  `adcp_reporting_feed_consumers` check constraint with `adcp_reporting_feed_consumers_cursor_scope` (an account
  consumer may now carry an `xid`; a pre-upgrade account row keeps a NULL one), and creates
  `adcp_reporting_changes_account_xid`. On a large `adcp_reporting_changes` table create the index first with
  `CREATE INDEX CONCURRENTLY IF NOT EXISTS adcp_reporting_changes_account_xid ON adcp_reporting_changes
  (account_id, xid, seq)`, because a plain `CREATE INDEX` blocks appends while it builds; the migration then skips it.
  The old `(account_id, seq)` index stays, because it serves the seq-only mapping; drop it once no older host runs.
  **Do not run an older host's change maintenance (`prune_changes`, `retire_expired_periods`) alongside the new
  reader.** The older code holds an account consumer's changes by `seq` alone and records only `pruned_through_seq`,
  so against a consumer holding new-format cursors it can prune a change the consumer has not read without advancing
  the horizon the new reader checks. Stop the older hosts' maintenance, or the hosts, first. Rolling back after a
  consumer saved a new-format account cursor is not supported (the older SDK rejects it): reset those consumers.
- A cursor older than the retained history raises `ReportingChangeCursorExpiredError` (`code == "CURSOR_EXPIRED"`).
  Resynchronize from `list_current_revisions` and resume from the cursor returned with that read.
- **A read with no cursor can raise `CURSOR_EXPIRED` too.** `changes_after` reads the prune horizon, reads the page,
  then reads the horizon again. A prune deletes rows and advances the horizon in one transaction, so one that commits
  between those reads would otherwise yield a page that lacks the pruned changes and a cursor that silently passes them.
  The page is rejected instead. Retrying the read starts from the new, later horizon, which is the oldest retained
  change; a consumer that had been reading from a cursor resynchronizes from `list_current_revisions` as usual. Handle
  `CURSOR_EXPIRED` on every `changes_after` call, including a first read, by matching `error.code`.
- A registered consumer holds back `prune_changes` and `retire_expired_periods` until it has passed those changes in
  `(xid, seq)` order (an account consumer only within its account), up to `max_feed_hold_days` (default 7) after its
  last update, so a dead consumer cannot block retention. `prune_changes` takes its victims in `(xid, seq)` order and
  records a per-account `(xid, seq)` horizon, so a batch cut by its limit never leaves a retained change below the
  horizon. Schedule `prune_changes(change_retention_days=30)` next to the other maintenance. Cursors are the same bytes
  in both SDKs.
- **Checkpoints are forward-only within a feed scope.** `save_feed_consumer_cursor` ignores a cursor behind the saved
  one, so a delayed or repeated acknowledgment cannot pull the consumer, or its retention hold, backward and make it
  reprocess changes. Every consumer compares `(xid, seq)`. The call returns
  `True` when it wrote the checkpoint and `False` when it ignored it (behind the saved position, or equal with
  `refresh_unchanged=False`). An equal cursor by default rewrites the checkpoint and renews the hold, which is the
  heartbeat for an idle consumer. A change of scope (account to deployment, deployment to account, or between
  accounts) replaces the position, because positions in different feeds are not comparable. To replay deliberately,
  pass `rewind=True`; the position and hold move to that cursor and the write always applies. A rewound cursor is not
  checked against the retention horizon, so it must still be inside retained history or the next read raises
  `CURSOR_EXPIRED`. The scope is read from the cursor itself, so save only cursors your own code got from
  `changes_after`. `remove_feed_consumer(name)` unregisters a consumer so it stops holding back pruning; it returns
  `True` when a registration was removed.

## Host reads

In-process consumers such as pacing, alerts and a warehouse sink read the ledger directly. Both reads return revision
headers; rows come from the verified paged reader.

```python
current = await store.get_current_revision(account_id="acct_a", reporting_obligation_id="robl_1")
page = await store.list_current_revisions(
    account_id="acct_a", period_start_from=start, period_start_to=end, delivery_config_id="daily", limit=100
)
while page.cursor:
    page = await store.list_current_revisions(..., cursor=page.cursor)
```

The current revision is the official revision if one exists, otherwise the snapshot nothing supersedes yet.
`list_current_revisions` pages obligations whose period starts in `[period_start_from, period_start_to)` in period order
and omits obligations without a revision. Its cursor is the format the JavaScript SDK uses. A change-feed consumer
that receives `CURSOR_EXPIRED` resynchronizes from this read.

`list_current_revisions` pages by `(period_start, reporting_obligation_id)`. Enabling `change_feed` creates
`reporting_obligations_account_period_idx` to back that order; a host without it can create the same index itself on
`reporting_obligations (account_id, period_start, reporting_obligation_id)`. A cursor whose position is not a
timestamp with a zone raises `ValueError`, never a driver error.

## Period retirement

`store.retire_expired_periods()` retires a whole period once its retention window has elapsed, as one ordered,
resumable sequence that never deletes the records that locate row bytes while the bytes remain stored:

1. **Tombstone.** Under the account lock, a `retiring` tombstone records the final revision, its digests, and the
   revision and adjustment counts, and the period's row sets stop being served.
2. **External bytes.** The period's recorded object versions are deleted. A failure leaves the period `retiring` with
   every locator intact; the next pass resumes `retiring` periods before new candidates.
3. **Records.** Under the account lock the manifests, bodies and the period's ledger records are deleted, the
   tombstone becomes `retired`, and a `retirement` change is appended when the change feed is on.

A period qualifies once the later of its period end, its newest revision's `created_at` and its newest adjustment's
`created_at`, plus `max(status_retention_days, ledger_record_retention_days)`, has passed. It is held, and simply not a
candidate this pass, while a materialization, a receipt or pending materializer work references it, or while a
registered feed consumer updated within `max_feed_hold_days` has not passed its change rows. A silent consumer stops
holding after `max_feed_hold_days`, so retention is never blocked forever. Eligibility is re-checked under the account
lock before the tombstone is written, so a late revision cannot be retired with a stale candidate. A tombstoned period
is never recreated or extended: `commit_obligation`, `commit_revision` and `commit_adjustment` refuse it with
`PERIOD_RETIRED`.

**Current limit: record deletion is effectively off for production deployments.** Several Python extension tables
(provisional observations, reconciliation records, notification events) are append-only by trigger and foreign key, and
their guards are frozen catalog objects. Every production period carries reconciliation records, and a reconciliation
record *holds* its period, so retirement never even picks those periods up; a period whose protected records are
provisional observations or notification events finishes phases 1 and 2 and then stays `retiring`, reported in
`protected`. Either way the **row bytes are freed** (the worker schedules `prune_expired_row_sets` for exactly this),
reads answer as expired, and the records stay. Phase 3 deletes every record of a period or none. Relaxing those guards
is an audit-model decision for the maintainers, deliberately not made here; until it is, plan storage for the records
themselves, which are small headers and receipts, not row bytes.

Stuck periods never crowd out the rest, with the same names and numbers as the JavaScript SDK. A period that cannot
finish records `attempts`, `next_attempt_at` and `last_failure` (a stable code, `RECORDS_PROTECTED` for protected
records) on its tombstone and backs off: 1 minute, doubling, capped at 6 hours. Ready retries take at most half of a
pass, rounded up, and fresh periods fill the rest; retries only backfill slots fresh periods leave empty. The result
reports what was left alone: `protected` (this pass), `held` (expired periods a hold kept out, bounded count),
`deferred` (retiring periods backing off, not attempted this pass) and `stuck` (periods with five or more failed
attempts, worst first, at most 20: `(reporting_obligation_id, attempts, cause)`).

Tombstones live in `adcp_reporting_period_tombstones`, created with row storage or the change feed.

## Scheduling

`ReportingProductionSupport` checks maintenance for the features your store opted into after each producer and materializer turn. Its `maintenance_seconds` setting (default 60; `None` disables it) is a minimum interval between checks, not an independent schedule. An ordinary `ReliableReportingService` with `worker_interval` runs status-walk pruning on an independent 60-second maintenance loop:

| Store option | Operation | Bound |
| --- | --- | --- |
| PostgreSQL status walks | `prune_expired_status_walks` | 400 walks, in batches of 20 |
| `row_storage` | `sweep_row_write_intents` | 100 intents |
| `row_storage` | `prune_expired_row_sets` | 20 periods |
| `row_storage` or `change_feed` | `retire_expired_periods` | 20 periods |
| `change_feed` | `prune_changes` | 10,000 rows |
| `orphan_collection` | `collect_orphaned_row_objects` | `limit` objects per binding per pass (default 1000), full listings spaced by `interval_seconds` |

The theoretical ceiling at one 400-walk pass per minute is 24,000 deletions per hour. A buyer polling every five minutes creates 12 walks per hour per account; 1,000 such accounts create 12,000 per hour. At the ceiling, that leaves capacity to clear a 10,000-walk backlog in about 50 minutes, or about 25 minutes without new walks. Production worker turns, lock and statement timeouts, saved-walk size, and database I/O can lower the actual rate. Each batch has a 250 ms lock wait limit and a three-second statement limit, and each pass has a 15-second total limit. A failed batch leaves earlier committed batches intact; the next pass resumes. Call pruning outside a store transaction; an active caller-bound transaction raises `RuntimeError` before pruning changes any connection setting. A child task that inherits the transaction context can prune after the outer transaction ends. A service without a scheduled worker, or with `maintenance_seconds=None`, must schedule `PgReportingLedgerStore.prune_expired_status_walks()` every 60 seconds in an external worker. Expired walks remain inaccessible on reads but occupy storage until pruned.

Each operation is bounded and resumable. A failing operation never stops the worker: the next interval retries it.
Only the closed operation name and integer counters are logged, never an exception, provider message or identifier:

- `REPORTING_MAINTENANCE_FAILED` (warning): the operation raised or reported failed items (a binding that cannot
  delete, for example). Read `causes` from the result for the stable per-item code.
- `REPORTING_MAINTENANCE_PENDING` (info): work was left in place on purpose, with the counters `protected`, `held`,
  `deferred`, `skipped_unconfigured`, `unsupported` (object bindings whose provider cannot list) and `row_limited` (an indexed existence check found expired walks after pruning reached its row limit). A retirement that does nothing because every period is held shows up here
  instead of looking like a healthy idle worker.
- `REPORTING_MAINTENANCE_STALLED` (warning): work nobody is reaching, with `overdue` (intents expired for more than
  `overdue_after_seconds`, default 24 hours, and still unswept: a binding no host configures any more, or one that
  keeps failing, so objects leak), `stuck` (periods with five or more failed retirement attempts), `time_limited` (status-walk pruning reached its pass deadline; this alone does not establish that expired walks remain) and `fenced`
  (object bindings the orphan collector refused to delete from because another database holds the namespace's claim;
  see [the clone fence](#the-clone-fence)).

The last pass's counters are also on `ReportingProductionSupport.maintenance_report`, per operation.
`prune_expired_row_sets` is scheduled so row bytes are reclaimed even while a period's records stay; its only hold is
pending materializer work. The intent sweep skips bindings this host does not configure (counted in
`skipped_unconfigured`, unless an intent has no recorded objects, which needs no binding) and backs a failing intent
off (`sweep_attempts` and `next_sweep_at` on the shared write-intent table, the same columns the JavaScript SDK adds:
1 minute, doubling, capped at 6 hours; counted as `deferred`), trying never-failed intents first, so one broken binding
cannot starve the others.
Outside the production service, call the same methods from your own scheduler.
