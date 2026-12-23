"""PostgreSQL-backed :class:`~adcp.reporting.ledger.store.ReportingLedgerStore`.

Durable counterpart to
:class:`~adcp.reporting.ledger.store.InMemoryReportingLedgerStore`, following
the same shape as :class:`adcp.decisioning.PgTaskRegistry`: the caller supplies
an :class:`psycopg_pool.AsyncConnectionPool`, we never open, own, or close it,
and each operation takes a short-lived connection.

Quickstart
----------

::

    from psycopg_pool import AsyncConnectionPool
    from adcp.reporting.ledger import PgReportingLedgerStore, ReportingProducer

    async with AsyncConnectionPool(dsn, min_size=2, max_size=10) as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()          # idempotent; safe on every boot
        producer = ReportingProducer(source=..., offerings=..., store=store)
        await producer.run_worker()

Schema bootstrap
----------------

:meth:`create_schema` creates or upgrades the schema transactionally, including
the account-qualified configuration primary key for beta.15 installations.
The raw DDL ships in :file:`reporting_ledger.sql` followed by
:file:`reporting_ledger_account_generations.sql`,
:file:`reporting_ledger_obligation_currency.sql`,
:file:`reporting_ledger_data_through_precision.sql`,
:file:`reporting_ledger_revision_coverage.sql`,
:file:`reporting_ledger_reconciliation.sql`, and
:file:`reporting_notification_outbox.sql`; run all seven in one transaction
when using Alembic, Flyway, or psql. See :file:`docs/reporting-ledger-migration.md`
for deployment and compatibility notes.

Where the invariants actually live
----------------------------------

In the schema, not in Python.  A ledger that enforces "one official revision
per obligation" in application code is one deploy away from two workers racing
past it.  The partial unique indexes in the DDL are the enforcement:

* one obligation per ``(account, config generation, period)``;
* one official revision per obligation;
* one successor per superseded revision;
* one unsuperseded consumer-status leaf per logical chain.

Python turns the resulting integrity errors into typed
:class:`~adcp.reporting.ledger.store.LedgerConflictError` values so a handler can
map them to wire errors without matching on driver prose.

A note on the ``# noqa: S608  # nosec B608`` comments
----------------------------------------------------

Several queries f-string a column list or a filter clause into the SQL.  Every
interpolated value is a module-level constant defined in this file -- column
lists and literal clause fragments -- and never a caller-supplied value.
Caller data is always bound as a ``%s`` parameter.  The alternative, repeating
twenty column names inline at each of nine call sites, is how column lists and
row mappers drift apart.

Change-feed ordering
--------------------

Every immutable write appends to ``reporting_ledger_changes`` in the *same*
transaction, under a transaction-scoped advisory lock on the account.  That
lock is what makes sequence order equal commit order per account: without it a
transaction could take a low sequence, commit late, and be invisible to a
consumer that had already checkpointed past it.  A silently lost record is the
one failure mode a reporting ledger must not have.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import zlib
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import monotonic, perf_counter_ns
from typing import TYPE_CHECKING, Any, ClassVar, Literal, cast
from uuid import uuid4
from weakref import ReferenceType, WeakValueDictionary, ref


@dataclass
class _ConsumerStatusAdmission:
    limit: int
    permits: asyncio.Semaphore


@dataclass
class _StatusWalkRetention:
    swept: int = 0
    row_limited: int = 0
    time_limited: int = 0


@dataclass
class _ReportingTransactionLifetime:
    pool: object | None
    task: asyncio.Task[Any] | None
    connection: Any | None = None
    active: bool = True


@dataclass
class _ReportingTransactionBinding:
    lifetime: _ReportingTransactionLifetime
    parent: _ReportingTransactionBinding | None


_BOUND_CONNECTION: ContextVar[_ReportingTransactionBinding | None] = ContextVar(
    "reporting_bound_connection", default=None
)
_DEFAULT_PRODUCER_LOCK_TIMEOUT_MS = 120_000
_MAX_POSTGRES_TIMEOUT_MS = 2_147_483_647
_POSTGRES_BIND_PARAMETER_LIMIT = 65_535
_STATUS_WALK_VALUES_RECORD_LIMIT = (_POSTGRES_BIND_PARAMETER_LIMIT - 1) // 4
_STATUS_WALK_PAGE_RECORD_LIMIT = 256
_STATUS_WALK_PRUNE_LIMIT = 400
_STATUS_WALK_PRUNE_BATCH = 20
_STATUS_WALK_PRUNE_LOCK_TIMEOUT_MS = 250
_STATUS_WALK_PRUNE_STATEMENT_TIMEOUT_MS = 3_000
_STATUS_WALK_PRUNE_PASS_SECONDS = 15.0
_STATUS_CHECKOUT_SECONDS = 3.0
_BULK_POOL_SLOTS: WeakValueDictionary[int, asyncio.Semaphore] = WeakValueDictionary()
_INGEST_POOL_SLOTS: WeakValueDictionary[int, _ConsumerStatusAdmission] = WeakValueDictionary()

from adcp.reporting.canonical_json import canonical_json_utf8_v1
from adcp.reporting.currency import require_frozen_currency
from adcp.reporting.ledger import provisional as provisional_models
from adcp.reporting.ledger import store as ledger_store
from adcp.reporting.ledger._record_rows import (
    _ADJUSTMENT_COLUMNS,
    _CONFIGURATION_COLUMNS,
    _ISSUE_COLUMNS,
    _OBLIGATION_COLUMNS,
    _REVISION_COLUMNS,
    _STATUS_COLUMNS,
    _STATUS_COLUMNS_BARE,
    _adjustment_from_row,
    _configuration_from_row,
    _configuration_payload,
    _consumer_status_payload,
    _definition_payload,
    _issue_from_row,
    _obligation_from_row,
    _revision_from_row,
    _revision_payload,
    _schedule_payload,
    _status_from_row,
)
from adcp.reporting.ledger.health import issue_id_for_occurrence
from adcp.reporting.ledger.host_reads import ReportingCurrentRevisionsPageV1
from adcp.reporting.ledger.models import (
    ConsumerStatusRecord,
    LedgerRecordKind,
    LedgerSnapshot,
    ReportingAdjustmentRecord,
    ReportingCaller,
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
    ReportingIssueLifecycle,
    ReportingObligationRecord,
    ReportingPeriodBoundary,
    ReportingRevisionRecord,
)
from adcp.reporting.ledger.notification_models import (
    DirtyReason,
    ReportingDomainEvent,
    ReportingNotificationError,
    ReportingStatusEvidence,
    ReportingStatusScope,
    configuration_evidence,
    decode_status_scope,
    issue_evidence,
    validate_scope_refinement,
)
from adcp.reporting.ledger.provisional import ProvisionalAcquisition, ProvisionalObservation
from adcp.reporting.ledger.schedule import period_precedes_cutover
from adcp.reporting.ledger.store import (
    LeasedConfiguration,
    LedgerConflictError,
    LedgerPage,
    ReportingRowPage,
    RestatementCheckpoint,
    RetryScheduleEntry,
    check_issue_state_transition,
    configuration_lifecycle,
    encode_cursor,
    issue_is_retirable,
    reject_reserved_authoritative_party,
    validate_adjustment_currency,
    validate_managed_revision_rows,
    validate_revision_currency,
)
from adcp_reporting_storage.contract import STORAGE_CONTRACT, require_adcp_contract
from adcp_reporting_storage.ledger.row_storage import (
    REPORTING_ROW_STORAGE_DDL_PATH,
    ReportingRowStorageOptionsV1,
    ReportingRowStorageV1,
    ReportingRowStoreError,
)
from adcp_reporting_storage.migrations import upgrade_not_contracted_error

if TYPE_CHECKING:
    from psycopg_pool import AsyncConnectionPool

    from adcp.reporting._source_authorization import InlineSealPublisher
    from adcp.reporting.inline_source import ReportingSealStore, SealedSlice
    from adcp.reporting.ledger.status_projection import ReportingStatusSnapshot
    from adcp.reporting.ledger.status_snapshot import (
        ReportingExactRevisionRead,
        ReportingStatusWalk,
        ReportingStatusWalkPage,
    )
    from adcp_reporting_storage.ledger.change_feed import (
        ReportingChangeKindV1,
        ReportingChangesPageV1,
        _SnapshotProbeScope,
    )
    from adcp_reporting_storage.ledger.issue_events import ReportingIssueEventLease
    from adcp_reporting_storage.ledger.orphan_collector import (
        ReportingOrphanCollectionOptionsV1,
        ReportingOrphanCollectionResultV1,
        ReportingOrphanFenceTakeoverV1,
    )
    from adcp_reporting_storage.ledger.period_retirement import ReportingPeriodRetirementV1
    from adcp_reporting_storage.ledger.row_migration import ReportingRowMigrationBatchV1
    from adcp_reporting_storage.ledger.row_retention import (
        ReportingRowIntentSweepV1,
        ReportingRowPruneV1,
    )
    from adcp_reporting_storage.ledger.status_snapshot import PreparedConsumerProjection

try:
    from psycopg_pool import AsyncConnectionPool as _AsyncConnectionPool  # noqa: F401

    PG_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised by the install-hint path
    PG_AVAILABLE = False

_INSTALL_HINT = (
    "PgReportingLedgerStore requires psycopg3 and psycopg-pool. "
    "Install the 'pg' extra: `pip install 'adcp-reporting-storage[pg]'`."
)

_ROW_MIGRATION_DDL_PATH = Path(__file__).parent / "reporting_row_migration.sql"
_CHANGES_DDL_PATH = Path(__file__).parent / "reporting_changes.sql"
_RETIREMENT_DDL_PATH = Path(__file__).parent / "reporting_period_retirement.sql"
_PROVISIONAL_HISTORY_TABLES = (
    "reporting_provisional_acquisitions",
    "reporting_provisional_observations",
    "adcp_reporting_reused_observations",
)
_STABILIZATION_TABLE = "adcp_reporting_stabilization_checkpoints"
_PROVISIONAL_HISTORY_VIEW = "adcp_reporting_provisional_history"
_BIGINT_MAX = 2**63 - 1

__all__ = ["PG_AVAILABLE", "PgReportingLedgerStore"]


@dataclass(frozen=True)
class _PeriodLease:
    pool: ReferenceType[Any]
    lease_key: str
    token: str
    generation_key: ReportingConfigurationGenerationKey
    period_start: datetime
    period_end: datetime


_PERIOD_LEASE: ContextVar[_PeriodLease | None] = ContextVar("reporting_period_lease", default=None)


@dataclass
class _ConsumerProjectionState:
    plan: PreparedConsumerProjection
    recorded: list[ConsumerStatusRecord]
    events: list[
        tuple[
            ReportingStatusScope,
            ReportingStatusEvidence | None,
            ReportingStatusEvidence,
        ]
    ]


_CONSUMER_PROJECTION: ContextVar[_ConsumerProjectionState | None] = ContextVar(
    "reporting_consumer_projection", default=None
)


class _ConsumerProjectionChangedError(LedgerConflictError):
    def __init__(self, recorded_ids: tuple[str, ...] | None = None) -> None:
        super().__init__(
            "CONSUMER_PROJECTION_CHANGED",
            "reporting status inputs changed while the projection was being prepared",
        )
        self.recorded_ids = recorded_ids


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


def _fingerprint(value: object) -> str:
    return hashlib.sha256(canonical_json_utf8_v1(value)).hexdigest()


def _staged_key(revision: ReportingRevisionRecord) -> tuple[str, str, str]:
    return (revision.account_id, revision.reporting_revision_id, revision.revision_content_sha256)


def _json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), sort_keys=True, default=str)


def _status_walk_payloads(
    walk: ReportingStatusWalk,
) -> tuple[str, str, list[tuple[int, str, str, int]]]:
    compact = walk.filters.get("walk_format") == 2
    return (
        _json(walk.filters),
        _json(walk.header),
        [
            (
                record.ordinal,
                record.kind,
                record.payload["input"] if compact else _json(record.payload),
                record.node_count,
            )
            for record in walk.records
        ],
    )


def _status_walk_pages(records: list[tuple[int, str, str, int]]) -> list[tuple[int, bytes]]:
    return [
        (
            records[start][0],
            zlib.compress(
                _json(
                    [
                        [record[1], record[2]]
                        for record in records[start : start + _STATUS_WALK_PAGE_RECORD_LIMIT]
                    ]
                ).encode(),
                level=1,
            ),
        )
        for start in range(0, len(records), _STATUS_WALK_PAGE_RECORD_LIMIT)
    ]


_LEASE_ACCOUNT_WAIT_SECONDS = 0.05
#: A full verified read hydrates one revision's canonical bytes in memory; cap it by default.
_DEFAULT_HYDRATION_BYTES = 256 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class _DeferredObjectRead:
    """An object-bound page read, performed after the database connection is released."""

    storage: ReportingRowStorageV1
    handle: Any
    offset: int
    limit: int


# Reads never register bindings, so one shared instance serves every store that
# was not configured for row-storage writes.
_READ_ONLY_ROW_STORAGE = ReportingRowStorageV1()


class PgReportingLedgerStore:
    """Durable reporting ledger over a caller-supplied connection pool."""

    is_durable: ClassVar[bool] = True
    #: The reporting storage contract this store's DDL implements; adcp refuses a
    #: store whose contract differs from its own (``adcp_reporting_storage.contract``).
    storage_contract: ClassVar[int] = STORAGE_CONTRACT
    #: This store records issue-lifecycle events and serves them to the issue
    #: observer (adcp-client-python#1258); ``issue_events_ready()`` says whether
    #: migration 0008 installed their table.
    issue_events_supported: ClassVar[bool] = True
    _compact_status_walks: ClassVar[bool] = True

    def __init__(
        self,
        *,
        pool: AsyncConnectionPool,
        clock: Callable[[], datetime] | None = None,
        notifications: bool = False,
        row_storage: bool | ReportingRowStorageOptionsV1 | None = None,
        change_feed: bool = False,
        snapshot_stall_threshold_milliseconds: int = 60_000,
        on_snapshot_stall_metric: Callable[[dict[str, str]], None] | None = None,
        orphan_collection: ReportingOrphanCollectionOptionsV1 | None = None,
        producer_lock_timeout: timedelta = timedelta(
            milliseconds=_DEFAULT_PRODUCER_LOCK_TIMEOUT_MS
        ),
        consumer_status_ingest_limit: int | None = None,
        consumer_status_admission_timeout: float = _STATUS_CHECKOUT_SECONDS,
    ) -> None:
        if not PG_AVAILABLE:
            raise ImportError(_INSTALL_HINT)
        # Fail at construction, naming the pair, rather than on the first read.
        require_adcp_contract()
        self._pool = pool
        pool_size = getattr(pool, "max_size", 1)
        ingest_limit = (
            max(1, pool_size - 1)
            if consumer_status_ingest_limit is None
            else consumer_status_ingest_limit
        )
        if not 1 <= ingest_limit <= max(1, pool_size - 1):
            raise ValueError("consumer_status_ingest_limit must leave a connection for reads")
        if consumer_status_admission_timeout <= 0:
            raise ValueError("consumer_status_admission_timeout must be positive")
        registered = _INGEST_POOL_SLOTS.get(id(pool))
        if registered is not None and registered.limit != ingest_limit:
            raise ValueError("stores sharing a pool must use the same consumer_status_ingest_limit")
        if registered is None:
            registered = _ConsumerStatusAdmission(ingest_limit, asyncio.Semaphore(ingest_limit))
            _INGEST_POOL_SLOTS[id(pool)] = registered
        self._consumer_status_admission = registered
        self._consumer_status_admission_timeout = consumer_status_admission_timeout
        if (
            not timedelta(0)
            < producer_lock_timeout
            <= timedelta(milliseconds=_MAX_POSTGRES_TIMEOUT_MS)
        ):
            raise ValueError(
                "producer_lock_timeout must be positive and fit PostgreSQL milliseconds"
            )
        self._producer_lock_timeout_ms = max(1, producer_lock_timeout // timedelta(milliseconds=1))
        # Opt-in chunked row storage. Without it new revisions keep their rows in
        # reporting_revision_rows; reads handle both forms either way.
        self._row_storage: ReportingRowStorageV1 | None = (
            None
            if row_storage is None or row_storage is False
            else ReportingRowStorageV1(
                row_storage if isinstance(row_storage, ReportingRowStorageOptionsV1) else None
            )
        )
        # Opt-in listing collector for row objects the write-intent sweep cannot see, scheduled by
        # the production worker. It needs row storage; its position lives in this process.
        if orphan_collection is not None:
            from adcp_reporting_storage.ledger.orphan_collector import (
                ReportingOrphanCollectionOptionsV1,
                ReportingOrphanCollectionStateV1,
            )

            if not isinstance(orphan_collection, ReportingOrphanCollectionOptionsV1):
                raise TypeError("orphan_collection must be ReportingOrphanCollectionOptionsV1")
            if self._row_storage is None:
                raise ValueError("orphan_collection requires row_storage")
            self._orphan_state = ReportingOrphanCollectionStateV1()
        self._orphan_collection = orphan_collection
        self._row_sets_known = False
        self._tombstones_known = False
        # Opt-in shared host change feed (adcp_reporting_changes), PostgreSQL 13+.
        self._change_feed = change_feed is True
        if (
            type(snapshot_stall_threshold_milliseconds) is not int
            or snapshot_stall_threshold_milliseconds < 0
        ):
            raise ValueError("snapshot_stall_threshold_milliseconds must be nonnegative")
        self._snapshot_stall_threshold_milliseconds = snapshot_stall_threshold_milliseconds
        self._on_snapshot_stall_metric = on_snapshot_stall_metric
        self._last_snapshot_stall_warning = float("-inf")
        self._last_snapshot_stall_check_warning = float("-inf")
        self._snapshot_stall_probe_scopes: dict[
            tuple[str | None, tuple[ReportingChangeKindV1, ...] | None], _SnapshotProbeScope
        ] = {}
        self._staged_rows: dict[tuple[str, str, str], Any] = {}
        # Change timestamps and the snapshot boundary default to the *database* clock,
        # which is what makes two readers of one snapshot agree even across
        # application hosts with drifting clocks -- do not override it in
        # production for that reason. Overriding is for replay, backfill, and
        # tests that need to stand at a specific instant relative to seeded
        # evidence rather than wherever wall-clock time happens to fall.
        self._clock = clock
        self._notifications_enabled = notifications
        self._period_close_sample: tuple[int, datetime | None, str, str, str, int] | None = None

    def _transaction_binding(self, *, same_task: bool) -> _ReportingTransactionBinding | None:
        bound = _BOUND_CONNECTION.get()
        task = asyncio.current_task() if same_task else None
        while bound is not None:
            lifetime = bound.lifetime
            if (
                lifetime.active
                and lifetime.pool is self._pool
                and (not same_task or lifetime.task is task)
            ):
                return bound
            bound = bound.parent
        return None

    def _bound_connection(self) -> Any | None:
        bound = self._transaction_binding(same_task=True)
        return bound.lifetime.connection if bound is not None else None

    @asynccontextmanager
    async def _connection(self, *, timeout: float | None = None) -> AsyncIterator[Any]:
        bound = self._bound_connection()
        if bound is not None:
            yield bound
        else:
            async with self._pool.connection(timeout=timeout) as connection:
                yield connection

    @asynccontextmanager
    async def _checkout_budget(
        self, *, bulk: bool, timeout: float | None = None
    ) -> AsyncIterator[float | None]:
        from psycopg_pool import PoolTimeout

        if not bulk or self._bound_connection() is not None or self._pool.max_size <= 1:
            yield timeout
            return

        if timeout is None:
            timeout = self._pool.timeout
        slots = _BULK_POOL_SLOTS.setdefault(
            id(self._pool), asyncio.Semaphore(self._pool.max_size - 1)
        )
        deadline = monotonic() + timeout
        acquisition = asyncio.create_task(slots.acquire())
        try:
            done, _ = await asyncio.wait({acquisition}, timeout=timeout)
            remaining = deadline - monotonic()
            if not done or remaining <= 0:
                raise PoolTimeout("pool checkout budget exhausted")
            acquisition.result()
            yield remaining
        finally:
            if not acquisition.done():
                acquisition.cancel()
            elif not acquisition.cancelled() and acquisition.exception() is None:
                slots.release()

    @asynccontextmanager
    async def consumer_status_admission(self) -> AsyncIterator[None]:
        from psycopg_pool import PoolTimeout

        slots = self._consumer_status_admission.permits
        acquisition = asyncio.create_task(slots.acquire())
        try:
            try:
                done, _ = await asyncio.wait(
                    {acquisition}, timeout=self._consumer_status_admission_timeout
                )
                if not done:
                    raise PoolTimeout("consumer status admission budget exhausted")
                acquisition.result()
            except PoolTimeout as error:
                raise LedgerConflictError(
                    "REPORTING_STATUS_UNAVAILABLE",
                    "reporting status is temporarily unavailable; retry the request",
                ) from error
            yield
        finally:
            if not acquisition.done():
                acquisition.cancel()
            elif not acquisition.cancelled() and acquisition.exception() is None:
                slots.release()

    @asynccontextmanager
    async def _status_connection(self, *, bulk: bool = False) -> AsyncIterator[Any]:
        from psycopg_pool import PoolTimeout

        try:
            async with (
                self._checkout_budget(
                    bulk=bulk, timeout=min(self._pool.timeout, _STATUS_CHECKOUT_SECONDS)
                ) as timeout,
                self._connection(timeout=timeout) as connection,
            ):
                yield connection
        except PoolTimeout as error:
            raise LedgerConflictError(
                "REPORTING_STATUS_UNAVAILABLE",
                "reporting status is temporarily unavailable; retry the request",
            ) from error

    def _standalone_producer_wait(self) -> bool:
        """A caller-bound transaction retains its own lock-wait policy."""
        return self._bound_connection() is None

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[PgReportingLedgerStore]:
        """Group source operations into one committed status boundary.

        Pool ownership remains with the adopter. Nested turns are savepoints;
        callers acquire accounts in canonical order when touching several.
        """
        parent = _BOUND_CONNECTION.get()
        shared = self._transaction_binding(same_task=True)
        lifetime = (
            shared.lifetime
            if shared is not None
            else _ReportingTransactionLifetime(self._pool, asyncio.current_task())
        )
        try:
            async with self._connection() as connection:
                lifetime.connection = connection
                binding = _ReportingTransactionBinding(lifetime, parent)
                async with connection.transaction():
                    token = _BOUND_CONNECTION.set(binding)
                    try:
                        yield self
                    finally:
                        _BOUND_CONNECTION.reset(token)
        finally:
            if shared is None:
                lifetime.active = False
                lifetime.pool = None
                lifetime.connection = None
                lifetime.task = None

    async def plan_consumer_statuses(
        self,
        account_id: str,
        statuses: tuple[ConsumerStatusRecord, ...],
        cursor: Any = None,
    ) -> PreparedConsumerProjection:
        from adcp_reporting_storage.ledger.status_snapshot import prepare_consumer_projection

        return await prepare_consumer_projection(self, account_id, statuses, cursor)

    @asynccontextmanager
    async def transaction_with_status_plan(
        self, plan: PreparedConsumerProjection
    ) -> AsyncIterator[PgReportingLedgerStore]:
        from adcp.reporting.ledger.consumer_status_timing import CONSUMER_STATUS_TIMING
        from adcp_reporting_storage.ledger.status_snapshot import (
            apply_intents_on,
            read_snapshot_fingerprint_on,
        )

        timing = CONSUMER_STATUS_TIMING.get()
        lock_acquired_ns = 0
        commit_started_ns = 0
        committed_fingerprint: tuple[tuple[str, ...], ...] | None = None
        try:
            async with self.transaction():
                connection = self._bound_connection()
                assert connection is not None
                wait_started_ns = perf_counter_ns()
                await self._lock_account(connection, plan.account_id)
                lock_acquired_ns = perf_counter_ns()
                if timing is not None:
                    timing.lock_wait_ns += lock_acquired_ns - wait_started_ns
                    timing.lock_wait_samples_ns.append(lock_acquired_ns - wait_started_ns)
                has_scope_storage = await self._issue_scope_storage_on(connection)
                fingerprint = await read_snapshot_fingerprint_on(
                    connection,
                    account_id=plan.account_id,
                    include_issue_scopes=has_scope_storage,
                )
                if fingerprint != plan.fingerprint:
                    raise _ConsumerProjectionChangedError()
                state = _ConsumerProjectionState(plan, [], [])
                token = _CONSUMER_PROJECTION.set(state)
                try:
                    yield self
                    if tuple(state.recorded) != plan.statuses:
                        raise _ConsumerProjectionChangedError(
                            tuple(status.reporting_status_id for status in state.recorded)
                        )
                    intents_started_ns = perf_counter_ns()
                    await apply_intents_on(self, connection, plan.intents)
                    if timing is not None:
                        timing.intents_ns += perf_counter_ns() - intents_started_ns
                    dirty_started_ns = perf_counter_ns()
                    if self._notifications_enabled and state.events:
                        from adcp_reporting_storage.outbox.pg import mark_dirty_batch

                        at = await self._notification_now(connection)
                        await mark_dirty_batch(
                            connection,
                            plan.account_id,
                            tuple(
                                (scope, "consumer_status", at, before, after)
                                for scope, before, after in state.events
                            ),
                        )
                    if timing is not None:
                        timing.dirty_ns += perf_counter_ns() - dirty_started_ns
                    if plan.statuses or plan.intents:
                        committed_fingerprint = await read_snapshot_fingerprint_on(
                            connection,
                            account_id=plan.account_id,
                            include_issue_scopes=has_scope_storage,
                        )
                    commit_started_ns = perf_counter_ns()
                finally:
                    _CONSUMER_PROJECTION.reset(token)
        finally:
            finished_ns = perf_counter_ns()
            if timing is not None and lock_acquired_ns:
                timing.lock_hold_ns += finished_ns - lock_acquired_ns
                timing.lock_hold_samples_ns.append(finished_ns - lock_acquired_ns)
            if timing is not None and commit_started_ns:
                timing.commit_ns += finished_ns - commit_started_ns
        plan.cursor.snapshot = plan.next_snapshot
        plan.cursor.fingerprint = committed_fingerprint or plan.fingerprint

    # -- what the protocol layer may ask of a durable store ------------------
    #
    # ``adcp`` composes queues, projections and capability checks over this
    # store without importing it; see :mod:`adcp.reporting.outbox.durable` and
    # :mod:`adcp.reporting.production.store`. Exact-class checks live here so
    # a subclass is refused exactly where it was refused before.

    @property
    def clock(self) -> Callable[[], datetime] | None:
        return self._clock

    @property
    def storage_identity(self) -> object:
        return self._pool

    @property
    def latest_period_batch_capacity(self) -> int:
        """Leave a connection available for the ordinary producer when possible."""
        return max(1, int(self._pool.max_size) - 1)

    @property
    def storage_open(self) -> bool:
        return self._pool.closed is False

    @property
    def notifications_enabled(self) -> bool:
        return self._notifications_enabled

    @property
    def durable_reconciliation(self) -> bool:
        return False

    def _is_core_ledger(self) -> bool:
        from adcp_reporting_storage.ledger.delivery_pg import PgReportingReconciliationStore

        return type(self) in {PgReportingLedgerStore, PgReportingReconciliationStore}

    def _is_own_queue(self, outbox: object) -> bool:
        from adcp_reporting_storage.outbox.pg import PgReportingOutbox

        return (
            type(outbox) is PgReportingOutbox
            and self._is_core_ledger()
            and outbox._pool is self._pool
            and self._notifications_enabled
        )

    async def validate_notification_chain(self, outbox: object) -> None:
        from adcp_reporting_storage.outbox._schema import validate_schema

        if not self._is_own_queue(outbox):
            raise ReportingNotificationError("notification_chain_unready")
        async with self._pool.connection() as connection, connection.transaction():
            await validate_schema(connection)

    def validate_activity_chain(self, outbox: object) -> None:
        if not self._is_own_queue(outbox):
            raise ReportingNotificationError("activity_chain_unready")

    def validate_composite_activity_chain(
        self, *, outbox: object, status_store: object, reader: object
    ) -> None:
        from adcp_reporting_storage.outbox.pg import PgReportingOutbox
        from adcp_reporting_storage.outbox.status_activity_pg import PgReportingActivityUnionStore
        from adcp_reporting_storage.outbox.status_pg import (
            PgReportingStatusOutbox,
            PgStatusNotificationStore,
        )

        if (
            type(status_store) is not PgStatusNotificationStore
            or not self._is_core_ledger()
            or type(outbox) is not PgReportingOutbox
            or type(reader) is not PgReportingActivityUnionStore
            or reader.b_outbox is not outbox
            or reader.status_outbox is not status_store.outbox
            or status_store.ledger is not self
            or outbox._pool is not self._pool
            or type(status_store.outbox) is not PgReportingStatusOutbox
            or status_store.outbox._pool is not self._pool
            or outbox._clock is not status_store.outbox._clock
            or not self._notifications_enabled
        ):
            raise ReportingNotificationError("activity_chain_unready")

    def activity_schema_contract(self, *, composite: bool) -> str:
        from adcp_reporting_storage.outbox import _schema

        contract = _schema._digest(_schema.REQUIRED_OBJECTS)
        if composite:
            from adcp_reporting_storage.outbox import status_schema

            contract += ":" + _schema._digest(status_schema.REQUIRED_STATUS_OBJECTS)
        return contract

    async def validate_activity_schema(self, *, composite: bool) -> None:
        from adcp_reporting_storage.outbox import _schema

        async with self._pool.connection() as connection:
            try:
                installed = await _schema.schema_objects(connection)
            except Exception:
                raise ReportingNotificationError(
                    "notification_schema_unready:catalog_unavailable"
                ) from None
            # One physical catalog capture, each required contract once.
            retired = await _schema.legacy_rows_retired(connection, installed)
            _schema._validate_schema_objects(
                installed, activity=True, **({"legacy_rows_retired": True} if retired else {})
            )
            if composite:
                from adcp_reporting_storage.outbox import status_schema

                status_schema._validate_status_objects(installed, activity=True, status=False)

    def maintenance_operations(self) -> tuple[tuple[str, Callable[[], Awaitable[Any]]], ...]:
        """Retention passes for the features this store opted into, in run order."""
        operations: list[tuple[str, Callable[[], Awaitable[Any]]]] = []
        operations.append(("status_walk_pruning", self.prune_expired_status_walks))
        if self._row_storage is not None:
            operations.append(("intent_sweep", lambda: self.sweep_row_write_intents(limit=100)))
            # Frees row bytes of periods past retention even while their records stay
            # (protected by append-only guards), so storage is reclaimed whether or not
            # records can be.
            operations.append(("row_pruning", lambda: self.prune_expired_row_sets(limit=20)))
        if self._row_storage is not None or self._change_feed:
            operations.append(("period_retirement", lambda: self.retire_expired_periods(limit=20)))
        if self._change_feed:
            operations.append(("change_pruning", lambda: self.prune_changes()))
        if self._orphan_collection is not None:
            operations.append(("orphan_collection", self._run_orphan_collection))
        return tuple(operations)

    async def _run_orphan_collection(self) -> ReportingOrphanCollectionResultV1:
        from adcp_reporting_storage.ledger.orphan_collector import run_orphan_collection_pass

        assert self._orphan_collection is not None
        return await run_orphan_collection_pass(self, self._orphan_collection, self._orphan_state)

    async def prune_expired_status_walks(
        self,
        *,
        limit: int = _STATUS_WALK_PRUNE_LIMIT,
        stopping: Callable[[], bool] | None = None,
    ) -> _StatusWalkRetention:
        if not 1 <= limit <= _STATUS_WALK_PRUNE_LIMIT:
            raise ValueError(
                f"status walk prune limit must be from 1 to {_STATUS_WALK_PRUNE_LIMIT}"
            )
        if self._transaction_binding(same_task=False) is not None:
            raise RuntimeError("status-walk pruning cannot run inside a reporting transaction")
        result = _StatusWalkRetention()
        try:
            await asyncio.wait_for(
                self._prune_expired_status_walks(limit=limit, stopping=stopping, result=result),
                timeout=_STATUS_WALK_PRUNE_PASS_SECONDS,
            )
        except asyncio.TimeoutError:
            result.time_limited = 1
        return result

    async def _prune_expired_status_walks(
        self, *, limit: int, stopping: Callable[[], bool] | None, result: _StatusWalkRetention
    ) -> None:
        async with self._status_connection(bulk=True) as connection:
            async with connection.transaction():
                await self._status_walk_prune_timeouts(connection)
                ready = await self._status_walks_ready(connection)
            if not ready:
                return
            while result.swept < limit:
                if stopping is not None and stopping():
                    break
                batch = min(_STATUS_WALK_PRUNE_BATCH, limit - result.swept)
                async with connection.transaction():
                    await self._status_walk_prune_timeouts(connection)
                    rows = await (
                        await connection.execute(
                            "WITH expired AS ("
                            " SELECT walk_id FROM reporting_status_walks"
                            " WHERE expires_at <= now() ORDER BY expires_at, walk_id"
                            " FOR UPDATE SKIP LOCKED LIMIT %s"
                            ") DELETE FROM reporting_status_walks w USING expired e"
                            " WHERE w.walk_id = e.walk_id RETURNING w.walk_id",
                            (batch,),
                        )
                    ).fetchall()
                result.swept += len(rows)
                if len(rows) < batch:
                    break
            if result.swept == limit:
                async with connection.transaction():
                    await self._status_walk_prune_timeouts(connection)
                    row = await (
                        await connection.execute(
                            "SELECT EXISTS(SELECT 1 FROM reporting_status_walks"
                            " WHERE expires_at <= now())"
                        )
                    ).fetchone()
                result.row_limited = int(row is not None and row[0])

    @staticmethod
    async def _status_walk_prune_timeouts(connection: Any) -> None:
        await connection.execute(
            "SELECT set_config('lock_timeout', %s, true),"
            " set_config('statement_timeout', %s, true)",
            (
                f"{_STATUS_WALK_PRUNE_LOCK_TIMEOUT_MS}ms",
                f"{_STATUS_WALK_PRUNE_STATEMENT_TIMEOUT_MS}ms",
            ),
        )

    @asynccontextmanager
    async def source_publication(
        self, account_id: str, *, seals: ReportingSealStore | None = None
    ) -> AsyncIterator[InlineSealPublisher | None]:
        from psycopg import Error
        from psycopg.errors import DeadlockDetected, LockNotAvailable

        from adcp.reporting import inline_storage as sdk_inline_storage
        from adcp.reporting.inline_storage import InlineStorageError
        from adcp_reporting_storage.inline_storage import PgReportingSealStore

        # The declared SDK dependency range includes releases without this
        # private classification; they retain the closed public code.
        lock_contention_type = getattr(
            sdk_inline_storage, "_InlineStorageLockContentionError", None
        )
        standalone = self._standalone_producer_wait()
        if isinstance(seals, PgReportingSealStore) and seals._pool is self._pool:
            # The backend's audited READ COMMITTED transaction owns both the
            # account lock and seal write. A second pool checkout would deadlock
            # with a size-one pool, and would separate the publication boundary.
            failure = None
            lock_contended = False
            try:

                async def acquire_account(connection: Any) -> None:
                    await self._lock_account(
                        connection,
                        account_id,
                        producer=standalone,
                        producer_lock_timeout_ms=self._producer_lock_timeout_ms,
                    )

                async with seals._transaction(before_tables=acquire_account) as connection:
                    owner = asyncio.current_task()

                    async def publish(key: str, sealed: SealedSlice) -> SealedSlice:
                        if asyncio.current_task() is not owner:
                            raise InlineStorageError("INVALID_INPUT")
                        prepared = seals._prepare_seal(
                            account_id=account_id, source_execution_key=key, sealed=sealed
                        )
                        return await seals._put_on(connection, prepared)

                    yield publish
            except InlineStorageError as error:
                failure = error.code
                lock_contended = lock_contention_type is not None and isinstance(
                    error, lock_contention_type
                )
            except (DeadlockDetected, LockNotAvailable):
                failure = "RESOURCE_UNAVAILABLE"
                lock_contended = True
            except Error:
                failure = "RESOURCE_UNAVAILABLE"
            if failure is not None:
                if lock_contended and lock_contention_type is not None:
                    raise lock_contention_type()
                raise InlineStorageError(failure)
            return
        # Keep the live authorization check and ledger commit on the same
        # account transaction, including commits replayed after a restart.
        async with self.transaction(), self._connection() as connection:
            await self._lock_account(
                connection,
                account_id,
                producer=standalone,
                producer_lock_timeout_ms=self._producer_lock_timeout_ms,
            )
            yield None

    async def create_schema(self) -> None:
        """Create or upgrade the ledger atomically, serializing concurrent boots.

        Applies the versioned migrations made of this store's DDL
        (``adcp_reporting_storage.migrations`` ``0001``–``0003``) that are not
        yet recorded in ``adcp_schema_migrations``, then this store's optional
        DDL (change feed, row storage), all in one transaction under the
        reporting schema lock. A ledger created by adcp-reporting-storage
        0.1.0b4 or 0.2.0b0 is expanded: ``offering_id`` is added with ``''``
        for every existing account-level generation, beside the keys that
        release uses, so its processes keep running through a rolling deploy.
        The applied versions are recorded, so ``python -m adcp migrate
        --status`` reads them. Re-running is a no-op. A boot never applies the
        contract step (``python -m adcp migrate --contract``). The later
        migrations (``0004`` onward: subscription state, inline storage, status
        checkpoint offerings, the contract step) are applied and recorded by
        ``python -m adcp migrate``, or by the stores that own them.

        The bootstrap takes a transaction-scoped schema lock before any DDL.
        Keep the migration in that transaction, including with an autocommit
        pool, so a second process cannot observe a partially upgraded schema.

        When the catalog already holds exactly what this DDL installs, no DDL
        runs and no lock is taken, so a boot never waits on (or deadlocks
        with) running workers. Otherwise every table lock is taken first, in
        the reporting lock order and bounded, and contention is retried. See
        :mod:`adcp_reporting_storage._schema_install`.
        """
        await self._install_schema(())
        await self.ready_row_storage()

    def _schema_plan(self, extensions: tuple[str, ...] = ()) -> tuple[str, ...]:
        """Every DDL file this store's ``create_schema`` runs, in order."""
        from adcp_reporting_storage._schema_install import ledger_plan

        return (
            ledger_plan(change_feed=self._change_feed, row_storage=self._row_storage is not None)
            + extensions
        )

    async def _install_schema(
        self,
        extensions: tuple[str, ...],
        *,
        verify: Callable[[Any], Awaitable[None]] | None = None,
    ) -> None:
        """Install the ledger DDL, then ``extensions`` (package-relative DDL files).

        Skips all of it, lock-free, when the catalog shows it installed; the
        ledger checks and ``verify`` run either way.
        """
        from adcp_reporting_storage._schema_install import install_schema

        async def install(connection: Any) -> None:
            await self._create_schema_on(connection)
            root = Path(__file__).resolve().parents[1]
            for path in extensions:
                await connection.execute((root / path).read_text())

        async def checks(connection: Any) -> None:
            await self._verify_schema_on(connection)
            if verify is not None:
                await verify(connection)

        async with self._connection() as connection:
            await install_schema(connection, self._schema_plan(extensions), install, checks)

    async def ready_row_storage(self) -> None:
        """Probe and register the configured row bindings. Safe to call repeatedly.

        ``create_schema`` calls this after its migration commits. Call it on boot
        when the schema is managed outside this store. Registration commits in
        its own transaction so a later rollback cannot strand an unregistered
        binding.
        """
        if self._row_storage is None:
            return
        async with self._pool.connection() as connection, connection.transaction():
            await self._row_storage.ready(connection)

    async def migrate_inline_rows(
        self,
        *,
        limit: int = 100,
        account_id: str | None = None,
        cursor: str | None = None,
        binding_id: str | None = None,
    ) -> ReportingRowMigrationBatchV1:
        """Move legacy inline rows into verified chunks, one bounded batch at a time.

        Each revision's rows must reproduce its committed binding before chunks
        are written. A revision that does not is quarantined and reported in
        ``quarantined``, never rewritten, and reads of it fail with
        ``ROWS_INTEGRITY_FAILED``. Pass the returned ``cursor`` back to resume; it is
        ``None`` once no candidates remain. Requires the ``row_storage`` option.
        """
        from adcp_reporting_storage.ledger.row_migration import migrate_inline_rows

        return await migrate_inline_rows(
            self, limit=limit, account_id=account_id, cursor=cursor, binding_id=binding_id
        )

    async def sweep_row_write_intents(
        self,
        *,
        limit: int = 100,
        account_id: str | None = None,
        overdue_after_seconds: int = 24 * 3600,
    ) -> ReportingRowIntentSweepV1:
        """Resolve abandoned object uploads: delete only what an expired upload created.

        An expired write intent with no committed header moves to ``sweeping`` under
        the account lock, so no writer can commit against it, then the objects it
        created are deleted at their recorded versions. Adopted objects and objects a
        committed chunk references are never touched. An intent that fails backs off
        (1 minute, doubling, capped at 6 hours) and never-failed intents go first, so one
        broken binding cannot starve the rest; ``overdue_after_seconds`` (default 24 hours)
        sets when an unswept intent is counted as ``overdue``. Schedule it alongside the
        producer.
        """
        from adcp_reporting_storage.ledger.row_retention import sweep_row_write_intents

        return await sweep_row_write_intents(
            self, limit=limit, account_id=account_id, overdue_after_seconds=overdue_after_seconds
        )

    async def collect_orphaned_row_objects(
        self,
        *,
        min_age_seconds: int | None = None,
        limit: int = 1_000,
        page_size: int | None = None,
        dry_run: bool = False,
        include_read_only: bool = False,
        bindings: Sequence[str] | None = None,
        cursors: Mapping[str, str] | None = None,
        skip_bindings: Sequence[str] | None = None,
        acknowledge_exclusive_namespace: bool = False,
        now: datetime | None = None,
    ) -> ReportingOrphanCollectionResultV1:
        """Delete row objects that no ledger record or open upload names.

        Opt-in and listing-based: it covers what the write-intent sweep cannot see (an upload
        whose ``PUT`` succeeded before its intent recorded it, intents for a binding no running
        host configures, intents lost to a database restore). It lists each configured object
        binding under ``{prefix}/{namespace_key}/`` and deletes an object only when it is a
        well-formed row object, older than ``min_age_seconds`` (default 7 days, at least 1 day),
        and no ledger record or open upload names it, under the per-object lock of every binding.
        Deleting needs ``acknowledge_exclusive_namespace=True`` and is fenced against a clone or
        restore of this database; ``dry_run`` deletes nothing. See
        :func:`adcp_reporting_storage.ledger.orphan_collector.collect_orphaned_row_objects`.
        """
        from adcp_reporting_storage.ledger.orphan_collector import collect_orphaned_row_objects

        return await collect_orphaned_row_objects(
            self,
            min_age_seconds=min_age_seconds,
            limit=limit,
            page_size=page_size,
            dry_run=dry_run,
            include_read_only=include_read_only,
            bindings=bindings,
            cursors=cursors,
            skip_bindings=skip_bindings,
            acknowledge_exclusive_namespace=acknowledge_exclusive_namespace,
            now=now,
        )

    async def take_over_orphan_collector_fence(
        self,
        *,
        acknowledge_previous_owner_gone: bool,
        bindings: Sequence[str] | None = None,
        include_read_only: bool = False,
    ) -> list[ReportingOrphanFenceTakeoverV1]:
        """Claim the orphan collector's namespace for this database, fencing every other copy out.

        The deliberate step after a restore, or when the database that held the fence is gone for
        good. Stop the previous owner's collector first. See
        :func:`adcp_reporting_storage.ledger.orphan_collector.take_over_orphan_collector_fence`.
        """
        from adcp_reporting_storage.ledger.orphan_collector import (
            take_over_orphan_collector_fence,
        )

        return await take_over_orphan_collector_fence(
            self,
            acknowledge_previous_owner_gone=acknowledge_previous_owner_gone,
            bindings=bindings,
            include_read_only=include_read_only,
        )

    async def prune_expired_row_sets(
        self,
        *,
        limit: int = 20,
        account_id: str | None = None,
        ledger_record_retention_days: int | None = None,
    ) -> ReportingRowPruneV1:
        """Retire the row bytes of periods past their retention window, resumably.

        Rows stop being served first, then external objects are deleted at their
        recorded versions, then the manifests and bodies go. A failed delete leaves
        the period ``pruning`` with every locator intact and the next pass resumes.
        See :mod:`adcp_reporting_storage.ledger.row_retention` for what qualifies a period.
        """
        from adcp_reporting_storage.ledger.row_retention import prune_expired_row_sets

        return await prune_expired_row_sets(
            self,
            limit=limit,
            account_id=account_id,
            ledger_record_retention_days=ledger_record_retention_days,
        )

    async def changes_after(
        self,
        *,
        cursor: str | None = None,
        account_id: str | None = None,
        kinds: Sequence[ReportingChangeKindV1] | None = None,
        limit: int = 500,
    ) -> ReportingChangesPageV1:
        """Read the shared host change feed; see :mod:`adcp_reporting_storage.ledger.change_feed`.

        Every feed, account-scoped or deployment-wide, orders by ``(xid, seq)`` below the
        reading snapshot's ``xmin``; an account cursor from before that carries only ``seq``
        and is mapped to a position that skips nothing. A cursor older than the retained history
        raises ``ReportingChangeCursorExpiredError``, and so does a read with no cursor when a
        prune commits while the page is being read (the horizon is read again after the page).
        Requires ``change_feed=True``.
        """
        from adcp_reporting_storage.ledger.change_feed import changes_after

        return await changes_after(
            self, cursor=cursor, account_id=account_id, kinds=kinds, limit=limit
        )

    async def save_feed_consumer_cursor(
        self,
        name: str,
        cursor: str,
        *,
        refresh_unchanged: bool = True,
        rewind: bool = False,
    ) -> bool:
        """Register a named consumer's position, holding back pruning and retirement.

        Forward-only within a feed scope: a cursor behind the saved one is ignored and the
        call returns ``False``. Pass ``rewind=True`` to move the position back deliberately.
        See :func:`adcp_reporting_storage.ledger.change_feed.save_feed_consumer_cursor`.
        """
        from adcp_reporting_storage.ledger.change_feed import save_feed_consumer_cursor

        return await save_feed_consumer_cursor(
            self, name, cursor, refresh_unchanged=refresh_unchanged, rewind=rewind
        )

    async def remove_feed_consumer(self, name: str) -> bool:
        """Unregister a consumer so it stops holding back pruning; ``True`` if it was registered."""
        from adcp_reporting_storage.ledger.change_feed import remove_feed_consumer

        return await remove_feed_consumer(self, name)

    async def prune_changes(
        self,
        *,
        change_retention_days: int = 30,
        max_feed_hold_days: int = 7,
        limit: int = 10_000,
    ) -> int:
        """Delete change rows past retention that every live registered consumer has passed."""
        from adcp_reporting_storage.ledger.change_feed import prune_changes

        return await prune_changes(
            self,
            change_retention_days=change_retention_days,
            max_feed_hold_days=max_feed_hold_days,
            limit=limit,
        )

    async def retire_expired_periods(
        self,
        *,
        limit: int = 20,
        account_id: str | None = None,
        ledger_record_retention_days: int | None = None,
        max_feed_hold_days: int = 7,
    ) -> ReportingPeriodRetirementV1:
        """Retire whole periods past ``max(status_retention_days, ledger_record_retention_days)``.

        Tombstone and stop serving rows, delete external bytes, then delete the period's
        records: ordered and resumable, so the records that locate row bytes are never
        deleted while the bytes remain. Periods referenced by a materialization, a receipt
        or an unread registered feed consumer are held. See
        :mod:`adcp_reporting_storage.ledger.period_retirement` for what Python can delete today.
        """
        from adcp_reporting_storage.ledger.period_retirement import retire_expired_periods

        return await retire_expired_periods(
            self,
            limit=limit,
            account_id=account_id,
            ledger_record_retention_days=ledger_record_retention_days,
            max_feed_hold_days=max_feed_hold_days,
        )

    async def retire_legacy_inline_rows(self) -> bool:
        """Rename ``reporting_revision_rows`` after every revision is migrated or quarantined.

        The table is renamed, never truncated, so binaries that predate chunked
        rows fail closed. Returns ``False`` when it was already retired.
        """
        from adcp_reporting_storage.ledger.row_migration import retire_legacy_inline_rows

        return await retire_legacy_inline_rows(self)

    async def _create_schema_on(self, connection: Any) -> None:
        from adcp_reporting_storage._schema_install import LEDGER_OWNED_DDL
        from adcp_reporting_storage.migration import require_owned_schema_or_empty
        from adcp_reporting_storage.migrations import apply_pending

        await require_owned_schema_or_empty(connection)
        package = Path(__file__).resolve().parents[1]
        # The same files, in the same order, that the install fingerprint covers.
        owned = tuple(package / path for path in LEDGER_OWNED_DDL)
        # The versioned migrations made of this store's own DDL first (0001-0003),
        # recorded as applied, so a 0.1.0b4/0.2.0b0 ledger is upgraded in place
        # and carries its version; the idempotent files below then only
        # re-verify what they installed. Migrations of other stores' tables
        # (0004 subscription state, 0005 inline storage, 0006 status checkpoint
        # offerings) stay pending for python -m adcp migrate: the catalog
        # contract of this store's older binaries is exactly its own
        # reporting_* objects.
        await apply_pending(
            connection,
            within=frozenset(path.resolve().relative_to(package).as_posix() for path in owned),
        )
        for path in owned:
            await connection.execute(path.read_text())
        if self._change_feed:
            await connection.execute(_CHANGES_DDL_PATH.read_text())
        if self._change_feed or self._row_storage is not None:
            await connection.execute(_RETIREMENT_DDL_PATH.read_text())
        if self._row_storage is not None:
            await connection.execute(REPORTING_ROW_STORAGE_DDL_PATH.read_text())
            await connection.execute(_ROW_MIGRATION_DDL_PATH.read_text())
        await self._verify_schema_on(connection)

    async def _verify_schema_on(self, connection: Any) -> None:
        """The catalog checks ``create_schema`` ends with; reads only the catalog."""
        await self._require_provisional_schema(connection)
        if self._notifications_enabled:
            from adcp_reporting_storage.outbox._schema import validate_schema

            await validate_schema(connection)

    async def _require_provisional_schema(self, connection: Any) -> None:
        from adcp_reporting_storage.outbox._schema import validate_provisional_schema

        await validate_provisional_schema(connection)
        tables = await self._provisional_tables(connection)
        for name in ("adcp_reporting_reused_observations", _PROVISIONAL_HISTORY_VIEW):
            if name not in tables:
                raise LedgerConflictError(
                    "PROVISIONAL_SCHEMA_UNREADY",
                    f"provisional_schema_unready:missing:object:{name}",
                )

    @staticmethod
    async def _provisional_tables(connection: Any) -> set[str]:
        """Resolve the same tables as the ledger statements and reject split schemas."""
        names = [
            "reporting_restatement_checkpoints",
            _STABILIZATION_TABLE,
            _PROVISIONAL_HISTORY_VIEW,
            *_PROVISIONAL_HISTORY_TABLES,
        ]
        rows = await (
            await connection.execute(
                "SELECT c.relname, c.relnamespace = ("
                " SELECT ledger.relnamespace FROM pg_catalog.pg_class ledger"
                " WHERE ledger.relname='reporting_obligations'"
                " AND pg_catalog.pg_table_is_visible(ledger.oid))"
                " FROM unnest(%s::text[]) AS requested(name)"
                " JOIN pg_catalog.pg_class c ON c.relname=requested.name"
                " AND pg_catalog.pg_table_is_visible(c.oid)",
                (names,),
            )
        ).fetchall()
        for name, in_ledger in rows:
            if not in_ledger:
                raise LedgerConflictError(
                    "PROVISIONAL_SCHEMA_UNREADY",
                    f"provisional_schema_unready:outside_ledger:{name}",
                )
        return {name for name, _ in rows}

    @staticmethod
    def _stabilization_checkpoint_join(tables: set[str]) -> str:
        """Join private policy metadata when reading a checkpoint on either schema version."""
        if _STABILIZATION_TABLE in tables:
            return (
                " LEFT JOIN adcp_reporting_stabilization_checkpoints s"
                " ON s.reporting_obligation_id=c.reporting_obligation_id"
                " AND s.next_observation=c.next_observation AND s.checked_at=c.checked_at"
            )
        return (
            " CROSS JOIN (SELECT NULL::jsonb AS stabilization_policy,"
            " NULL::timestamptz AS next_stabilization_due_at) s"
        )

    async def _notification_now(self, connection: Any) -> datetime:
        from adcp_reporting_storage.outbox.pg import database_now

        if self._clock is not None:
            # Preserve the explicit conformance clock across deferred boundary
            # capture. Production leaves this unset and captures database time
            # after the complete source transaction's writes, before commit.
            await connection.execute("SELECT set_config('adcp.status_clock_override', 'on', true)")
        return await database_now(connection, self._clock)

    async def _record_notification(self, connection: Any, event: ReportingDomainEvent) -> None:
        if self._notifications_enabled:
            from adcp_reporting_storage.outbox.pg import enqueue_event

            await enqueue_event(connection, event)

    async def _dirty_status(
        self,
        connection: Any,
        scope: ReportingStatusScope,
        reason: DirtyReason,
        before: ReportingStatusEvidence | None = None,
        after: ReportingStatusEvidence | None = None,
    ) -> None:
        if self._notifications_enabled:
            from adcp_reporting_storage.outbox.pg import mark_dirty

            await mark_dirty(
                connection, scope, reason, await self._notification_now(connection), before, after
            )

    async def _settle_and_dirty_status(
        self,
        connection: Any,
        scope: ReportingStatusScope,
        reason: DirtyReason,
        before: ReportingStatusEvidence | None = None,
        after: ReportingStatusEvidence | None = None,
    ) -> None:
        if self._notifications_enabled:
            from adcp_reporting_storage.ledger.status_snapshot import settle_snapshot_on

            await settle_snapshot_on(self, connection, account_id=scope.account_id)
            await self._dirty_status(connection, scope, reason, before, after)

    async def _dirty_issue(
        self,
        connection: Any,
        issue: ReportingIssueLifecycle,
        status_scope: ReportingStatusScope | None,
        before: ReportingIssueLifecycle | None = None,
        *,
        enqueue: bool = True,
    ) -> None:
        from adcp.reporting.ledger.models import ledger_asdict

        has_scope_storage = await self._issue_scope_storage_on(connection)
        row = (
            await (
                await connection.execute(
                    "SELECT scope FROM reporting_issue_status_scopes"
                    " WHERE account_id = %s AND issue_id = %s",
                    (issue.account_id, issue.issue_id),
                )
            ).fetchone()
            if has_scope_storage
            else None
        )
        existing = decode_status_scope(row[0]) if row else None
        scope = (
            status_scope
            or existing
            or ReportingStatusScope(issue.account_id, consumer_id=issue.consumer_id)
        )
        if (
            scope.account_id != issue.account_id
            or issue.consumer_id is not None
            and scope.consumer_id != issue.consumer_id
        ):
            raise ReportingNotificationError("invalid_status_scope")
        validate_scope_refinement(existing, scope)
        if scope.generation_key is not None:
            key = scope.generation_key
            configuration = await (
                await connection.execute(
                    "SELECT feed_purpose FROM reporting_configurations WHERE account_id = %s"
                    " AND consumer_id = %s AND delivery_config_id = %s AND delivery_co"
                    "nfig_version = %s AND offering_id = %s",
                    (
                        scope.account_id,
                        key.consumer_id,
                        key.delivery_config_id,
                        key.delivery_config_version,
                        key.offering_id or "",
                    ),
                )
            ).fetchone()
            if configuration is None or (
                scope.feed_purpose is not None and configuration[0] != scope.feed_purpose
            ):
                raise ReportingNotificationError("invalid_status_scope")
        if scope.reporting_obligation_id is not None:
            obligation = await (
                await connection.execute(
                    "SELECT delivery_config_id, delivery_config_version, feed_purpose,"
                    " offering_id FROM reporting_obligations WHERE account_id = %s"
                    " AND consumer_id = %s AND reporting_obligation_id = %s",
                    (scope.account_id, scope.consumer_id, scope.reporting_obligation_id),
                )
            ).fetchone()
            if (
                obligation is None
                or (
                    scope.generation_key is not None
                    and (obligation[0], obligation[1], obligation[3] or None)
                    != (
                        scope.generation_key.delivery_config_id,
                        scope.generation_key.delivery_config_version,
                        scope.generation_key.offering_id,
                    )
                )
                or (scope.feed_purpose is not None and obligation[2] != scope.feed_purpose)
            ):
                raise ReportingNotificationError("invalid_status_scope")
        if not has_scope_storage:
            # Default-off Core writers also support the pre-outbox schema.
            # Migration introduces scope persistence without rewriting history.
            return
        await connection.execute(
            "INSERT INTO reporting_issue_status_scopes (account_id, issue_id, scope)"
            " VALUES (%s,%s,%s::jsonb) ON CONFLICT (account_id, issue_id)"
            " DO UPDATE SET scope = EXCLUDED.scope",
            (issue.account_id, issue.issue_id, _json(ledger_asdict(scope))),
        )
        if enqueue and (before != issue or existing != scope):
            await self._settle_and_dirty_status(
                connection,
                scope,
                "issue",
                issue_evidence(before) if before else None,
                issue_evidence(issue),
            )

    async def _issue_scope_storage_on(self, connection: Any) -> bool:
        row = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema())"
                " || '.reporting_issue_status_scopes')"
            )
        ).fetchone()
        present = row is not None and row[0] is not None
        if not present and self._notifications_enabled:
            raise ReportingNotificationError(
                "notification_schema_unready:missing:reporting_issue_status_scopes"
            )
        return present

    # -- change feed ------------------------------------------------------

    async def _append_change(
        self,
        connection: Any,
        account_id: str,
        kind: LedgerRecordKind,
        record_id: str,
        *,
        consumer_id: str,
        obligation_id: str | None = None,
    ) -> None:
        if self._change_feed and kind != "consumer_status":
            # The shared host feed (adcp_reporting_changes). It runs after the account
            # lock the caller already holds, so per-account sequence order is commit order.
            await connection.execute(
                "INSERT INTO adcp_reporting_changes"
                " (account_id, record_kind, record_id, obligation_id) VALUES (%s, %s, %s, %s)",
                (account_id, kind, record_id, obligation_id or record_id),
            )
        await connection.execute(
            "INSERT INTO reporting_ledger_changes"
            " (account_id, consumer_id, record_kind, record_id, committed_at)"
            " VALUES (%s, %s, %s, %s, COALESCE(%s, now()))"
            " ON CONFLICT (account_id, consumer_id, record_kind, record_id) DO NOTHING",
            (
                account_id,
                consumer_id,
                kind,
                record_id,
                self._clock() if self._clock is not None else None,
            ),
        )

    @staticmethod
    async def _bound_lock_waits(connection: Any) -> None:
        # set_config(..., true) is SET LOCAL: the cap ends with this transaction
        # (or savepoint rollback) and never lengthens an adopter's shorter limit.
        # SKIP LOCKED does not skip relation, FK, trigger, or advisory-lock waits.
        await connection.execute(
            "SELECT set_config('lock_timeout',"
            " LEAST(COALESCE(NULLIF(setting::integer,0),5000),5000)::text,true)"
            " FROM pg_settings WHERE name='lock_timeout'"
        )

    def worker_lock_errors(self) -> tuple[type[Exception], ...]:
        from psycopg.errors import DeadlockDetected, LockNotAvailable

        if self._bound_connection() is not None:
            # The adopter owns the outer rollback and any locks acquired before
            # our savepoint. Only standalone worker turns may reacquire a lease.
            return ()
        return (DeadlockDetected, LockNotAvailable)

    @staticmethod
    @asynccontextmanager
    async def _snapshot_read(connection: Any) -> AsyncIterator[Any]:
        """A read-only transaction over one MVCC snapshot, without the account lock.

        Every writer of an account holds its advisory lock until commit, and a
        PostgreSQL transaction's commit is visible before its locks release. A
        REPEATABLE READ snapshot therefore contains each writer transaction
        whole or not at all, and the account's writers as a prefix of their
        lock order: the same state the lock-holding read saw, as of the last
        committed writer, without waiting on an in-flight one. READ ONLY makes
        any write attempt on this path an error instead of a race.

        Inside a caller's transaction (a bound adopter connection) a savepoint
        cannot change isolation, so the caller's transaction owns the boundary.
        """
        from psycopg.pq import TransactionStatus

        if connection.info.transaction_status != TransactionStatus.IDLE:
            async with connection.transaction():
                yield connection
            return
        async with connection.transaction():
            await connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            # No advisory lock is taken; this still bounds relation waits (DDL).
            await PgReportingLedgerStore._bound_lock_waits(connection)
            yield connection

    @staticmethod
    async def _lock_account(
        connection: Any,
        account_id: str,
        *,
        producer: bool = False,
        producer_lock_timeout_ms: int = _DEFAULT_PRODUCER_LOCK_TIMEOUT_MS,
        wait: bool = True,
    ) -> bool:
        """Serialize this account's feed appends so seq order == commit order.

        Only a busy sweep try-lock returns False, before any status row locks.

        Steps 2 and 3 of the reporting lock order (see
        :mod:`adcp_reporting_storage._schema_install`): the account lock, then
        the account's status rows, before any ledger table. Schema installs,
        migrations and empty-ledger replacements lock the status tables first
        for the same reason; keep the two in step.
        """
        key = (f"adcp.reporting:{account_id}",)
        if producer:
            # Staying in the advisory-lock queue lets this writer follow the
            # current holders while later account work queues behind it.
            previous = await (
                await connection.execute(
                    "SELECT current_setting('lock_timeout'), current_setting('statement_timeout')"
                )
            ).fetchone()
            assert previous is not None
            await connection.execute(
                "SELECT set_config('lock_timeout', %s, true)",
                (f"{producer_lock_timeout_ms}ms",),
            )
            await connection.execute("SELECT set_config('statement_timeout', '0', true)")
            await connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", key)
            await connection.execute("SELECT set_config('lock_timeout', %s, true)", (previous[0],))
            await connection.execute(
                "SELECT set_config('statement_timeout', %s, true)", (previous[1],)
            )
        elif wait:
            await PgReportingLedgerStore._bound_lock_waits(connection)
            await connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", key)
        else:
            locked = await (
                await connection.execute("SELECT pg_try_advisory_xact_lock(hashtext(%s))", key)
            ).fetchone()
            if not locked[0]:
                return False
        await PgReportingLedgerStore._bound_lock_waits(connection)
        # Optional C lock order: account, boundary cursor, canonical typed scopes,
        # then source evidence. A/B schemas and custom stores need no C methods.
        present = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema()) || '.reporting_status_accounts')"
            )
        ).fetchone()
        if present is not None and present[0] is not None:
            await (
                await connection.execute(
                    "SELECT 1 FROM reporting_status_accounts WHERE account_id=%s FOR UPDATE",
                    (account_id,),
                )
            ).fetchall()
            await (
                await connection.execute(
                    "SELECT 1 FROM reporting_status_scope_checkpoints WHERE account_id=%s"
                    " ORDER BY account_id, consumer_namespace, delivery_config_id, version,"
                    " scope_kind, obligation_namespace, offering_id FOR UPDATE",
                    (account_id,),
                )
            ).fetchall()

        return True

    # -- configurations ---------------------------------------------------

    @staticmethod
    async def _insert_configuration(connection: Any, query: str, params: tuple[Any, ...]) -> Any:
        try:
            return await connection.execute(query, params)
        except Exception as error:
            # An expanded ledger refuses a subscription generation until contract.
            not_contracted = upgrade_not_contracted_error(error)
            if not_contracted is not None:
                raise not_contracted from error
            raise

    async def put_configuration(self, configuration: ReportingConfiguration) -> None:
        reject_reserved_authoritative_party(configuration)
        if configuration.media_buy_scope == "all_media_buys" and configuration.media_buy_ids:
            raise LedgerConflictError(
                "INVALID_REQUEST", "an all_media_buys generation has no fixed media_buy_ids"
            )
        key = configuration.generation_key
        payload = _configuration_payload(configuration)
        digest = _fingerprint(payload)
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, key.account_id)
            inserted_cursor = await self._insert_configuration(
                connection,
                "INSERT INTO reporting_configurations"
                " (delivery_config_id, delivery_config_version, account_id,"
                "  report_definition_id, reporting_profile, feed_purpose, required_finality,"
                "  account_timezone, schedule, media_buy_ids, activated_at, deactivated_at,"
                "  automated_recovery_seconds, status_retention_days, definition,"
                "  authoritative_party, content_sha256, consumer_id, quarantined, offering_id,"
                "  media_buy_scope)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s,"
                "         %s::jsonb, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (account_id, consumer_id, delivery_config_id, delive"
                "ry_config_version, offering_id) DO NOTHING"
                " RETURNING delivery_config_id",
                (
                    key.delivery_config_id,
                    key.delivery_config_version,
                    key.account_id,
                    configuration.report_definition_id,
                    configuration.reporting_profile,
                    configuration.feed_purpose,
                    configuration.required_finality,
                    configuration.account_timezone,
                    _json(payload["schedule"]),
                    _json(sorted(configuration.media_buy_ids)),
                    configuration.activated_at,
                    configuration.deactivated_at,
                    configuration.automated_recovery_window.total_seconds(),
                    configuration.status_retention_days,
                    _json(payload["definition"]) if payload["definition"] else None,
                    configuration.authoritative_party,
                    digest,
                    configuration.consumer_id,
                    configuration.quarantined,
                    key.offering_id or "",
                    configuration.media_buy_scope,
                ),
            )
            inserted = await inserted_cursor.fetchone()
            # Check *after* the insert. ON CONFLICT waits for a concurrent
            # winner; a fresh READ COMMITTED statement sees its retained
            # content. A pre-insert check followed by DO NOTHING could silently
            # accept a different immutable generation from a losing writer.
            row = await (
                await connection.execute(
                    "SELECT content_sha256, activated_at, deactivated_at,"
                    " automated_recovery_seconds, status_retention_days, quarantined"
                    " FROM reporting_configurations"
                    " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                    " AND delivery_config_version = %s AND offering_id = %s FOR UPDATE",
                    (
                        key.account_id,
                        key.consumer_id,
                        key.delivery_config_id,
                        key.delivery_config_version,
                        key.offering_id or "",
                    ),
                )
            ).fetchone()
            if row is not None and row[5]:
                raise LedgerConflictError(
                    "REPORTING_GENERATION_QUARANTINED", "legacy evidence is read-only"
                )
            if row is None or row[0] != digest:
                raise LedgerConflictError(
                    "CONFIGURATION_GENERATION_IMMUTABLE",
                    f"configuration {key.delivery_config_id}@{key.delivery_config_version} "
                    "already exists with different content for this account; publish a new "
                    "version instead of editing a retained generation",
                )

            scope = ReportingStatusScope(configuration.account_id, configuration.generation_key)
            if inserted is not None:
                if self._notifications_enabled:
                    await self._dirty_status(
                        connection,
                        scope,
                        "configuration",
                        after=configuration_evidence(configuration),
                    )
                return
            # rc.3 carries activation/deactivation and the recovery/retention
            # windows as lifecycle state over one immutable generation, so a
            # re-put that changes only those must apply -- otherwise a
            # deactivated feed keeps minting obligations -- and must co-commit
            # its status-dirty generation on this exact connection. An
            # unchanged re-put stays a no-op and enqueues nothing.
            retained = replace(
                configuration,
                activated_at=_utc(row[1]) if row[1] else None,
                deactivated_at=_utc(row[2]) if row[2] else None,
                automated_recovery_window=timedelta(seconds=float(row[3])),
                status_retention_days=row[4],
            )
            if configuration_lifecycle(retained) == configuration_lifecycle(configuration):
                return
            await connection.execute(
                "UPDATE reporting_configurations SET activated_at = %s, deactivated_at = %s,"
                " automated_recovery_seconds = %s, status_retention_days = %s"
                " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                " AND delivery_config_version = %s AND offering_id = %s",
                (
                    configuration.activated_at,
                    configuration.deactivated_at,
                    configuration.automated_recovery_window.total_seconds(),
                    configuration.status_retention_days,
                    key.account_id,
                    key.consumer_id,
                    key.delivery_config_id,
                    key.delivery_config_version,
                    key.offering_id or "",
                ),
            )
            if self._notifications_enabled:
                await self._dirty_status(
                    connection,
                    scope,
                    "configuration",
                    before=configuration_evidence(retained),
                    after=configuration_evidence(configuration),
                )

    async def list_configurations(
        self, *, caller: ReportingCaller, delivery_config_ids: Sequence[str] | None = None
    ) -> tuple[ReportingConfiguration, ...]:
        async with self._connection() as connection:
            return await self._list_configurations_on(
                connection,
                account_id=caller.account_id,
                consumer_id=caller.consumer_id,
                delivery_config_ids=delivery_config_ids,
            )

    async def list_all_configurations(self) -> tuple[ReportingConfiguration, ...]:
        """One ordered scan for trusted service recovery, including retired generations."""
        async with self._connection() as connection:
            rows = await (
                await connection.execute(
                    f"SELECT {_CONFIGURATION_COLUMNS}"  # noqa: S608  # nosec B608
                    " FROM reporting_configurations WHERE NOT quarantined"
                    " ORDER BY account_id, consumer_id, delivery_config_id,"
                    " delivery_config_version, offering_id"
                )
            ).fetchall()
        return tuple(_configuration_from_row(row) for row in rows)

    @staticmethod
    async def _list_configurations_on(
        connection: Any,
        *,
        account_id: str,
        consumer_id: str,
        delivery_config_ids: Sequence[str] | None = None,
    ) -> tuple[ReportingConfiguration, ...]:
        clause = " AND delivery_config_id = ANY(%s)" if delivery_config_ids else ""
        params: list[Any] = [account_id, consumer_id]
        if delivery_config_ids:
            params.append(list(delivery_config_ids))
        rows = await (
            await connection.execute(
                f"SELECT {_CONFIGURATION_COLUMNS}"  # noqa: S608  # nosec B608
                " FROM reporting_configurations"
                f" WHERE account_id = %s AND consumer_id = %s{clause}"  # noqa: S608 — clause is a literal
                " ORDER BY delivery_config_id, delivery_config_version, offering_id",
                tuple(params),
            )
        ).fetchall()
        return tuple(_configuration_from_row(row) for row in rows)

    @staticmethod
    async def _require_writable_generation(
        connection: Any, key: ReportingConfigurationGenerationKey
    ) -> datetime | None:
        row = await (
            await connection.execute(
                "SELECT quarantined, deactivated_at FROM reporting_configurations"
                " WHERE account_id=%s"
                " AND consumer_id=%s AND delivery_config_id=%s AND delivery_config_version=%s"
                " AND offering_id=%s",
                (
                    key.account_id,
                    key.consumer_id,
                    key.delivery_config_id,
                    key.delivery_config_version,
                    key.offering_id or "",
                ),
            )
        ).fetchone()
        if row is None:
            raise LedgerConflictError(
                "UNKNOWN_CONFIGURATION_GENERATION", "generation is unavailable"
            )
        if row[0]:
            raise LedgerConflictError(
                "REPORTING_GENERATION_QUARANTINED",
                "establish a new owned generation after operator reconciliation",
            )
        return _utc(row[1]) if row[1] else None

    # -- obligations ------------------------------------------------------

    async def commit_agent_obligation(
        self, configuration: ReportingConfiguration, obligation: ReportingObligationRecord
    ) -> ReportingObligationRecord:
        """Commit only while the generation's lifecycle remains the observed one."""
        key = configuration.generation_key
        standalone = self._standalone_producer_wait()
        async with self.transaction(), self._connection() as connection:
            await self._lock_account(
                connection,
                key.account_id,
                producer=standalone,
                producer_lock_timeout_ms=self._producer_lock_timeout_ms,
            )
            retained = await self._list_configurations_on(
                connection,
                account_id=key.account_id,
                consumer_id=key.consumer_id,
                delivery_config_ids=[key.delivery_config_id],
            )
            current = next((item for item in retained if item.generation_key == key), None)
            if (
                current is None
                or obligation.generation_key != key
                or configuration_lifecycle(current) != configuration_lifecycle(configuration)
            ):
                raise LedgerConflictError(
                    "CONFIGURATION_LIFECYCLE_CHANGED", "configuration changed"
                )
            return await self.commit_obligation(obligation)

    async def _period_is_tombstoned(
        self, connection: Any, obligation: ReportingObligationRecord
    ) -> bool:
        """Whether retirement already took this period, so a replay cannot resurrect it."""
        if not self._tombstones_known:
            present = await (
                await connection.execute(
                    "SELECT to_regclass(quote_ident(current_schema())"
                    " || '.adcp_reporting_period_tombstones')"
                )
            ).fetchone()
            if present is None or present[0] is None:
                return False
            self._tombstones_known = True
        key = obligation.generation_key
        row = await (
            await connection.execute(
                "SELECT 1 FROM adcp_reporting_period_tombstones"
                " WHERE reporting_obligation_id = %s OR (account_id = %s AND consumer_id = %s"
                " AND delivery_config_id = %s AND delivery_config_version = %s"
                " AND period_start = %s AND period_end = %s) LIMIT 1",
                (
                    obligation.reporting_obligation_id,
                    key.account_id,
                    key.consumer_id,
                    key.delivery_config_id,
                    key.delivery_config_version,
                    obligation.period.start,
                    obligation.period.end,
                ),
            )
        ).fetchone()
        return row is not None

    async def _obligation_is_tombstoned(self, connection: Any, obligation_id: str) -> bool:
        present = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema())"
                " || '.adcp_reporting_period_tombstones')"
            )
        ).fetchone()
        if present is None or present[0] is None:
            return False
        row = await (
            await connection.execute(
                "SELECT 1 FROM adcp_reporting_period_tombstones"
                " WHERE reporting_obligation_id = %s LIMIT 1",
                (obligation_id,),
            )
        ).fetchone()
        return row is not None

    async def commit_obligation(
        self, obligation: ReportingObligationRecord
    ) -> ReportingObligationRecord:
        stored, _ = await self._commit_obligation(obligation, producer=False)
        return stored

    async def commit_obligation_with_status(
        self, obligation: ReportingObligationRecord
    ) -> tuple[ReportingObligationRecord, bool]:
        return await self._commit_obligation(obligation, producer=self._standalone_producer_wait())

    def _latest_period_lock_timeout_ms(self, obligation: ReportingObligationRecord) -> int:
        now = _utc(self._clock()) if self._clock is not None else datetime.now(timezone.utc)
        end = _utc(obligation.period.end)
        age = now - end
        if age >= end - _utc(obligation.period.start):
            return self._producer_lock_timeout_ms
        remaining_ms = _DEFAULT_PRODUCER_LOCK_TIMEOUT_MS - age // timedelta(milliseconds=1)
        return max(1, min(self._producer_lock_timeout_ms, remaining_ms))

    async def _commit_obligation(
        self, obligation: ReportingObligationRecord, *, producer: bool
    ) -> tuple[ReportingObligationRecord, bool]:
        key = obligation.generation_key
        async with (
            self._checkout_budget(bulk=producer) as timeout,
            self._connection(timeout=timeout) as connection,
            connection.transaction(),
        ):
            await self._lock_account(
                connection,
                key.account_id,
                producer=producer,
                producer_lock_timeout_ms=(
                    self._latest_period_lock_timeout_ms(obligation)
                    if producer
                    else self._producer_lock_timeout_ms
                ),
            )
            await self._require_writable_generation(connection, key)
            existing_row = await (
                await connection.execute(
                    f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
                    " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                    " AND delivery_config_version = %s AND offering_id = %s"
                    " AND period_start = %s AND period_end = %s",
                    (
                        key.account_id,
                        key.consumer_id,
                        key.delivery_config_id,
                        key.delivery_config_version,
                        key.offering_id or "",
                        obligation.period.start,
                        obligation.period.end,
                    ),
                )
            ).fetchone()
            if existing_row is not None:
                return _obligation_from_row(existing_row), False
            if await self._period_is_tombstoned(connection, obligation):
                raise LedgerConflictError(
                    "PERIOD_RETIRED",
                    "this period was retired; a retired obligation is never recreated",
                )
            require_frozen_currency(obligation.currency)
            try:
                inserted = await (
                    await connection.execute(
                        "INSERT INTO reporting_obligations"
                        " (reporting_obligation_id, account_id, delivery_config_id,"
                        "  delivery_config_version, report_definition_id, reporting_profile,"
                        "  feed_purpose, period_key, period_start, period_end, source_timezone,"
                        "  expected_at, scope_resolved_at, automated_recovery_deadline_at,"
                        "  required_finality, coverage_status, media_buy_ids, package_ids,"
                        "  schedule, definition, created_at, currency, consumer_id, offering_id,"
                        "  coverage)"
                        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,"
                        "         %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s, %s,"
                        "         %s::jsonb)"
                        " ON CONFLICT (account_id, consumer_id, delivery_config_id, delive"
                        "ry_config_version, offering_id,"
                        "              period_start, period_end) DO NOTHING"
                        " RETURNING reporting_obligation_id",
                        (
                            obligation.reporting_obligation_id,
                            key.account_id,
                            key.delivery_config_id,
                            key.delivery_config_version,
                            obligation.report_definition_id,
                            obligation.reporting_profile,
                            obligation.feed_purpose,
                            obligation.period.period_key,
                            obligation.period.start,
                            obligation.period.end,
                            obligation.period.source_timezone,
                            obligation.period.expected_at,
                            obligation.scope_resolved_at,
                            obligation.automated_recovery_deadline_at,
                            obligation.required_finality,
                            obligation.coverage_status,
                            _json(sorted(obligation.media_buy_ids)),
                            _json(sorted(obligation.package_ids)),
                            _json(_schedule_payload(obligation.schedule)),
                            (
                                _json(_definition_payload(obligation.definition))
                                if obligation.definition
                                else None
                            ),
                            obligation.created_at,
                            obligation.currency,
                            obligation.consumer_id,
                            obligation.offering_id or "",
                            (
                                _json(obligation.coverage.to_storage_wire())
                                if obligation.coverage is not None
                                else None
                            ),
                        ),
                    )
                ).fetchone()
            except Exception as error:
                raise _translate_integrity_error(error) from error
            if inserted is not None:
                await self._append_change(
                    connection,
                    obligation.account_id,
                    "obligation",
                    obligation.reporting_obligation_id,
                    consumer_id=obligation.consumer_id,
                    obligation_id=obligation.reporting_obligation_id,
                )
                if self._notifications_enabled:
                    await self._dirty_status(
                        connection,
                        ReportingStatusScope.for_obligation(obligation),
                        "obligation",
                        after=ReportingStatusEvidence(
                            "obligation", obligation.reporting_obligation_id
                        ),
                    )
                return obligation, True
        # Another worker won the period close; converge on its obligation.
        existing = await self.find_obligation(
            account_id=obligation.account_id,
            consumer_id=obligation.consumer_id,
            delivery_config_id=obligation.delivery_config_id,
            delivery_config_version=obligation.delivery_config_version,
            period_start=obligation.period.start,
            period_end=obligation.period.end,
            offering_id=obligation.offering_id,
        )
        if existing is None:  # pragma: no cover - only under concurrent deletion
            raise LedgerConflictError(
                "OBLIGATION_LOST", "the obligation vanished between insert and read"
            )
        return existing, False

    async def get_obligation(
        self, *, account_id: str, reporting_obligation_id: str
    ) -> ReportingObligationRecord | None:
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
                    " WHERE account_id = %s AND reporting_obligation_id = %s",
                    (account_id, reporting_obligation_id),
                )
            ).fetchone()
        return _obligation_from_row(row) if row else None

    async def find_obligation(
        self,
        *,
        account_id: str,
        consumer_id: str,
        delivery_config_id: str,
        delivery_config_version: int,
        period_start: datetime,
        period_end: datetime,
        offering_id: str | None = None,
    ) -> ReportingObligationRecord | None:
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
                    " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                    " AND delivery_config_version = %s AND offering_id = %s"
                    " AND period_start = %s AND period_end = %s",
                    (
                        account_id,
                        consumer_id,
                        delivery_config_id,
                        delivery_config_version,
                        offering_id or "",
                        period_start,
                        period_end,
                    ),
                )
            ).fetchone()
        return _obligation_from_row(row) if row else None

    # -- reporting-subscription owed sets ----------------------------------

    async def list_generation_obligations(
        self, generation_key: ReportingConfigurationGenerationKey
    ) -> tuple[ReportingObligationRecord, ...]:
        """One generation's obligations in period order (an owed set is exactly these)."""
        async with self._connection() as connection:
            rows = await (
                await connection.execute(
                    f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
                    " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                    " AND delivery_config_version = %s AND offering_id = %s"
                    " ORDER BY period_start, period_end, reporting_obligation_id",
                    (
                        generation_key.account_id,
                        generation_key.consumer_id,
                        generation_key.delivery_config_id,
                        generation_key.delivery_config_version,
                        generation_key.offering_id or "",
                    ),
                )
            ).fetchall()
        return tuple(_obligation_from_row(row) for row in rows)

    async def record_owed_set_progress(
        self, generation_key: ReportingConfigurationGenerationKey, through: datetime
    ) -> datetime:
        """Advance an owed set's completeness horizon; it never moves backwards."""
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, generation_key.account_id)
            row = await (
                await connection.execute(
                    "SELECT offering_id FROM reporting_configurations WHERE account_id=%s"
                    " AND consumer_id=%s AND delivery_config_id=%s AND delivery_config_version=%s"
                    " AND offering_id=%s",
                    (
                        generation_key.account_id,
                        generation_key.consumer_id,
                        generation_key.delivery_config_id,
                        generation_key.delivery_config_version,
                        generation_key.offering_id or "",
                    ),
                )
            ).fetchone()
            if row is None or not row[0]:
                raise LedgerConflictError(
                    "UNKNOWN_CONFIGURATION_GENERATION",
                    "owed-set progress applies only to a reporting subscription generation",
                )
            stored = await (
                await connection.execute(
                    "INSERT INTO adcp_reporting_owed_set_progress (account_id, consumer_id,"
                    " delivery_config_id, delivery_config_version, offering_id, owed_through)"
                    " VALUES (%s, %s, %s, %s, %s, %s)"
                    " ON CONFLICT (account_id, consumer_id, delivery_config_id,"
                    " delivery_config_version, offering_id) DO UPDATE SET owed_through ="
                    " GREATEST(adcp_reporting_owed_set_progress.owed_through,"
                    " EXCLUDED.owed_through)"
                    " RETURNING owed_through",
                    (
                        generation_key.account_id,
                        generation_key.consumer_id,
                        generation_key.delivery_config_id,
                        generation_key.delivery_config_version,
                        generation_key.offering_id,
                        _utc(through),
                    ),
                )
            ).fetchone()
        return _utc(stored[0])

    async def owed_set_through(
        self, generation_key: ReportingConfigurationGenerationKey
    ) -> datetime | None:
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT owed_through FROM adcp_reporting_owed_set_progress"
                    " WHERE account_id=%s AND consumer_id=%s AND delivery_config_id=%s"
                    " AND delivery_config_version=%s AND offering_id=%s",
                    (
                        generation_key.account_id,
                        generation_key.consumer_id,
                        generation_key.delivery_config_id,
                        generation_key.delivery_config_version,
                        generation_key.offering_id or "",
                    ),
                )
            ).fetchone()
        return _utc(row[0]) if row else None

    async def producer_closed_through(
        self, configuration: ReportingConfiguration
    ) -> datetime | None:
        key = configuration.generation_key
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT max(period_end) FROM reporting_obligations"
                    " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                    " AND delivery_config_version = %s",
                    (
                        key.account_id,
                        key.consumer_id,
                        key.delivery_config_id,
                        key.delivery_config_version,
                    ),
                )
            ).fetchone()
        return row[0] if row else None

    # -- revisions --------------------------------------------------------

    async def commit_revision(
        self, revision: ReportingRevisionRecord, rows: Sequence[dict[str, Any]]
    ) -> ReportingRevisionRecord:
        rows = tuple(deepcopy(row) for row in rows)
        if revision.row_count != len(rows):
            raise LedgerConflictError(
                "ROW_COUNT_MISMATCH",
                f"revision declares {revision.row_count} rows but {len(rows)} were supplied",
            )
        validate_managed_revision_rows(revision, rows)
        digest = _fingerprint(_revision_payload(revision))
        from adcp.reporting.ledger.store import (
            revision_data_through_evidence_matches,
            validate_revision_coverage,
            validate_revision_data_through,
        )

        standalone = self._standalone_producer_wait()
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(
                connection,
                revision.account_id,
                producer=standalone,
                producer_lock_timeout_ms=self._producer_lock_timeout_ms,
            )
            existing = await (
                await connection.execute(
                    f"SELECT {_REVISION_COLUMNS}, content_sha256 FROM reporting_revisions"  # noqa: S608  # nosec B608
                    " WHERE reporting_revision_id = %s AND account_id = %s",
                    (revision.reporting_revision_id, revision.account_id),
                )
            ).fetchone()
            if existing is not None:
                if existing[-1] != digest:
                    raise LedgerConflictError(
                        "REVISION_IMMUTABLE",
                        f"revision {revision.reporting_revision_id} already exists with "
                        "different content; a restatement is a new revision",
                    )
                retained = _revision_from_row(existing[:-1])
                if not revision_data_through_evidence_matches(retained, revision):
                    raise LedgerConflictError(
                        "REVISION_IMMUTABLE",
                        f"revision {revision.reporting_revision_id} already exists with "
                        "different data-through evidence",
                    )
                return retained
            obligation = await (
                await connection.execute(
                    f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
                    " WHERE reporting_obligation_id = %s AND account_id = %s",
                    (revision.reporting_obligation_id, revision.account_id),
                )
            ).fetchone()
            if obligation is None:
                raise LedgerConflictError(
                    "OBLIGATION_NOT_FOUND",
                    "a revision must attach to an obligation committed at the period close",
                )
            stored_obligation = _obligation_from_row(obligation)
            await self._require_period_lease(connection, stored_obligation)
            cutover = await self._require_writable_generation(
                connection, stored_obligation.generation_key
            )
            if not period_precedes_cutover(stored_obligation.period.start, cutover):
                raise LedgerConflictError(
                    "INVALID_PERIOD",
                    "the obligation period is outside the configuration generation",
                )
            if await self._period_is_tombstoned(connection, stored_obligation):
                raise LedgerConflictError(
                    "PERIOD_RETIRED",
                    "this period is being retired; no revision may be added to it",
                )
            validate_revision_currency(stored_obligation, revision, rows)
            validate_revision_data_through(stored_obligation, revision)
            validate_revision_coverage(stored_obligation, revision, rows)
            revision_history = await (
                await connection.execute(
                    "SELECT EXISTS(SELECT 1 FROM reporting_revisions"
                    " WHERE account_id=%s AND reporting_obligation_id=%s),"
                    " EXISTS(SELECT 1 FROM reporting_revisions"
                    " WHERE account_id=%s AND reporting_obligation_id=%s"
                    " AND finality='official')",
                    (
                        revision.account_id,
                        revision.reporting_obligation_id,
                        revision.account_id,
                        revision.reporting_obligation_id,
                    ),
                )
            ).fetchone()
            assert revision_history is not None
            has_revisions, has_official = revision_history
            tables = await self._provisional_tables(connection)
            if not tables.isdisjoint(_PROVISIONAL_HISTORY_TABLES):
                pending = await (
                    await connection.execute(
                        "SELECT 1 FROM reporting_provisional_acquisitions a"
                        " LEFT JOIN reporting_restatement_checkpoints c"
                        " USING (account_id, reporting_obligation_id)"
                        " WHERE a.account_id=%s AND a.reporting_obligation_id=%s"
                        " AND a.ordinal >= COALESCE(c.next_observation, 0) LIMIT 1",
                        (revision.account_id, revision.reporting_obligation_id),
                    )
                ).fetchone()
                if pending is not None:
                    raise LedgerConflictError(
                        "OBSERVATION_CONFLICT", "a source acquisition is reserved"
                    )
            if revision.finality == "snapshot" and has_official:
                raise LedgerConflictError(
                    "OFFICIAL_REVISION_TERMINAL",
                    "a new snapshot cannot follow the official revision",
                )
            if revision.supersedes_reporting_revision_id:
                await self._require_current_leaf(connection, revision)
            elif revision.finality == "snapshot" and has_revisions:
                raise LedgerConflictError(
                    "SUPERSEDES_STALE", "the obligation already has a snapshot root"
                )
            write_error = None
            try:
                await connection.execute(
                    "INSERT INTO reporting_revisions"
                    " (reporting_revision_id, account_id, reporting_obligation_id, finality,"
                    "  revision_content_sha256, row_count, control_totals, observed_at,"
                    "  data_through, data_through_precision, created_at,"
                    "  supersedes_reporting_revision_id,"
                    "  finality_basis, finality_policy_id, finalized_at, readable,"
                    "  readable_at_commit, source_publication_id, source_manifest_sha256,"
                    "  content_sha256, canonical_content_digest, managed_control_totals, coverage)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s,"
                    "         %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb)",
                    (
                        revision.reporting_revision_id,
                        revision.account_id,
                        revision.reporting_obligation_id,
                        revision.finality,
                        revision.revision_content_sha256,
                        revision.row_count,
                        _json([[name, value] for name, value in revision.control_totals]),
                        revision.observed_at,
                        revision.data_through,
                        revision.data_through_precision,
                        revision.created_at,
                        revision.supersedes_reporting_revision_id,
                        revision.finality_basis,
                        revision.finality_policy_id,
                        revision.finalized_at,
                        revision.readable,
                        revision.readable_at_commit,
                        revision.source_publication_id,
                        revision.source_manifest_sha256,
                        digest,
                        (
                            _json(revision.canonical_content_digest.to_wire())
                            if revision.canonical_content_digest is not None
                            else None
                        ),
                        (
                            _json([item.to_wire() for item in revision.managed_control_totals])
                            if revision.managed_control_totals is not None
                            else None
                        ),
                        (
                            _json(revision.coverage.to_wire())
                            if revision.coverage is not None
                            else None
                        ),
                    ),
                )
            except Exception as error:  # psycopg raises UniqueViolation subclasses
                write_error = _translate_integrity_error(error)
            if write_error is not None:
                raise write_error
            if self._row_storage is not None:
                from adcp_reporting_storage.ledger.row_write import persist_revision_row_set

                await persist_revision_row_set(
                    self,
                    connection,
                    revision,
                    rows,
                    self._staged_rows.pop(_staged_key(revision), None),
                )
            elif rows:
                await connection.cursor().executemany(
                    "INSERT INTO reporting_revision_rows"
                    " (reporting_revision_id, ordinal, row_payload)"
                    " SELECT reporting_revision_id, %s, %s::jsonb FROM reporting_revisions"
                    " WHERE account_id = %s AND reporting_revision_id = %s",
                    [
                        (ordinal, _json(row), revision.account_id, revision.reporting_revision_id)
                        for ordinal, row in enumerate(rows)
                    ],
                )
            await self._append_change(
                connection,
                revision.account_id,
                "revision",
                revision.reporting_revision_id,
                consumer_id=_obligation_from_row(obligation).consumer_id,
                obligation_id=revision.reporting_obligation_id,
            )
            if self._notifications_enabled:
                from adcp.reporting.ledger.notification_events import revision_event

                event = revision_event(
                    revision,
                    await self._notification_now(connection),
                    consumer_id=_obligation_from_row(obligation).consumer_id,
                    first_revision=not has_revisions,
                )
                if event is not None:
                    await self._record_notification(connection, event)
                await self._dirty_status(
                    connection,
                    ReportingStatusScope.for_obligation(_obligation_from_row(obligation)),
                    "revision",
                    after=ReportingStatusEvidence(
                        "revision",
                        revision.reporting_revision_id,
                        readable=revision.readable,
                        supersedes_id=revision.supersedes_reporting_revision_id,
                    ),
                )
        return revision

    async def _write_revision_row_set(
        self,
        connection: Any,
        revision: ReportingRevisionRecord,
        rows: Sequence[dict[str, Any]],
        *,
        binding_id: str | None = None,
    ) -> None:
        """Prepare and store a revision's rows in this transaction (``postgres`` bindings only).

        Used by the inline-row migration, which has no upload phase. The commit path
        goes through :func:`~adcp_reporting_storage.ledger.row_write.persist_revision_row_set`.
        """
        from adcp_reporting_storage.ledger.row_write import prepare_revision_row_set

        storage = self._row_storage
        assert storage is not None
        prepared = await prepare_revision_row_set(self, revision, rows, binding_id=binding_id)
        if prepared.binding.kind != "postgres":
            raise ReportingRowStoreError(
                "INVALID_INPUT",
                "migrated rows are written inside the ledger transaction;"
                " select a postgres binding",
            )
        await storage.write_in_transaction(connection, prepared)

    async def stage_revision_rows(
        self, revision: ReportingRevisionRecord, rows: Sequence[dict[str, Any]]
    ) -> bool:
        """Upload an ``object``-bound revision's chunks ahead of its ledger commit.

        Call this before ``commit_revision`` (and outside any store transaction) so
        the upload runs without a transaction or the account lock. The producer
        does this for you. ``commit_revision`` then writes the locators and closes
        the write intent atomically with the header. Returns whether anything was
        staged; replays and stores without row storage return ``False``.
        """
        from adcp_reporting_storage.ledger.row_write import stage_revision_rows

        if self._row_storage is None:
            return False
        rows = tuple(deepcopy(row) for row in rows)
        if revision.row_count != len(rows):
            raise LedgerConflictError(
                "ROW_COUNT_MISMATCH",
                f"revision declares {revision.row_count} rows but {len(rows)} were supplied",
            )
        validate_managed_revision_rows(revision, rows)
        staged = await stage_revision_rows(self, revision, rows)
        if staged is None:
            return False
        self._staged_rows[_staged_key(revision)] = staged
        return True

    def discard_staged_revision_rows(self, revision: ReportingRevisionRecord) -> None:
        """Forget staged chunks of a revision that will not commit; the intent expires."""
        self._staged_rows.pop(_staged_key(revision), None)

    async def _row_sets_present(self, connection: Any) -> bool:
        if self._row_sets_known:
            return True
        row = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema()) || '.adcp_reporting_row_sets')"
            )
        ).fetchone()
        self._row_sets_known = row is not None and row[0] is not None
        return self._row_sets_known

    @staticmethod
    async def _require_current_leaf(connection: Any, revision: ReportingRevisionRecord) -> None:
        target = revision.supersedes_reporting_revision_id
        row = await (
            await connection.execute(
                "SELECT r.reporting_revision_id,"
                " EXISTS (SELECT 1 FROM reporting_revisions s"
                "         WHERE s.account_id = r.account_id"
                "           AND s.supersedes_reporting_revision_id = r.reporting_revision_id)"
                " FROM reporting_revisions r"
                " WHERE r.reporting_revision_id = %s AND r.account_id = %s"
                "   AND r.reporting_obligation_id = %s",
                (target, revision.account_id, revision.reporting_obligation_id),
            )
        ).fetchone()
        if row is None:
            raise LedgerConflictError(
                "SUPERSEDES_UNKNOWN", f"revision {target} is not part of this obligation's chain"
            )
        if row[1]:
            raise LedgerConflictError(
                "SUPERSEDES_STALE",
                f"revision {target} has already been superseded; a stale pointer would fork "
                "the chain and let a successful retry erase a recorded restatement",
            )

    async def list_revisions(
        self, *, account_id: str, reporting_obligation_id: str
    ) -> tuple[ReportingRevisionRecord, ...]:
        async with self._connection() as connection:
            rows = await (
                await connection.execute(
                    f"SELECT {_REVISION_COLUMNS} FROM reporting_revisions"  # noqa: S608  # nosec B608
                    " WHERE account_id = %s AND reporting_obligation_id = %s"
                    " ORDER BY created_at, reporting_revision_id",
                    (account_id, reporting_obligation_id),
                )
            ).fetchall()
        return tuple(_revision_from_row(row) for row in rows)

    async def get_provisional_acquisition(
        self, *, account_id: str, reporting_obligation_id: str, ordinal: int
    ) -> ProvisionalAcquisition | None:
        async with self._connection() as connection:
            await self._provisional_tables(connection)
            row = await (
                await connection.execute(
                    "SELECT payload FROM reporting_provisional_acquisitions"
                    " WHERE account_id=%s AND reporting_obligation_id=%s AND ordinal=%s",
                    (account_id, reporting_obligation_id, ordinal),
                )
            ).fetchone()
        return ProvisionalAcquisition.from_wire(row[0]) if row is not None else None

    async def reserve_provisional_acquisition(
        self, acquisition: ProvisionalAcquisition
    ) -> ProvisionalAcquisition:
        standalone = self._standalone_producer_wait()
        async with self.transaction(), self._connection() as connection:
            await self._lock_account(
                connection,
                acquisition.account_id,
                producer=standalone,
                producer_lock_timeout_ms=self._producer_lock_timeout_ms,
            )
            await self._require_provisional_schema(connection)
            key = (acquisition.account_id, acquisition.obligation_id, acquisition.ordinal)
            existing = await (
                await connection.execute(
                    "SELECT payload FROM reporting_provisional_acquisitions"
                    " WHERE account_id=%s AND reporting_obligation_id=%s AND ordinal=%s",
                    key,
                )
            ).fetchone()
            obligation = await self.get_obligation(
                account_id=acquisition.account_id,
                reporting_obligation_id=acquisition.obligation_id,
            )
            if obligation is None:
                raise LedgerConflictError("OBLIGATION_NOT_FOUND", "unknown observation obligation")
            if not acquisition.binds(obligation):
                raise LedgerConflictError("OBSERVATION_CONFLICT", "acquisition generation differs")
            if existing is not None:
                retained = ProvisionalAcquisition.from_wire(existing[0])
                if not retained.binds(obligation):
                    raise LedgerConflictError(
                        "OBSERVATION_CONFLICT",
                        "retained source acquisition lacks matching consumer identity; "
                        "operator reconciliation and a new configuration generation are required",
                    )
                return retained
            duplicate = await (
                await connection.execute(
                    "SELECT 1 FROM reporting_provisional_acquisitions"
                    " WHERE account_id=%s AND source_execution_key=%s",
                    (acquisition.account_id, acquisition.execution_key),
                )
            ).fetchone()
            if duplicate is not None:
                raise LedgerConflictError(
                    "OBSERVATION_CONFLICT", "execution key is already reserved"
                )
            checkpoint = await self.get_restatement_checkpoint(
                account_id=acquisition.account_id,
                reporting_obligation_id=acquisition.obligation_id,
            )
            expected = (
                checkpoint.next_observation
                if checkpoint
                else len(
                    await self.list_revisions(
                        account_id=acquisition.account_id,
                        reporting_obligation_id=acquisition.obligation_id,
                    )
                )
            )
            if acquisition.ordinal != expected:
                raise LedgerConflictError("OBSERVATION_CONFLICT", "observation ordinal changed")
            await connection.execute(
                "INSERT INTO reporting_provisional_acquisitions"
                " (account_id,reporting_obligation_id,ordinal,source_execution_key,payload)"
                " VALUES (%s,%s,%s,%s,%s::jsonb)",
                (*key, acquisition.execution_key, _json(acquisition.to_wire())),
            )
            return ProvisionalAcquisition.from_wire(acquisition.to_wire())

    async def get_provisional_observation(
        self, *, account_id: str, reporting_obligation_id: str
    ) -> ProvisionalObservation | None:
        history = await self.list_provisional_observations(
            account_id=account_id, reporting_obligation_id=reporting_obligation_id, limit=1
        )
        return history[0] if history else None

    async def verify_snapshot_origin(self, revision: ReportingRevisionRecord) -> None:
        async with self._connection() as connection:
            await self._provisional_tables(connection)
            witness = await (
                await connection.execute(
                    "SELECT origin FROM (SELECT COALESCE("
                    " CASE WHEN payload #>> '{acquisition,predecessor_revision_id}'"
                    " IS DISTINCT FROM reporting_revision_id"
                    " THEN payload #>> '{manifest,publication_id}' END,"
                    " payload->>'revision_publication_id') AS origin, ordinal"
                    " FROM adcp_reporting_provisional_history WHERE account_id=%s"
                    " AND reporting_obligation_id=%s AND reporting_revision_id=%s) refs"
                    " WHERE origin IS NOT NULL ORDER BY ordinal LIMIT 1",
                    (
                        revision.account_id,
                        revision.reporting_obligation_id,
                        revision.reporting_revision_id,
                    ),
                )
            ).fetchone()
        if witness is not None:
            ledger_store.validate_snapshot_origin(revision, witness[0])

    async def get_stabilization_schedule(
        self, generation: ReportingConfigurationGenerationKey
    ) -> provisional_models.ProvisionalPolicy | None:
        async with self._connection() as connection:
            # configure() can precede schema creation on a brand-new installation.
            tables = await self._provisional_tables(connection)
            if tables.isdisjoint(_PROVISIONAL_HISTORY_TABLES):
                return None
            await self._require_provisional_schema(connection)
            policy_join = self._stabilization_checkpoint_join(tables)
            row = await (
                await connection.execute(
                    "SELECT a.payload->'policy' FROM reporting_obligations o"  # noqa: S608  # nosec B608
                    " JOIN reporting_provisional_acquisitions a"
                    " USING(account_id, reporting_obligation_id)"
                    " LEFT JOIN adcp_reporting_provisional_history h"
                    " USING(account_id, reporting_obligation_id, ordinal)"
                    " LEFT JOIN reporting_restatement_checkpoints c"
                    " USING(account_id, reporting_obligation_id)"
                    f"{policy_join}"
                    " WHERE o.account_id=%s AND o.consumer_id=%s AND o.delivery_config_id=%s"
                    " AND o.delivery_config_version=%s"
                    " AND a.payload #>> '{request,trigger}' = 'scheduled_poll'"
                    " AND a.payload #>> '{request,publication_class}'"
                    " = 'PROVISIONAL_SNAPSHOT'"
                    " AND (a.payload->>'output_finality' IS NULL OR (h.ordinal IS NULL"
                    " AND a.payload->>'output_finality'='official'"
                    " AND a.payload #>> '{policy,until_stabilized}' IS DISTINCT FROM 'true'))"
                    " AND (h.ordinal IS NOT NULL OR c.next_observation IS NULL"
                    " OR c.next_observation=a.ordinal OR (c.next_observation>a.ordinal"
                    " AND s.stabilization_policy=a.payload->'policy'))"
                    " AND (o.required_finality='official'"
                    " OR a.payload #>> '{policy,until_stabilized}' = 'true'"
                    " OR a.payload #>> '{policy,official_close_lag_us}' IS NOT NULL)"
                    " ORDER BY (h.ordinal IS NOT NULL) DESC,"
                    " COALESCE(h.payload->>'checked_at',"
                    " a.payload #>> '{request,period,source_read_cutoff_at}')::timestamptz DESC,"
                    " a.ordinal DESC LIMIT 1",
                    (
                        generation.account_id,
                        generation.consumer_id,
                        generation.delivery_config_id,
                        generation.delivery_config_version,
                    ),
                )
            ).fetchone()
        return provisional_models.ProvisionalPolicy.from_wire(row[0]) if row is not None else None

    async def list_provisional_observations(
        self,
        *,
        account_id: str,
        reporting_obligation_id: str,
        limit: int,
        scheduled_snapshots_only: bool = False,
    ) -> tuple[ProvisionalObservation, ...]:
        if type(limit) is not int or limit <= 0:
            raise ValueError("observation history limit must be a positive integer")
        async with self._connection() as connection:
            await self._require_provisional_schema(connection)
            rows = await (
                await connection.execute(
                    "SELECT payload FROM adcp_reporting_provisional_history"
                    " WHERE account_id=%s AND reporting_obligation_id=%s"
                    " AND (NOT %s OR ("
                    " payload #>> '{acquisition,request,trigger}' = 'scheduled_poll'"
                    " AND payload #>> '{acquisition,request,publication_class}'"
                    " = 'PROVISIONAL_SNAPSHOT'"
                    " AND payload #>> '{acquisition,output_finality}' IS NULL))"
                    " ORDER BY ordinal DESC LIMIT %s",
                    (
                        account_id,
                        reporting_obligation_id,
                        scheduled_snapshots_only,
                        min(limit, _BIGINT_MAX),
                    ),
                )
            ).fetchall()
        return tuple(ProvisionalObservation.from_wire(row[0]) for row in reversed(rows))

    async def commit_provisional_observation(
        self,
        observation: ProvisionalObservation,
        revision: ReportingRevisionRecord | None,
        rows: Sequence[dict[str, Any]],
    ) -> ReportingRevisionRecord:
        acquisition = observation.acquisition
        key = (acquisition.account_id, acquisition.obligation_id, acquisition.ordinal)
        reuse_candidate = ledger_store.validate_provisional_revision(observation, revision)
        standalone = self._standalone_producer_wait()
        async with self.transaction(), self._connection() as connection:
            await self._lock_account(
                connection,
                acquisition.account_id,
                producer=standalone,
                producer_lock_timeout_ms=self._producer_lock_timeout_ms,
            )
            await self._require_provisional_schema(connection)
            obligation = await self.get_obligation(
                account_id=acquisition.account_id,
                reporting_obligation_id=acquisition.obligation_id,
            )
            if obligation is None or not acquisition.binds(obligation):
                raise LedgerConflictError(
                    "OBSERVATION_CONFLICT",
                    "observation replay differs: acquisition does not bind this obligation",
                )
            await self._require_period_lease(connection, obligation)
            require_origin = acquisition.requires_snapshot_origin(obligation)
            existing = await (
                await connection.execute(
                    "SELECT reporting_revision_id,payload FROM adcp_reporting_provisional_history"
                    " WHERE account_id=%s AND reporting_obligation_id=%s AND ordinal=%s",
                    key,
                )
            ).fetchone()
            if existing is not None:
                retained_observation = ProvisionalObservation.from_wire(existing[1])
                if (
                    retained_observation.acquisition != acquisition
                    or existing[0] != observation.revision_id
                ):
                    raise LedgerConflictError("OBSERVATION_CONFLICT", "observation replay differs")
                retained_revision = await self.get_revision(
                    account_id=acquisition.account_id, reporting_revision_id=existing[0]
                )
                if retained_revision is None:
                    raise LedgerConflictError(
                        "HISTORY_UNAVAILABLE", "observation revision is missing"
                    )
                ledger_store.validate_snapshot_origin(
                    retained_revision, retained_observation.revision_publication_id
                )
                if require_origin and retained_revision.finality == "snapshot":
                    await self.verify_snapshot_origin(retained_revision)
                    ledger_store.validate_snapshot_origin(
                        retained_revision, observation.revision_publication_id
                    )
                # Reuse the immutable publication replay checks while holding
                # the observation's account lock and transaction.
                reused = reuse_candidate and existing[0] == observation.revision_id
                if retained_revision.finality == "snapshot" or revision is None or reused:
                    ledger_store.validate_retained_provisional_observation(
                        retained_revision, retained_observation, rows
                    )
                if revision is None or reused:
                    return retained_revision
                return await self.commit_revision(revision, rows)
            reserved = await (
                await connection.execute(
                    "SELECT payload FROM reporting_provisional_acquisitions"
                    " WHERE account_id=%s AND reporting_obligation_id=%s AND ordinal=%s",
                    key,
                )
            ).fetchone()
            if reserved is None or ProvisionalAcquisition.from_wire(reserved[0]) != acquisition:
                raise LedgerConflictError("OBSERVATION_CONFLICT", "acquisition was not reserved")
            checkpoint = await self.get_restatement_checkpoint(
                account_id=acquisition.account_id,
                reporting_obligation_id=acquisition.obligation_id,
            )
            if checkpoint is not None and checkpoint.next_observation != acquisition.ordinal:
                raise LedgerConflictError("OBSERVATION_CONFLICT", "observation ordinal changed")
            # Consume the reservation under the account lock. Failure of the
            # ordinary revision write also rolls this checkpoint back.
            await self.record_restatement_checkpoint(
                RestatementCheckpoint.after_acquisition(
                    acquisition, observation.checked_at, observation.provisional_until, checkpoint
                )
            )
            if revision is None or reuse_candidate:
                if acquisition.predecessor_revision_id != observation.revision_id:
                    raise LedgerConflictError(
                        "OBSERVATION_CONFLICT", "snapshot predecessor differs"
                    )
                committed = await self.get_revision(
                    account_id=acquisition.account_id,
                    reporting_revision_id=observation.revision_id,
                )
                if (
                    committed is None
                    or committed.finality != "snapshot"
                    or committed.reporting_obligation_id != acquisition.obligation_id
                ):
                    raise LedgerConflictError(
                        "HISTORY_UNAVAILABLE", "snapshot predecessor is missing"
                    )
                current = await (
                    await connection.execute(
                        "SELECT 1 FROM reporting_revisions"
                        " WHERE account_id=%s AND reporting_obligation_id=%s"
                        " AND finality='snapshot' AND supersedes_reporting_revision_id=%s"
                        " LIMIT 1",
                        (*key[:2], observation.revision_id),
                    )
                ).fetchone()
                if current is not None:
                    raise LedgerConflictError(
                        "OBSERVATION_CONFLICT", "snapshot predecessor is no longer current"
                    )
                if require_origin:
                    await self.verify_snapshot_origin(committed)
                ledger_store.validate_retained_provisional_observation(
                    committed,
                    observation.bind_revision(committed, require_origin=require_origin),
                    rows,
                    require_readable=False,
                    require_origin=require_origin,
                )
                if not committed.readable:
                    if revision is None:
                        raise LedgerConflictError(
                            "HISTORY_UNAVAILABLE", "snapshot predecessor is not readable"
                        )
                    committed = await self.commit_revision(revision, rows)
                    observation = replace(observation, revision_id=committed.reporting_revision_id)
            else:
                committed = await self.commit_revision(revision, rows)
            observation = observation.bind_revision(committed, require_origin=require_origin)
            from psycopg import sql

            observation_table = (
                "adcp_reporting_reused_observations"
                if revision is None or reuse_candidate
                else "reporting_provisional_observations"
            )
            await connection.execute(
                sql.SQL(
                    "INSERT INTO {} (account_id,reporting_obligation_id,ordinal,"
                    "reporting_revision_id,payload) VALUES (%s,%s,%s,%s,%s::jsonb)"
                ).format(sql.Identifier(observation_table)),
                (*key, committed.reporting_revision_id, _json(observation.to_wire())),
            )
            return committed

    async def get_retry_schedule(self, *, scope_key: str) -> RetryScheduleEntry | None:
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT retry_not_before, attempt, blocked, recorded_at"
                    " FROM adcp_reporting_producer_retry_schedules"
                    " WHERE scope_key = %s",
                    (scope_key,),
                )
            ).fetchone()
        return (
            RetryScheduleEntry(scope_key, _utc(row[0]), int(row[1]), row[2], _utc(row[3]))
            if row
            else None
        )

    async def record_retry_schedule(self, entry: RetryScheduleEntry) -> RetryScheduleEntry:
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    "INSERT INTO adcp_reporting_producer_retry_schedules"
                    " (scope_key, retry_not_before, attempt, blocked, recorded_at)"
                    " VALUES (%s, %s, %s, %s, %s)"
                    " ON CONFLICT (scope_key) DO UPDATE SET"
                    " retry_not_before = CASE WHEN EXCLUDED.attempt = 0 OR EXCLUDED.blocked"
                    " OR adcp_reporting_producer_retry_schedules.blocked OR %s"
                    " THEN EXCLUDED.retry_not_before ELSE GREATEST("
                    " adcp_reporting_producer_retry_schedules.retry_not_before,"
                    " EXCLUDED.retry_not_before) END,"
                    " attempt = EXCLUDED.attempt, blocked = EXCLUDED.blocked,"
                    " recorded_at = EXCLUDED.recorded_at"
                    " WHERE EXCLUDED.recorded_at >="
                    " adcp_reporting_producer_retry_schedules.recorded_at"
                    " AND (EXCLUDED.attempt = 0 OR EXCLUDED.blocked OR %s"
                    " OR (NOT adcp_reporting_producer_retry_schedules.blocked AND"
                    " adcp_reporting_producer_retry_schedules.attempt <= EXCLUDED.attempt))"
                    " RETURNING retry_not_before, attempt, blocked, recorded_at",
                    (
                        entry.scope_key,
                        entry.retry_not_before,
                        entry.attempt,
                        entry.blocked,
                        entry.recorded_at,
                        entry.replayed,
                        entry.replayed,
                    ),
                )
            ).fetchone()
        if row is None:
            stored = await self.get_retry_schedule(scope_key=entry.scope_key)
            assert stored is not None
            return stored
        return RetryScheduleEntry(entry.scope_key, _utc(row[0]), int(row[1]), row[2], _utc(row[3]))

    async def get_restatement_checkpoint(
        self, *, account_id: str, reporting_obligation_id: str
    ) -> RestatementCheckpoint | None:
        async with self._connection() as connection:
            tables = await self._provisional_tables(connection)
            policy_join = self._stabilization_checkpoint_join(tables)
            row = await (
                await connection.execute(
                    "SELECT c.account_id, c.reporting_obligation_id, c.checked_at,"  # noqa: S608  # nosec B608
                    " c.next_observation, c.provisional_until, s.stabilization_policy,"
                    " s.next_stabilization_due_at"
                    f" FROM reporting_restatement_checkpoints c{policy_join}"
                    " WHERE c.account_id = %s AND c.reporting_obligation_id = %s",
                    (account_id, reporting_obligation_id),
                )
            ).fetchone()
        if row is None:
            return None
        return RestatementCheckpoint(
            account_id=row[0],
            reporting_obligation_id=row[1],
            checked_at=_utc(row[2]),
            next_observation=int(row[3]),
            provisional_until=_utc(row[4]) if row[4] else None,
            stabilization_policy=(
                provisional_models.ProvisionalPolicy.from_wire(row[5]) if row[5] else None
            ),
            next_stabilization_due_at=_utc(row[6]) if row[6] else None,
        )

    async def record_restatement_checkpoint(
        self, checkpoint: RestatementCheckpoint
    ) -> RestatementCheckpoint:
        async with self._connection() as connection, connection.transaction():
            await self._provisional_tables(connection)
            obligation = await (
                await connection.execute(
                    "SELECT 1 FROM reporting_obligations"
                    " WHERE reporting_obligation_id = %s AND account_id = %s",
                    (checkpoint.reporting_obligation_id, checkpoint.account_id),
                )
            ).fetchone()
            if obligation is None:
                raise LedgerConflictError(
                    "OBLIGATION_NOT_FOUND",
                    "a restatement checkpoint must attach to an obligation for this account",
                )
            row = await (
                await connection.execute(
                    "INSERT INTO reporting_restatement_checkpoints"
                    " (account_id, reporting_obligation_id, checked_at, next_observation,"
                    "  provisional_until)"
                    " VALUES (%s, %s, %s, %s, %s)"
                    " ON CONFLICT (reporting_obligation_id) DO UPDATE SET"
                    " checked_at = EXCLUDED.checked_at,"
                    " next_observation = EXCLUDED.next_observation,"
                    " provisional_until = EXCLUDED.provisional_until"
                    " WHERE reporting_restatement_checkpoints.account_id = EXCLUDED.account_id"
                    "   AND (reporting_restatement_checkpoints.next_observation"
                    "        < EXCLUDED.next_observation"
                    "     OR (reporting_restatement_checkpoints.next_observation"
                    "         = EXCLUDED.next_observation"
                    "         AND reporting_restatement_checkpoints.checked_at"
                    "             < EXCLUDED.checked_at))"
                    " RETURNING account_id, reporting_obligation_id, checked_at,"
                    " next_observation, provisional_until",
                    (
                        checkpoint.account_id,
                        checkpoint.reporting_obligation_id,
                        checkpoint.checked_at,
                        checkpoint.next_observation,
                        checkpoint.provisional_until,
                    ),
                )
            ).fetchone()
            if row and (
                checkpoint.stabilization_policy is not None
                or checkpoint.next_stabilization_due_at is not None
            ):
                await connection.execute(
                    "INSERT INTO adcp_reporting_stabilization_checkpoints"
                    " (reporting_obligation_id, next_observation, checked_at,"
                    " stabilization_policy, next_stabilization_due_at)"
                    " VALUES (%s, %s, %s, %s::jsonb, %s)"
                    " ON CONFLICT (reporting_obligation_id) DO UPDATE SET"
                    " next_observation=EXCLUDED.next_observation, checked_at=EXCLUDED.checked_at,"
                    " stabilization_policy=EXCLUDED.stabilization_policy,"
                    " next_stabilization_due_at=EXCLUDED.next_stabilization_due_at",
                    (
                        checkpoint.reporting_obligation_id,
                        checkpoint.next_observation,
                        checkpoint.checked_at,
                        (
                            json.dumps(checkpoint.stabilization_policy.to_wire())
                            if checkpoint.stabilization_policy is not None
                            else None
                        ),
                        checkpoint.next_stabilization_due_at,
                    ),
                )
        if row is None:
            stored = await self.get_restatement_checkpoint(
                account_id=checkpoint.account_id,
                reporting_obligation_id=checkpoint.reporting_obligation_id,
            )
            if stored is None:
                raise LedgerConflictError(
                    "OBLIGATION_NOT_FOUND",
                    "a restatement checkpoint must attach to an obligation for this account",
                )
            return stored
        return RestatementCheckpoint(
            account_id=row[0],
            reporting_obligation_id=row[1],
            checked_at=_utc(row[2]),
            next_observation=int(row[3]),
            provisional_until=_utc(row[4]) if row[4] else None,
            stabilization_policy=checkpoint.stabilization_policy,
            next_stabilization_due_at=(
                _utc(checkpoint.next_stabilization_due_at)
                if checkpoint.next_stabilization_due_at is not None
                else None
            ),
        )

    async def get_revision(
        self, *, account_id: str, reporting_revision_id: str
    ) -> ReportingRevisionRecord | None:
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    f"SELECT {_REVISION_COLUMNS} FROM reporting_revisions"  # noqa: S608  # nosec B608
                    " WHERE account_id = %s AND reporting_revision_id = %s",
                    (account_id, reporting_revision_id),
                )
            ).fetchone()
        return _revision_from_row(row) if row else None

    async def get_current_revision(
        self, *, account_id: str, reporting_obligation_id: str
    ) -> ReportingRevisionRecord | None:
        """The obligation's current revision header: the official revision if one exists,
        otherwise the snapshot nothing supersedes yet.

        One indexed lookup. Rows are read separately through the verified paged reader.
        """
        query = "".join(
            (
                "SELECT ",
                _REVISION_COLUMNS,
                " FROM reporting_revisions r WHERE r.account_id = %s",
                " AND r.reporting_obligation_id = %s AND ",
                _CURRENT_REVISION_FILTER,
                _CURRENT_REVISION_ORDER,
                " LIMIT 1",
            )
        )
        async with self._connection() as connection:
            row = await (
                await connection.execute(query, (account_id, reporting_obligation_id))
            ).fetchone()
        return _revision_from_row(row) if row else None

    async def list_current_revisions(
        self,
        *,
        account_id: str,
        period_start_from: datetime,
        period_start_to: datetime,
        delivery_config_id: str | None = None,
        limit: int = 100,
        cursor: str | None = None,
    ) -> ReportingCurrentRevisionsPageV1:
        """Current revision headers for an account's obligations whose period starts in
        ``[period_start_from, period_start_to)``, ordered by period start.

        Obligations without a revision yet are omitted. Page with ``cursor``; the
        cursor format matches the JavaScript SDK's. A change-feed consumer that
        received ``CURSOR_EXPIRED`` resynchronizes from this read.
        """
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        after: tuple[str, str] | None = None
        if cursor is not None:
            try:
                padded = cursor + "=" * (-len(cursor) % 4)
                parsed = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
                start, identity = parsed["start"], parsed["id"]
                if not isinstance(start, str) or not isinstance(identity, str):
                    raise ValueError("invalid")
                # A cursor the JavaScript SDK wrote or a corrupted one must fail as a
                # cursor error here, not as a driver error from the timestamp cast.
                moment = datetime.fromisoformat(start.replace("Z", "+00:00"))
                if moment.tzinfo is None:
                    raise ValueError("invalid")
                after = (start, identity)
            except (ValueError, KeyError, TypeError, UnicodeError, AttributeError):
                raise ValueError("current revisions cursor is invalid") from None
        query = "".join(
            (
                "SELECT ",
                _OUTER_REVISION_COLUMNS,
                ", to_char(o.period_start AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US\"Z\"')",
                " FROM reporting_obligations o JOIN LATERAL (SELECT ",
                _REVISION_COLUMNS,
                " FROM reporting_revisions r WHERE r.account_id = o.account_id",
                " AND r.reporting_obligation_id = o.reporting_obligation_id AND ",
                _CURRENT_REVISION_FILTER,
                _CURRENT_REVISION_ORDER,
                " LIMIT 1) r ON TRUE",
                " WHERE o.account_id = %s AND o.period_start >= %s AND o.period_start < %s",
                " AND (%s::text IS NULL OR o.delivery_config_id = %s)",
                " AND (%s::timestamptz IS NULL OR (o.period_start, o.reporting_obligation_id)",
                "      > (%s::timestamptz, %s::text))",
                " ORDER BY o.period_start, o.reporting_obligation_id LIMIT %s",
            )
        )
        async with self._connection() as connection:
            rows = await (
                await connection.execute(
                    query,
                    (
                        account_id,
                        period_start_from,
                        period_start_to,
                        delivery_config_id,
                        delivery_config_id,
                        after[0] if after else None,
                        after[0] if after else None,
                        after[1] if after else None,
                        limit + 1,
                    ),
                )
            ).fetchall()
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit:
            last = page[-1]
            next_cursor = (
                base64.urlsafe_b64encode(
                    json.dumps({"start": last[-1], "id": last[2]}, separators=(",", ":")).encode()
                )
                .rstrip(b"=")
                .decode("ascii")
            )
        return ReportingCurrentRevisionsPageV1(
            tuple(_revision_from_row(row[:-1]) for row in page), next_cursor
        )

    async def read_revision_rows(
        self,
        *,
        account_id: str,
        reporting_revision_id: str,
        cursor: str | None = None,
        limit: int = 500,
    ) -> ReportingRowPage:
        from adcp.reporting.ledger.store import revision_row_offset

        offset = revision_row_offset(cursor, reporting_revision_id, limit)
        async with self._connection() as connection:
            owned = await (
                await connection.execute(
                    "SELECT row_count, revision_content_sha256,"
                    " (managed_control_totals IS NULL AND jsonb_array_length(control_totals) > 0)"
                    " FROM reporting_revisions"
                    " WHERE account_id = %s AND reporting_revision_id = %s",
                    (account_id, reporting_revision_id),
                )
            ).fetchone()
            if owned is None:
                raise LedgerConflictError("REVISION_NOT_FOUND", "no such revision for this account")
            page_rows = await self._read_row_set_page(
                connection,
                account_id=account_id,
                reporting_revision_id=reporting_revision_id,
                row_count=int(owned[0]),
                revision_sha256=str(owned[1]),
                legacy=bool(owned[2]),
                offset=offset,
                limit=limit,
            )
            if page_rows is None:
                guarded = await self._guard_inline_rows(connection, reporting_revision_id)
                rows = await (
                    await connection.execute(
                        "SELECT row_payload FROM reporting_revision_rows"
                        " WHERE reporting_revision_id = %s"
                        " ORDER BY ordinal OFFSET %s LIMIT %s",
                        (reporting_revision_id, offset, limit),
                    )
                ).fetchall()
                page_rows = [row[0] for row in rows]
                if guarded and len(page_rows) != max(0, min(limit, int(owned[0]) - offset)):
                    raise ReportingRowStoreError(
                        "ROWS_INTEGRITY_FAILED", "inline rows do not cover the revision"
                    )
        if isinstance(page_rows, _DeferredObjectRead):
            # Object-store I/O never holds a pooled database connection: a slow provider
            # on a small pool would exhaust it, and an idle-in-transaction timeout would
            # kill the connection mid-read.
            page_rows = await self._read_object_page(
                page_rows, account_id=account_id, reporting_revision_id=reporting_revision_id
            )
        total = int(owned[0])
        has_more = offset + limit < total
        return ReportingRowPage(
            reporting_revision_id=reporting_revision_id,
            rows=tuple(page_rows),
            total_count=total,
            has_more=has_more,
            cursor=(
                encode_cursor(
                    {"ownership": 2, "revision": reporting_revision_id, "offset": offset + limit}
                )
                if has_more
                else None
            ),
        )

    async def read_verified_revision_rows(
        self,
        *,
        account_id: str,
        reporting_revision_id: str,
        max_bytes: int | None = _DEFAULT_HYDRATION_BYTES,
    ) -> tuple[dict[str, Any], ...]:
        """Every row of one revision, proven against its committed binding.

        Unlike the paged read, which verifies each segment it releases, this reads
        the whole revision and checks ``revision_content_sha256`` over the stored
        bytes, with the totals encoding the revision was written under. Chunked
        revisions are hashed as stored, never re-serialized. A legacy inline
        revision can only be re-canonicalized from JSONB, which proves the same
        binding when its numbers survive that round trip.

        ``max_bytes`` caps hydration of a chunked revision's canonical bytes (default
        256 MiB; ``None`` removes the cap). Raises ``ROWS_INTEGRITY_FAILED`` when the
        rows do not reproduce the binding, and never returns unverified rows.
        """
        from adcp.reporting.ledger.producer import (
            recompute_revision_content_sha256,
            revision_binding_algorithm,
        )

        revision = await self.get_revision(
            account_id=account_id, reporting_revision_id=reporting_revision_id
        )
        if revision is None:
            raise LedgerConflictError("REVISION_NOT_FOUND", "no such revision for this account")
        legacy = revision_binding_algorithm(revision) == "legacy_py_core_pairs_v0"
        storage = self._row_storage or _READ_ONLY_ROW_STORAGE
        typed = [item.to_wire() for item in revision.managed_control_totals or ()]
        pairs = [{"name": name, "value": value} for name, value in revision.control_totals]

        async def read_all(connection: Any, handle: Any) -> tuple[dict[str, Any], ...]:
            try:
                rows = await storage.read_all(
                    connection,
                    handle,
                    control_totals=typed,
                    max_bytes=max_bytes,
                    also_verify=(pairs, revision.revision_content_sha256) if legacy else None,
                )
            except ReportingRowStoreError as error:
                if connection is not None:
                    await self._expired_after_failure(
                        error, connection, storage, account_id, reporting_revision_id
                    )
                else:
                    async with self._connection() as current:
                        await self._expired_after_failure(
                            error, current, storage, account_id, reporting_revision_id
                        )
                raise
            return tuple(rows)

        handle = None
        async with self._connection() as connection:
            if await self._row_sets_present(connection):
                try:
                    handle = await storage.find(connection, reporting_revision_id, account_id)
                except ReportingRowStoreError as error:
                    await self._expired_after_failure(
                        error, connection, storage, account_id, reporting_revision_id
                    )
                    raise
            if handle is not None:
                if handle.row_count != revision.row_count or handle.digest_profile != (
                    "rows_v1" if legacy else "revision_envelope_v1"
                ):
                    raise ReportingRowStoreError(
                        "ROWS_INTEGRITY_FAILED", "row set does not match its revision header"
                    )
                if not legacy and handle.content_sha256 != revision.revision_content_sha256.lower():
                    raise ReportingRowStoreError(
                        "ROWS_INTEGRITY_FAILED", "row set does not match its revision header"
                    )
                if handle.kind == "postgres":
                    return await read_all(connection, handle)
            else:
                await self._guard_inline_rows(connection, reporting_revision_id)
                inline = await (
                    await connection.execute(
                        "SELECT row_payload FROM reporting_revision_rows"
                        " WHERE reporting_revision_id = %s ORDER BY ordinal",
                        (reporting_revision_id,),
                    )
                ).fetchall()
        if handle is not None:
            # Object-store I/O never holds a pooled database connection.
            return await read_all(None, handle)
        legacy_rows = [row[0] for row in inline]
        try:
            matches = (
                len(legacy_rows) == revision.row_count
                and recompute_revision_content_sha256(revision, legacy_rows)
                == revision.revision_content_sha256.lower()
            )
        except Exception:
            matches = False
        if not matches:
            raise ReportingRowStoreError(
                "ROWS_INTEGRITY_FAILED", "rows do not reproduce the revision binding"
            )
        return tuple(legacy_rows)

    async def _guard_inline_rows(self, connection: Any, reporting_revision_id: str) -> bool:
        """Refuse inline rows the migration quarantined or retired.

        Returns whether row storage is installed, in which case inline reads are
        also checked for completeness. A database without row storage keeps the
        original behavior and pays no extra query.
        """
        if not self._row_sets_known:
            return False
        state = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema()) || '.reporting_revision_rows'),"
                " to_regclass(quote_ident(current_schema()) || '.adcp_reporting_row_quarantine')"
            )
        ).fetchone()
        if state is not None and state[1] is not None:
            marked = await (
                await connection.execute(
                    "SELECT 1 FROM adcp_reporting_row_quarantine WHERE reporting_revision_id = %s",
                    (reporting_revision_id,),
                )
            ).fetchone()
            if marked is not None:
                raise ReportingRowStoreError(
                    "ROWS_INTEGRITY_FAILED", "this revision's inline rows failed migration"
                )
        if state is None or state[0] is None:
            raise ReportingRowStoreError(
                "ROWS_UNAVAILABLE", "the revision has no chunks and the inline row table is retired"
            )
        return True

    async def _read_row_set_page(
        self,
        connection: Any,
        *,
        account_id: str,
        reporting_revision_id: str,
        row_count: int,
        revision_sha256: str,
        legacy: bool,
        offset: int,
        limit: int,
    ) -> list[dict[str, Any]] | _DeferredObjectRead | None:
        """Verified rows from the revision's row set, or ``None`` for legacy inline rows.

        Reads work with or without the write option: any database that has the
        row-storage tables serves the chunks it holds. A row set whose bytes
        cannot be verified raises ``ROWS_INTEGRITY_FAILED`` and is never
        released; expired rows read like an unknown revision. An object-bound row set
        is returned as a deferred read so the caller releases its connection first.
        """
        if not await self._row_sets_present(connection):
            return None
        storage = self._row_storage or _READ_ONLY_ROW_STORAGE
        try:
            handle = await storage.find(connection, reporting_revision_id, account_id)
            if handle is None:
                return None
            if handle.row_count != row_count or (
                # A retained pair-hashed revision records the rows-only profile; every
                # other revision's row set must carry the header's own binding digest.
                handle.digest_profile != ("rows_v1" if legacy else "revision_envelope_v1")
                or (not legacy and handle.content_sha256 != revision_sha256.lower())
            ):
                raise ReportingRowStoreError(
                    "ROWS_INTEGRITY_FAILED", "row set does not match its revision header"
                )
            if handle.kind == "object":
                return _DeferredObjectRead(storage, handle, offset, limit)
            return await storage.read_page(connection, handle, offset, limit)
        except ReportingRowStoreError as error:
            await self._expired_after_failure(
                error, connection, storage, account_id, reporting_revision_id
            )
            raise

    @staticmethod
    async def _expired_after_failure(
        error: ReportingRowStoreError,
        connection: Any,
        storage: ReportingRowStorageV1,
        account_id: str,
        reporting_revision_id: str,
    ) -> None:
        """Turn a read that raced retention into the expired answer, never an alarm.

        Pruning can finish between a reader's statements, leaving an empty manifest or a
        deleted body. Re-read the row set: if it is now retired, the rows expired.
        """
        if error.code in ("ROWS_UNAVAILABLE", "ROWS_INTEGRITY_FAILED"):
            try:
                await storage.find(connection, reporting_revision_id, account_id)
            except ReportingRowStoreError as current:
                if current.code != "ROWS_EXPIRED":
                    return
                error = current
            else:
                return
        if error.code == "ROWS_EXPIRED":
            raise LedgerConflictError(
                "REVISION_NOT_FOUND", "no such revision for this account"
            ) from None

    async def _read_object_page(
        self, deferred: _DeferredObjectRead, *, account_id: str, reporting_revision_id: str
    ) -> list[dict[str, Any]]:
        try:
            return await deferred.storage.read_page(
                None, deferred.handle, deferred.offset, deferred.limit
            )
        except ReportingRowStoreError as error:
            async with self._connection() as connection:
                await self._expired_after_failure(
                    error, connection, deferred.storage, account_id, reporting_revision_id
                )
            raise

    async def set_revision_readable(
        self, *, account_id: str, reporting_revision_id: str, readable: bool
    ) -> None:
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, account_id)
            existing = await (
                await connection.execute(
                    "SELECT readable, reporting_obligation_id FROM reporting_revisions"
                    " WHERE account_id = %s AND reporting_revision_id = %s FOR UPDATE",
                    (account_id, reporting_revision_id),
                )
            ).fetchone()
            if existing is None:
                raise LedgerConflictError("REVISION_NOT_FOUND", "no such revision for this account")
            if existing[0] == readable:
                return
            await connection.execute(
                "UPDATE reporting_revisions SET readable = %s"
                " WHERE account_id = %s AND reporting_revision_id = %s",
                (readable, account_id, reporting_revision_id),
            )
            if self._notifications_enabled:
                obligation = await (
                    await connection.execute(
                        f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # nosec B608
                        " WHERE account_id = %s AND reporting_obligation_id = %s",
                        (account_id, existing[1]),
                    )
                ).fetchone()
                assert obligation is not None
                await self._dirty_status(
                    connection,
                    ReportingStatusScope.for_obligation(_obligation_from_row(obligation)),
                    "readability",
                    ReportingStatusEvidence(
                        "revision", reporting_revision_id, readable=existing[0]
                    ),
                    ReportingStatusEvidence("revision", reporting_revision_id, readable=readable),
                )

    # -- adjustments ------------------------------------------------------

    async def commit_adjustment(
        self, adjustment: ReportingAdjustmentRecord
    ) -> ReportingAdjustmentRecord:
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, adjustment.account_id)
            existing = await (
                await connection.execute(
                    f"SELECT {_ADJUSTMENT_COLUMNS} FROM reporting_adjustments"  # noqa: S608  # nosec B608
                    " WHERE reporting_adjustment_id = %s AND account_id = %s",
                    (adjustment.reporting_adjustment_id, adjustment.account_id),
                )
            ).fetchone()
            if existing is not None:
                stored = _adjustment_from_row(existing)
                if stored != adjustment:
                    raise LedgerConflictError(
                        "ADJUSTMENT_IMMUTABLE", "adjustment content is immutable"
                    )
                return stored
            revision = await (
                await connection.execute(
                    "SELECT finality, reporting_obligation_id FROM reporting_revisions"
                    " WHERE reporting_revision_id = %s AND account_id = %s",
                    (adjustment.adjusts_reporting_revision_id, adjustment.account_id),
                )
            ).fetchone()
            if revision is None:
                raise LedgerConflictError(
                    "REVISION_NOT_FOUND", "an adjustment must name a committed revision"
                )
            if await self._obligation_is_tombstoned(connection, revision[1]):
                raise LedgerConflictError(
                    "PERIOD_RETIRED",
                    "this period is being retired; no adjustment may be added to it",
                )
            if revision[0] != "official":
                raise LedgerConflictError(
                    "ADJUSTMENT_REQUIRES_OFFICIAL",
                    "adjustments correct an official revision; restate a snapshot with a "
                    "superseding snapshot revision instead",
                )
            obligation = await (
                await connection.execute(
                    f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
                    " WHERE reporting_obligation_id = %s AND account_id = %s",
                    (revision[1], adjustment.account_id),
                )
            ).fetchone()
            if obligation is None:
                raise LedgerConflictError(
                    "OBLIGATION_NOT_FOUND", "the adjustment target has no obligation"
                )
            await self._require_writable_generation(
                connection, _obligation_from_row(obligation).generation_key
            )
            validate_adjustment_currency(_obligation_from_row(obligation), adjustment)
            inserted = await (
                await connection.execute(
                    "INSERT INTO reporting_adjustments"
                    " (reporting_adjustment_id, account_id, adjusts_reporting_revision_id,"
                    "  reason_code, reason_detail, accounting_period_start,"
                    "  accounting_period_end, control_total_deltas, correction_observed_at,"
                    "  created_at, managed_control_total_deltas)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s::jsonb)"
                    " ON CONFLICT (reporting_adjustment_id) DO NOTHING"
                    " RETURNING reporting_adjustment_id",
                    (
                        adjustment.reporting_adjustment_id,
                        adjustment.account_id,
                        adjustment.adjusts_reporting_revision_id,
                        adjustment.reason_code,
                        adjustment.reason_detail,
                        adjustment.accounting_period_start,
                        adjustment.accounting_period_end,
                        _json([[name, value] for name, value in adjustment.control_total_deltas]),
                        adjustment.correction_observed_at,
                        adjustment.created_at,
                        (
                            _json(
                                [item.to_wire() for item in adjustment.managed_control_total_deltas]
                            )
                            if adjustment.managed_control_total_deltas is not None
                            else None
                        ),
                    ),
                )
            ).fetchone()
            if inserted is None:
                raise LedgerConflictError("ADJUSTMENT_UNAVAILABLE", "adjustment is unavailable")
            await self._append_change(
                connection,
                adjustment.account_id,
                "adjustment",
                adjustment.reporting_adjustment_id,
                consumer_id=_obligation_from_row(obligation).consumer_id,
                obligation_id=_obligation_from_row(obligation).reporting_obligation_id,
            )
            if self._notifications_enabled:
                from adcp.reporting.ledger.notification_events import adjustment_event

                await self._record_notification(
                    connection,
                    adjustment_event(
                        adjustment,
                        await self._notification_now(connection),
                        consumer_id=_obligation_from_row(obligation).consumer_id,
                    ),
                )
                await self._dirty_status(
                    connection,
                    ReportingStatusScope.for_obligation(_obligation_from_row(obligation)),
                    "adjustment",
                    after=ReportingStatusEvidence("adjustment", adjustment.reporting_adjustment_id),
                )
        return adjustment

    async def list_adjustments(
        self, *, account_id: str, reporting_revision_ids: Sequence[str]
    ) -> tuple[ReportingAdjustmentRecord, ...]:
        if not reporting_revision_ids:
            return ()
        async with self._connection() as connection:
            rows = await (
                await connection.execute(
                    f"SELECT {_ADJUSTMENT_COLUMNS} FROM reporting_adjustments"  # noqa: S608  # nosec B608
                    " WHERE account_id = %s AND adjusts_reporting_revision_id = ANY(%s)"
                    " ORDER BY created_at, reporting_adjustment_id",
                    (account_id, list(reporting_revision_ids)),
                )
            ).fetchall()
        return tuple(_adjustment_from_row(row) for row in rows)

    # -- consumer status (preview) ----------------------------------------

    async def record_consumer_status(
        self, status: ConsumerStatusRecord
    ) -> tuple[ConsumerStatusRecord, bool]:
        from adcp.reporting.evidence import consumer_reference
        from adcp.reporting.ledger.status_snapshot import validate_status_evidence
        from adcp_reporting_storage.ledger.status_snapshot import read_status_evidence_on

        consumer_reference(status.consumer_id)
        key = status.generation_key
        digest = _fingerprint(_consumer_status_payload(status))
        prepared: ReportingStatusSnapshot | None = None
        if self._notifications_enabled and self._standalone_producer_wait():
            async with self._connection() as connection, self._snapshot_read(connection):
                evidence = await read_status_evidence_on(connection, status, clock=self._clock)
                try:
                    validate_status_evidence(status, evidence)
                except LedgerConflictError:
                    pass
                else:
                    prepared = evidence
        async with self._connection() as connection, connection.transaction():
            projection = _CONSUMER_PROJECTION.get()
            planned = (
                projection is not None
                and projection.plan.account_id == status.account_id
                and self._bound_connection() is connection
            )
            if not planned:
                await self._lock_account(connection, status.account_id)
            planned_evidence = (
                projection.plan.evidence.get((status.consumer_id, status.reporting_status_id))
                if planned and projection is not None
                else None
            )
            if planned_evidence is None:
                replay = await self._replay(connection, status, digest)
                if replay is not None:
                    return replay, False
            current = (
                replace(planned_evidence, as_of=await self._notification_now(connection))
                if planned_evidence is not None
                else await read_status_evidence_on(connection, status, clock=self._clock)
            )
            # The earlier check remains valid only for the same seller evidence.
            # A later clock cannot invalidate a status that was already timely.
            if (
                prepared is None
                or current.as_of < prepared.as_of
                or current.configurations != prepared.configurations
                or current.obligations != prepared.obligations
                or current.revisions != prepared.revisions
            ):
                validate_status_evidence(status, current)

            if planned_evidence is not None:
                assert projection is not None
                leaf_id = projection.plan.leaf_ids[(status.consumer_id, status.reporting_status_id)]
                leaf = (leaf_id,) if leaf_id is not None else None
            else:
                leaf = await (
                    await connection.execute(
                        "SELECT reporting_status_id FROM reporting_consumer_statuses"
                        " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                        "   AND delivery_config_version = %s AND report_definition_id = %s"
                        "   AND period_start = %s AND period_end = %s AND superseded = FALSE",
                        (
                            key.account_id,
                            status.consumer_id,
                            key.delivery_config_id,
                            key.delivery_config_version,
                            status.report_definition_id,
                            status.period_start,
                            status.period_end,
                        ),
                    )
                ).fetchone()
            if status.supersedes_reporting_status_id:
                if leaf is None or leaf[0] != status.supersedes_reporting_status_id:
                    raise LedgerConflictError(
                        "STATUS_SUPERSEDES_STALE",
                        "supersedes_reporting_status_id must name this chain's current leaf; "
                        "a stale pointer would let a successful retry erase a recorded outage",
                    )
                await connection.execute(
                    "UPDATE reporting_consumer_statuses SET superseded = TRUE"
                    " WHERE account_id = %s AND consumer_id = %s AND reporting_status_id = %s",
                    (key.account_id, status.consumer_id, status.supersedes_reporting_status_id),
                )
            elif leaf is not None:
                raise LedgerConflictError(
                    "STATUS_SUPERSEDES_REQUIRED",
                    "this chain already has a current statement; a new statement must "
                    "explicitly supersede it",
                )
            try:
                await connection.execute(
                    "INSERT INTO reporting_consumer_statuses"
                    " (reporting_status_id, account_id, consumer_id, delivery_config_id,"
                    "  delivery_config_version, report_definition_id, period_start, period_end,"
                    "  period_source_timezone, consumer_status, status_as_of, recorded_at,"
                    "  supersedes_reporting_status_id, reporting_obligation_id,"
                    "  reporting_revision_id, observed_revision_content_sha256, failure_code,"
                    "  mismatch_code, consumer_commit_ref, seller_ledger_snapshot_id,"
                    "  seller_ledger_as_of, superseded, content_sha256, offering_id)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,"
                    "         %s, %s, %s, %s, %s, FALSE, %s, %s)",
                    (
                        status.reporting_status_id,
                        status.account_id,
                        status.consumer_id,
                        status.delivery_config_id,
                        status.delivery_config_version,
                        status.report_definition_id,
                        status.period_start,
                        status.period_end,
                        status.period_source_timezone,
                        status.consumer_status,
                        status.status_as_of,
                        status.recorded_at,
                        status.supersedes_reporting_status_id,
                        status.reporting_obligation_id,
                        status.reporting_revision_id,
                        status.observed_revision_content_sha256,
                        status.failure_code,
                        status.mismatch_code,
                        status.consumer_commit_ref,
                        status.seller_ledger_snapshot_id,
                        status.seller_ledger_as_of,
                        digest,
                        status.offering_id or "",
                    ),
                )
            except Exception as error:
                raise _translate_integrity_error(error) from error
            await self._append_change(
                connection,
                status.account_id,
                "consumer_status",
                status.reporting_status_id,
                consumer_id=status.consumer_id,
            )
            projection = _CONSUMER_PROJECTION.get()
            if projection is not None and self._bound_connection() is connection:
                projection.recorded.append(status)
                projection.events.append(
                    (
                        ReportingStatusScope(
                            status.account_id,
                            status.generation_key,
                            status.reporting_obligation_id,
                            status.consumer_id,
                        ),
                        ReportingStatusEvidence("consumer_status", leaf[0]) if leaf else None,
                        ReportingStatusEvidence(
                            "consumer_status",
                            status.reporting_status_id,
                            supersedes_id=status.supersedes_reporting_status_id,
                        ),
                    )
                )
            elif self._notifications_enabled:
                await self._settle_and_dirty_status(
                    connection,
                    ReportingStatusScope(
                        status.account_id,
                        status.generation_key,
                        status.reporting_obligation_id,
                        status.consumer_id,
                    ),
                    "consumer_status",
                    ReportingStatusEvidence("consumer_status", leaf[0]) if leaf else None,
                    ReportingStatusEvidence(
                        "consumer_status",
                        status.reporting_status_id,
                        supersedes_id=status.supersedes_reporting_status_id,
                    ),
                )
            else:
                from adcp_reporting_storage.ledger.status_snapshot import settle_snapshot_on

                await settle_snapshot_on(self, connection, account_id=status.account_id)
        return status, True

    async def record_consumer_status_with_lifecycle(
        self, status: ConsumerStatusRecord
    ) -> tuple[ConsumerStatusRecord, bool]:
        """Optional participant: the record and lifecycle share the source transaction."""
        return await self.record_consumer_status(status)

    async def read_exact_revision(
        self,
        *,
        caller: ReportingCaller,
        reporting_revision_id: str,
        period_close_grace: timedelta,
    ) -> ReportingExactRevisionRead | None:
        """Point-read exact metadata over one consistent read-only boundary."""
        from psycopg.errors import LockNotAvailable, QueryCanceled

        from adcp_reporting_storage.ledger.status_snapshot import read_exact_revision_on

        bound = self._bound_connection()
        if bound is not None:
            return await read_exact_revision_on(
                self,
                bound,
                caller=caller,
                reporting_revision_id=reporting_revision_id,
                period_close_grace=period_close_grace,
            )
        try:
            async with self._status_connection() as connection, self._snapshot_read(connection):
                return await read_exact_revision_on(
                    self,
                    connection,
                    caller=caller,
                    reporting_revision_id=reporting_revision_id,
                    period_close_grace=period_close_grace,
                )
        except (LockNotAvailable, QueryCanceled) as error:
            raise LedgerConflictError(
                "REPORTING_STATUS_UNAVAILABLE",
                "reporting status is temporarily unavailable; retry the request",
            ) from error

    async def read_status_snapshot(self, *, caller: ReportingCaller) -> ReportingStatusSnapshot:
        from psycopg.errors import LockNotAvailable, QueryCanceled

        from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
        from adcp.reporting.materializer.capture import private_snapshot
        from adcp_reporting_storage.ledger.status_snapshot import (
            project_snapshot_on,
            project_snapshot_rows,
            read_snapshot_rows_on,
        )

        principal = ReportingDeliveryPrincipal(caller.account_id, caller.consumer_id)
        bound = self._bound_connection()
        if bound is not None:
            # The adopter's transaction owns the boundary, rollback and retry.
            return private_snapshot(
                await project_snapshot_on(self, bound, account_id=caller.account_id), principal
            )
        try:
            # A status read needs one consistent boundary, not exclusivity: read
            # the last committed writer boundary without queueing behind the
            # account's in-flight writers.
            async with (
                self._status_connection(bulk=True) as connection,
                self._snapshot_read(connection),
            ):
                as_of, rows = await read_snapshot_rows_on(
                    connection,
                    account_id=caller.account_id,
                    clock=self._clock,
                    include_issue_scopes=await self._issue_scope_storage_on(connection),
                )
        except (LockNotAvailable, QueryCanceled) as error:
            # The bounded lock wait or the adopter's statement timeout expired.
            # The request is valid and an identical retry succeeds once the
            # database is less busy, as for a capability readiness read.
            raise LedgerConflictError(
                "REPORTING_STATUS_UNAVAILABLE",
                "reporting status is temporarily unavailable; retry the request",
            ) from error
        settled = await asyncio.to_thread(project_snapshot_rows, caller.account_id, as_of, rows)
        return private_snapshot(settled, principal)

    async def save_status_walk(self, walk: ReportingStatusWalk, *, ttl: timedelta) -> None:
        from adcp.reporting.ledger.status_snapshot import (
            _STATUS_PAGE_TIMING,
            _finish_status_page_timing,
        )

        timing = _STATUS_PAGE_TIMING.get()
        try:
            await self._persist_status_walk(walk, ttl=ttl)
        except BaseException as error:
            if (
                timing is not None
                and timing.account_id == walk.account_id
                and timing.awaiting_persistence
                and not timing.request_active
            ):
                _finish_status_page_timing(timing, error)
            raise
        else:
            if (
                timing is not None
                and timing.account_id == walk.account_id
                and timing.awaiting_persistence
                and not timing.request_active
            ):
                _finish_status_page_timing(timing)

    async def _persist_status_walk(self, walk: ReportingStatusWalk, *, ttl: timedelta) -> None:
        if ttl <= timedelta(0):
            raise ValueError("status walk ttl must be positive")
        filters, header, records = await asyncio.to_thread(_status_walk_payloads, walk)
        pages = (
            await asyncio.to_thread(_status_walk_pages, records)
            if walk.filters.get("walk_format") == 2 and records
            else []
        )
        async with self._status_connection(bulk=True) as connection, connection.transaction():
            if not await self._status_walks_ready(connection):
                if walk.filters.get("walk_format") == 2:
                    raise LedgerConflictError(
                        "REPORTING_STATUS_UNAVAILABLE", "status walk storage is unavailable"
                    )
                return
            await connection.execute(
                "INSERT INTO reporting_status_walks"
                " (walk_id, account_id, consumer_id, snapshot_id, source_sequence,"
                " lower_sequence, ledger_as_of, filters, header, total_count, expires_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, now() + %s)"
                " ON CONFLICT (walk_id) DO UPDATE SET"
                " expires_at = GREATEST(reporting_status_walks.expires_at, EXCLUDED.expires_at)",
                (
                    walk.walk_id,
                    walk.account_id,
                    walk.consumer_id,
                    walk.snapshot_id,
                    walk.source_sequence,
                    walk.lower,
                    walk.as_of,
                    filters,
                    header,
                    len(records),
                    ttl,
                ),
            )
            if records:
                if pages and await self._status_walk_pages_ready(connection):
                    await connection.execute(
                        "INSERT INTO reporting_status_walk_pages (walk_id, ordinal, payload)"
                        " SELECT %s, ordinal, payload"
                        " FROM unnest(%s::integer[], %s::bytea[]) AS pages(ordinal, payload)"
                        " ON CONFLICT (walk_id, ordinal) DO NOTHING",
                        (
                            walk.walk_id,
                            [page[0] for page in pages],
                            [page[1] for page in pages],
                        ),
                    )
                elif walk.filters.get("walk_format") == 2:
                    await connection.execute(
                        "INSERT INTO reporting_status_walk_records"
                        " (walk_id, ordinal, record_kind, payload, node_count)"
                        " SELECT %s, ordinal - 1, kind, jsonb_build_object('input', data), 0"
                        " FROM unnest(%b::text[], %b::text[]) WITH ORDINALITY"
                        " AS records(kind, data, ordinal)"
                        " ON CONFLICT (walk_id, ordinal) DO NOTHING",
                        (
                            walk.walk_id,
                            [record[1] for record in records],
                            [record[2] for record in records],
                        ),
                    )
                elif len(records) <= _STATUS_WALK_VALUES_RECORD_LIMIT:
                    record_parameters: list[object] = [walk.walk_id]
                    for record in records:
                        record_parameters.extend(record)
                    values = ",".join("(%s,%s,%s,%s)" for _ in records)
                    await connection.execute(
                        "INSERT INTO reporting_status_walk_records"
                        " (walk_id, ordinal, record_kind, payload, node_count)"
                        " SELECT %s, ordinal, record_kind, payload::jsonb, node_count"
                        f" FROM (VALUES {values})"  # noqa: S608  # nosec B608
                        " AS records(ordinal, record_kind, payload, node_count)"
                        " ON CONFLICT (walk_id, ordinal) DO NOTHING",
                        record_parameters,
                    )
                else:
                    await connection.execute(
                        "INSERT INTO reporting_status_walk_records"
                        " (walk_id, ordinal, record_kind, payload, node_count)"
                        " SELECT %s, ordinal, record_kind, payload, node_count"
                        " FROM unnest(%s::integer[], %s::text[], %s::jsonb[], %s::integer[])"
                        " AS records(ordinal, record_kind, payload, node_count)"
                        " ON CONFLICT (walk_id, ordinal) DO NOTHING",
                        (
                            walk.walk_id,
                            [record[0] for record in records],
                            [record[1] for record in records],
                            [record[2] for record in records],
                            [record[3] for record in records],
                        ),
                    )

    async def read_status_walk_page(
        self,
        *,
        caller: ReportingCaller,
        walk_id: str,
        offset: int,
        limit: int,
    ) -> ReportingStatusWalkPage | None:
        """Read one bounded ordinal slice while fencing expiry cleanup."""
        from adcp.reporting.ledger.status_snapshot import (
            _STATUS_PAGE_TIMING,
            ReportingStatusWalk,
            ReportingStatusWalkPage,
            ReportingStatusWalkRecord,
            StatusWalkRecordKind,
        )

        compact = walk_id.startswith("rplw2_")
        async with self._status_connection() as connection:
            read_started = perf_counter_ns()
            if not await self._status_walks_ready(connection):
                return None
            record_rows: list[tuple[Any, ...]]
            if compact:
                async with connection.transaction():
                    row = await (
                        await connection.execute(
                            "SELECT walk_id, account_id, consumer_id, snapshot_id, source_sequence,"
                            " lower_sequence, ledger_as_of, filters, header, total_count"
                            " FROM reporting_status_walks"
                            " WHERE walk_id = %s AND account_id = %s AND consumer_id = %s"
                            " AND expires_at > now() FOR SHARE",
                            (walk_id, caller.account_id, caller.consumer_id),
                        )
                    ).fetchone()
                    if row is None:
                        return None
                    packed = []
                    if await self._status_walk_pages_ready(connection):
                        packed = await (
                            await connection.execute(
                                "SELECT ordinal, payload FROM reporting_status_walk_pages"
                                " WHERE walk_id = %s AND ordinal >= %s AND ordinal <= %s"
                                " ORDER BY ordinal",
                                (
                                    walk_id,
                                    offset
                                    // _STATUS_WALK_PAGE_RECORD_LIMIT
                                    * _STATUS_WALK_PAGE_RECORD_LIMIT,
                                    (offset + limit - 1)
                                    // _STATUS_WALK_PAGE_RECORD_LIMIT
                                    * _STATUS_WALK_PAGE_RECORD_LIMIT,
                                ),
                            )
                        ).fetchall()
                    if packed:
                        record_rows = [
                            (ordinal + index, item[0], item[1])
                            for ordinal, payload in packed
                            for index, item in enumerate(json.loads(zlib.decompress(payload)))
                            if offset <= ordinal + index < offset + limit
                        ]
                    else:
                        record_rows = await (
                            await connection.execute(
                                "SELECT ordinal, record_kind, payload->>'input'"
                                " FROM reporting_status_walk_records"
                                " WHERE walk_id = %s AND ordinal >= %s"
                                " ORDER BY ordinal LIMIT %s",
                                (walk_id, offset, limit),
                            )
                        ).fetchall()
            else:
                async with connection.transaction():
                    row = await (
                        await connection.execute(
                            "SELECT walk_id, account_id, consumer_id, snapshot_id, source_sequence,"
                            " lower_sequence, ledger_as_of, filters, header, total_count"
                            " FROM reporting_status_walks"
                            " WHERE walk_id = %s AND account_id = %s AND consumer_id = %s"
                            " AND expires_at > now() FOR SHARE",
                            (walk_id, caller.account_id, caller.consumer_id),
                        )
                    ).fetchone()
                    if row is None:
                        return None
                    record_rows = await (
                        await connection.execute(
                            "SELECT ordinal, record_kind, payload, node_count"
                            " FROM reporting_status_walk_records"
                            " WHERE walk_id = %s AND ordinal >= %s"
                            " ORDER BY ordinal LIMIT %s",
                            (walk_id, offset, limit),
                        )
                    ).fetchall()
        timing = _STATUS_PAGE_TIMING.get()
        if timing is not None and timing.account_id == caller.account_id:
            timing.raw_db_read_ns += perf_counter_ns() - read_started
        expected = min(limit, max(0, int(row[9]) - offset))
        if len(record_rows) != expected or any(
            int(item[0]) != offset + index for index, item in enumerate(record_rows)
        ):
            return None
        records = tuple(
            ReportingStatusWalkRecord(
                int(item[0]),
                cast(StatusWalkRecordKind, item[1]),
                {"input": item[2]} if compact else dict(item[2]),
                0 if compact else int(item[3]),
            )
            for item in record_rows
        )
        walk = ReportingStatusWalk(
            row[0],
            row[1],
            row[2],
            row[3],
            int(row[4]),
            int(row[5]),
            _utc(row[6]),
            dict(row[7]),
            dict(row[8]),
            records,
        )
        return ReportingStatusWalkPage(walk, int(row[9]))

    async def _status_walk_storage_ready(self) -> bool:
        async with self._status_connection() as connection:
            return await self._status_walks_ready(connection)

    @staticmethod
    async def _status_walk_pages_ready(connection: Any) -> bool:
        row = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema())"
                " || '.reporting_status_walk_pages') IS NOT NULL"
            )
        ).fetchone()
        return bool(row and row[0])

    @staticmethod
    async def _status_walks_ready(connection: Any) -> bool:
        row = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema())"
                " || '.reporting_status_walks') IS NOT NULL"
                " AND to_regclass(quote_ident(current_schema())"
                " || '.reporting_status_walk_records') IS NOT NULL"
            )
        ).fetchone()
        return bool(row and row[0])

    @staticmethod
    async def _get_consumer_status(
        connection: Any, status: ConsumerStatusRecord
    ) -> ConsumerStatusRecord | None:
        row = await (
            await connection.execute(
                # Bare columns: this query has no `s` alias to qualify against.
                f"SELECT {_STATUS_COLUMNS_BARE} FROM reporting_consumer_statuses"  # noqa: S608  # nosec B608
                " WHERE reporting_status_id = %s AND account_id = %s AND consumer_id = %s",
                (status.reporting_status_id, status.account_id, status.consumer_id),
            )
        ).fetchone()
        return _status_from_row(row) if row else None

    async def resolve_consumer_status_replay(
        self, status: ConsumerStatusRecord
    ) -> ConsumerStatusRecord | None:
        async with self._connection() as connection:
            return await self._replay(
                connection, status, _fingerprint(_consumer_status_payload(status))
            )

    async def _replay(
        self, connection: Any, status: ConsumerStatusRecord, digest: str
    ) -> ConsumerStatusRecord | None:
        existing = await (
            await connection.execute(
                "SELECT content_sha256 FROM reporting_consumer_statuses"
                " WHERE reporting_status_id = %s AND account_id = %s AND consumer_id = %s",
                (status.reporting_status_id, status.account_id, status.consumer_id),
            )
        ).fetchone()
        if existing is None:
            return None
        if existing[0] != digest:
            raise LedgerConflictError(
                "STATUS_IDENTITY_CONFLICT",
                f"reporting_status_id {status.reporting_status_id} was already "
                "recorded with different content",
            )
        stored = await self._get_consumer_status(connection, status)
        assert stored is not None
        return stored

    async def list_consumer_statuses(
        self,
        *,
        account_id: str,
        consumer_id: str,
        reporting_obligation_ids: Sequence[str] | None = None,
    ) -> tuple[ConsumerStatusRecord, ...]:
        # Attaches by obligation id *or* by the exact logical period key, so a
        # chain filed before the obligation existed is not lost, forked, or
        # reset when the seller later repairs the missing obligation.
        clause = ""
        params: list[Any] = [account_id, consumer_id]
        if reporting_obligation_ids is not None:
            clause = (
                " AND EXISTS ("
                "   SELECT 1 FROM reporting_obligations o"
                "   WHERE o.reporting_obligation_id = ANY(%s)"
                "     AND o.account_id = s.account_id"
                "     AND (o.reporting_obligation_id = s.reporting_obligation_id OR ("
                "         o.delivery_config_id = s.delivery_config_id"
                "     AND o.delivery_config_version = s.delivery_config_version"
                "     AND o.offering_id = s.offering_id"
                "     AND o.report_definition_id = s.report_definition_id"
                "     AND o.period_start = s.period_start"
                "     AND o.period_end = s.period_end)))"
            )
            params.append(list(reporting_obligation_ids))
        async with self._connection() as connection:
            rows = await (
                await connection.execute(
                    f"SELECT {_STATUS_COLUMNS} FROM reporting_consumer_statuses s"  # noqa: S608  # nosec B608
                    f" WHERE s.account_id = %s AND s.consumer_id = %s{clause}"
                    " ORDER BY s.recorded_at, s.reporting_status_id",
                    tuple(params),
                )
            ).fetchall()
        return tuple(_status_from_row(row) for row in rows)

    # -- issue lifecycle --------------------------------------------------

    async def ensure_issue_opened(
        self,
        *,
        issue_key: str,
        account_id: str,
        consumer_id: str | None,
        observed_at: datetime,
        status_scope: ReportingStatusScope | None = None,
    ) -> ReportingIssueLifecycle:
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, account_id)
            return await self._ensure_issue_opened_on(
                connection,
                issue_key=issue_key,
                account_id=account_id,
                consumer_id=consumer_id,
                observed_at=observed_at,
                status_scope=status_scope,
            )

    async def _ensure_issue_opened_on(
        self,
        connection: Any,
        *,
        issue_key: str,
        account_id: str,
        consumer_id: str | None,
        observed_at: datetime,
        status_scope: ReportingStatusScope | None = None,
        enqueue: bool = True,
    ) -> ReportingIssueLifecycle:
        live = await self._live_issue(connection, issue_key, account_id)
        if live is not None:
            if live.consumer_id != consumer_id:
                raise ReportingNotificationError("invalid_status_scope")
            await self._dirty_issue(connection, live, status_scope, live, enqueue=enqueue)
            return live
        row = await (
            await connection.execute(
                "SELECT generation, consumer_id, issue_id FROM reporting_issue_lifecycle"
                " WHERE account_id = %s AND issue_key = %s ORDER BY generation DESC LIMIT 1",
                (account_id, issue_key),
            )
        ).fetchone()
        if row is not None:
            if row[1] != consumer_id:
                raise ReportingNotificationError("invalid_status_scope")
            previous = (
                await (
                    await connection.execute(
                        "SELECT scope FROM reporting_issue_status_scopes"
                        " WHERE account_id=%s AND issue_id=%s",
                        (account_id, row[2]),
                    )
                ).fetchone()
                if await self._issue_scope_storage_on(connection)
                else None
            )
            previous_scope = decode_status_scope(previous[0]) if previous else None
            if status_scope is not None:
                validate_scope_refinement(previous_scope, status_scope)
            else:
                status_scope = previous_scope
        generation = int(row[0] if row else 0) + 1
        issue_id = issue_id_for_occurrence(issue_key, generation)
        await connection.execute(
            "INSERT INTO reporting_issue_lifecycle"
            " (issue_key, account_id, generation, issue_id, consumer_id, opened_at, issue_state)"
            " VALUES (%s, %s, %s, %s, %s, %s, 'open')",
            (issue_key, account_id, generation, issue_id, consumer_id, _utc(observed_at)),
        )
        record = ReportingIssueLifecycle(
            issue_key=issue_key,
            issue_id=issue_id,
            account_id=account_id,
            consumer_id=consumer_id,
            opened_at=_utc(observed_at),
            generation=generation,
        )
        await self._dirty_issue(connection, record, status_scope, enqueue=enqueue)
        await self._record_issue_transition(connection, before_state=None, after=record)
        return record

    async def set_issue_state(
        self,
        *,
        issue_key: str,
        account_id: str,
        state: Literal["acknowledged", "waived"],
        at: datetime,
        external_ref: str | None = None,
        status_scope: ReportingStatusScope | None = None,
    ) -> ReportingIssueLifecycle:
        if state not in {"acknowledged", "waived"}:
            raise LedgerConflictError(
                "ISSUE_STATE_NOT_OPERATOR_SETTABLE",
                f"issue_state {state!r} is not settable by an operator. 'resolved' is "
                "reachable only when the condition actually clears -- the projection "
                "retires it -- because a seller must not retire a mismatch out of a "
                "degraded projection while the statement that caused it is still the "
                "consumer's current leaf",
            )
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, account_id)
            from adcp_reporting_storage.ledger.status_snapshot import settle_snapshot_on

            await settle_snapshot_on(self, connection, account_id=account_id)
            live = await self._live_issue(connection, issue_key, account_id)
            if live is None:
                raise LedgerConflictError(
                    "ISSUE_NOT_OPEN",
                    f"no open issue {issue_key!r} for this account; a retired issue cannot be "
                    "reopened, and a recurrence gets a new occurrence",
                )
            check_issue_state_transition(live.issue_state, state)
            if state == "waived" and live.issue_state != "waived":
                from adcp.reporting.ledger.status_projection import bind_mismatch_waiver
                from adcp_reporting_storage.ledger.status_snapshot import read_snapshot_on

                snapshot = await read_snapshot_on(
                    connection,
                    account_id=account_id,
                    as_of=_utc(at),
                    include_issue_scopes=await self._issue_scope_storage_on(connection),
                )
                live = bind_mismatch_waiver(snapshot, live)
                await _save_waiver_binding(connection, live)
            waived_at = (
                live.retired_at
                if live.waived_reporting_status_id is not None and live.retired_at is not None
                else _utc(at)
            )
            await connection.execute(
                "UPDATE reporting_issue_lifecycle"
                " SET issue_state = %s,"
                "     external_ref = COALESCE(%s, external_ref),"
                "     retired_at = CASE WHEN %s = 'waived' THEN %s ELSE retired_at END"
                " WHERE account_id = %s AND issue_key = %s AND generation = %s",
                (
                    state,
                    external_ref,
                    state,
                    waived_at,
                    account_id,
                    issue_key,
                    live.generation,
                ),
            )
            refreshed = await self._issue_row(connection, issue_key, account_id, live.generation)
            assert refreshed is not None
            # Derive the no-op from the resulting row rather than predicting
            # it: an idempotent re-acknowledge changes nothing and enqueues
            # nothing, while anything that does move retained evidence stays
            # reconstructable for the projector.
            await self._dirty_issue(connection, refreshed, status_scope, live)
            await self._record_issue_transition(
                connection,
                before_state=live.issue_state,
                after=refreshed,
                occurred_at=_utc(at) if state == "acknowledged" else None,
            )
            return refreshed

    async def retire_issue(
        self,
        *,
        issue_key: str,
        account_id: str,
        at: datetime,
        status_scope: ReportingStatusScope | None = None,
    ) -> ReportingIssueLifecycle | None:
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, account_id)
            return await self._retire_issue_on(
                connection,
                issue_key=issue_key,
                account_id=account_id,
                at=at,
                status_scope=status_scope,
            )

    async def _retire_issue_on(
        self,
        connection: Any,
        *,
        issue_key: str,
        account_id: str,
        at: datetime,
        status_scope: ReportingStatusScope | None = None,
        enqueue: bool = True,
    ) -> ReportingIssueLifecycle | None:
        live = await self._live_issue(connection, issue_key, account_id)
        if live is None or not issue_is_retirable(live.issue_state):
            return None
        if live.issue_state != "waived":
            check_issue_state_transition(live.issue_state, "resolved")
        await connection.execute(
            "UPDATE reporting_issue_lifecycle SET issue_state = 'resolved', retired_at = %s"
            " WHERE account_id = %s AND issue_key = %s AND generation = %s",
            (_utc(at), account_id, issue_key, live.generation),
        )
        retired = await self._issue_row(connection, issue_key, account_id, live.generation)
        assert retired is not None
        await self._dirty_issue(connection, retired, status_scope, live, enqueue=enqueue)
        await self._record_issue_transition(
            connection, before_state=live.issue_state, after=retired
        )
        return retired

    async def get_issue(self, *, issue_key: str, account_id: str) -> ReportingIssueLifecycle | None:
        async with self._connection() as connection:
            return await self._live_issue(connection, issue_key, account_id)

    async def _record_issue_transition(
        self,
        connection: Any,
        *,
        before_state: str | None,
        after: ReportingIssueLifecycle,
        occurred_at: datetime | None = None,
    ) -> None:
        from adcp_reporting_storage.ledger.issue_events import record_issue_transition_on

        await record_issue_transition_on(
            connection,
            before_state=before_state,
            after=after,
            clock=self._clock,
            occurred_at=occurred_at,
        )

    # -- issue events (adcp-client-python#1258) ----------------------------
    #
    # A transactional outbox of issue-lifecycle transitions for the adopter's
    # issue observer: see :mod:`adcp_reporting_storage.ledger.issue_events`.

    async def issue_events_ready(self) -> bool:
        """Whether migration ``0008`` installed the issue-event outbox.

        Until it has, lifecycle writes record no events. Install it with
        ``python -m adcp migrate``.
        """
        from adcp_reporting_storage.ledger.issue_events import issue_event_storage_on

        async with self._connection() as connection, connection.transaction():
            return await issue_event_storage_on(connection)

    async def sweep_issue_escalations(self, *, after: timedelta, limit: int = 100) -> int:
        """Record ``escalated`` for occurrences still open or acknowledged past
        ``opened_at + after`` (the seller's ``consumer_mismatch_escalation``).

        Settles each candidate account first, so a cleared condition resolves
        instead of escalating. Exactly once per occurrence across replicas.
        Sweeps at most ``limit`` accounts; returns the events recorded.
        """
        from adcp_reporting_storage.ledger.issue_events import sweep_escalations

        return await sweep_escalations(self, after=after, limit=limit)

    async def claim_issue_events(
        self, *, lease_seconds: float = 60.0, limit: int = 20
    ) -> tuple[ReportingIssueEventLease, ...]:
        """Lease up to ``limit`` due events, at most one per occurrence.

        An occurrence's events are claimable in recording order, each once
        the one before it is delivered. Settle each lease with
        :meth:`complete_issue_event` or :meth:`release_issue_event`; an
        unsettled lease expires after ``lease_seconds`` and is claimed again.
        """
        from adcp_reporting_storage.ledger.issue_events import claim

        return await claim(self, lease_seconds=lease_seconds, limit=limit)

    async def complete_issue_event(self, lease: ReportingIssueEventLease) -> bool:
        """Stamp a delivered event; ``False`` when its lease was lost."""
        from adcp_reporting_storage.ledger.issue_events import complete

        return await complete(self, lease)

    async def release_issue_event(
        self, lease: ReportingIssueEventLease, *, retry_after: timedelta
    ) -> bool:
        """Give back a failed delivery, due again ``retry_after`` from now."""
        from adcp_reporting_storage.ledger.issue_events import release

        return await release(self, lease, retry_after=retry_after)

    async def prune_issue_events(self, *, older_than: timedelta, limit: int = 1000) -> int:
        """Delete up to ``limit`` events delivered more than ``older_than`` ago."""
        from adcp_reporting_storage.ledger.issue_events import prune

        return await prune(self, older_than=older_than, limit=limit)

    @staticmethod
    async def _live_issue(
        connection: Any, issue_key: str, account_id: str
    ) -> ReportingIssueLifecycle | None:
        row = await (
            await connection.execute(
                f"SELECT {_ISSUE_COLUMNS} FROM reporting_issue_lifecycle"  # noqa: S608  # nosec B608
                " WHERE account_id = %s AND issue_key = %s"
                "   AND issue_state IN ('open', 'acknowledged', 'waived')",
                (account_id, issue_key),
            )
        ).fetchone()
        return await _with_waiver_binding(connection, _issue_from_row(row)) if row else None

    @staticmethod
    async def _issue_row(
        connection: Any, issue_key: str, account_id: str, generation: int
    ) -> ReportingIssueLifecycle | None:
        row = await (
            await connection.execute(
                f"SELECT {_ISSUE_COLUMNS} FROM reporting_issue_lifecycle"  # noqa: S608  # nosec B608
                " WHERE account_id = %s AND issue_key = %s AND generation = %s",
                (account_id, issue_key, generation),
            )
        ).fetchone()
        return await _with_waiver_binding(connection, _issue_from_row(row)) if row else None

    # -- snapshots --------------------------------------------------------

    async def open_snapshot(
        self, *, caller: ReportingCaller, filters_fingerprint: str
    ) -> LedgerSnapshot:
        account_id = caller.account_id
        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT COALESCE(MAX(seq), 0), now() FROM reporting_ledger_changes"
                    " WHERE account_id=%s AND consumer_id=%s AND record_kind IN"
                    " ('obligation','revision','adjustment','consumer_status')",
                    (account_id, caller.consumer_id),
                )
            ).fetchone()
        assert row is not None
        max_sequence = int(row[0])
        as_of = _utc(self._clock()) if self._clock is not None else _utc(row[1])
        return LedgerSnapshot(
            snapshot_id="rpls_"
            + _fingerprint([account_id, caller.consumer_id, filters_fingerprint, max_sequence])[
                :32
            ],
            account_id=account_id,
            consumer_id=caller.consumer_id,
            ledger_as_of=as_of,
            max_sequence=max_sequence,
        )

    async def read_page(
        self,
        *,
        snapshot: LedgerSnapshot,
        consumer_id: str | None,
        delivery_config_ids: Sequence[str] | None,
        media_buy_ids: Sequence[str] | None,
        offset: int,
        limit: int,
        changes_after_sequence: int | None,
        feed_purposes: Sequence[str] | None = None,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> LedgerPage:
        if consumer_id not in {None, snapshot.consumer_id}:
            raise LedgerConflictError(
                "CURSOR_SNAPSHOT_MISMATCH", "snapshot belongs to another caller"
            )
        consumer_id = snapshot.consumer_id
        lower = changes_after_sequence or 0
        parameters: list[Any] = [snapshot.account_id, consumer_id, lower, snapshot.max_sequence]
        if delivery_config_ids or period_start is not None or period_end is not None:
            query = (
                "SELECT c.seq, c.record_kind, c.record_id FROM reporting_ledger_changes c"
                " LEFT JOIN reporting_adjustments a ON c.record_kind = 'adjustment'"
                "  AND a.account_id = c.account_id AND a.reporting_adjustment_id = c.record_id"
                " LEFT JOIN reporting_revisions r ON r.account_id = c.account_id"
                "  AND r.reporting_revision_id = CASE c.record_kind"
                "    WHEN 'revision' THEN c.record_id"
                "    WHEN 'adjustment' THEN a.adjusts_reporting_revision_id END"
                " LEFT JOIN reporting_obligations o ON o.account_id = c.account_id"
                "  AND o.reporting_obligation_id = CASE c.record_kind"
                "    WHEN 'obligation' THEN c.record_id ELSE r.reporting_obligation_id END"
                " LEFT JOIN reporting_consumer_statuses s ON c.record_kind = 'consumer_status'"
                "  AND s.account_id = c.account_id AND s.consumer_id = c.consumer_id"
                "  AND s.reporting_status_id = c.record_id"
                " WHERE c.account_id = %s AND c.consumer_id = %s AND c.seq > %s AND c.seq <= %s"
            )
            if delivery_config_ids:
                query += " AND COALESCE(o.delivery_config_id, s.delivery_config_id) = ANY(%s)"
                parameters.append(list(delivery_config_ids))
            if period_start is not None:
                query += " AND COALESCE(o.period_end, s.period_end) > %s"
                parameters.append(period_start)
            if period_end is not None:
                query += " AND COALESCE(o.period_start, s.period_start) < %s"
                parameters.append(period_end)
            query += " ORDER BY c.seq"
        else:
            query = (
                "SELECT seq, record_kind, record_id FROM reporting_ledger_changes"
                " WHERE account_id = %s AND consumer_id=%s AND seq > %s AND seq <= %s"
                " ORDER BY seq"
            )
        async with self._connection() as connection:
            rows = await (await connection.execute(query, parameters)).fetchall()

            selected: list[tuple[int, LedgerRecordKind, Any]] = []
            for _seq, kind, record_id in rows:
                record = await self._resolve(
                    connection, snapshot.account_id, kind, record_id, consumer_id=consumer_id
                )
                if record is None:
                    continue
                if not await self._in_scope(
                    connection,
                    kind,
                    record,
                    delivery_config_ids,
                    media_buy_ids,
                    consumer_id,
                    feed_purposes,
                    period_start,
                    period_end,
                ):
                    continue
                selected.append((_seq, kind, record))

        window = selected[offset : offset + limit]
        has_more = offset + limit < len(selected)
        return LedgerPage(
            obligations=tuple(item[2] for item in window if item[1] == "obligation"),
            revisions=tuple(item[2] for item in window if item[1] == "revision"),
            adjustments=tuple(item[2] for item in window if item[1] == "adjustment"),
            consumer_statuses=tuple(item[2] for item in window if item[1] == "consumer_status"),
            total_count=len(selected),
            has_more=has_more,
            cursor=(
                encode_cursor({"snapshot": snapshot.snapshot_id, "offset": offset + limit})
                if has_more
                else None
            ),
        )

    async def _resolve(
        self,
        connection: Any,
        account_id: str,
        kind: str,
        record_id: str,
        *,
        consumer_id: str | None = None,
    ) -> Any | None:
        if kind not in _RESOLVERS:
            return None  # Higher-tier records are never projected by Core.
        table, columns, key, builder = _RESOLVERS[kind]
        consumer_filter = " AND consumer_id=%s" if kind == "consumer_status" else ""
        parameters = (
            (account_id, record_id, consumer_id) if consumer_filter else (account_id, record_id)
        )
        row = await (
            await connection.execute(
                f"SELECT {columns} FROM {table} WHERE account_id = %s AND {key} = %s"  # noqa: S608  # nosec B608
                f"{consumer_filter}",  # nosec B608
                parameters,
            )
        ).fetchone()
        return builder(row) if row else None

    async def _in_scope(
        self,
        connection: Any,
        kind: str,
        record: Any,
        delivery_config_ids: Sequence[str] | None,
        media_buy_ids: Sequence[str] | None,
        consumer_id: str | None,
        feed_purposes: Sequence[str] | None = None,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> bool:
        from adcp.reporting.ledger.status_projection import configuration_selected, period_selected

        if kind == "consumer_status":
            # A caller sees only its own statements; another consumer's
            # operational status is never disclosed.
            if consumer_id is None or record.consumer_id != consumer_id:
                return False
            owner = record
            start, end = record.period_start, record.period_end
        else:
            owner = await self._obligation_for(connection, kind, record)
            if owner is None or owner.consumer_id != consumer_id:
                return False
            start, end = owner.period.start, owner.period.end
            if media_buy_ids and not set(media_buy_ids).intersection(owner.media_buy_ids):
                return False
        configurations = await self._list_configurations_on(
            connection,
            account_id=record.account_id,
            consumer_id=owner.consumer_id,
            delivery_config_ids=[owner.delivery_config_id],
        )
        configuration = next(
            (c for c in configurations if c.generation_key == owner.generation_key), None
        )
        if configuration is None:
            return False
        return configuration_selected(
            configuration,
            delivery_config_ids=delivery_config_ids or (),
            media_buy_ids=media_buy_ids or (),
            feed_purposes=feed_purposes or (),
        ) and period_selected(start, end, period_start, period_end)

    async def _obligation_for(
        self, connection: Any, kind: str, record: Any
    ) -> ReportingObligationRecord | None:
        if kind == "obligation":
            found: ReportingObligationRecord = record
            return found
        if kind == "revision":
            return await self._resolve(
                connection, record.account_id, "obligation", record.reporting_obligation_id
            )
        revision = await self._resolve(
            connection, record.account_id, "revision", record.adjusts_reporting_revision_id
        )
        if revision is None:
            return None
        return await self._resolve(
            connection, revision.account_id, "obligation", revision.reporting_obligation_id
        )

    # -- leasing ----------------------------------------------------------

    async def _period_close_generations_on(
        self, connection: Any, identity: tuple[str, str, str, int]
    ) -> list[tuple[str, str, int]]:
        # A base-tier store may share a schema installed by another participant.
        # Probe on this transaction without caching schema presence or validating
        # every catalog object on the lease path. Call only after the account lock.
        present = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema())"
                " || '.reporting_materializer_candidates') IS NOT NULL"
            )
        ).fetchone()
        if not present[0]:
            return []
        rows = await (
            await connection.execute(
                "SELECT consumer_id,reporting_obligation_id,generation"
                " FROM reporting_materializer_candidates WHERE account_id=%s"
                " AND consumer_id=%s AND delivery_config_id=%s AND delivery_config_version=%s",
                identity,
            )
        ).fetchall()
        return [(row[0], row[1], row[2]) for row in rows]

    async def _restore_period_close_generations_on(
        self,
        connection: Any,
        identity: tuple[str, str, str, int],
        snapshot: list[tuple[str, str, int]],
    ) -> None:
        # These SDK writes change only lease fields. All supported source writers
        # hold the same account lock, so no source change can intervene. Restore
        # only the captured generation plus the known single trigger increment;
        # never decrement blindly if the trigger was disabled or did not fire.
        # Unexpected generation changes remain fenced for schema/target validation.
        # Wakeups and due_at/reason retain the production tier's existing behavior.
        if not snapshot:
            return
        await connection.execute(
            "UPDATE reporting_materializer_candidates c SET generation=s.generation"
            " FROM unnest(%s::text[],%s::text[],%s::bigint[])"
            " AS s(consumer_id,reporting_obligation_id,generation)"
            " WHERE c.account_id=%s AND c.consumer_id=%s AND c.delivery_config_id=%s"
            " AND c.delivery_config_version=%s AND c.consumer_id=s.consumer_id"
            " AND c.reporting_obligation_id=s.reporting_obligation_id"
            " AND c.generation=s.generation+1",
            (
                [row[0] for row in snapshot],
                [row[1] for row in snapshot],
                [row[2] for row in snapshot],
                *identity,
            ),
        )

    @staticmethod
    def _period_lease_key(
        configuration: ReportingConfiguration, period: ReportingPeriodBoundary
    ) -> str:
        key = configuration.generation_key
        identity = [
            "adcp.reporting.period",
            key.account_id,
            key.consumer_id,
            key.delivery_config_id,
            key.delivery_config_version,
            period.start.astimezone(timezone.utc).isoformat(),
            period.end.astimezone(timezone.utc).isoformat(),
        ]
        return hashlib.sha256(canonical_json_utf8_v1(identity)).hexdigest()

    async def _require_period_lease(
        self, connection: Any, obligation: ReportingObligationRecord
    ) -> None:
        lease = _PERIOD_LEASE.get()
        if lease is None:
            return
        if (
            lease.pool() is not self._pool
            or lease.generation_key != obligation.generation_key
            or lease.period_start != _utc(obligation.period.start)
            or lease.period_end != _utc(obligation.period.end)
        ):
            raise LedgerConflictError("PERIOD_LEASE_MISMATCH", "publication differs from claim")
        row = await (
            await connection.execute(
                "SELECT 1 FROM adcp_reporting_period_leases"
                " WHERE lease_key=%s AND lease_token=%s"
                " AND lease_expires_at>clock_timestamp() FOR UPDATE",
                (lease.lease_key, lease.token),
            )
        ).fetchone()
        if row is None:
            raise LedgerConflictError("PERIOD_LEASE_LOST", "period claim expired or was replaced")

    @asynccontextmanager
    async def lease_reporting_period(
        self,
        configuration: ReportingConfiguration,
        period: ReportingPeriodBoundary,
        *,
        lease_seconds: float = 900.0,
    ) -> AsyncIterator[bool]:
        """Claim one period durably without holding a connection during source work."""
        if lease_seconds <= 0:
            raise ValueError("period lease duration must be positive")
        lease_key = self._period_lease_key(configuration, period)
        token = uuid4().hex
        async with self._pool.connection() as connection, connection.transaction():
            row = await (
                await connection.execute(
                    "INSERT INTO adcp_reporting_period_leases"
                    " (lease_key, lease_token, lease_expires_at)"
                    " VALUES (%s, %s, clock_timestamp() + %s * interval '1 second')"
                    " ON CONFLICT (lease_key) DO UPDATE"
                    " SET lease_token=EXCLUDED.lease_token,"
                    " lease_expires_at=EXCLUDED.lease_expires_at"
                    " WHERE adcp_reporting_period_leases.lease_expires_at<=clock_timestamp()"
                    " RETURNING lease_token",
                    (lease_key, token, lease_seconds),
                )
            ).fetchone()
        if row is None:
            yield False
            return
        lease = _PeriodLease(
            ref(self._pool),
            lease_key,
            token,
            configuration.generation_key,
            _utc(period.start),
            _utc(period.end),
        )
        context_token = _PERIOD_LEASE.set(lease)
        cancellation: asyncio.CancelledError | None = None
        try:
            yield True
        except asyncio.CancelledError as error:
            cancellation = error
        finally:
            _PERIOD_LEASE.reset(context_token)
            # Checkout, token-checked deletion and commit must finish together.
            # A cancelled publisher must not leave the period busy until expiry.
            release = asyncio.create_task(self._release_reporting_period(lease))
            while not release.done():
                try:
                    await asyncio.shield(release)
                except asyncio.CancelledError as error:
                    cancellation = error
                except Exception:
                    break  # Observe the transaction outcome below.
            if cancellation is not None:
                if not release.cancelled():
                    release.exception()
                raise cancellation
            release.result()

    async def _release_reporting_period(self, lease: _PeriodLease) -> None:
        async with self._pool.connection() as connection, connection.transaction():
            await connection.execute(
                "DELETE FROM adcp_reporting_period_leases WHERE lease_key=%s AND lease_token=%s",
                (lease.lease_key, lease.token),
            )

    async def lease_period_close(
        self, *, worker_id: str, now: datetime, lease_seconds: float
    ) -> LeasedConfiguration | None:
        from psycopg.errors import LockNotAvailable
        from psycopg.pq import TransactionStatus

        moment = _utc(now)
        expires = moment + timedelta(seconds=lease_seconds)
        after = self._period_close_sample
        wait_until = None
        following = None
        result = None
        async with self._connection() as connection:
            # Never add a blocking account edge while a caller transaction may
            # already own locks. Standalone turns may queue only before the first
            # account acquisition, including acquisitions that find a stale row.
            can_wait = connection.info.transaction_status == TransactionStatus.IDLE
            async with connection.transaction():
                await self._bound_lock_waits(connection)
                # A materializer installed by any participant adds an AFTER UPDATE
                # trigger taking the account lock. Sample without row locks, then take
                # that account lock before locking a configuration. The base store can
                # share that schema, so the ordering belongs here, not only on a tier.
                for _ in range(2):
                    continuation = (
                        " AND (COALESCE(t.lease_turn,0),"
                        " COALESCE(c.lease_expires_at,'-infinity'::timestamptz),"
                        " c.account_id,c.consumer_id,c.delivery_config_id,c.delivery_confi"
                        "g_version)"
                        " > (%s,COALESCE(%s::timestamptz,'-infinity'::timestamptz),%s,%s,%s,%s)"
                        if after is not None
                        else ""
                    )
                    query = (
                        "SELECT c.account_id,c.consumer_id,c.delivery_config_id,c.delivery"
                        "_config_version,"  # nosec B608
                        " COALESCE(t.lease_turn,0),c.lease_expires_at FROM"
                        " reporting_configurations c"
                        " LEFT JOIN adcp_reporting_configuration_lease_turns t"
                        " ON (t.account_id,t.consumer_id,t.delivery_config_id,t.delivery_c"
                        "onfig_version)"
                        " = (c.account_id,c.consumer_id,c.delivery_config_id,c.delivery_co"
                        "nfig_version)"
                        # An owed set is never leased: its service runs it explicitly.
                        " WHERE NOT c.quarantined AND c.offering_id = ''"
                        " AND (c.lease_expires_at IS NULL OR c.lea"
                        "se_expires_at<=%s)"
                        + continuation
                        + " ORDER BY COALESCE(t.lease_turn,0),c.lease_expires_at NULLS FIRST,"
                        " c.account_id,c.consumer_id,c.delivery_config_id,c.delivery_confi"
                        "g_version LIMIT 32"
                    )
                    rows = await (
                        await connection.execute(query, (moment, *(after or ())))
                    ).fetchall()
                    if rows or after is None:
                        break
                    after = None
                for candidate in rows:
                    row = candidate[:4]
                    following = (candidate[4], candidate[5], *row)
                    locked = await (
                        await connection.execute(
                            "SELECT pg_try_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                            (row[0],),
                        )
                    ).fetchone()
                    if not locked[0]:
                        if not can_wait:
                            continue
                        # A try-lock alone can starve behind a continuous queue of
                        # ordinary writers, even though each writer commits promptly.
                        # Join that queue briefly, sharing one wait budget per turn.
                        # The savepoint rolls back a timed-out wait and its SET LOCAL;
                        # successful acquisition restores the caller's lock timeout.
                        if wait_until is None:
                            wait_until = monotonic() + _LEASE_ACCOUNT_WAIT_SECONDS
                        remaining_ms = int((wait_until - monotonic()) * 1000)
                        if remaining_ms <= 0:
                            continue
                        try:
                            async with connection.transaction():
                                previous, configured_ms = await (
                                    await connection.execute(
                                        "SELECT current_setting('lock_timeout'),setting::integer"
                                        " FROM pg_settings WHERE name='lock_timeout'"
                                    )
                                ).fetchone()
                                limit_ms = min(remaining_ms, configured_ms or remaining_ms)
                                await connection.execute(
                                    "SELECT set_config('lock_timeout',%s,true)", (f"{limit_ms}ms",)
                                )
                                await connection.execute(
                                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' ||"
                                    " %s))",
                                    (row[0],),
                                )
                                await connection.execute(
                                    "SELECT set_config('lock_timeout',%s,true)", (previous,)
                                )
                        except LockNotAvailable:
                            continue
                    can_wait = False
                    snapshot = await self._period_close_generations_on(connection, tuple(row))
                    acquired = await (
                        await connection.execute(
                            "UPDATE reporting_configurations SET lease_worker_id = %s,"
                            " lease_expires_at = %s"
                            " WHERE offering_id = ''"
                            " AND (account_id,consumer_id,delivery_config_id,delivery_config"
                            "_version) = ("
                            " SELECT c.account_id,c.consumer_id,c.delivery_config_id,c.deliver"
                            "y_config_version"
                            " FROM reporting_configurations c WHERE c.account_id=%s"
                            " AND c.consumer_id=%s AND c.delivery_config_id=%s AND c.delivery_"
                            "config_version=%s"
                            " AND NOT c.quarantined AND c.offering_id = ''"
                            " AND (c.lease_expires_at IS NULL OR c.lease"
                            "_expires_at<=%s)"
                            " FOR UPDATE OF c SKIP LOCKED) RETURNING account_id",
                            (worker_id, expires, *row, moment),
                        )
                    ).fetchone()
                    if acquired is None:
                        continue
                    await self._restore_period_close_generations_on(
                        connection, tuple(row), snapshot
                    )
                    await connection.execute(
                        "INSERT INTO adcp_reporting_configuration_lease_turns"
                        " (account_id,consumer_id,delivery_config_id,delivery_config_versi"
                        "on,lease_turn)"
                        " VALUES(%s,%s,%s,%s,nextval('adcp_reporting_configuration_lease_t"
                        "urn_seq'))"
                        " ON CONFLICT(account_id,consumer_id,delivery_config_id,delivery_c"
                        "onfig_version)"
                        " DO UPDATE SET"
                        " lease_turn=nextval('adcp_reporting_configuration_lease_turn_seq')",
                        tuple(row),
                    )
                    result = LeasedConfiguration(row[0], row[1], row[2], row[3], expires)
                    break
        # Only sampling uses this hint: leases and fairness ranks stay transactional.
        # Continue past a busy prefix on the next turn; a successful turn returns to
        # durable fairness order. Empty tails wrap at most once without row locks.
        self._period_close_sample = following if result is None else None
        return result

    async def release_period_close(self, lease: LeasedConfiguration, *, worker_id: str) -> None:
        key = lease.generation_key
        identity = (
            key.account_id,
            key.consumer_id,
            key.delivery_config_id,
            key.delivery_config_version,
        )
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, key.account_id)
            snapshot = await self._period_close_generations_on(connection, identity)
            released = await (
                await connection.execute(
                    "UPDATE reporting_configurations SET lease_worker_id = NULL,"
                    " lease_expires_at = NULL"
                    " WHERE account_id = %s AND consumer_id = %s AND delivery_config_id = %s"
                    " AND delivery_config_version = %s AND offering_id = ''"
                    " AND lease_worker_id = %s"
                    " AND lease_expires_at = %s RETURNING account_id",
                    (*identity, worker_id, lease.lease_expires_at),
                )
            ).fetchone()
            if released is not None:
                await self._restore_period_close_generations_on(connection, identity, snapshot)


