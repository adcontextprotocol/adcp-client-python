"""C-only queues and connection-bound PostgreSQL status transactions.

A/B workers cannot claim any of these rows. The generic outbox state machine
uses a closed table adapter; no SQL or table name comes from caller input.
"""

from __future__ import annotations

import json
import logging
from asyncio import sleep
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import asdict, replace
from datetime import timedelta
from importlib.resources import files
from secrets import randbelow, token_hex
from typing import TYPE_CHECKING, Any, Literal

from pydantic import TypeAdapter

from adcp._deferred_adapters import deferred_adapter
from adcp.reporting.ledger.delivery_models import ReportingDeliveryRecord
from adcp.reporting.ledger.models import ReportingDeliveryEscalation, ReportingIssueLifecycle
from adcp.reporting.ledger.notification_models import (
    ReportingDomainEvent,
    ReportingNotificationError,
    StatusChanged,
    decode_status_scope,
    event_storage,
)
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_status_scope,
    projection_scopes,
    with_replay_lifecycles,
)
from adcp.reporting.ledger.status_snapshot import snapshot_from_storage
from adcp.reporting.outbox.models import DeliveryBinding
from adcp.reporting.outbox.status import (
    StatusCheckpoint,
    StatusDueLease,
    StatusTurn,
    advance_checkpoint,
    escalation_identity,
    settled_replay,
)
from adcp_reporting_storage.ledger.pg import PG_AVAILABLE, PgReportingLedgerStore
from adcp_reporting_storage.ledger.status_snapshot import (
    persist_replay_lifecycles_on,
    settle_snapshot_on,
)
from adcp_reporting_storage.migration import schema_ahead_error
from adcp_reporting_storage.outbox.pg import PgReportingOutbox, database_now

_logger = logging.getLogger(__name__)
_ACCOUNT_LOCK_ATTEMPTS = 3
_ACCOUNT_LOCK_RETRY_MS = 25

