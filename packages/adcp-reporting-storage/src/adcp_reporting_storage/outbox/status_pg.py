"""C-only queues and connection-bound PostgreSQL status transactions.

A/B workers cannot claim any of these rows. The generic outbox state machine
uses a closed table adapter; no SQL or table name comes from caller input.
"""

from __future__ import annotations

import json
import logging
from asyncio import sleep, to_thread
from collections.abc import AsyncIterator, Iterable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from secrets import randbelow, token_hex
from typing import TYPE_CHECKING, Any, Literal

from pydantic import TypeAdapter
from pydantic_core import to_json

from adcp._deferred_adapters import deferred_adapter
from adcp.reporting.ledger.delivery_models import ReportingDeliveryRecord
from adcp.reporting.ledger.models import (
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
    ReportingDeliveryEscalation,
    ReportingIssueLifecycle,
    ReportingObligationRecord,
    ledger_asdict,
)
from adcp.reporting.ledger.notification_models import (
    ReportingDomainEvent,
    ReportingNotificationError,
    ReportingStatusDirty,
    ReportingStatusScope,
    StatusChanged,
    decode_dirty,
    decode_status_scope,
    event_storage,
)
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_status_scope,
    projection_scopes,
    prove_status_retention,
    status_matches_obligation,
    with_replay_lifecycles,
)
from adcp.reporting.ledger.status_snapshot import snapshot_from_storage
from adcp.reporting.outbox.models import DeliveryBinding
from adcp.reporting.outbox.status import (
    StatusCheckpoint,
    StatusDueLease,
    StatusRevisionTransition,
    StatusTurn,
    advance_checkpoint,
    escalation_identity,
    revision_transition_from_dirty,
    settled_replay,
)
from adcp_reporting_storage.ledger.pg import PG_AVAILABLE, PgReportingLedgerStore
from adcp_reporting_storage.ledger.status_snapshot import (
    persist_replay_lifecycles_on,
    read_snapshot_on,
    settle_snapshot_on,
)
from adcp_reporting_storage.outbox.pg import PgReportingOutbox, database_now
from adcp_reporting_storage.outbox.status_projection_worker import run_status_projection

_logger = logging.getLogger(__name__)
_ACCOUNT_LOCK_ATTEMPTS = 3
_ACCOUNT_LOCK_RETRY_MS = 25
_READINESS_CHECKOUT_SECONDS = 1.0


@dataclass(frozen=True)
class _DeferredAccountLock:
    """Request a nonblocking account acquisition for deferred status work."""

    account_id: str


# ReportingStatusScope.checkpoint_key, in column order: offering_id is '' for
# an account-level generation and names a subscription generation's offering.
_KEY_COLUMNS = (
    "account_id",
    "consumer_namespace",
    "delivery_config_id",
    "version",
    "scope_kind",
    "obligation_namespace",
    "offering_id",
)
_KEY = ", ".join(_KEY_COLUMNS)
_WHERE = (
    "account_id=%s AND consumer_namespace=%s AND delivery_config_id=%s AND version=%s"
    " AND scope_kind=%s AND obligation_namespace=%s AND offering_id=%s"
)
_CHECKPOINT = (
    "scope::text, fingerprint, generation, snapshot::text, next_due_at, source_sequence, baseline,"
    " publishable, lease_token, lease_expires_at, selector_semantics_version,"
    " selector_writer_floor, initialized"
)

if TYPE_CHECKING:
    from adcp.reporting.outbox.worker import ReportingNotificationWorker


@deferred_adapter
def _lifecycle_adapter() -> TypeAdapter[ReportingIssueLifecycle]:
    return TypeAdapter(ReportingIssueLifecycle)


def _replay_storage(snapshot: ReportingStatusSnapshot) -> str:
    scopes = dict(snapshot.issue_scopes)
    return json.dumps(
        [
            {
                "lifecycle": _lifecycle_adapter().dump_python(i, mode="json"),
                "scope": ledger_asdict(scopes[i.issue_id]) if i.issue_id in scopes else None,
            }
            for i in snapshot.lifecycles
        ]
    )


def _with_replay(
    snapshot: ReportingStatusSnapshot, rows: list[dict[str, Any]]
) -> ReportingStatusSnapshot:
    prior = replace(
        snapshot,
        lifecycles=tuple(_lifecycle_adapter().validate_python(r["lifecycle"]) for r in rows),
        issue_scopes=tuple(
            (r["lifecycle"]["issue_id"], decode_status_scope(r["scope"]))
            for r in rows
            if r["scope"] is not None
        ),
    )
    return settled_replay(with_replay_lifecycles(snapshot, prior))


def _decoded_json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _snapshot_from_text(value: Any) -> ReportingStatusSnapshot:
    return snapshot_from_storage(_decoded_json(value))


def _snapshot_with_replay_from_text(snapshot: Any, replay: Any) -> ReportingStatusSnapshot:
    return _with_replay(_snapshot_from_text(snapshot), _decoded_json(replay))


def _with_replay_from_text(
    snapshot: ReportingStatusSnapshot, replay: Any
) -> ReportingStatusSnapshot:
    return _with_replay(snapshot, _decoded_json(replay))


def _dirty_from_text(rows: tuple[Any, ...]) -> tuple[ReportingStatusDirty, ...]:
    return tuple(decode_dirty(_decoded_json(value)) for value in rows)


class _StatusQueueConnection:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def transaction(self) -> Any:
        return self.connection.transaction()

    async def execute(self, query: str, params: Any = None) -> Any:
        for old, new in (
            ("reporting_notification_", "reporting_status_notification_"),
            ("reporting_webhook_", "reporting_status_webhook_"),
        ):
            query = query.replace(old, new)
        return await self.connection.execute(query, params)


class PgReportingStatusOutbox(PgReportingOutbox):
    """Separate C events, expansion, delivery and activity, with generic HTTP logic."""

    @asynccontextmanager
    async def _connection(self) -> AsyncIterator[Any]:
        async with self._pool.connection() as connection:
            yield _StatusQueueConnection(connection)

    async def create_schema(self) -> None:
        await PgStatusNotificationStore(
            PgReportingLedgerStore(pool=self._pool, clock=self._clock, notifications=True)
        ).create_schema()

    async def _next_attempt_on(self, conn: Any, binding: DeliveryBinding) -> int:
        b = binding
        row = await (
            await conn.execute(
                "INSERT INTO reporting_webhook_attempt_heads (account_id, consumer_namespace,"
                " principal_id, subscriber_id, idempotency_key, last_attempt)"
                " VALUES (%s,%s,%s,%s,%s,1) ON CONFLICT"
                " (account_id, consumer_namespace, principal_id, subscriber_id, idempotency_key)"
                " DO UPDATE SET last_attempt=reporting_webhook_attempt_heads.last_attempt+1"
                " WHERE reporting_webhook_attempt_heads.account_id=%s"
                " AND reporting_webhook_attempt_heads.consumer_namespace=%s"
                " AND reporting_webhook_attempt_heads.principal_id=%s RETURNING last_attempt",
                (
                    b.account_id,
                    b.consumer_namespace,
                    b.principal_id,
                    b.subscriber_id,
                    b.idempotency_key,
                    b.account_id,
                    b.consumer_namespace,
                    b.principal_id,
                ),
            )
        ).fetchone()
        assert row is not None
        return int(row[0])