# --------------------------------------------------------------------------
# Row mapping
# --------------------------------------------------------------------------


def _translate_integrity_error(error: Exception) -> LedgerConflictError:
    """Map a constraint name onto the invariant it protects.

    Matching the index name rather than the driver's prose: the message text
    varies by Postgres version and locale, the index name does not.
    """
    not_contracted = upgrade_not_contracted_error(error)
    if not_contracted is not None:
        return not_contracted
    text = str(error)
    if "reporting_revisions_one_official" in text:
        return LedgerConflictError(
            "OFFICIAL_REVISION_TERMINAL",
            "an official revision already exists for this obligation; publish a later source "
            "correction as an adjustment",
        )
    if "reporting_revisions_pkey" in text:
        return LedgerConflictError("REVISION_NOT_FOUND", "no such revision for this account")
    if "reporting_revisions_one_successor" in text:
        return LedgerConflictError(
            "SUPERSEDES_STALE",
            "that revision has already been superseded; a stale pointer would fork the chain",
        )
    if "reporting_consumer_statuses_one_leaf" in text:
        return LedgerConflictError(
            "STATUS_SUPERSEDES_STALE",
            "this chain already has a current statement; supersede it explicitly",
        )
    if "reporting_consumer_statuses_one_successor" in text:
        return LedgerConflictError(
            "STATUS_SUPERSEDES_STALE",
            "that statement has already been superseded",
        )
    if "reporting_obligations_period_key" in text:
        return LedgerConflictError(
            "OBLIGATION_EXISTS", "an obligation already exists for this logical period"
        )
    if "reporting_obligations_pkey" in text:
        return LedgerConflictError(
            "OBLIGATION_IDENTITY_CONFLICT",
            "the obligation identifier already belongs to a different logical period",
        )
    return LedgerConflictError("LEDGER_WRITE_FAILED", "the ledger write violated an integrity rule")