_KEY_COLUMNS = (
    "account_id",
    "consumer_namespace",
    "delivery_config_id",
    "version",
    "scope_kind",
    "obligation_namespace",
)
_KEY = ", ".join(_KEY_COLUMNS)
_WHERE = (
    "account_id=%s AND consumer_namespace=%s AND delivery_config_id=%s AND version=%s"
    " AND scope_kind=%s AND obligation_namespace=%s"
)
_CHECKPOINT = (
    "scope, fingerprint, generation, snapshot, next_due_at, source_sequence, baseline, publishable,"
    " lease_token, lease_expires_at, selector_semantics_version, selector_writer_floor, initialized"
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
                "scope": asdict(scopes[i.issue_id]) if i.issue_id in scopes else None,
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
        "INSERT INTO reporting_status_notification_events"
        " (account_id, consumer_namespace, delivery_config_id, version, scope_kind,"
        " obligation_namespace, notification_id, notification_type, cause_kind, cause_id,"
        " cause_generation, fingerprint, fired_at, snapshot)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)",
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


def _checkpoint(row: Any) -> StatusCheckpoint | None:
    if row is None or not row[-1]:
        return None
    return StatusCheckpoint(decode_status_scope(row[0]), *row[1:-1])


_CHECKPOINT_BATCH_SIZE = 256


def _checkpoint_batches(
    checkpoints: tuple[StatusCheckpoint, ...],
) -> tuple[tuple[str, int], ...]:
    """Bound the number of checkpoint snapshots per UPDATE."""
    batches = []
    for start in range(0, len(checkpoints), _CHECKPOINT_BATCH_SIZE):
        rows = []
        for checkpoint in checkpoints[start : start + _CHECKPOINT_BATCH_SIZE]:
            rows.append(
                {
                    **dict(zip(_KEY_COLUMNS, checkpoint.scope.checkpoint_key, strict=True)),
                    "scope": asdict(checkpoint.scope),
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
            async with self.ledger._pool.connection() as connection:
                await validate_status_schema(connection, activity=worker.activity is not None)
        except ReportingNotificationError:
            return False
        return True

    async def managed_delivery_recorded(self, *, account_id: str) -> bool:
        async with self.ledger._pool.connection() as connection:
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

        async with self.ledger._pool.connection() as connection, connection.transaction():
            await self.ledger._create_schema_on(connection)
            await connection.execute(
                files("adcp_reporting_storage.ledger")
                .joinpath("reporting_status_notifications.sql")
                .read_text()
            )
            await connection.execute(
                files("adcp_reporting_storage.ledger")
                .joinpath("reporting_status_selector_version.sql")
                .read_text()
            )
            await validate_status_schema(connection)

    async def _lock_status_account(
        self, connection: Any, account_id: str, *, wait: bool, defer_lock_timeout: bool
    ) -> bool:
        if defer_lock_timeout:
            from psycopg.errors import LockNotAvailable

            try:
                async with connection.transaction():
                    return await self.ledger._lock_account(connection, account_id, wait=wait)
            except LockNotAvailable:
                return False
        return await self.ledger._lock_account(connection, account_id, wait=wait)

    @asynccontextmanager
    async def _transaction(
        self, account_id: str, *, wait: bool = True, defer_lock_timeout: bool = False
    ) -> AsyncIterator[Any]:
        async with self.ledger._pool.connection() as connection, connection.transaction():
            await connection.execute(
                "SELECT set_config('adcp.reporting.selector_semantics_version', '2', true)"
            )
            locked = await self._lock_status_account(
                connection, account_id, wait=wait, defer_lock_timeout=defer_lock_timeout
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
                await sleep(
                    (_ACCOUNT_LOCK_RETRY_MS + randbelow(_ACCOUNT_LOCK_RETRY_MS)) / 1000
                )
            transaction = (
                self._transaction(account_id, defer_lock_timeout=True)
                if queued
                else self._transaction(account_id, wait=False)
            )
            async with transaction as connection:
                if connection is not None:
                    yield connection
                    return

        context: dict[str, Any] = {
            "account_id": account_id,
            "phase": phase,
            "attempts": attempts,
        }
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
        # Insert placeholders before allocating random IDs. New and existing
        # typed scopes have exactly the same row-lock/notification boundary.
        for scope in projection_scopes(snapshot):
            try:
                await connection.execute(
                    f"INSERT INTO reporting_status_scope_checkpoints ({_KEY}, scope, fingerprint,"  # nosec B608
                    " snapshot, source_sequence, baseline, publishable, selector_writer_floor)"
                    " VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s,"
                    ' \'{"health":"waiting"}\',0,FALSE,FALSE,2)'
                    f" ON CONFLICT ({_KEY}) DO NOTHING",  # nosec B608
                    (*scope.checkpoint_key, json.dumps(asdict(scope)), "0" * 64),
                )
            except Exception as error:
                ahead = schema_ahead_error(error)
                if ahead is not None:
                    raise ahead from error
                raise
        await (
            await connection.execute(
                "SELECT 1 FROM reporting_status_scope_checkpoints WHERE account_id=%s"
                f" ORDER BY {_KEY}"  # nosec B608
                " FOR UPDATE",
                (snapshot.account_id,),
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
                json.dumps(asdict(checkpoint.scope)),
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
    ) -> int:
        await self._lock_scopes_on(connection, snapshot)
        snapshot = settled_replay(snapshot)
        checkpoints = []
        events = []
        rows = await (
            await connection.execute(
                f"SELECT {_CHECKPOINT} FROM reporting_status_scope_checkpoints"  # nosec B608
                f" WHERE account_id=%s ORDER BY {_KEY} FOR UPDATE",
                (snapshot.account_id,),
            )
        ).fetchall()
        for row in rows:
            scope = decode_status_scope(row[0])
            result = project_status_scope(
                StatusProjectionInput(
                    snapshot,
                    scope,
                    self.escalation,
                    reconciliation=reconciliation,
                    consumer_status_enabled=consumer_status_enabled,
                )
            )
            checkpoint, event = advance_checkpoint(
                _checkpoint(row),
                result,
                fired_at=await database_now(connection, self.ledger._clock),
                source_sequence=through,
                baseline=baseline,
            )
            checkpoints.append(checkpoint)
            if event is not None and enqueue:
                events.append(event)
        for batch, expected in _checkpoint_batches(tuple(checkpoints)):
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
                " AND c.scope_kind=b.scope_kind AND c.obligation_namespace=b.obligation_namespace",
                (batch,),
            )
            if updated.rowcount != expected:
                raise ReportingNotificationError("status_projection_fence_lost")
        for event in events:
            await self._enqueue_status_on(connection, event)
        return len(events)

    async def _enqueue_status_on(self, connection: Any, event: ReportingDomainEvent) -> None:
        await _enqueue_on(connection, event)

    async def baseline(self, *, account_id: str) -> bool:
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
        from adcp_reporting_storage.outbox.status_schema import validate_status_schema

        async with self._transaction(account_id) as connection:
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
                    " ORDER BY account_id, consumer_namespace, delivery_config_id, version,"
                    " scope_kind, obligation_namespace FOR UPDATE",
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
        async with self._transaction(row[0]) as connection:
            return await self._rebuild_on(connection, row[0])

    async def _project_on(self, connection: Any, account_id: str) -> StatusTurn:
        through = await self._account_on(connection, account_id)
        row = await (
            await connection.execute(
                "SELECT through, input FROM reporting_status_boundaries WHERE account_id=%s"
                " AND through > %s ORDER BY through LIMIT 1",
                (account_id, through),
            )
        ).fetchone()
        if row is None:
            return StatusTurn(False)
        snapshot = snapshot_from_storage(row[1])
        await self._lock_scopes_on(connection, snapshot)
        replay = await (
            await connection.execute(
                "SELECT replay_lifecycles FROM reporting_status_accounts WHERE account_id=%s",
                (account_id,),
            )
        ).fetchone()
        snapshot = _with_replay(snapshot, replay[0])
        await persist_replay_lifecycles_on(self.ledger, connection, snapshot)
        count = await self._apply_on(connection, snapshot, through=row[0])
        await connection.execute(
            "UPDATE reporting_status_accounts SET dirty_sequence=%s, replay_lifecycles=%s::jsonb"
            " WHERE account_id=%s",
            (row[0], _replay_storage(snapshot), account_id),
        )
        return StatusTurn(True, count)

    async def project_one(self, *, account_id: str) -> StatusTurn:
        async with self._status_transaction(account_id, "projection") as connection:
            if connection is None:
                return StatusTurn(False)
            rebuilt = await self._rebuild_on(connection, account_id)
            if rebuilt.did_work:
                return rebuilt
            return await self._project_on(connection, account_id)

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

    async def complete_due(self, lease: StatusDueLease) -> StatusTurn:
        try:
            async with self._sweep_transaction(lease.scope.account_id, "complete") as connection:
                if connection is None:
                    return StatusTurn(False)
                if await self._needs_rebuild_on(connection, lease.scope.account_id):
                    return StatusTurn(False)
                await self._account_on(connection, lease.scope.account_id)
                if not await self._held_on(connection, lease):
                    return StatusTurn(False)
                count = 0
                repaired = False
                while (turn := await self._project_on(connection, lease.scope.account_id)).did_work:
                    count += turn.events
                    repaired = True
                snapshot = await settle_snapshot_on(
                    self.ledger, connection, account_id=lease.scope.account_id
                )
                through = await self._account_on(connection, lease.scope.account_id)
                if repaired:
                    count += await self._apply_on(connection, snapshot, through=through)
                else:
                    for _ in range(1000):
                        row = await (
                            await connection.execute(
                                "SELECT min(next_due_at) FROM reporting_status_scope_checkpoints"
                                " WHERE account_id=%s AND next_due_at <= %s",
                                (lease.scope.account_id, snapshot.as_of),
                            )
                        ).fetchone()
                        if row is None or row[0] is None:
                            break
                        count += await self._apply_on(
                            connection, replace(snapshot, as_of=row[0]), through=through
                        )
                    else:
                        raise ReportingNotificationError("status_deadline_limit")
                if not await self._ack_on(connection, lease):
                    raise _ExpiredStatusLeaseError
                return StatusTurn(True, count)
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
        return tuple(c for row in rows if (c := _checkpoint(row)) is not None)


class _ExpiredStatusLeaseError(Exception):
    pass