async def _enqueue_on(connection: Any, event: ReportingDomainEvent) -> None:
    cause = event.cause
    if not isinstance(cause, StatusChanged):
        raise ReportingNotificationError("invalid_status_projection")
    key = cause.scope.checkpoint_key
    await connection.execute(
        f"INSERT INTO reporting_status_notification_events ({_KEY},"  # nosec B608
        " notification_id, notification_type, cause_kind, cause_id,"
        " cause_generation, fingerprint, fired_at, snapshot)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)",
        (
            *key,
            event.notification_id,
            event.notification_type,
            cause.kind,
            event.cause_id,
            event.cause_generation,
            cause.fingerprint,
            event.fired_at,
            json.dumps(event_storage(event)),
        ),
    )
    await connection.execute(
        "INSERT INTO reporting_status_notification_expansions"
        " (account_id, consumer_namespace, notification_id, emission_generation, due_at)"
        " VALUES (%s,%s,%s,1,%s)",
        (event.account_id, event.consumer_namespace, event.notification_id, event.fired_at),
    )


def _checkpoint_for_scope(scope: ReportingStatusScope, row: Any) -> StatusCheckpoint | None:
    if not row[-1]:
        return None
    values = list(row[1:-1])
    values[2] = _decoded_json(values[2])
    return StatusCheckpoint(scope, *values)


def _checkpoint(row: Any) -> StatusCheckpoint | None:
    if row is None:
        return None
    return _checkpoint_for_scope(decode_status_scope(_decoded_json(row[0])), row)


def _checkpoints_from_rows(rows: tuple[Any, ...]) -> tuple[StatusCheckpoint | None, ...]:
    return tuple(_checkpoint(row) for row in rows)


def _status_scope_input(
    snapshot: ReportingStatusSnapshot, checkpoint_rows: tuple[Any, ...]
) -> tuple[tuple[ReportingStatusScope, ...], tuple[StatusCheckpoint | None, ...]]:
    projected = projection_scopes(snapshot)
    checkpoints = []
    for scope, row in zip(projected, checkpoint_rows, strict=False):
        if _decoded_json(row[0]) != ledger_asdict(scope):
            break
        checkpoints.append(_checkpoint_for_scope(scope, row))
    matched = len(checkpoints)
    if matched == len(projected) == len(checkpoint_rows):
        return projected, tuple(checkpoints)

    by_key = {projected[i].checkpoint_key: checkpoint for i, checkpoint in enumerate(checkpoints)}
    combined = set(projected)
    remaining = (
        {json.dumps(ledger_asdict(scope), sort_keys=True): scope for scope in projected[matched:]}
        if matched < len(checkpoint_rows)
        else {}
    )
    for row in checkpoint_rows[matched:]:
        value = _decoded_json(row[0])
        scope = remaining.get(json.dumps(value, sort_keys=True)) or decode_status_scope(value)
        combined.add(scope)
        by_key[scope.checkpoint_key] = _checkpoint_for_scope(scope, row)
    scopes = tuple(sorted(combined, key=lambda scope: scope.checkpoint_key))
    return scopes, tuple(by_key.get(scope.checkpoint_key) for scope in scopes)


@dataclass(frozen=True)
class _PreparedStatusUpdates:
    checkpoints: tuple[StatusCheckpoint, ...]
    events: tuple[ReportingDomainEvent | None, ...]


def _prepare_status_updates(
    snapshot: ReportingStatusSnapshot,
    checkpoint_rows: tuple[Any, ...],
    escalation: ReportingDeliveryEscalation | None,
    *,
    fired_at: datetime,
    source_sequence: int,
    baseline: bool,
    reconciliation: tuple[ReportingDeliveryRecord, ...] | None,
    consumer_status_enabled: bool,
    revision_transition: StatusRevisionTransition | None,
) -> _PreparedStatusUpdates:
    settled = settled_replay(snapshot)
    scopes, previous = _status_scope_input(settled, checkpoint_rows)
    results = tuple(
        project_status_scope(
            StatusProjectionInput(
                settled,
                scope,
                escalation,
                reconciliation=reconciliation,
                consumer_status_enabled=consumer_status_enabled,
            )
        )
        for scope in scopes
    )
    advanced = tuple(
        advance_checkpoint(
            checkpoint,
            result,
            fired_at=fired_at,
            source_sequence=source_sequence,
            baseline=baseline,
            revision_transition=revision_transition,
        )
        for checkpoint, result in zip(previous, results, strict=True)
    )
    return _PreparedStatusUpdates(
        tuple(checkpoint for checkpoint, _event in advanced),
        tuple(event for _checkpoint, event in advanced),
    )


@dataclass(frozen=True)
class _StatusBoundaryInput:
    cursor: int
    through: int
    snapshot: ReportingStatusSnapshot
    persisted: ReportingStatusSnapshot
    checkpoint_rows: tuple[tuple[Any, ...], ...]
    fired_at: datetime
    revision_transition: StatusRevisionTransition | None
    rebuilding: bool = False
    complete_rebuild: bool = False
    requires_no_boundary: bool = False
    reconciliation: tuple[ReportingDeliveryRecord, ...] | None = None
    consumer_status_enabled: bool = True
    enqueue: bool = True
    baseline: bool = False
    dirty: tuple[ReportingStatusDirty, ...] = ()


@dataclass(frozen=True)
class _StatusProjectionTargets:
    configurations: tuple[ReportingConfiguration, ...]
    obligations: tuple[ReportingObligationRecord, ...]


@deferred_adapter
def _targets_adapter() -> TypeAdapter[_StatusProjectionTargets]:
    return TypeAdapter(_StatusProjectionTargets)


@dataclass(frozen=True)
class _StatusBoundaryChanges:
    lifecycle_writes: ReportingStatusSnapshot
    missing: tuple[tuple[Any, ...], ...]
    checkpoint_batches: tuple[tuple[str, int], ...]
    events: tuple[ReportingDomainEvent | None, ...]
    replay_storage: str


@dataclass(frozen=True)
class _StatusProjectionRequest:
    boundary: _StatusBoundaryInput
    targets: bytes | None = None

    def __reduce__(
        self,
    ) -> tuple[type[_StatusProjectionRequest], tuple[_StatusBoundaryInput, bytes]]:
        value = self.boundary
        if self.targets is not None:
            return type(self), (value, self.targets)
        targets = _StatusProjectionTargets(
            value.snapshot.configurations,
            value.snapshot.obligations,
        )
        persisted = value.persisted
        lifecycle_state = ReportingStatusSnapshot(
            persisted.account_id,
            persisted.as_of,
            lifecycles=persisted.lifecycles,
            issue_scopes=persisted.issue_scopes,
        )
        evidence = replace(
            value,
            snapshot=replace(value.snapshot, configurations=(), obligations=()),
            persisted=lifecycle_state,
        )
        return type(self), (evidence, to_json(targets))

    def project(self, escalation: ReportingDeliveryEscalation | None) -> _StatusBoundaryChanges:
        value = self.boundary
        if self.targets is not None:
            targets = _targets_adapter().validate_json(self.targets)
            value = replace(
                value,
                snapshot=replace(
                    value.snapshot,
                    configurations=targets.configurations,
                    obligations=targets.obligations,
                ),
            )
        return _project_status_changes(value, escalation)


@dataclass(frozen=True)
class _PreparedStatusBoundary:
    cursor: int
    through: int
    snapshot: ReportingStatusSnapshot
    lifecycle_writes: ReportingStatusSnapshot
    checkpoints_before: tuple[tuple[Any, ...], ...]
    missing: tuple[tuple[Any, ...], ...]
    checkpoint_batches: tuple[tuple[str, int], ...]
    events: tuple[ReportingDomainEvent | None, ...]
    enqueue: bool
    replay_storage: str
    rebuilding: bool
    complete_rebuild: bool
    requires_no_boundary: bool

    def checkpoints_match(self, rows: tuple[tuple[Any, ...], ...]) -> bool:
        if len(rows) != len(self.events):
            return False
        if not self.missing:
            return rows == self.checkpoints_before
        return tuple(row for row in rows if row[-1]) == tuple(
            row for row in self.checkpoints_before if row[-1]
        )