_OUTER_REVISION_COLUMNS = ", ".join(f"r.{name.strip()}" for name in _REVISION_COLUMNS.split(","))
# The current revision of an obligation is the official one if it exists, otherwise the
# snapshot nothing supersedes yet. An official revision is terminal, so it is never superseded.
_CURRENT_REVISION_FILTER = (
    "NOT EXISTS (SELECT 1 FROM reporting_revisions s WHERE s.account_id = r.account_id"
    " AND s.supersedes_reporting_revision_id = r.reporting_revision_id)"
)
_CURRENT_REVISION_ORDER = (
    " ORDER BY (r.finality = 'official') DESC, r.created_at DESC, r.reporting_revision_id DESC"
)


async def _waiver_storage_on(connection: Any) -> bool:
    row = await (
        await connection.execute(
            "SELECT to_regclass(format('%I.reporting_issue_waiver_bindings', current_schema()))"
            " IS NOT NULL"
        )
    ).fetchone()
    return bool(row[0])


async def _with_waiver_binding(
    connection: Any, issue: ReportingIssueLifecycle
) -> ReportingIssueLifecycle:
    if issue.issue_state != "waived" or not await _waiver_storage_on(connection):
        return issue
    row = await (
        await connection.execute(
            "SELECT reporting_status_id, conflict_sha256 FROM reporting_issue_waiver_bindings"
            " WHERE account_id=%s AND issue_key=%s AND generation=%s",
            (issue.account_id, issue.issue_key, issue.generation),
        )
    ).fetchone()
    return (
        replace(issue, waived_reporting_status_id=row[0], waived_conflict_sha256=row[1])
        if row
        else issue
    )


