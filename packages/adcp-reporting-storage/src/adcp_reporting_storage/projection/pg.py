"""Connection-bound v2 capture over the reviewed feed and status participants."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, replace
from typing import Any

from adcp.reporting.feed.snapshot import StoredFeedSnapshot
from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
from adcp.reporting.ledger.models import ReportingDeliveryEscalation
from adcp.reporting.ledger.notification_models import (
    ReportingDomainEvent,
    ReportingNotificationError,
)
from adcp.reporting.ledger.status_projection import with_replay_lifecycles
from adcp.reporting.outbox.status import (
    StatusDueLease,
    StatusTurn,
    escalation_identity,
    revision_transition_from_snapshots,
    settled_replay,
)
from adcp.reporting.projection.capture import (
    ReportingProjectionInput,
    decode_projection_input,
    with_projection_core,
)
from adcp.reporting.projection.history import (
    checkpoint_document,
    checkpoint_key,
    decode_boundary,
    decode_checkpoint,
    project_boundary,
)
from adcp_reporting_storage.feed.pg import PgReportingFeedStore, _CapturedFeed, _PreparedFeed
from adcp_reporting_storage.ledger.status_snapshot import read_snapshot_on
from adcp_reporting_storage.outbox.pg import database_now
from adcp_reporting_storage.outbox.status_pg import _CHECKPOINT as _LEGACY_CHECKPOINT
from adcp_reporting_storage.outbox.status_pg import (
    PgStatusNotificationStore,
    _DeferredAccountLock,
    _enqueue_on,
    _prepare_status_boundary,
    _PreparedStatusBoundary,
    _readiness_read,
    _StatusBoundaryInput,
)
from adcp_reporting_storage.outbox.status_pg import _checkpoint as _legacy_checkpoint
from adcp_reporting_storage.projection.notifications import (
    PgReportingProjectionOutbox,
    _ProjectionQueueConnection,
)
from adcp_reporting_storage.projection.schema import validate_projection_schema


@dataclass(frozen=True)
class _ProjectionTurnInput:
    state: tuple[Any, ...]
    cursor: int
    value: ReportingProjectionInput
    status: _StatusBoundaryInput


@dataclass(frozen=True)
class _PreparedProjectionTurn:
    state: tuple[Any, ...]
    cursor: int
    value: ReportingProjectionInput
    status: _PreparedStatusBoundary


@dataclass(frozen=True)
class _ActivationReplayInput:
    state: tuple[Any, ...]
    through: int
    cursor: int
    floor: int
    kind: str
    raw: dict[str, Any]
    boundary: Any
    previous: dict[str, Any]
    baselines: dict[str, Any]


@dataclass(frozen=True)
class _PreparedActivationReplay:
    value: _ActivationReplayInput
    steps: tuple[Any, ...]


class _ProjectionFeedConnection:
    """Closed SDK table selection; no adopter-supplied SQL identifiers."""

    def __init__(self, connection: Any) -> None:
        self.connection = connection

    async def execute(self, query: str, params: Any = None) -> Any:
        return await self.connection.execute(
            query.replace("reporting_feed_snapshots", "reporting_projection_feed_snapshots"), params
        )


class PgReportingProjectionStore(PgReportingFeedStore):
    """Optional v2 store. Installation alone neither activates tiers nor sends readiness."""

    # Replaced (never mutated) by the status projection that reads this store;
    # present from construction so the production store protocol matches.
    projection_read_policy: dict[str, Any] = {}
    projection_read_escalation: ReportingDeliveryEscalation | None = None

    async def create_schema(self) -> None:
        await self._install_schema(
            tuple(
                f"ledger/{name}"
                for name in (
                    "reporting_materializer.sql",
                    "reporting_receipt_ingestion.sql",
                    "reporting_feed.sql",
                    "reporting_status_notifications.sql",
                    "reporting_status_selector_version.sql",
                    "reporting_projection.sql",
                    "reporting_status_checkpoint_offerings.sql",
                    "reporting_projection_notifications.sql",
                    "reporting_projection_feed.sql",
                )
            )
        )

    async def _feed_snapshot_on(
        self, connection: Any, snapshot_id: str, caller: ReportingDeliveryPrincipal
    ) -> StoredFeedSnapshot | None:
        legacy = await super()._feed_snapshot_on(connection, snapshot_id, caller)
        if legacy is not None:
            return legacy
        return await super()._feed_snapshot_on(
            _ProjectionFeedConnection(connection), snapshot_id, caller
        )

    async def _save_feed_snapshot_on(self, connection: Any, stored: _PreparedFeed) -> None:
        if stored.snapshot.representation_version == 2:
            connection = _ProjectionFeedConnection(connection)
        await super()._save_feed_snapshot_on(connection, stored)

    async def _capture_feed_on(
        self, connection: Any, caller: ReportingDeliveryPrincipal
    ) -> _CapturedFeed:
        captured = await super()._capture_feed_on(connection, caller)
        row = await (
            await connection.execute(
                "SELECT ownership_enabled,consumer_status_enabled"
                " FROM reporting_projection_accounts WHERE account_id=%s"
                " AND current_input IS NOT NULL",
                (caller.account_id,),
            )
        ).fetchone()
        if row is None:
            return captured
        await validate_projection_schema(connection, notifications=self._notifications_enabled)
        return replace(
            captured,
            representation_version=2,
            revision_ownership=row[0],
            activated_consumer_status_enabled=row[1],
        )

    async def read_projection_input(
        self, *, caller: ReportingDeliveryPrincipal
    ) -> ReportingProjectionInput:
        async with self._connection() as connection, connection.transaction():
            await self._lock_account(connection, caller.account_id)
            await validate_projection_schema(connection, notifications=self._notifications_enabled)
            row = await (
                await connection.execute(
                    "SELECT input,content_sha256=reporting_receipt_ingestion_sha256(input)"
                    " FROM reporting_projection_inputs WHERE account_id=%s"
                    " AND EXISTS (SELECT 1 FROM reporting_projection_accounts a"
                    " WHERE a.account_id=reporting_projection_inputs.account_id"
                    " AND a.current_input IS NOT NULL)"
                    " ORDER BY sequence DESC LIMIT 1",
                    (caller.account_id,),
                )
            ).fetchone()
            if row is None:
                raise ReportingNotificationError("status_projection_activation_required")
            if not row[1]:
                raise ReportingNotificationError("status_projection_history_corrupt")
            value = decode_projection_input(row[0])
            return value.at(await database_now(connection, self._clock))

    async def read_tier_status(
        self,
        request: dict[str, Any],
        *,
        caller: ReportingDeliveryPrincipal,
        consumer_status_enabled: bool = False,
    ) -> dict[str, Any]:
        from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
        from adcp.reporting.projection.wire import render_tier_status

        async with self._connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT policy FROM reporting_projection_accounts WHERE account_id=%s"
                    " AND current_input IS NOT NULL",
                    (caller.account_id,),
                )
            ).fetchone()
        if row is None:
            return await ReportingStatusHandler(
                self, consumer_status_enabled=consumer_status_enabled
            ).handle(request, caller=ReportingStatusCaller(caller.account_id, caller.consumer_id))
        value = await self.read_projection_input(caller=caller)
        return await asyncio.to_thread(
            render_tier_status, self, request, value, caller, row[0], consumer_status_enabled
        )


class PgReportingStatusProjection(PgStatusNotificationStore):
    """v2 input/cursor lifecycle reusing C's pure projector, checkpoint and event transaction."""

    _projection_version = 2
    ledger: PgReportingProjectionStore

    def __init__(
        self,
        ledger: PgReportingProjectionStore,
        *,
        consumer_status_enabled: bool = False,
        revision_ownership: bool = False,
        escalation: ReportingDeliveryEscalation | None = None,
    ) -> None:
        if not isinstance(ledger, PgReportingProjectionStore):
            raise ReportingNotificationError("status_projection_component_unready")
        if type(consumer_status_enabled) is not bool or type(revision_ownership) is not bool:
            raise ValueError("projection feature selections must be booleans")
        self.ledger, self.escalation = ledger, escalation
        self.consumer_status_enabled, self.revision_ownership = (
            consumer_status_enabled,
            revision_ownership,
        )
        self.outbox = PgReportingProjectionOutbox(pool=ledger._pool, clock=ledger._clock)
        ledger.projection_read_policy = self.policy
        ledger.projection_read_escalation = escalation

    async def _enqueue_status_on(self, connection: Any, event: ReportingDomainEvent) -> None:
        await _enqueue_on(_ProjectionQueueConnection(connection), event)

    @property
    def policy(self) -> dict[str, Any]:
        return {
            "version": 2,
            "escalation": escalation_identity(self.escalation),
            "consumer_status_enabled": self.consumer_status_enabled,
            "ownership_enabled": self.revision_ownership,
            "notifications_enabled": self.ledger._notifications_enabled,
        }

    async def create_schema(self) -> None:
        await self.ledger.create_schema()

    @asynccontextmanager
    async def _transaction(
        self, account_id: str | _DeferredAccountLock, *, defer_lock_timeout: bool = False
    ) -> AsyncIterator[Any]:
        async with self.ledger._connection() as connection, connection.transaction():
            await connection.execute(
                "SELECT set_config('adcp.reporting.projection_version','2',true)"
            )
            await connection.execute(
                "SELECT set_config('adcp.reporting.selector_semantics_version','2',true)"
            )
            await connection.execute(
                "SELECT set_config('adcp.reporting.projection_internal','on',true)"
            )
            if not await self._lock_status_account(
                connection, account_id, defer_lock_timeout=defer_lock_timeout
            ):
                yield None
                return
            if self.ledger._clock is not None:
                await connection.execute(
                    "SELECT set_config('adcp.reporting.projection_clock',%s,true)",
                    (self.ledger._clock().isoformat(),),
                )
            yield connection

    async def _state_on(self, connection: Any, account_id: str) -> tuple[Any, ...]:
        row = await (
            await connection.execute(
                "SELECT policy,cursor,max_sequence,checkpoint_floor,current_input,current_as_of"
                " FROM reporting_projection_accounts WHERE account_id=%s FOR UPDATE",
                (account_id,),
            )
        ).fetchone()
        if row is None:
            raise ReportingNotificationError("status_projection_activation_required")
        if row[0] != self.policy:
            raise ReportingNotificationError("status_projection_policy_conflict")
        return tuple(row)

    async def _read_state_on(self, connection: Any, account_id: str) -> tuple[Any, ...]:
        row = await (
            await connection.execute(
                "SELECT policy,cursor,max_sequence,checkpoint_floor,current_input,current_as_of"
                " FROM reporting_projection_accounts WHERE account_id=%s",
                (account_id,),
            )
        ).fetchone()
        if row is None:
            raise ReportingNotificationError("status_projection_activation_required")
        if row[0] != self.policy:
            raise ReportingNotificationError("status_projection_policy_conflict")
        return tuple(row)

    async def _account_on(self, connection: Any, account_id: str) -> int:
        await self._state_on(connection, account_id)
        return await super()._account_on(connection, account_id)

    async def baseline_ready(self, *, account_id: str) -> bool:
        # Committed activation state only; see PgStatusNotificationStore.baseline_ready.
        async with (
            _readiness_read(),
            self.ledger._connection() as connection,
            self.ledger._snapshot_read(connection),
        ):
            await validate_projection_schema(
                connection, notifications=self.ledger._notifications_enabled
            )
            row = await (
                await connection.execute(
                    "SELECT policy,current_input IS NOT NULL FROM reporting_projection_accounts"
                    " WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            if row is None:
                return False
            if row[0] != self.policy:
                raise ReportingNotificationError("status_projection_policy_conflict")
            return bool(row[1])

    async def activate(self, *, account_id: str) -> bool:
        """Fence, replay captured private history, then activate the frozen baseline.

        Each retained input advances in its own transaction. Cancellation or a
        process crash resumes at that exact cursor. The derived historical
        events stay in an immutable epoch-zero journal, never a delivery queue.
        Old C projectors/sweepers must first be stopped and drained.
        """
        started = await self._begin_activation(account_id=account_id)
        idle = False
        while True:
            async with self.ledger._connection() as connection:
                state = await self._read_state_on(connection, account_id)
            if state[4] is not None:
                return started
            if idle:
                raise ReportingNotificationError("status_baseline_deferred")
            idle = not (await self.project_one(account_id=account_id, activation=True)).did_work

    async def _begin_activation(self, *, account_id: str) -> bool:
        async with self._status_transaction(account_id, "baseline") as connection:
            if connection is None:
                raise ReportingNotificationError("status_baseline_deferred")
            await validate_projection_schema(
                connection, notifications=self.ledger._notifications_enabled
            )
            existing = await (
                await connection.execute(
                    "SELECT policy FROM reporting_projection_accounts WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            if existing is not None:
                await self._state_on(connection, account_id)
                return False
            now = await database_now(connection, self.ledger._clock)
            old = await (
                await connection.execute(
                    "SELECT dirty_sequence,baseline_complete,policy FROM reporting_status_accounts"
                    " WHERE account_id=%s FOR UPDATE",
                    (account_id,),
                )
            ).fetchone()
            dirty = await (
                await connection.execute(
                    "SELECT coalesce(max_sequence,0) FROM reporting_status_dirty_heads"
                    " WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            through = int(dirty[0]) if dirty else 0
            if old is not None and old[1]:
                if old[2] != escalation_identity(self.escalation):
                    raise ReportingNotificationError("status_policy_conflict")
                if int(old[0]) != through or await self._needs_rebuild_on(connection, account_id):
                    raise ReportingNotificationError("status_projection_legacy_drain_required")
            rows = await (
                await connection.execute(
                    "SELECT source_sequence,lease_expires_at,next_due_at FROM"
                    " reporting_status_scope_checkpoints"
                    " WHERE account_id=%s ORDER BY"
                    " consumer_namespace,delivery_config_id,version,scope_kind,"
                    " obligation_namespace,offering_id FOR UPDATE",
                    (account_id,),
                )
            ).fetchall()
            if any(
                (r[1] is not None and r[1] > now) or (r[2] is not None and r[2] <= now)
                for r in rows
            ):
                raise ReportingNotificationError("status_projection_legacy_drain_required")
            floor = max((int(r[0]) for r in rows), default=0)
            # The inherited SDK column list is fixed; the account is bound.
            old_checkpoints = [
                _legacy_checkpoint(r)
                for r in await (
                    await connection.execute(
                        f"SELECT {_LEGACY_CHECKPOINT} FROM reporting_status_scope_checkpoints"  # nosec B608
                        " WHERE account_id=%s",
                        (account_id,),
                    )
                ).fetchall()
            ]
            generation_floor = max((c.generation for c in old_checkpoints if c), default=0)
            legacy_head = await (
                await connection.execute(
                    "SELECT captured_sequence FROM reporting_materializer_accounts"
                    " WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            legacy_through = int(legacy_head[0]) if legacy_head else 0
            await connection.execute(
                "INSERT INTO"
                " reporting_status_accounts(account_id,policy,baseline_complete,dirty_sequence,"
                "baseline_highwater,baseline_at,selector_target_version,selector_transition)"
                " VALUES(%s,%s::jsonb,TRUE,%s,%s,%s,2,'complete')"
                " ON CONFLICT(account_id) DO NOTHING",
                (
                    account_id,
                    json.dumps(escalation_identity(self.escalation)),
                    through,
                    through,
                    now,
                ),
            )
            await connection.execute(
                "INSERT INTO"
                " reporting_projection_accounts(account_id,activated_at,notifications_enabled,"
                "consumer_status_enabled,ownership_enabled,policy,legacy_through,checkpoint_floor,"
                "legacy_capture_through,legacy_generation_floor)"
                " VALUES(%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s)",
                (
                    account_id,
                    now,
                    self.ledger._notifications_enabled,
                    self.consumer_status_enabled,
                    self.revision_ownership,
                    json.dumps(self.policy),
                    through,
                    floor + legacy_through,
                    legacy_through,
                    generation_floor,
                ),
            )
            for checkpoint in old_checkpoints:
                if checkpoint is None:
                    continue
                document = json.dumps(checkpoint_document(checkpoint))
                await connection.execute(
                    "INSERT INTO reporting_projection_legacy_baselines VALUES"
                    " (%s,%s,%s::jsonb,reporting_receipt_ingestion_sha256(%s::jsonb))",
                    (account_id, checkpoint_key(checkpoint), document, document),
                )
            await connection.execute(
                "UPDATE reporting_status_scope_checkpoints SET projection_writer_floor=2,"
                "lease_token=NULL,lease_expires_at=NULL WHERE account_id=%s",
                (account_id,),
            )
            await connection.execute("SELECT reporting_projection_capture(%s)", (account_id,))
            return True

    async def baseline(self, *, account_id: str) -> bool:
        return await self.activate(account_id=account_id)

    async def _status_input_on(
        self,
        connection: Any,
        state: tuple[Any, ...],
        value: ReportingProjectionInput,
        *,
        cursor: int,
        previous: ReportingProjectionInput | None,
        enqueue: bool,
    ) -> _StatusBoundaryInput:
        snapshot = settled_replay(value.core)
        persisted = await read_snapshot_on(
            connection,
            account_id=snapshot.account_id,
            as_of=snapshot.as_of,
        )
        scopes, checkpoints = await self._checkpoint_input_on(connection, snapshot)
        transition = (
            revision_transition_from_snapshots(
                previous.core,
                snapshot,
                other_changes=previous.reconciliation != value.reconciliation,
            )
            if previous is not None
            else None
        )
        return _StatusBoundaryInput(
            int(state[1]),
            int(state[3]) + cursor,
            snapshot,
            persisted,
            scopes,
            checkpoints,
            await database_now(connection, self.ledger._clock),
            transition,
            reconciliation=value.reconciliation,
            consumer_status_enabled=self.consumer_status_enabled,
            enqueue=enqueue,
        )

    async def _turn_input(
        self, account_id: str
    ) -> _ProjectionTurnInput | _ActivationReplayInput | None:
        async with (
            self.ledger._connection() as connection,
            self.ledger._snapshot_read(connection),
        ):
            state = await self._read_state_on(connection, account_id)
            cursor, floor = int(state[1]), int(state[3])
            if state[4] is None:
                metadata = await (
                    await connection.execute(
                        "SELECT legacy_capture_through,legacy_capture_cursor,checkpoint_floor"
                        " FROM reporting_projection_accounts WHERE account_id=%s",
                        (account_id,),
                    )
                ).fetchone()
                through, legacy_cursor, floor = map(int, metadata)
                if legacy_cursor < through:
                    row = await (
                        await connection.execute(
                            "SELECT kind,input,"
                            " content_sha256=reporting_receipt_ingestion_sha256(input),"
                            " count(*) OVER (PARTITION BY account_sequence)"
                            " FROM (SELECT 'materializer' AS kind,account_sequence,input,"
                            " content_sha256 FROM reporting_materializer_status_boundaries"
                            " WHERE account_id=%s AND account_sequence>%s"
                            " AND account_sequence<=%s UNION ALL SELECT 'receipt',"
                            " account_sequence,input,content_sha256"
                            " FROM reporting_receipt_ingestion_boundaries WHERE account_id=%s"
                            " AND account_sequence>%s AND account_sequence<=%s) b"
                            " ORDER BY account_sequence LIMIT 1",
                            (
                                account_id,
                                legacy_cursor,
                                through,
                                account_id,
                                legacy_cursor,
                                through,
                            ),
                        )
                    ).fetchone()
                    if row is None or not row[2] or row[3] != 1:
                        raise ReportingNotificationError("status_projection_history_corrupt")
                    boundary = decode_boundary(row[0], row[1])
                    if (
                        boundary.account_sequence != legacy_cursor + 1
                        or boundary.caller.account_id != account_id
                    ):
                        raise ReportingNotificationError("status_projection_history_corrupt")
                    previous_rows = await (
                        await connection.execute(
                            "SELECT scope_key,checkpoint"
                            " FROM reporting_projection_legacy_checkpoints"
                            " WHERE account_id=%s AND consumer_id=%s ORDER BY scope_key",
                            (account_id, boundary.caller.consumer_id),
                        )
                    ).fetchall()
                    baseline_rows = await (
                        await connection.execute(
                            "SELECT scope_key,checkpoint"
                            " FROM reporting_projection_legacy_baselines"
                            " WHERE account_id=%s ORDER BY scope_key",
                            (account_id,),
                        )
                    ).fetchall()
                    return _ActivationReplayInput(
                        state,
                        through,
                        legacy_cursor,
                        floor,
                        row[0],
                        row[1],
                        boundary,
                        {r[0]: decode_checkpoint(r[1]) for r in previous_rows},
                        {r[0]: decode_checkpoint(r[1]) for r in baseline_rows},
                    )
                row = await (
                    await connection.execute(
                        "SELECT input,content_sha256=reporting_receipt_ingestion_sha256(input)"
                        " FROM reporting_projection_inputs"
                        " WHERE account_id=%s AND sequence=1",
                        (account_id,),
                    )
                ).fetchone()
                if row is None or not row[1]:
                    raise ReportingNotificationError("status_projection_history_corrupt")
                value = decode_projection_input(row[0])
                status = await self._status_input_on(
                    connection,
                    state,
                    value,
                    cursor=1,
                    previous=None,
                    enqueue=False,
                )
                return _ProjectionTurnInput(state, 1, value, status)

            row = await (
                await connection.execute(
                    "SELECT sequence,input,content_sha256=reporting_receipt_ingestion_sha256(input)"
                    " FROM reporting_projection_inputs WHERE account_id=%s AND sequence>%s"
                    " ORDER BY sequence LIMIT 1",
                    (account_id, cursor),
                )
            ).fetchone()
            next_value = None
            if row is not None:
                if row[0] != cursor + 1 or not row[2]:
                    raise ReportingNotificationError("status_projection_history_corrupt")
                next_value = decode_projection_input(row[1])
            now = await database_now(connection, self.ledger._clock)
            deadline = await (
                await connection.execute(
                    "SELECT min(next_due_at) FROM reporting_status_scope_checkpoints"
                    " WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            due = deadline[0] if deadline else None
            if (
                due is not None
                and due <= now
                and (next_value is None or due < next_value.core.as_of)
            ):
                value = decode_projection_input(state[4]).at(due)
                if due < state[5]:
                    raise ReportingNotificationError("status_projection_clock_regressed")
            elif next_value is not None:
                value, cursor = next_value, int(row[0])
                if value.core.as_of < state[5]:
                    raise ReportingNotificationError("status_projection_clock_regressed")
            else:
                return None
            prior = decode_projection_input(state[4])
            value = with_projection_core(
                value, settled_replay(with_replay_lifecycles(value.core, prior.core))
            )
            status = await self._status_input_on(
                connection,
                state,
                value,
                cursor=cursor,
                previous=prior,
                enqueue=self.ledger._notifications_enabled,
            )
            return _ProjectionTurnInput(state, cursor, value, status)

    def _prepare_replay(self, value: _ActivationReplayInput) -> _PreparedActivationReplay:
        steps = project_boundary(
            value.boundary,
            value.previous,
            baselines=value.baselines,
            source_sequence=value.floor - value.through + value.boundary.account_sequence,
            escalation=self.escalation,
            consumer_status_enabled=self.consumer_status_enabled,
        )
        return _PreparedActivationReplay(value, tuple(steps))

    def _projection_commit_transaction(
        self, account_id: str, lease: StatusDueLease | None, *, activation: bool
    ) -> AbstractAsyncContextManager[Any]:
        if activation and lease is None:
            return self._status_transaction(account_id, "baseline")
        return self._commit_transaction(account_id, lease)

    async def _commit_replay(
        self,
        prepared: _PreparedActivationReplay,
        *,
        lease: StatusDueLease | None = None,
        activation: bool = False,
    ) -> StatusTurn | None:
        value = prepared.value
        account_id = value.boundary.caller.account_id
        async with self._projection_commit_transaction(
            account_id, lease, activation=activation
        ) as connection:
            if connection is None:
                return StatusTurn(False)
            if await self._state_on(connection, account_id) != value.state:
                return None
            if lease is not None and not await self._held_on(connection, lease):
                return StatusTurn(False)
            metadata = await (
                await connection.execute(
                    "SELECT legacy_capture_through,legacy_capture_cursor,checkpoint_floor"
                    " FROM reporting_projection_accounts WHERE account_id=%s",
                    (account_id,),
                )
            ).fetchone()
            if tuple(map(int, metadata)) != (value.through, value.cursor, value.floor):
                return None
            raw = json.dumps(value.raw)
            await connection.execute(
                "INSERT INTO reporting_projection_legacy_inputs VALUES"
                " (%s,%s,%s,%s,%s::jsonb,reporting_receipt_ingestion_sha256(%s::jsonb))",
                (
                    account_id,
                    value.boundary.account_sequence,
                    value.boundary.caller.consumer_id,
                    value.kind,
                    raw,
                    raw,
                ),
            )
            await self._lock_prepared_scopes_on(
                connection,
                account_id,
                tuple(step.checkpoint.scope for step in prepared.steps),
            )
            for step in prepared.steps:
                key = checkpoint_key(step.checkpoint)
                document = json.dumps(step.document())
                await connection.execute(
                    "INSERT INTO reporting_projection_legacy_steps VALUES"
                    " (%s,%s,%s,%s::jsonb,reporting_receipt_ingestion_sha256(%s::jsonb))",
                    (
                        account_id,
                        value.boundary.account_sequence,
                        key,
                        document,
                        document,
                    ),
                )
                checkpoint = json.dumps(checkpoint_document(step.checkpoint))
                await connection.execute(
                    "INSERT INTO reporting_projection_legacy_checkpoints VALUES"
                    " (%s,%s,%s,%s::jsonb,reporting_receipt_ingestion_sha256(%s::jsonb))"
                    " ON CONFLICT(account_id,scope_key) DO UPDATE SET"
                    " checkpoint=EXCLUDED.checkpoint,content_sha256=EXCLUDED.content_sha256",
                    (
                        account_id,
                        value.boundary.caller.consumer_id,
                        key,
                        checkpoint,
                        checkpoint,
                    ),
                )
                await self._write_on(connection, step.checkpoint)
            await connection.execute(
                "UPDATE reporting_projection_accounts SET legacy_capture_cursor=%s"
                " WHERE account_id=%s",
                (value.boundary.account_sequence, account_id),
            )
            if lease is not None and not await self._ack_on(connection, lease):
                raise ReportingNotificationError("status_lease_lost")
            return StatusTurn(True)

    async def _commit_projection(
        self,
        prepared: _PreparedProjectionTurn,
        *,
        lease: StatusDueLease | None = None,
        activation: bool = False,
    ) -> StatusTurn | None:
        account_id = prepared.value.core.account_id
        async with self._projection_commit_transaction(
            account_id, lease, activation=activation
        ) as connection:
            if connection is None:
                return StatusTurn(False)
            if await self._state_on(connection, account_id) != prepared.state:
                return None
            if lease is not None and not await self._held_on(connection, lease):
                return StatusTurn(False)
            count = await self._commit_prepared_status_on(connection, prepared.status)
            if count is None:
                return None
            await connection.execute(
                "UPDATE reporting_projection_accounts SET"
                " cursor=%s,current_input=%s::jsonb,current_as_of=%s WHERE account_id=%s",
                (
                    prepared.cursor,
                    prepared.value.document.decode(),
                    prepared.value.core.as_of,
                    account_id,
                ),
            )
            if lease is not None and not await self._ack_on(connection, lease):
                raise ReportingNotificationError("status_lease_lost")
            return StatusTurn(True, count)

    async def project_one(self, *, account_id: str, activation: bool = False) -> StatusTurn:
        for _ in range(3):
            value = await self._turn_input(account_id)
            if value is None:
                return StatusTurn(False)
            if isinstance(value, _ActivationReplayInput):
                prepared_replay = await asyncio.to_thread(self._prepare_replay, value)
                replayed = await self._commit_replay(prepared_replay, activation=activation)
                if replayed is not None:
                    return replayed
                continue
            prepared = _PreparedProjectionTurn(
                value.state,
                value.cursor,
                value.value,
                await asyncio.to_thread(_prepare_status_boundary, value.status, self.escalation),
            )
            committed = await self._commit_projection(prepared, activation=activation)
            if committed is not None:
                return committed
        raise ReportingNotificationError("status_projection_fence_lost")

    async def rebuild_one(self) -> StatusTurn:
        async with self.ledger._connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT account_id FROM reporting_projection_accounts WHERE cursor<max_sequence"
                    " AND policy=%s::jsonb ORDER BY account_id LIMIT 1",
                    (json.dumps(self.policy),),
                )
            ).fetchone()
        return await self.project_one(account_id=row[0]) if row else StatusTurn(False)

    async def complete_due(self, lease: StatusDueLease) -> StatusTurn:
        async with self._sweep_transaction(lease.scope.account_id, "recheck") as connection:
            if connection is None:
                return StatusTurn(False)
            await self._state_on(connection, lease.scope.account_id)
            if not await self._held_on(connection, lease):
                return StatusTurn(False)
        for _ in range(3):
            value = await self._turn_input(lease.scope.account_id)
            if value is None:
                async with self._sweep_transaction(lease.scope.account_id, "empty") as connection:
                    if connection is None:
                        return StatusTurn(False)
                    await self._state_on(connection, lease.scope.account_id)
                    if not await self._ack_on(connection, lease):
                        raise ReportingNotificationError("status_lease_lost")
                    return StatusTurn(False)
            if isinstance(value, _ActivationReplayInput):
                prepared_replay = await asyncio.to_thread(self._prepare_replay, value)
                replayed = await self._commit_replay(prepared_replay, lease=lease)
                if replayed is not None:
                    return replayed
                continue
            prepared = _PreparedProjectionTurn(
                value.state,
                value.cursor,
                value.value,
                await asyncio.to_thread(_prepare_status_boundary, value.status, self.escalation),
            )
            committed = await self._commit_projection(prepared, lease=lease)
            if committed is not None:
                return committed
        raise ReportingNotificationError("status_projection_fence_lost")

    async def sweep_one(self) -> StatusTurn:
        async with self.ledger._connection() as connection:
            at = await database_now(connection, self.ledger._clock)
            row = await (
                await connection.execute(
                    "SELECT c.account_id FROM reporting_status_scope_checkpoints c"
                    " JOIN reporting_projection_accounts a ON a.account_id=c.account_id"
                    " WHERE c.next_due_at<=%s AND a.policy=%s::jsonb"
                    " AND (c.lease_expires_at IS NULL OR c.lease_expires_at<=%s)"
                    " ORDER BY c.next_due_at,c.account_id LIMIT 1",
                    (at, json.dumps(self.policy), at),
                )
            ).fetchone()
        if row is None:
            return StatusTurn(False)
        lease = await self.claim_due(account_id=row[0])
        return await self.complete_due(lease) if lease is not None else StatusTurn(False)