def _placeholder(scope: ReportingStatusScope) -> tuple[Any, ...]:
    return (*scope.checkpoint_key, json.dumps(ledger_asdict(scope)), "0" * 64)


_CHECKPOINT_BATCH_SIZE = 256


def _checkpoint_batches(
    checkpoints: tuple[StatusCheckpoint, ...],
) -> tuple[tuple[str, int], ...]:
    batches = []
    for start in range(0, len(checkpoints), _CHECKPOINT_BATCH_SIZE):
        rows = []
        for checkpoint in checkpoints[start : start + _CHECKPOINT_BATCH_SIZE]:
            rows.append(
                {
                    **dict(zip(_KEY_COLUMNS, checkpoint.scope.checkpoint_key, strict=True)),
                    "scope": ledger_asdict(checkpoint.scope),
                    "fingerprint": checkpoint.fingerprint,
                    "generation": checkpoint.generation,
                    "snapshot": checkpoint.snapshot,
                    "next_due_at": (
                        checkpoint.next_due_at.isoformat() if checkpoint.next_due_at else None
                    ),
                    "source_sequence": checkpoint.source_sequence,
                    "baseline": checkpoint.baseline,
                    "publishable": checkpoint.publishable,
                    "selector_semantics_version": checkpoint.selector_semantics_version,
                    "selector_writer_floor": checkpoint.selector_writer_floor,
                }
            )
        batches.append((json.dumps(rows), len(rows)))
    return tuple(batches)


def _changed_obligations(
    snapshot: ReportingStatusSnapshot, change: ReportingStatusDirty
) -> set[str] | None:
    key = change.scope.generation_key
    evidence = change.after
    if key is None or evidence is None:
        return None
    if change.reason == "consumer_status":
        if evidence.record_kind != "consumer_status":
            return None
        ids = {evidence.record_id}
        if change.before is not None:
            ids.add(change.before.record_id)
        statements = [
            s for s in snapshot.statuses if s.reporting_status_id in ids and s.generation_key == key
        ]
        if len(statements) != len(ids):
            return None
        return {
            o.reporting_obligation_id
            for o in snapshot.obligations
            if any(status_matches_obligation(s, o) for s in statements)
        }

    obligation_id = change.scope.reporting_obligation_id
    if obligation_id is None:
        return None
    owners = snapshot._index.obligations_with_id(obligation_id)
    if len(owners) != 1 or owners[0].generation_key != key:
        return None
    if change.reason == "obligation":
        if evidence.record_kind == "obligation" and evidence.record_id == obligation_id:
            return {obligation_id}
    elif change.reason in {"revision", "readability"}:
        if evidence.record_kind == "revision" and any(
            r.reporting_revision_id == evidence.record_id
            for r in snapshot._index.revisions_of(obligation_id)
        ):
            return {obligation_id}
    return None


def _affected_scopes(
    value: _StatusBoundaryInput,
    scopes: tuple[ReportingStatusScope, ...],
    checkpoints: tuple[StatusCheckpoint | None, ...],
) -> set[ReportingStatusScope] | None:
    if (
        value.baseline
        or value.rebuilding
        or value.reconciliation is not None
        or not value.consumer_status_enabled
        or value.through - value.cursor != len(value.dirty)
        or (not value.dirty and not value.requires_no_boundary)
    ):
        return None

    generations: set[ReportingConfigurationGenerationKey] = set()
    history = {}
    for config in value.snapshot.configurations:
        if config.quarantined or config.activated_at is None:
            generations.add(config.generation_key)
        elif not config.owed_set and value.snapshot.as_of - config.activated_at > timedelta(
            days=config.status_retention_days
        ):
            proof = prove_status_retention(
                (config,), (), as_of=value.snapshot.as_of, period_start=None, period_end=None
            )
            for generation, issue in proof.generation_issues:
                history[generation] = issue.to_wire()
    obligations: set[str] = set()
    parents = {c.generation_key for c in value.snapshot.configurations if c.owed_set}
    for sequence, change in enumerate(value.dirty, value.cursor + 1):
        key = change.scope.generation_key
        if (
            change.sequence != sequence
            or key is None
            or key.account_id != value.snapshot.account_id
        ):
            return None
        if change.reason == "configuration":
            if (
                change.after is None
                or change.after.record_kind != "configuration"
                or change.after.record_id != key.delivery_config_id
                or change.after.record_version != key.delivery_config_version
            ):
                return None
            generations.add(key)
            continue
        affected = _changed_obligations(value.snapshot, change)
        if affected is None:
            return None
        parents.add(key)
        obligations.update(affected)

    selected: set[ReportingStatusScope] = set()
    for scope, previous in zip(scopes, checkpoints, strict=True):
        if previous is not None and (
            previous.source_sequence != value.cursor or previous.scope != scope
        ):
            return None
        if (
            previous is None
            or not previous.publishable
            or (previous.next_due_at is not None and previous.next_due_at <= value.snapshot.as_of)
            or scope.generation_key in generations
            or (
                scope.generation_key is not None
                and scope.generation_key in history
                and history[scope.generation_key] not in previous.snapshot["issues"]
            )
            or scope.reporting_obligation_id in obligations
            or (scope.reporting_obligation_id is None and scope.generation_key in parents)
            or any(
                issue["code"] == "REVISION_UNREADABLE"
                or (
                    issue["code"] == "PRODUCTION_FAILED"
                    and not issue.get("reporting_obligation_id")
                )
                for issue in previous.snapshot["issues"]
            )
        ):
            selected.add(scope)
    return selected


def _prepare_status_boundary(
    value: _StatusBoundaryInput,
    escalation: ReportingDeliveryEscalation | None,
) -> _PreparedStatusBoundary:
    """Build one complete checkpoint/event fanout without holding database locks."""
    return _assemble_status_boundary(value, _project_status_changes(value, escalation))


async def _prepare_status_boundary_in_worker(
    value: _StatusBoundaryInput,
    escalation: ReportingDeliveryEscalation | None,
) -> _PreparedStatusBoundary:
    changes = await run_status_projection(_StatusProjectionRequest(value).project, escalation)
    return _assemble_status_boundary(value, changes)


def _project_status_changes(
    value: _StatusBoundaryInput,
    escalation: ReportingDeliveryEscalation | None,
) -> _StatusBoundaryChanges:
    snapshot = settled_replay(value.snapshot)
    persisted = {(issue.issue_key, issue.generation): issue for issue in value.persisted.lifecycles}
    persisted_scopes = dict(value.persisted.issue_scopes)
    scopes = dict(snapshot.issue_scopes)
    lifecycle_writes = tuple(
        issue
        for issue in snapshot.lifecycles
        if persisted.get((issue.issue_key, issue.generation)) != issue
        or persisted_scopes.get(issue.issue_id) != scopes.get(issue.issue_id)
    )
    lifecycle_write_ids = {issue.issue_id for issue in lifecycle_writes}
    targets, checkpoints = _status_scope_input(value.snapshot, value.checkpoint_rows)
    selected = None if lifecycle_writes else _affected_scopes(value, targets, checkpoints)
    missing = []
    advanced: list[tuple[StatusCheckpoint, ReportingDomainEvent | None]] = []
    for scope, checkpoint in zip(targets, checkpoints, strict=True):
        if checkpoint is None:
            missing.append(_placeholder(scope))
        if selected is not None and scope not in selected and checkpoint is not None:
            advanced.append((replace(checkpoint, source_sequence=value.through), None))
            continue
        result = project_status_scope(
            StatusProjectionInput(
                snapshot,
                scope,
                escalation,
                reconciliation=value.reconciliation,
                consumer_status_enabled=value.consumer_status_enabled,
            )
        )
        advanced.append(
            advance_checkpoint(
                checkpoint,
                result,
                fired_at=value.fired_at,
                source_sequence=value.through,
                baseline=value.baseline,
                revision_transition=value.revision_transition,
            )
        )
    return _StatusBoundaryChanges(
        ReportingStatusSnapshot(
            snapshot.account_id,
            snapshot.as_of,
            lifecycles=lifecycle_writes,
            issue_scopes=tuple(
                (issue_id, scope)
                for issue_id, scope in snapshot.issue_scopes
                if issue_id in lifecycle_write_ids
            ),
        ),
        tuple(missing),
        _checkpoint_batches(tuple(item[0] for item in advanced)),
        tuple(item[1] for item in advanced),
        _replay_storage(snapshot),
    )