async def _save_waiver_binding(connection: Any, issue: ReportingIssueLifecycle) -> None:
    if issue.waived_reporting_status_id is None:
        return
    if not await _waiver_storage_on(connection):
        raise LedgerConflictError("WAIVER_SCHEMA_UNAVAILABLE", "migrate before recording a waiver")
    await connection.execute(
        "INSERT INTO reporting_issue_waiver_bindings"
        " (account_id,issue_key,generation,reporting_status_id,conflict_sha256)"
        " VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
        (
            issue.account_id,
            issue.issue_key,
            issue.generation,
            issue.waived_reporting_status_id,
            issue.waived_conflict_sha256,
        ),
    )
    stored = await _with_waiver_binding(connection, replace(issue, issue_state="waived"))
    if (stored.waived_reporting_status_id, stored.waived_conflict_sha256) != (
        issue.waived_reporting_status_id,
        issue.waived_conflict_sha256,
    ):
        raise LedgerConflictError("WAIVER_BINDING_IMMUTABLE", "a recorded waiver cannot be rebound")


_RESOLVERS: dict[str, tuple[str, str, str, Any]] = {
    "obligation": (
        "reporting_obligations",
        _OBLIGATION_COLUMNS,
        "reporting_obligation_id",
        _obligation_from_row,
    ),
    "revision": (
        "reporting_revisions",
        _REVISION_COLUMNS,
        "reporting_revision_id",
        _revision_from_row,
    ),
    "adjustment": (
        "reporting_adjustments",
        _ADJUSTMENT_COLUMNS,
        "reporting_adjustment_id",
        _adjustment_from_row,
    ),
    "consumer_status": (
        "reporting_consumer_statuses",
        _STATUS_COLUMNS_BARE,
        "reporting_status_id",
        _status_from_row,
    ),
}