def _assemble_status_boundary(
    value: _StatusBoundaryInput, changes: _StatusBoundaryChanges
) -> _PreparedStatusBoundary:
    return _PreparedStatusBoundary(
        value.cursor,
        value.through,
        value.snapshot,
        changes.lifecycle_writes,
        value.checkpoint_rows,
        changes.missing,
        changes.checkpoint_batches,
        changes.events,
        value.enqueue,
        changes.replay_storage,
        value.rebuilding,
        value.complete_rebuild,
        value.requires_no_boundary,
    )


@asynccontextmanager
async def _readiness_read() -> AsyncIterator[None]:
    """Report a busy database as ``status_storage_busy``: not ready, not failed.

    Readiness reads take no account lock, but a relation lock (DDL) or a
    statement timeout can still cancel them, directly or through the schema
    catalog check. Capability discovery then omits the status claim for this
    response instead of failing the buyer's call.
    """
    from psycopg.errors import LockNotAvailable, QueryCanceled
    from psycopg_pool import PoolTimeout

    busy = (PoolTimeout, LockNotAvailable, QueryCanceled)
    try:
        yield
    except busy as error:
        raise ReportingNotificationError("status_storage_busy") from error
    except ReportingNotificationError as error:
        if not isinstance(error.__context__, busy):
            raise
        raise ReportingNotificationError("status_storage_busy") from error


class PgStatusNotificationStore:
    """Optional C transaction participant over an existing notification-enabled ledger."""

    def __init__(
        self,
        ledger: PgReportingLedgerStore,
        *,
        escalation: ReportingDeliveryEscalation | None = None,
    ) -> None:
        if not PG_AVAILABLE:
            raise ImportError(
                "PgStatusNotificationStore requires PostgreSQL; install adcp-reporting-storage[pg]"
            )
        if not isinstance(ledger, PgReportingLedgerStore) or not ledger._notifications_enabled:
            raise ReportingNotificationError("status_chain_unready")
        self.ledger, self.escalation = ledger, escalation
        self.outbox = PgReportingStatusOutbox(pool=ledger._pool, clock=ledger._clock)

    # -- adcp.reporting.outbox.durable.ReportingDurableStatusStore -------------

    @asynccontextmanager
    async def _readiness_connection(self) -> AsyncIterator[Any]:
        # Proving an optional capability must leave time for the rest of discovery.
        # Respect shorter pool limits without changing the budget for ledger operations.
        pool = self.ledger._pool
        timeout = min(pool.timeout, _READINESS_CHECKOUT_SECONDS)
        async with _readiness_read(), pool.connection(timeout=timeout) as connection:
            yield connection

    async def status_queue_durable(self, worker: ReportingNotificationWorker) -> bool:
        from adcp_reporting_storage.outbox.status_schema import validate_status_schema

        if (
            type(self) is not PgStatusNotificationStore
            or type(worker.outbox) is not PgReportingStatusOutbox
            or worker.outbox is not self.outbox
            or self.ledger._pool is not self.outbox._pool
            or not self.ledger._notifications_enabled
            or (worker.activity is not None and worker.activity is not worker.outbox)
        ):
            return False
        try:
            async with self._readiness_connection() as connection:
                await validate_status_schema(connection, activity=worker.activity is not None)
        except ReportingNotificationError:
            return False
        return True

    async def managed_delivery_recorded(self, *, account_id: str) -> bool:
        async with self._readiness_connection() as connection:
            managed = await (
                await connection.execute(
                    "SELECT EXISTS(SELECT 1 FROM reporting_reconciliation_records"
                    " WHERE account_id=%s AND record_kind='destination_binding')",
                    (account_id,),
                )
            ).fetchone()
        return bool(managed is not None and managed[0])

    async def create_schema(self) -> None:
        from adcp_reporting_storage.outbox.status_schema import validate_status_schema

        await self.ledger._install_schema(
            (
                "ledger/reporting_status_notifications.sql",
                "ledger/reporting_status_selector_version.sql",
                "ledger/reporting_status_checkpoint_offerings.sql",
            ),
            verify=validate_status_schema,
        )

    async def _lock_status_account(
        self,
        connection: Any,
        account: str | _DeferredAccountLock,
        *,
        defer_lock_timeout: bool = False,
    ) -> bool:
        if defer_lock_timeout:
            from psycopg.errors import LockNotAvailable

            try:
                async with connection.transaction():
                    return await self._lock_status_account(connection, account)
            except LockNotAvailable:
                return False
        if isinstance(account, _DeferredAccountLock):
            return await self.ledger._lock_account(connection, account.account_id, wait=False)
        return await self.ledger._lock_account(connection, account)

    @asynccontextmanager
    async def _transaction(
        self, account_id: str | _DeferredAccountLock, *, defer_lock_timeout: bool = False
    ) -> AsyncIterator[Any]:
        async with self.ledger._pool.connection() as connection, connection.transaction():
            await connection.execute(
                "SELECT set_config('adcp.reporting.selector_semantics_version', '2', true)"
            )
            locked = await self._lock_status_account(
                connection, account_id, defer_lock_timeout=defer_lock_timeout
            )
            yield connection if locked else None

    async def oldest_due_age_seconds(self, *, account_id: str) -> float | None:
        """Age of the oldest due checkpoint, including leased work, or None if caught up."""
        async with self.ledger._connection() as connection, connection.transaction():
            await self.ledger._bound_lock_waits(connection)
            at = await database_now(connection, self.ledger._clock)
            row = await (
                await connection.execute(
                    "SELECT min(next_due_at) FROM reporting_status_scope_checkpoints"
                    " WHERE account_id=%s AND next_due_at<=%s",
                    (account_id, at),
                )
            ).fetchone()
            if row[0] is None:
                return None
            age: timedelta = at - row[0]
            return age.total_seconds()

    @asynccontextmanager
    async def _deferred_transaction(
        self, account_id: str, phase: str, *, operation: Literal["status", "sweep"]
    ) -> AsyncIterator[Any]:
        # A savepoint cannot release an adopter's outer transaction for backoff.
        standalone = self.ledger._bound_connection() is None
        queued = standalone and operation == "status" and phase == "baseline"
        attempts = _ACCOUNT_LOCK_ATTEMPTS if standalone else 1
        for attempt in range(attempts):
            if attempt:
                await sleep((_ACCOUNT_LOCK_RETRY_MS + randbelow(_ACCOUNT_LOCK_RETRY_MS)) / 1000)
            transaction = (
                self._transaction(account_id, defer_lock_timeout=True)
                if queued
                else self._transaction(_DeferredAccountLock(account_id))
            )
            async with transaction as connection:
                if connection is not None:
                    yield connection
                    return

        context: dict[str, Any] = {"account_id": account_id, "phase": phase, "attempts": attempts}
        if operation == "sweep":
            context["deferrals"] = 1
            context["oldest_due_age_seconds"] = await self.oldest_due_age_seconds(
                account_id=account_id
            )
        _logger.info(
            "reporting_sweep_deferred" if operation == "sweep" else "reporting_status_deferred",
            extra=context,
        )
        yield None

    def _sweep_transaction(self, account_id: str, phase: str) -> AbstractAsyncContextManager[Any]:
        return self._deferred_transaction(account_id, phase, operation="sweep")

    def _status_transaction(self, account_id: str, phase: str) -> AbstractAsyncContextManager[Any]:
        return self._deferred_transaction(account_id, phase, operation="status")

    def _commit_transaction(
        self, account_id: str, lease: StatusDueLease | None
    ) -> AbstractAsyncContextManager[Any]:
        if lease is None:
            return self._status_transaction(account_id, "projection")
        return self._sweep_transaction(account_id, "commit")

    async def _account_on(self, connection: Any, account_id: str) -> int:
        row = await (
            await connection.execute(
                "SELECT dirty_sequence, policy, baseline_complete FROM reporting_status_accounts"
                " WHERE account_id=%s FOR UPDATE",
                (account_id,),
            )
        ).fetchone()
        if row is None or not row[2]:
            raise ReportingNotificationError("status_baseline_required")
        if row[1] != escalation_identity(self.escalation):
            raise ReportingNotificationError("status_policy_conflict")
        return int(row[0])

    async def _lock_scopes_on(self, connection: Any, snapshot: ReportingStatusSnapshot) -> None:
        await self._lock_prepared_scopes_on(
            connection,
            snapshot.account_id,
            (_placeholder(scope) for scope in projection_scopes(snapshot)),
        )

    async def _lock_prepared_scopes_on(
        self,
        connection: Any,
        account_id: str,
        placeholders: Iterable[tuple[Any, ...]],
    ) -> None:
        # Insert placeholders before allocating random IDs. New and existing
        # typed scopes have exactly the same row-lock/notification boundary.
        for placeholder in placeholders:
            await connection.execute(
                f"INSERT INTO reporting_status_scope_checkpoints ({_KEY}, scope,"  # nosec B608
                " fingerprint, snapshot, source_sequence, baseline, publishable,"
                " selector_writer_floor) VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,"
                ' \'{"health":"waiting"}\',0,FALSE,FALSE,2)'
                f" ON CONFLICT ({_KEY}) DO NOTHING",  # nosec B608
                placeholder,
            )
        await (
            await connection.execute(
                "SELECT 1 FROM reporting_status_scope_checkpoints WHERE account_id=%s"
                f" ORDER BY {_KEY}"  # nosec B608
                " FOR UPDATE",
                (account_id,),
            )
        ).fetchall()

    async def _write_on(self, connection: Any, checkpoint: StatusCheckpoint) -> None:
        await connection.execute(
            "UPDATE reporting_status_scope_checkpoints SET scope=%s::jsonb, fingerprint=%s,"
            " generation=%s, snapshot=%s::jsonb, next_due_at=%s, source_sequence=%s,"
            " baseline=%s, publishable=%s, initialized=TRUE, selector_semantics_version=%s,"
            " selector_writer_floor=%s"
            f" WHERE {_WHERE}",  # nosec B608
            (
                json.dumps(ledger_asdict(checkpoint.scope)),
                checkpoint.fingerprint,
                checkpoint.generation,
                json.dumps(checkpoint.snapshot),
                checkpoint.next_due_at,
                checkpoint.source_sequence,
                checkpoint.baseline,
                checkpoint.publishable,
                checkpoint.selector_semantics_version,
                checkpoint.selector_writer_floor,
                *checkpoint.scope.checkpoint_key,
            ),
        )

    async def _write_fanout_on(
        self,
        connection: Any,
        checkpoint_batches: tuple[tuple[str, int], ...],
        events: tuple[ReportingDomainEvent | None, ...],
        *,
        enqueue: bool,
    ) -> int:
        for batch, expected in checkpoint_batches:
            updated = await connection.execute(
                "UPDATE reporting_status_scope_checkpoints AS c SET"
                " scope=b.scope, fingerprint=b.fingerprint, generation=b.generation,"
                " snapshot=b.snapshot, next_due_at=b.next_due_at,"
                " source_sequence=b.source_sequence,"
                " baseline=b.baseline, publishable=b.publishable, initialized=TRUE,"
                " selector_semantics_version=b.selector_semantics_version,"
                " selector_writer_floor=b.selector_writer_floor"
                " FROM jsonb_populate_recordset(NULL::reporting_status_scope_checkpoints,"
                " %s::jsonb) AS b WHERE c.account_id=b.account_id"
                " AND c.consumer_namespace=b.consumer_namespace"
                " AND c.delivery_config_id=b.delivery_config_id AND c.version=b.version"
                " AND c.scope_kind=b.scope_kind AND c.obligation_namespace=b.obligation_namespace"
                " AND c.offering_id=b.offering_id",
                (batch,),
            )
            if updated.rowcount != expected:
                raise ReportingNotificationError("status_projection_fence_lost")
        count = 0
        for event in events:
            if event is not None and enqueue:
                await self._enqueue_status_on(connection, event)
                count += 1
        return count

    async def _apply_on(
        self,
        connection: Any,
        snapshot: ReportingStatusSnapshot,
        *,
        through: int,
        baseline: bool = False,
        reconciliation: tuple[ReportingDeliveryRecord, ...] | None = None,
        consumer_status_enabled: bool = True,
        enqueue: bool = True,
        revision_transition: StatusRevisionTransition | None = None,
    ) -> int:
        await self._lock_scopes_on(connection, snapshot)
        rows = await (
            await connection.execute(
                f"SELECT {_CHECKPOINT} FROM reporting_status_scope_checkpoints"  # nosec B608
                " WHERE account_id=%s"
                f" ORDER BY {_KEY}",  # nosec B608
                (snapshot.account_id,),
            )
        ).fetchall()
        prepared = await to_thread(
            _prepare_status_updates,
            snapshot,
            tuple(rows),
            self.escalation,
            fired_at=await database_now(connection, self.ledger._clock),
            source_sequence=through,
            baseline=baseline,
            reconciliation=reconciliation,
            consumer_status_enabled=consumer_status_enabled,
            revision_transition=revision_transition,
        )
        return await self._write_fanout_on(
            connection,
            await to_thread(_checkpoint_batches, prepared.checkpoints),
            prepared.events,
            enqueue=enqueue,
        )

    async def _enqueue_status_on(self, connection: Any, event: ReportingDomainEvent) -> None:
        await _enqueue_on(connection, event)

    async def baseline(self, *, account_id: str) -> bool:
        # Lock order (adcp_reporting_storage._schema_install): ``_transaction``
        # takes the account lock and this account's status rows, then the
        # status writes below precede the ledger reads of settle_snapshot_on.
        # A booting create_schema() takes no lock when its schema is installed,
        # and otherwise locks the status tables before the ledger tables too.
        from adcp_reporting_storage.outbox.status_schema import validate_status_schema

        async with self._status_transaction(account_id, "baseline") as connection:
            if connection is None:
                raise ReportingNotificationError("status_baseline_deferred")
            await validate_status_schema(connection)
            row = await (
                await connection.execute(
                    "SELECT baseline_complete FROM reporting_status_accounts WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            if row is not None and row[0]:
                if not await self._needs_rebuild_on(connection, account_id):
                    await self._account_on(connection, account_id)
                return False
            await connection.execute(
                "INSERT INTO reporting_status_accounts (account_id, policy) VALUES (%s,%s::jsonb)"
                " ON CONFLICT (account_id) DO NOTHING",
                (account_id, json.dumps(escalation_identity(self.escalation))),
            )
            snapshot = await settle_snapshot_on(self.ledger, connection, account_id=account_id)
            row = await (
                await connection.execute(
                    "SELECT max_sequence FROM reporting_status_dirty_heads WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            through = int(row[0]) if row is not None else 0
            await self._apply_on(connection, snapshot, through=through, baseline=True)
            await connection.execute(
                "UPDATE reporting_status_accounts SET baseline_complete=TRUE,"
                " baseline_highwater=%s,"
                " dirty_sequence=%s, baseline_at=%s, replay_lifecycles=%s::jsonb"
                ", selector_target_version=2, selector_transition='complete'"
                " WHERE account_id=%s",
                (through, through, snapshot.as_of, _replay_storage(snapshot), account_id),
            )
            return True

    async def baseline_ready(self, *, account_id: str) -> bool:
        """Read readiness from committed state; never wait on the account's writers.

        Capability discovery asks this per account. The account lock serializes
        writers, but readiness is a property of committed state: ``baseline``
        and each selector-rebuild phase commit their readiness columns in one
        transaction, so one read-only snapshot sees each of them whole or not
        at all. Waiting for an in-flight writer would only move the answer by
        that writer's commit, which the probe cannot observe anyway.
        """
        from adcp_reporting_storage.outbox.status_schema import validate_status_schema

        async with (
            self._readiness_connection() as connection,
            self.ledger._snapshot_read(connection),
        ):
            await validate_status_schema(connection)
            row = await (
                await connection.execute(
                    "SELECT baseline_complete, policy FROM reporting_status_accounts"
                    " WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            if row is None or not row[0] or await self._needs_rebuild_on(connection, account_id):
                return False
            if row[1] != escalation_identity(self.escalation):
                raise ReportingNotificationError("status_policy_conflict")
            # Readiness describes the durable lifecycle, independently of the
            # account's current business health or waived issue occurrences.
            return True

    async def _needs_rebuild_on(self, connection: Any, account_id: str) -> bool:
        row = await (
            await connection.execute(
                "SELECT selector_target_version <> 2 OR selector_transition <> 'complete'"
                " OR EXISTS(SELECT 1 FROM reporting_status_scope_checkpoints c"
                " WHERE c.account_id=a.account_id AND"
                " (c.selector_semantics_version <> 2 OR c.selector_writer_floor <> 2))"
                " FROM reporting_status_accounts a WHERE account_id=%s AND baseline_complete",
                (account_id,),
            )
        ).fetchone()
        return bool(row and row[0])

    async def _rebuild_on(self, connection: Any, account_id: str) -> StatusTurn:
        if not await self._needs_rebuild_on(connection, account_id):
            return StatusTurn(False)
        row = await (
            await connection.execute(
                "SELECT policy, selector_transition FROM reporting_status_accounts"
                " WHERE account_id=%s FOR UPDATE",
                (account_id,),
            )
        ).fetchone()
        expected = escalation_identity(self.escalation)
        legacy = {k: v for k, v in expected.items() if k != "selector_semantics_version"}
        if row[0] not in (expected, legacy):
            raise ReportingNotificationError("status_policy_conflict")
        if row[1] != "transitioning":
            # Phase one commits a checkpoint-local writer floor. The guard
            # never reads/locks an account, including for old due claimers.
            await (
                await connection.execute(
                    "SELECT 1 FROM reporting_status_scope_checkpoints WHERE account_id=%s"
                    f" ORDER BY {_KEY} FOR UPDATE",  # nosec B608
                    (account_id,),
                )
            ).fetchall()
            await connection.execute(
                "UPDATE reporting_status_scope_checkpoints SET selector_writer_floor=2"
                " WHERE account_id=%s AND selector_writer_floor <> 2",
                (account_id,),
            )
            await connection.execute(
                "UPDATE reporting_status_accounts SET selector_target_version=2,"
                " selector_transition='transitioning', policy=%s::jsonb WHERE account_id=%s",
                (json.dumps(expected), account_id),
            )
            return StatusTurn(True)
        # Phase two advances exactly one immutable boundary or deadline per
        # transaction. A crash leaves the durable cursor at the last commit.
        turn = await self._project_on(connection, account_id)
        if turn.did_work:
            return turn
        snapshot = await settle_snapshot_on(self.ledger, connection, account_id=account_id)
        through = await self._account_on(connection, account_id)
        due = await (
            await connection.execute(
                "SELECT min(next_due_at) FROM reporting_status_scope_checkpoints"
                " WHERE account_id=%s AND next_due_at <= %s",
                (account_id, snapshot.as_of),
            )
        ).fetchone()
        if due[0] is not None:
            count = await self._apply_on(
                connection, replace(snapshot, as_of=due[0]), through=through
            )
            return StatusTurn(True, count)
        count = await self._apply_on(connection, snapshot, through=through)
        await connection.execute(
            "UPDATE reporting_status_accounts SET selector_transition='complete',"
            " replay_lifecycles=%s::jsonb WHERE account_id=%s",
            (_replay_storage(snapshot), account_id),
        )
        return StatusTurn(True, count)

    async def rebuild_one(self) -> StatusTurn:
        """Discover incomplete C cutovers by index, without enumerating accounts."""
        expected = escalation_identity(self.escalation)
        policies = (
            json.dumps(expected),
            json.dumps({k: v for k, v in expected.items() if k != "selector_semantics_version"}),
        )
        async with self.ledger._pool.connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT account_id FROM reporting_status_accounts WHERE baseline_complete"
                    " AND (selector_target_version <> 2 OR selector_transition <> 'complete')"
                    " AND policy IN (%s::jsonb,%s::jsonb)"
                    " UNION SELECT c.account_id FROM reporting_status_scope_checkpoints c"
                    " JOIN reporting_status_accounts a ON a.account_id=c.account_id"
                    " WHERE (c.selector_semantics_version <> 2 OR c.selector_writer_floor <> 2)"
                    " AND a.baseline_complete AND a.policy IN (%s::jsonb,%s::jsonb)"
                    " ORDER BY account_id LIMIT 1",
                    (*policies, *policies),
                )
            ).fetchone()
        if row is None:
            return StatusTurn(False)
        return await self.project_one(account_id=row[0])

    async def _project_on(self, connection: Any, account_id: str) -> StatusTurn:
        through = await self._account_on(connection, account_id)
        row = await (
            await connection.execute(
                "SELECT first_sequence, through, input::text FROM reporting_status_boundaries"
                " WHERE account_id=%s"
                " AND through > %s ORDER BY through LIMIT 1",
                (account_id, through),
            )
        ).fetchone()
        if row is None:
            return StatusTurn(False)
        snapshot = await to_thread(_snapshot_from_text, row[2])
        dirty_rows = await (
            await connection.execute(
                "SELECT snapshot::text FROM reporting_status_dirty WHERE account_id=%s"
                " AND sequence BETWEEN %s AND %s ORDER BY sequence",
                (account_id, row[0], row[1]),
            )
        ).fetchall()
        dirty = await to_thread(_dirty_from_text, tuple(item[0] for item in dirty_rows))
        await self._lock_scopes_on(connection, snapshot)
        replay = await (
            await connection.execute(
                "SELECT replay_lifecycles::text FROM reporting_status_accounts"
                " WHERE account_id=%s",
                (account_id,),
            )
        ).fetchone()
        snapshot = await to_thread(_with_replay_from_text, snapshot, replay[0])
        await persist_replay_lifecycles_on(self.ledger, connection, snapshot)
        count = await self._apply_on(
            connection,
            snapshot,
            through=row[1],
            revision_transition=revision_transition_from_dirty(snapshot, dirty),
        )
        await connection.execute(
            "UPDATE reporting_status_accounts SET dirty_sequence=%s, replay_lifecycles=%s::jsonb"
            " WHERE account_id=%s",
            (row[1], _replay_storage(snapshot), account_id),
        )
        return StatusTurn(True, count)

    async def _checkpoint_input_on(
        self, connection: Any, snapshot: ReportingStatusSnapshot
    ) -> tuple[tuple[Any, ...], ...]:
        checkpoint_rows = await (
            await connection.execute(
                f"SELECT {_CHECKPOINT} FROM reporting_status_scope_checkpoints"  # nosec B608
                f" WHERE account_id=%s ORDER BY {_KEY}",
                (snapshot.account_id,),
            )
        ).fetchall()
        return tuple(checkpoint_rows)

    async def _boundary_input(self, account_id: str) -> _StatusBoundaryInput | None:
        async with (
            self.ledger._pool.connection() as connection,
            self.ledger._snapshot_read(connection),
        ):
            rebuilding = await self._needs_rebuild_on(connection, account_id)
            account = await (
                await connection.execute(
                    "SELECT dirty_sequence,policy,baseline_complete,replay_lifecycles::text,"
                    " selector_transition"
                    " FROM reporting_status_accounts WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            if account is None or not account[2]:
                raise ReportingNotificationError("status_baseline_required")
            expected = escalation_identity(self.escalation)
            legacy = {k: v for k, v in expected.items() if k != "selector_semantics_version"}
            if account[1] not in ((expected, legacy) if rebuilding else (expected,)):
                raise ReportingNotificationError("status_policy_conflict")
            if rebuilding and account[4] != "transitioning":
                raise _StatusRebuildRequiredError
            cursor = int(account[0])
            row = await (
                await connection.execute(
                    "SELECT first_sequence,through,input::text FROM reporting_status_boundaries"
                    " WHERE account_id=%s AND through>%s ORDER BY through LIMIT 1",
                    (account_id, cursor),
                )
            ).fetchone()
            if row is None and not rebuilding:
                return None
            if row is None:
                persisted = await read_snapshot_on(
                    connection,
                    account_id=account_id,
                    clock=self.ledger._clock,
                )
                snapshot = await to_thread(_with_replay_from_text, persisted, account[3])
                due = await (
                    await connection.execute(
                        "SELECT min(next_due_at) FROM reporting_status_scope_checkpoints"
                        " WHERE account_id=%s AND next_due_at<=%s",
                        (account_id, snapshot.as_of),
                    )
                ).fetchone()
                complete_rebuild = due is None or due[0] is None
                if not complete_rebuild:
                    assert due is not None
                    snapshot = replace(snapshot, as_of=due[0].astimezone(timezone.utc))
                through = cursor
                dirty: tuple[ReportingStatusDirty, ...] = ()
            else:
                snapshot = await to_thread(_snapshot_with_replay_from_text, row[2], account[3])
                persisted = await read_snapshot_on(
                    connection,
                    account_id=account_id,
                    as_of=snapshot.as_of,
                )
                dirty_rows = await (
                    await connection.execute(
                        "SELECT snapshot::text FROM reporting_status_dirty WHERE account_id=%s"
                        " AND sequence BETWEEN %s AND %s ORDER BY sequence",
                        (account_id, row[0], row[1]),
                    )
                ).fetchall()
                through = int(row[1])
                dirty = await to_thread(_dirty_from_text, tuple(item[0] for item in dirty_rows))
                complete_rebuild = False
            checkpoint_rows = await self._checkpoint_input_on(connection, snapshot)
            fired_at = await database_now(connection, self.ledger._clock)
        return _StatusBoundaryInput(
            cursor,
            through,
            snapshot,
            persisted,
            checkpoint_rows,
            fired_at,
            revision_transition_from_dirty(snapshot, dirty),
            rebuilding,
            complete_rebuild,
            rebuilding and row is None,
            dirty=dirty,
        )

    async def _deadline_input(self, account_id: str) -> _StatusBoundaryInput | None:
        async with (
            self.ledger._pool.connection() as connection,
            self.ledger._snapshot_read(connection),
        ):
            if await self._needs_rebuild_on(connection, account_id):
                raise _StatusRebuildRequiredError
            account = await (
                await connection.execute(
                    "SELECT dirty_sequence,policy,baseline_complete,replay_lifecycles::text"
                    " FROM reporting_status_accounts WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            if account is None or not account[2]:
                raise ReportingNotificationError("status_baseline_required")
            if account[1] != escalation_identity(self.escalation):
                raise ReportingNotificationError("status_policy_conflict")
            cursor = int(account[0])
            pending = await (
                await connection.execute(
                    "SELECT 1 FROM reporting_status_boundaries"
                    " WHERE account_id=%s AND through>%s LIMIT 1",
                    (account_id, cursor),
                )
            ).fetchone()
            if pending is not None:
                return None
            persisted = await read_snapshot_on(
                connection,
                account_id=account_id,
                clock=self.ledger._clock,
            )
            snapshot = await to_thread(_with_replay_from_text, persisted, account[3])
            due = await (
                await connection.execute(
                    "SELECT min(next_due_at) FROM reporting_status_scope_checkpoints"
                    " WHERE account_id=%s AND next_due_at<=%s",
                    (account_id, snapshot.as_of),
                )
            ).fetchone()
            if due is None or due[0] is None:
                return None
            snapshot = replace(snapshot, as_of=due[0].astimezone(timezone.utc))
            checkpoint_rows = await self._checkpoint_input_on(connection, snapshot)
            fired_at = await database_now(connection, self.ledger._clock)
        return _StatusBoundaryInput(
            cursor,
            cursor,
            snapshot,
            persisted,
            checkpoint_rows,
            fired_at,
            None,
            requires_no_boundary=True,
        )

    async def _commit_boundary(
        self,
        value: _PreparedStatusBoundary,
        *,
        lease: StatusDueLease | None = None,
    ) -> StatusTurn | None:
        async with self._commit_transaction(value.snapshot.account_id, lease) as connection:
            if connection is None:
                return StatusTurn(False)
            if lease is not None and not await self._owned_on(connection, lease):
                return StatusTurn(False)
            committed = await self._commit_boundary_on(connection, value)
            if committed is None:
                return None
            if lease is not None and not await self._finish_on(connection, lease):
                raise _ExpiredStatusLeaseError
            return committed

    async def _commit_boundary_on(
        self, connection: Any, value: _PreparedStatusBoundary
    ) -> StatusTurn | None:
        """Commit a prepared fanout only while its cursor and checkpoints still match."""
        rebuilding = await self._needs_rebuild_on(connection, value.snapshot.account_id)
        if rebuilding != value.rebuilding:
            return None
        if rebuilding:
            transition = await (
                await connection.execute(
                    "SELECT selector_transition FROM reporting_status_accounts"
                    " WHERE account_id=%s",
                    (value.snapshot.account_id,),
                )
            ).fetchone()
            if transition is None or transition[0] != "transitioning":
                return None
        if await self._account_on(connection, value.snapshot.account_id) != value.cursor:
            return None
        if value.requires_no_boundary:
            pending = await (
                await connection.execute(
                    "SELECT 1 FROM reporting_status_boundaries"
                    " WHERE account_id=%s AND through>%s LIMIT 1",
                    (value.snapshot.account_id, value.cursor),
                )
            ).fetchone()
            if pending is not None:
                return None
        count = await self._commit_prepared_status_on(connection, value)
        if count is None:
            return None
        updated = await connection.execute(
            "UPDATE reporting_status_accounts SET dirty_sequence=%s,replay_lifecycles=%s::jsonb,"
            " selector_transition=CASE WHEN %s THEN 'complete' ELSE selector_transition END"
            " WHERE account_id=%s AND dirty_sequence=%s",
            (
                value.through,
                value.replay_storage,
                value.complete_rebuild,
                value.snapshot.account_id,
                value.cursor,
            ),
        )
        if updated.rowcount != 1:
            raise ReportingNotificationError("status_projection_fence_lost")
        return StatusTurn(True, count)

    async def _commit_prepared_status_on(
        self, connection: Any, value: _PreparedStatusBoundary
    ) -> int | None:
        """Write a prepared status fanout if its checkpoints still match."""
        await self._lock_prepared_scopes_on(connection, value.snapshot.account_id, value.missing)
        rows = await self._checkpoint_input_on(connection, value.snapshot)
        if not value.checkpoints_match(rows):
            return None
        await persist_replay_lifecycles_on(self.ledger, connection, value.lifecycle_writes)
        return await self._write_fanout_on(
            connection, value.checkpoint_batches, value.events, enqueue=value.enqueue
        )

    async def project_one(self, *, account_id: str) -> StatusTurn:
        for _ in range(3):
            try:
                boundary = await self._boundary_input(account_id)
            except _StatusRebuildRequiredError:
                async with self._status_transaction(account_id, "projection") as connection:
                    if connection is None:
                        return StatusTurn(False)
                    transition = await (
                        await connection.execute(
                            "SELECT selector_transition FROM reporting_status_accounts"
                            " WHERE account_id=%s",
                            (account_id,),
                        )
                    ).fetchone()
                    if transition is not None and transition[0] == "transitioning":
                        continue
                    return await self._rebuild_on(connection, account_id)
            if boundary is None:
                return StatusTurn(False)
            prepared = await _prepare_status_boundary_in_worker(boundary, self.escalation)
            committed = await self._commit_boundary(prepared)
            if committed is not None:
                return committed
        raise ReportingNotificationError("status_projection_fence_lost")

    async def claim_due(
        self, *, account_id: str, lease_seconds: float = 30
    ) -> StatusDueLease | None:
        if lease_seconds <= 0:
            raise ValueError("lease_seconds must be positive")
        async with self._sweep_transaction(account_id, "claim") as connection:
            if connection is None:
                return None
            if await self._needs_rebuild_on(connection, account_id):
                return None
            await self._account_on(connection, account_id)
            at = await database_now(connection, self.ledger._clock)
            row = await (
                await connection.execute(
                    "SELECT scope, next_due_at FROM reporting_status_scope_checkpoints"
                    " WHERE account_id=%s AND next_due_at <= %s"
                    " AND (lease_expires_at IS NULL OR lease_expires_at <= %s)"
                    f" ORDER BY next_due_at, {_KEY} FOR UPDATE SKIP LOCKED LIMIT 1",  # nosec B608
                    (account_id, at, at),
                )
            ).fetchone()
            if row is None:
                return None
            # The claim clock is read after the nonblocking row lock as well.
            at = await database_now(connection, self.ledger._clock)
            lease = StatusDueLease(
                decode_status_scope(row[0]),
                token_hex(32),
                at + timedelta(seconds=lease_seconds),
                row[1],
            )
            await connection.execute(
                "UPDATE reporting_status_scope_checkpoints SET lease_token=%s, lease_expires_at=%s"
                f" WHERE {_WHERE}",  # nosec B608
                (lease.token, lease.expires_at, *lease.scope.checkpoint_key),
            )
            return lease

    async def _held_on(self, connection: Any, lease: StatusDueLease) -> bool:
        at = await database_now(connection, self.ledger._clock)
        row = await (
            await connection.execute(
                f"SELECT 1 FROM reporting_status_scope_checkpoints WHERE {_WHERE}"  # nosec B608
                " AND lease_token=%s AND lease_expires_at=%s AND lease_expires_at > %s FOR UPDATE",
                (*lease.scope.checkpoint_key, lease.token, lease.expires_at, at),
            )
        ).fetchone()
        return row is not None

    async def _ack_on(self, connection: Any, lease: StatusDueLease) -> bool:
        at = await database_now(connection, self.ledger._clock)
        cursor = await connection.execute(
            "UPDATE reporting_status_scope_checkpoints SET lease_token=NULL, lease_expires_at=NULL"
            f" WHERE {_WHERE} AND lease_token=%s AND lease_expires_at=%s AND lease_expires_at > %s",  # nosec B608
            (*lease.scope.checkpoint_key, lease.token, lease.expires_at, at),
        )
        return bool(cursor.rowcount)

    async def _owned_on(self, connection: Any, lease: StatusDueLease) -> bool:
        row = await (
            await connection.execute(
                f"SELECT 1 FROM reporting_status_scope_checkpoints WHERE {_WHERE}"  # nosec B608
                " AND lease_token=%s AND lease_expires_at=%s FOR UPDATE",
                (*lease.scope.checkpoint_key, lease.token, lease.expires_at),
            )
        ).fetchone()
        return row is not None

    async def _lease_satisfied_on(self, connection: Any, lease: StatusDueLease) -> bool:
        row = await (
            await connection.execute(
                f"SELECT 1 FROM reporting_status_scope_checkpoints WHERE {_WHERE}"  # nosec B608
                " AND next_due_at IS DISTINCT FROM %s",
                (*lease.scope.checkpoint_key, lease.due_at),
            )
        ).fetchone()
        return row is not None

    async def _finish_on(self, connection: Any, lease: StatusDueLease) -> bool:
        # The turn checked this lease under the account lock and still holds
        # that lock and the claimed row, so no sweeper can have taken the claim
        # since. Acknowledging by token alone keeps a unit that outlived its
        # lease from rolling back and repeating forever (#2051).
        cursor = await connection.execute(
            "UPDATE reporting_status_scope_checkpoints SET lease_token=NULL, lease_expires_at=NULL"
            f" WHERE {_WHERE} AND lease_token=%s AND lease_expires_at=%s",  # nosec B608
            (*lease.scope.checkpoint_key, lease.token, lease.expires_at),
        )
        return bool(cursor.rowcount)

    async def complete_due(self, lease: StatusDueLease) -> StatusTurn:
        try:
            async with self._sweep_transaction(lease.scope.account_id, "recheck") as connection:
                if connection is None:
                    return StatusTurn(False)
                if await self._needs_rebuild_on(connection, lease.scope.account_id):
                    return StatusTurn(False)
                await self._account_on(connection, lease.scope.account_id)
                if not await self._held_on(connection, lease):
                    return StatusTurn(False)
                if await self._lease_satisfied_on(connection, lease):
                    if not await self._finish_on(connection, lease):
                        raise _ExpiredStatusLeaseError
                    return StatusTurn(True)
            for _ in range(3):
                try:
                    boundary = await self._boundary_input(lease.scope.account_id)
                except _StatusRebuildRequiredError:
                    return StatusTurn(False)
                if boundary is None:
                    boundary = await self._deadline_input(lease.scope.account_id)
                    if boundary is None:
                        async with self._sweep_transaction(
                            lease.scope.account_id, "empty"
                        ) as connection:
                            if connection is None:
                                return StatusTurn(False)
                            if not await self._owned_on(connection, lease):
                                return StatusTurn(False)
                            if not await self._finish_on(connection, lease):
                                raise _ExpiredStatusLeaseError
                            return StatusTurn(True)
                prepared = await _prepare_status_boundary_in_worker(boundary, self.escalation)
                committed = await self._commit_boundary(prepared, lease=lease)
                if committed is not None:
                    return committed
            raise ReportingNotificationError("status_projection_fence_lost")
        except _ExpiredStatusLeaseError:
            return StatusTurn(False)

    async def release_due(self, lease: StatusDueLease) -> bool:
        async with self._transaction(lease.scope.account_id) as connection:
            return await self._ack_on(connection, lease)

    async def checkpoints(self, *, account_id: str) -> tuple[StatusCheckpoint, ...]:
        async with self.ledger._pool.connection() as connection:
            rows = await (
                await connection.execute(
                    f"SELECT {_CHECKPOINT} FROM reporting_status_scope_checkpoints"  # nosec B608
                    f" WHERE account_id=%s ORDER BY {_KEY}",
                    (account_id,),  # nosec B608
                )
            ).fetchall()
        checkpoints = await to_thread(_checkpoints_from_rows, tuple(rows))
        return tuple(checkpoint for checkpoint in checkpoints if checkpoint is not None)


class _ExpiredStatusLeaseError(Exception):
    pass


class _StatusRebuildRequiredError(Exception):
    pass
