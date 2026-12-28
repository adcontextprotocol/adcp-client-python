"""Connection ownership, atomic fanout and source/lifecycle failure boundaries."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from adcp_reporting_storage import PgReportingLedgerStore, PgStatusNotificationStore
from adcp_reporting_storage.projection.pg import (
    PgReportingProjectionStore,
    PgReportingStatusProjection,
)

from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller
from adcp.reporting.ledger import derive_period
from adcp.reporting.ledger.notification_models import ReportingNotificationError
from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
from adcp.reporting.ledger.status_projection import (
    StatusProjectionInput,
    mismatch_key,
    project_status_scope,
)
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.outbox import ReportingStatusScope, ReportingStatusSweeper

from . import test_reporting_status_projection_contract as _contract
from ._generation_support import (
    START,
    configuration,
    isolated_reporting_pool,
    obligation_for,
    revision_for,
)
from ._reliable_support import (
    ManualClock,
    NotificationHarness,
    SimulatedCrash,
    run_projection_in_test_interpreter,
)
from .test_reporting_notification_outbox import statement

status_harness = _contract.status_harness


def _status_storage(
    pool: Any, *, versioned: bool, clock: Any = None, consumer_status_enabled: bool = False
) -> tuple[Any, Any]:
    ledger = (
        PgReportingProjectionStore(pool=pool, notifications=True, clock=clock)
        if versioned
        else PgReportingLedgerStore(pool=pool, notifications=True, clock=clock)
    )
    status = (
        PgReportingStatusProjection(ledger, consumer_status_enabled=consumer_status_enabled)
        if versioned
        else PgStatusNotificationStore(ledger)
    )
    return ledger, status


async def wait_for_account_lock_waiter(pool: Any, task: asyncio.Task[Any]) -> None:
    for _ in range(200):
        async with pool.connection() as observer:
            row = await (
                await observer.execute(
                    "SELECT count(*) FROM pg_stat_activity"
                    " WHERE wait_event_type='Lock' AND wait_event='advisory'"
                    " AND state='active' AND pid<>pg_backend_pid()"
                    " AND query LIKE 'SELECT pg_advisory_xact_lock%'"
                )
            ).fetchone()
        if row[0]:
            return
        if task.done():
            await task
            raise AssertionError("account lock operation completed before waiting")
        await asyncio.sleep(0.01)
    raise AssertionError("account lock waiter not observed")


@pytest.mark.parametrize("versioned", [False, True], ids=["status", "projection"])
@pytest.mark.parametrize("phase", ["baseline", "projection"])
async def test_busy_status_work_preserves_pending_state(versioned, phase, caplog):
    async with isolated_reporting_pool(autocommit=True) as pool:
        ledger, status = _status_storage(pool, versioned=versioned, consumer_status_enabled=True)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        obligation = await ledger.commit_obligation(obligation_for(config))
        revision, rows = revision_for(obligation)
        await ledger.commit_revision(revision, rows)
        if phase == "projection":
            assert await status.baseline(account_id="acct_a")
            await ledger.record_consumer_status(
                replace(statement(obligation), consumer_status="unreadable")
            )
        before = (
            await status.checkpoints(account_id="acct_a"),
            await status.outbox.list_events(account_id="acct_a"),
        )

        caplog.set_level("INFO", logger="adcp_reporting_storage.outbox.status_pg")
        async with pool.connection() as holder, holder.transaction():
            await holder.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", ("adcp.reporting:acct_a",)
            )
            if phase == "baseline":
                with pytest.raises(ReportingNotificationError, match="status_baseline_deferred"):
                    await asyncio.wait_for(status.baseline(account_id="acct_a"), 20)
            else:
                turn = await asyncio.wait_for(status.project_one(account_id="acct_a"), 2)
                assert not turn.did_work
            assert (
                await status.checkpoints(account_id="acct_a"),
                await status.outbox.list_events(account_id="acct_a"),
            ) == before

        deferred = [
            record for record in caplog.records if record.message == "reporting_status_deferred"
        ]
        assert len(deferred) == 1
        assert deferred[0].phase == phase
        assert deferred[0].attempts == 3
        if phase == "baseline":
            assert await status.baseline(account_id="acct_a")
            assert await status.checkpoints(account_id="acct_a")
            assert not await status.baseline(account_id="acct_a")
        else:
            assert (await status.project_one(account_id="acct_a")).did_work
            events = await status.outbox.list_events(account_id="acct_a")
            assert len(events) == 2
            assert not (await status.project_one(account_id="acct_a")).did_work
            assert await status.outbox.list_events(account_id="acct_a") == events


@pytest.mark.parametrize("versioned", [False, True])
@pytest.mark.parametrize("phase", ["claim", "recheck", "empty", "commit"])
async def test_busy_sweep_defers_without_advancing_or_acknowledging(
    phase: str, versioned: bool, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = ManualClock()
    async with isolated_reporting_pool(autocommit=True) as pool:
        ledger, status = _status_storage(pool, versioned=versioned, clock=clock)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        obligation = await ledger.commit_obligation(obligation_for(config))
        clock.now = obligation.period.expected_at - timedelta(seconds=1)
        await status.baseline(account_id="acct_a")
        clock.advance(timedelta(seconds=8))
        lease = None
        if phase != "claim":
            lease = await status.claim_due(account_id="acct_a")
            assert lease is not None

        async def state():
            async with pool.connection() as reader:
                cursor = await (
                    await reader.execute(
                        "SELECT cursor FROM reporting_projection_accounts WHERE account_id='acct_a'"
                        if versioned
                        else "SELECT dirty_sequence FROM reporting_status_accounts"
                        " WHERE account_id='acct_a'"
                    )
                ).fetchone()
            return (
                cursor,
                await status.checkpoints(account_id="acct_a"),
                await status.outbox.list_events(account_id="acct_a"),
            )

        before = None
        caplog.set_level("INFO", logger="adcp_reporting_storage.outbox.status_pg")
        async with pool.connection() as holder, holder.transaction():

            async def hold_account():
                nonlocal before
                await holder.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))", ("adcp.reporting:acct_a",)
                )
                before = await state()

            if phase in ("claim", "recheck"):
                await hold_account()
            else:
                # Let the lease recheck commit. Only contend when the worker
                # comes back for the prepared commit or the empty acknowledgement.
                method = "_turn_input" if versioned else "_deadline_input"
                read_input = getattr(status, method)

                async def contend_after_read(account_id):
                    if phase == "empty":
                        # A sibling processes both scopes while this lease is live.
                        peer = type(status)(ledger)
                        sibling = await peer.claim_due(account_id=account_id)
                        assert sibling is not None
                        assert (await peer.complete_due(sibling)).events == 2
                    value = await read_input(account_id)
                    assert (value is None) == (phase == "empty")
                    await hold_account()
                    return value

                monkeypatch.setattr(status, method, contend_after_read)
            if lease is None:
                assert await status.claim_due(account_id="acct_a") is None
            else:
                assert not (await status.complete_due(lease)).did_work
            assert before is not None
            assert await state() == before
        monkeypatch.undo()

        deferred = [r for r in caplog.records if r.message == "reporting_sweep_deferred"]
        assert len(deferred) == 1
        assert deferred[0].deferrals == 1
        assert deferred[0].attempts == 3
        assert deferred[0].phase == phase
        assert deferred[0].oldest_due_age_seconds == (None if phase == "empty" else 7)
        if phase == "commit":
            assert lease is not None
            clock.now = lease.expires_at
            replacement = await status.claim_due(account_id="acct_a")
            assert replacement is not None and replacement.scope == lease.scope
            assert replacement.token != lease.token
            claimed = await state()
            assert not (await status.complete_due(lease)).did_work
            assert not await status.release_due(replace(replacement, expires_at=lease.expires_at))
            assert await state() == claimed
            lease = replacement
        if lease is None:
            lease = await status.claim_due(account_id="acct_a")
            assert lease is not None
        turn = await status.complete_due(lease)
        assert turn.did_work is not (versioned and phase == "empty")
        assert not (await status.complete_due(lease)).did_work
        assert await status.claim_due(account_id="acct_a") is None
        events = await status.outbox.list_events(account_id="acct_a")
        # Exactly one event for each of the obligation and aggregate scopes.
        assert len(events) == 2
        assert len({e.cause.scope.checkpoint_key for e in events}) == 2
        assert all(c.lease_token is None for c in await status.checkpoints(account_id="acct_a"))
        assert await status.oldest_due_age_seconds(account_id="acct_a") is None


async def test_sweep_retries_after_returning_the_connection(monkeypatch, caplog):
    from adcp_reporting_storage.outbox import status_pg

    clock = ManualClock()
    async with isolated_reporting_pool() as pool:
        ledger = PgReportingLedgerStore(pool=pool, notifications=True, clock=clock)
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        obligation = await ledger.commit_obligation(obligation_for(config))
        clock.now = obligation.period.expected_at - timedelta(seconds=1)
        await status.baseline(account_id="acct_a")
        clock.advance(timedelta(seconds=1))
        async with pool.connection() as holder:
            await holder.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", ("adcp.reporting:acct_a",)
            )
            delays = []

            async def release_during_backoff(delay):
                stats = pool.get_stats()
                assert stats["pool_available"] == stats["pool_size"] - 1
                delays.append(delay)
                await holder.commit()

            caplog.set_level("INFO", logger=status_pg.__name__)
            monkeypatch.setattr(status_pg, "sleep", release_during_backoff)
            turn = await ReportingStatusSweeper(status).run_once(account_id="acct_a")
            assert turn.did_work and turn.events == 2
            assert len(delays) == 1 and 0.025 <= delays[0] < 0.050
            assert all(r.message != "reporting_sweep_deferred" for r in caplog.records)


class _LiveAfterBaselineClock:
    def __init__(self, frozen: datetime) -> None:
        self.frozen = frozen
        self.live = False

    def __call__(self) -> datetime:
        return datetime.now(timezone.utc) if self.live else self.frozen


@asynccontextmanager
async def _status_backlog(
    count: int = 6,
    *,
    baseline: bool = True,
) -> AsyncIterator[
    tuple[
        PgReportingLedgerStore,
        PgStatusNotificationStore,
        _LiveAfterBaselineClock,
        list[Any],
        list[Any],
    ]
]:
    async with isolated_reporting_pool(autocommit=True) as pool:
        configs = []
        obligations = []
        for ordinal in range(count):
            schedule = replace(
                configuration().schedule,
                period_anchor=START + timedelta(minutes=ordinal),
            )
            config = replace(
                configuration(),
                delivery_config_id=f"daily-{ordinal}",
                schedule=schedule,
                media_buy_ids=(f"mb-{ordinal}",),
            )
            period = derive_period(schedule, account_timezone=config.account_timezone, ordinal=0)
            obligation = replace(
                obligation_for(config),
                reporting_obligation_id=f"rpo-{ordinal}",
                period=period,
                scope_resolved_at=period.end,
                automated_recovery_deadline_at=(
                    period.expected_at + config.automated_recovery_window
                ),
                created_at=period.end,
            )
            configs.append(config)
            obligations.append(obligation)
        clock = _LiveAfterBaselineClock(
            min(obligation.period.expected_at for obligation in obligations)
            - timedelta(microseconds=1)
        )
        ledger = PgReportingLedgerStore(pool=pool, clock=clock, notifications=True)
        await ledger.create_schema()
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        for config, obligation in zip(configs, obligations, strict=True):
            await ledger.put_configuration(config)
            await ledger.commit_obligation(obligation)
        if baseline:
            await status.baseline(account_id="acct_a")
        yield ledger, status, clock, configs, obligations


async def _slow_checkpoint_updates(ledger: PgReportingLedgerStore) -> None:
    async with ledger._pool.connection() as connection:
        await connection.execute(
            "CREATE FUNCTION slow_checkpoint() RETURNS trigger LANGUAGE plpgsql AS $$"
            " BEGIN PERFORM pg_sleep(0.1); RETURN NULL; END $$"
        )
        await connection.execute(
            "CREATE TRIGGER slow_checkpoint BEFORE UPDATE ON reporting_status_scope_checkpoints"
            " FOR EACH STATEMENT EXECUTE FUNCTION slow_checkpoint()"
        )


async def test_due_backlog_commits_one_ordered_deadline_per_run() -> None:
    async with _status_backlog() as (_, status, clock, _, obligations):
        clock.live = True
        due_at = []
        events = []
        for _ in range(32):
            lease = await status.claim_due(account_id="acct_a", lease_seconds=2)
            if lease is None:
                break
            due_at.append(lease.due_at)
            turn = await status.complete_due(lease)
            assert turn.did_work
            events.append(turn.events)
        else:
            pytest.fail("status deadline backlog failed to become idle")

        assert len(due_at) == len(obligations) * 2
        assert due_at == sorted(due_at)
        assert events == [2] * len(due_at)
        by_obligation: dict[str, list[str]] = {}
        for event in await status.outbox.list_events(account_id="acct_a"):
            obligation_id = event.cause.scope.reporting_obligation_id
            if obligation_id is not None:
                by_obligation.setdefault(obligation_id, []).append(event.cause.health)
        assert by_obligation == {
            obligation.reporting_obligation_id: ["delayed", "action_required"]
            for obligation in obligations
        }


async def test_due_turn_acknowledges_a_lease_satisfied_by_another_scope() -> None:
    async with _status_backlog(count=1) as (_, status, clock, _, _):
        clock.live = True
        first = await status.claim_due(account_id="acct_a", lease_seconds=30)
        second = await status.claim_due(account_id="acct_a", lease_seconds=30)
        assert first is not None and second is not None and first.scope != second.scope
        assert (await status.complete_due(first)).did_work
        completed = await status.complete_due(second)
        assert completed.did_work and completed.events == 0
        checkpoints = await status.checkpoints(account_id="acct_a")
        assert all(checkpoint.lease_token is None for checkpoint in checkpoints)


async def test_dirty_backlog_commits_progress_and_releases_the_account_lock(
    monkeypatch,
) -> None:
    async with _status_backlog(count=1) as (ledger, status, clock, configs, obligations):
        obligation = obligations[0]
        revision, rows = revision_for(obligation)
        await ledger.commit_revision(revision, rows)
        expected_health = ["complete"]
        for readable in (False, True) * 6:
            await ledger.set_revision_readable(
                account_id="acct_a",
                reporting_revision_id=revision.reporting_revision_id,
                readable=readable,
            )
            expected_health.append("complete" if readable else "action_required")

        clock.live = True
        lease = await status.claim_due(account_id="acct_a", lease_seconds=0.5)
        assert lease is not None
        entered = asyncio.Event()
        original = status._commit_boundary_on

        async def measured_commit(connection, boundary):
            turn = await original(connection, boundary)
            if turn is not None and turn.did_work:
                entered.set()
                await connection.execute("SELECT pg_sleep(0.05)")
            return turn

        monkeypatch.setattr(status, "_commit_boundary_on", measured_commit)
        completion = asyncio.create_task(status.complete_due(lease))
        await asyncio.wait_for(entered.wait(), 2)
        concurrent = replace(configs[0], delivery_config_id="concurrent")
        producer = asyncio.create_task(ledger.put_configuration(concurrent))
        turn, _ = await asyncio.wait_for(
            asyncio.gather(completion, producer),
            timeout=0.4,
        )
        assert turn.did_work

        async with ledger._pool.connection() as connection:
            cursor = await (
                await connection.execute(
                    "SELECT dirty_sequence FROM reporting_status_accounts WHERE account_id=%s",
                    ("acct_a",),
                )
            ).fetchone()
            head = await (
                await connection.execute(
                    "SELECT max(through) FROM reporting_status_boundaries WHERE account_id=%s",
                    ("acct_a",),
                )
            ).fetchone()
        assert 0 < cursor[0] < head[0]

        resumed = PgStatusNotificationStore(ledger)
        runs = 0
        while (await resumed.project_one(account_id="acct_a")).did_work:
            runs += 1
            assert runs < 32
        assert runs > 1
        obligation_health = [
            event.cause.health
            for event in await resumed.outbox.list_events(account_id="acct_a")
            if event.cause.scope.reporting_obligation_id == obligation.reporting_obligation_id
        ]
        assert obligation_health == expected_health


async def test_consumer_status_write_commits_while_status_projection_is_running(
    monkeypatch,
) -> None:
    from adcp_reporting_storage.outbox import status_pg

    async with _status_backlog(count=1) as (ledger, status, clock, _, obligations):
        obligation = obligations[0]
        revision, rows = revision_for(obligation)
        await ledger.commit_revision(revision, rows)
        clock.live = True
        original = status_pg.run_status_projection
        projecting = asyncio.Event()
        resumed = False

        async def slow_projection(*args, **kwargs):
            nonlocal resumed
            if not resumed:
                resumed = True
                projecting.set()
                await asyncio.sleep(0.5)
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_pg, "run_status_projection", slow_projection)
        projection = asyncio.create_task(status.project_one(account_id="acct_a"))
        await projecting.wait()
        write = asyncio.create_task(
            ledger.record_consumer_status(
                replace(
                    statement(obligation),
                    reporting_revision_id=revision.reporting_revision_id,
                    observed_revision_content_sha256=revision.revision_content_sha256,
                )
            )
        )
        await asyncio.wait_for(write, 0.4)
        assert not projection.done()
        assert (await asyncio.wait_for(projection, 30)).did_work
        assert (await status.project_one(account_id="acct_a")).did_work
        async with ledger._pool.connection() as connection:
            cursor = await (
                await connection.execute(
                    "SELECT dirty_sequence FROM reporting_status_accounts WHERE account_id=%s",
                    ("acct_a",),
                )
            ).fetchone()
            head = await (
                await connection.execute(
                    "SELECT max_sequence FROM reporting_status_dirty_heads WHERE account_id=%s",
                    ("acct_a",),
                )
            ).fetchone()
        assert cursor == head
        assert not (await status.project_one(account_id="acct_a")).did_work


async def test_revision_commit_defers_lifecycle_settlement(monkeypatch) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with _status_backlog(count=1) as (ledger, status, clock, _, obligations):
        clock.live = True
        calls = 0
        original = status_snapshot.settle_snapshot_on

        async def counted_settlement(*args, **kwargs):
            nonlocal calls
            calls += 1
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_snapshot, "settle_snapshot_on", counted_settlement)
        revision, rows = revision_for(obligations[0])
        await ledger.commit_revision(revision, rows)

        assert calls == 0
        assert (await status.project_one(account_id="acct_a")).did_work


async def test_consumer_status_ingest_settles_once_before_dirtying(monkeypatch) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with _status_backlog(count=1) as (ledger, _, clock, _, obligations):
        clock.live = True
        calls = 0
        original = status_snapshot.settle_snapshot_on

        async def counted_settlement(*args, **kwargs):
            nonlocal calls
            calls += 1
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_snapshot, "settle_snapshot_on", counted_settlement)
        _, recorded = await ledger.record_consumer_status(statement(obligations[0]))

        assert recorded
        assert calls == 1


async def test_consumer_status_evidence_avoids_full_account_snapshot(monkeypatch) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with _status_backlog(count=1) as (ledger, _, clock, _, obligations):
        clock.live = True
        reads = 0
        original = status_snapshot.read_snapshot_on

        async def counted_snapshot(*args, **kwargs):
            nonlocal reads
            reads += 1
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_snapshot, "read_snapshot_on", counted_snapshot)
        _, recorded = await ledger.record_consumer_status(statement(obligations[0]))

        assert recorded
        assert reads == 1


async def test_consumer_status_evidence_preparation_does_not_hold_account_lock(
    monkeypatch,
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with _status_backlog(count=1) as (ledger, _, clock, configs, obligations):
        clock.live = True
        entered = asyncio.Event()
        release = asyncio.Event()
        original = status_snapshot.read_status_evidence_on
        calls = 0

        async def paused_evidence(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                entered.set()
                await release.wait()
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_snapshot, "read_status_evidence_on", paused_evidence)
        ingest = asyncio.create_task(ledger.record_consumer_status(statement(obligations[0])))
        try:
            await asyncio.wait_for(entered.wait(), 2)
            concurrent = replace(configs[0], delivery_config_id="concurrent")
            await asyncio.wait_for(ledger.put_configuration(concurrent), 1)
        finally:
            release.set()
        _, recorded = await asyncio.wait_for(ingest, 5)
        assert recorded and calls >= 2
        async with ledger._pool.connection() as connection:
            reasons = await (
                await connection.execute(
                    "SELECT reason FROM reporting_status_dirty WHERE account_id=%s"
                    " ORDER BY sequence DESC LIMIT 2",
                    (configs[0].account_id,),
                )
            ).fetchall()
        assert {row[0] for row in reasons} == {"configuration", "consumer_status"}


async def test_consumer_status_rechecks_unmarked_generation_change(monkeypatch) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with _status_backlog(count=1) as (ledger, _, clock, configs, obligations):
        clock.live = True
        entered = asyncio.Event()
        release = asyncio.Event()
        original = status_snapshot.read_status_evidence_on
        calls = 0

        async def paused_evidence(*args, **kwargs):
            nonlocal calls
            evidence = await original(*args, **kwargs)
            calls += 1
            if calls == 1:
                entered.set()
                await release.wait()
            return evidence

        monkeypatch.setattr(status_snapshot, "read_status_evidence_on", paused_evidence)
        ingest = asyncio.create_task(ledger.record_consumer_status(statement(obligations[0])))
        try:
            await asyncio.wait_for(entered.wait(), 2)
            unmarked = PgReportingLedgerStore(pool=ledger._pool, notifications=False)
            await unmarked.put_configuration(replace(configs[0], deactivated_at=START))
        finally:
            release.set()
        with pytest.raises(LedgerConflictError, match="status period is outside") as error:
            await asyncio.wait_for(ingest, 5)
        assert error.value.code == "INVALID_STATUS_PERIOD"
        assert calls >= 2
        assert not await ledger.list_consumer_statuses(
            account_id=configs[0].account_id, consumer_id=configs[0].consumer_id
        )


async def test_consumer_status_rechecks_unmarked_revision_restatement(monkeypatch) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with _status_backlog(count=1) as (ledger, _, clock, _, obligations):
        clock.live = True
        obligation = obligations[0]
        first, rows = revision_for(obligation)
        await ledger.commit_revision(first, rows)
        mismatch = replace(
            statement(obligation),
            consumer_status="content_mismatch",
            reporting_revision_id=first.reporting_revision_id,
            observed_revision_content_sha256=first.revision_content_sha256,
            mismatch_code="metric_missing",
        )
        entered = asyncio.Event()
        release = asyncio.Event()
        original = status_snapshot.read_status_evidence_on
        calls = 0

        async def paused_evidence(*args, **kwargs):
            nonlocal calls
            evidence = await original(*args, **kwargs)
            calls += 1
            if calls == 1:
                entered.set()
                await release.wait()
            return evidence

        monkeypatch.setattr(status_snapshot, "read_status_evidence_on", paused_evidence)
        ingest = asyncio.create_task(ledger.record_consumer_status(mismatch))
        try:
            await asyncio.wait_for(entered.wait(), 2)
            restated, restated_rows = revision_for(obligation, suffix="restated")
            restated = replace(
                restated,
                supersedes_reporting_revision_id=first.reporting_revision_id,
            )
            unmarked = PgReportingLedgerStore(pool=ledger._pool, notifications=False)
            await unmarked.commit_revision(restated, restated_rows)
        finally:
            release.set()
        with pytest.raises(LedgerConflictError, match="revision is no longer required") as error:
            await asyncio.wait_for(ingest, 5)
        assert error.value.code == "REVISION_NOT_CURRENTLY_REQUIRED"
        assert calls >= 2
        assert not await ledger.list_consumer_statuses(
            account_id=obligation.account_id, consumer_id=obligation.consumer_id
        )
        async with ledger._pool.connection() as connection:
            dirty = await (
                await connection.execute(
                    "SELECT count(*) FROM reporting_status_dirty"
                    " WHERE account_id=%s AND reason='consumer_status'",
                    (obligation.account_id,),
                )
            ).fetchone()
        assert dirty == (0,)


async def test_consumer_status_write_commits_while_due_turn_projects_a_boundary(
    monkeypatch,
) -> None:
    from adcp_reporting_storage.outbox import status_pg

    async with _status_backlog(count=1) as (ledger, status, clock, _, obligations):
        clock.live = True
        lease = await status.claim_due(account_id="acct_a", lease_seconds=30)
        assert lease is not None
        obligation = obligations[0]
        revision, rows = revision_for(obligation)
        await ledger.commit_revision(revision, rows)
        original = status_pg.run_status_projection
        projecting = asyncio.Event()
        resumed = False

        async def slow_projection(*args, **kwargs):
            nonlocal resumed
            if not resumed:
                resumed = True
                projecting.set()
                await asyncio.sleep(0.5)
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_pg, "run_status_projection", slow_projection)
        projection = asyncio.create_task(status.complete_due(lease))
        await projecting.wait()
        write = asyncio.create_task(
            ledger.record_consumer_status(
                replace(
                    statement(obligation),
                    reporting_revision_id=revision.reporting_revision_id,
                    observed_revision_content_sha256=revision.revision_content_sha256,
                )
            )
        )
        await asyncio.wait_for(write, 0.4)
        assert not projection.done()
        assert (await asyncio.wait_for(projection, 30)).did_work


async def test_concurrent_projectors_fence_stale_checkpoint_writes(monkeypatch) -> None:
    from adcp_reporting_storage.outbox import status_pg

    async with _status_backlog(count=1) as (ledger, status, _, _, obligations):
        revision, rows = revision_for(obligations[0])
        await ledger.commit_revision(revision, rows)
        entered = asyncio.Event()
        release = asyncio.Event()
        blocked = False
        original = status_pg.run_status_projection

        async def pause_first(*args, **kwargs):
            nonlocal blocked
            if not blocked:
                blocked = True
                entered.set()
                await asyncio.wait_for(release.wait(), 2)
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_pg, "run_status_projection", pause_first)
        stale = asyncio.create_task(status.project_one(account_id="acct_a"))
        await entered.wait()
        winner = PgStatusNotificationStore(ledger)
        assert (await winner.project_one(account_id="acct_a")).did_work
        release.set()
        assert not (await asyncio.wait_for(stale, 30)).did_work
        events = await status.outbox.list_events(account_id="acct_a")
        assert len(events) == 2
        assert len({event.cause_id for event in events}) == 2


async def test_staging_sized_projection_bounds_account_lock_hold(
    monkeypatch, record_property
) -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        ledger = PgReportingLedgerStore(pool=pool, notifications=True)
        await ledger.create_schema()
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        obligation = await ledger.commit_obligation(obligation_for(config))
        first_status = statement(obligation)
        await ledger.record_consumer_status(first_status)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO reporting_configurations"
                " SELECT (jsonb_populate_record(NULL::reporting_configurations,"
                " to_jsonb(c) || jsonb_build_object("
                " 'delivery_config_id', 'daily-' || g::text,"
                " 'content_sha256', repeat('0', 64)))).*"
                " FROM reporting_configurations c CROSS JOIN generate_series(1,346) g"
                " WHERE c.account_id=%s AND c.delivery_config_id=%s",
                (config.account_id, config.delivery_config_id),
            )
            await connection.execute(
                "INSERT INTO reporting_consumer_statuses"
                " SELECT (jsonb_populate_record(NULL::reporting_consumer_statuses,"
                " to_jsonb(s) || jsonb_build_object("
                " 'reporting_status_id', 'bulk-' || g::text,"
                " 'period_start', s.period_start + g * interval '1 hour',"
                " 'period_end', s.period_end + g * interval '1 hour',"
                " 'reporting_obligation_id', NULL))).*"
                " FROM reporting_consumer_statuses s CROSS JOIN generate_series(1,411) g"
                " WHERE s.reporting_status_id=%s",
                (first_status.reporting_status_id,),
            )
            counts = await (
                await connection.execute(
                    "SELECT (SELECT count(*) FROM reporting_configurations),"
                    " (SELECT count(*) FROM reporting_consumer_statuses)"
                )
            ).fetchone()
        assert counts == (347, 412)
        await status.baseline(account_id=config.account_id)
        revision, rows = revision_for(obligation)
        await ledger.commit_revision(revision, rows)
        lock_holds = []
        original = status._transaction

        @asynccontextmanager
        async def measured_transaction(account_id):
            async with original(account_id) as connection:
                started = time.perf_counter()
                yield connection
            lock_holds.append(time.perf_counter() - started)

        monkeypatch.setattr(status, "_transaction", measured_transaction)
        assert (await status.project_one(account_id=config.account_id)).did_work
        assert len(lock_holds) == 1
        held = lock_holds[0]
        record_property("status_projection_account_lock_seconds", held)
        assert held < 1, f"staging-sized projection held the account lock for {held:.3f}s"


async def test_staging_sized_source_ingest_bounds_lock_and_keeps_concurrent_write(
    monkeypatch, record_property
) -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        ledger = PgReportingLedgerStore(pool=pool, notifications=True)
        await ledger.create_schema()
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        obligation = await ledger.commit_obligation(obligation_for(config))
        first_status = statement(obligation)
        await ledger.record_consumer_status(first_status)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO reporting_configurations"
                " SELECT (jsonb_populate_record(NULL::reporting_configurations,"
                " to_jsonb(c) || jsonb_build_object("
                " 'delivery_config_id', 'daily-' || g::text,"
                " 'content_sha256', repeat('0', 64)))).*"
                " FROM reporting_configurations c CROSS JOIN generate_series(1,346) g"
                " WHERE c.account_id=%s AND c.delivery_config_id=%s",
                (config.account_id, config.delivery_config_id),
            )
            await connection.execute(
                "INSERT INTO reporting_consumer_statuses"
                " SELECT (jsonb_populate_record(NULL::reporting_consumer_statuses,"
                " to_jsonb(s) || jsonb_build_object("
                " 'reporting_status_id', 'bulk-' || g::text,"
                " 'period_start', s.period_start + g * interval '1 hour',"
                " 'period_end', s.period_end + g * interval '1 hour',"
                " 'reporting_obligation_id', NULL))).*"
                " FROM reporting_consumer_statuses s CROSS JOIN generate_series(1,411) g"
                " WHERE s.reporting_status_id=%s",
                (first_status.reporting_status_id,),
            )
        await status.baseline(account_id=config.account_id)

        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO reporting_obligations"
                " SELECT (jsonb_populate_record(NULL::reporting_obligations,"
                " to_jsonb(o) || jsonb_build_object("
                " 'reporting_obligation_id', 'bulk-obligation-' || g::text,"
                " 'period_key', 'bulk-period-' || g::text,"
                " 'period_start', o.period_start + g * interval '1 hour',"
                " 'period_end', o.period_end + g * interval '1 hour',"
                " 'expected_at', o.expected_at + g * interval '1 hour',"
                " 'scope_resolved_at', o.scope_resolved_at + g * interval '1 hour',"
                " 'automated_recovery_deadline_at',"
                " o.automated_recovery_deadline_at + g * interval '1 hour',"
                " 'created_at', o.created_at + g * interval '1 hour'))).*"
                " FROM reporting_obligations o CROSS JOIN generate_series(2,998) g"
                " WHERE o.reporting_obligation_id=%s",
                (obligation.reporting_obligation_id,),
            )
            await connection.execute(
                "INSERT INTO reporting_consumer_statuses"
                " SELECT (jsonb_populate_record(NULL::reporting_consumer_statuses,"
                " to_jsonb(s) || jsonb_build_object("
                " 'reporting_status_id', 'bulk-extra-' || g::text,"
                " 'period_start', s.period_start + g * interval '1 hour',"
                " 'period_end', s.period_end + g * interval '1 hour',"
                " 'reporting_obligation_id', NULL, 'superseded', TRUE))).*"
                " FROM reporting_consumer_statuses s CROSS JOIN generate_series(412,1499) g"
                " WHERE s.reporting_status_id=%s",
                (first_status.reporting_status_id,),
            )

        period = derive_period(config.schedule, account_timezone=config.account_timezone, ordinal=1)
        contender = replace(
            obligation_for(config),
            reporting_obligation_id="rpo-concurrent",
            period=period,
            scope_resolved_at=period.end,
            automated_recovery_deadline_at=period.expected_at + config.automated_recovery_window,
            created_at=period.end,
        )
        next_status = replace(
            first_status,
            reporting_status_id="consumer-status-buyer-next",
            supersedes_reporting_status_id=first_status.reporting_status_id,
        )
        acquired = asyncio.Event()
        times: dict[str, float] = {}
        original = ledger._lock_account
        ingest: asyncio.Task[Any] | None = None
        producer: asyncio.Task[Any] | None = None

        async def measured_lock(connection, account_id, **kwargs):
            await original(connection, account_id, **kwargs)
            if asyncio.current_task() is ingest and "ingest" not in times:
                times["ingest"] = time.perf_counter()
                acquired.set()
            elif asyncio.current_task() is producer and "producer" not in times:
                times["producer"] = time.perf_counter()

        monkeypatch.setattr(ledger, "_lock_account", measured_lock)
        ingest = asyncio.create_task(ledger.record_consumer_status(next_status))
        await asyncio.wait_for(acquired.wait(), 10)
        producer = asyncio.create_task(ledger.commit_obligation(contender))
        (stored, recorded), _ = await asyncio.wait_for(asyncio.gather(ingest, producer), 15)
        held = times["producer"] - times["ingest"]
        record_property("source_ingest_account_lock_seconds", held)
        assert held < 1, f"staging-sized ingest held the account lock for {held:.3f}s"
        assert recorded and stored.reporting_status_id == next_status.reporting_status_id
        assert (
            await ledger.get_obligation(
                account_id=config.account_id,
                reporting_obligation_id=contender.reporting_obligation_id,
            )
        ) == contender
        async with pool.connection() as connection:
            reasons = await (
                await connection.execute(
                    "SELECT reason FROM reporting_status_dirty WHERE account_id=%s"
                    " ORDER BY sequence DESC LIMIT 2",
                    (config.account_id,),
                )
            ).fetchall()
            captured = await (
                await connection.execute(
                    "SELECT"
                    " EXISTS (SELECT 1 FROM jsonb_array_elements(input->'statuses') s"
                    " WHERE s->>'reporting_status_id'=%s),"
                    " EXISTS (SELECT 1 FROM jsonb_array_elements(input->'obligations') o"
                    " WHERE o->>'reporting_obligation_id'=%s)"
                    " FROM reporting_status_boundaries WHERE account_id=%s"
                    " ORDER BY through DESC LIMIT 1",
                    (
                        next_status.reporting_status_id,
                        contender.reporting_obligation_id,
                        config.account_id,
                    ),
                )
            ).fetchone()
        assert {row[0] for row in reasons} == {"consumer_status", "obligation"}
        assert captured == (True, True)


@pytest.mark.parametrize("versioned", [False, True], ids=["status", "projection"])
async def test_baseline_queues_behind_busy_account(versioned):
    async with isolated_reporting_pool() as pool:
        ledger, status = _status_storage(pool, versioned=versioned)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        await ledger.commit_obligation(obligation_for(config))

        async with pool.connection() as holder:
            await holder.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", ("adcp.reporting:acct_a",)
            )
            baseline = asyncio.create_task(status.baseline(account_id="acct_a"))
            try:
                await wait_for_account_lock_waiter(pool, baseline)
            finally:
                await holder.commit()
            completed = await asyncio.wait_for(baseline, 5)
            assert completed
            assert await status.baseline_ready(account_id="acct_a")


async def test_pool_of_one_uses_one_backend_and_no_nested_acquisition(monkeypatch):
    pytest.importorskip("psycopg")
    pytest.importorskip("psycopg_pool")
    from psycopg import AsyncConnection
    from psycopg_pool import AsyncConnectionPool

    queries = []

    class InstrumentedConnection(AsyncConnection):
        async def execute(self, query, params=None, **kwargs):
            if isinstance(query, str):
                queries.append((self.info.backend_pid, query))
            return await super().execute(query, params, **kwargs)

    async with isolated_reporting_pool(autocommit=True) as owner:
        async with AsyncConnectionPool(
            owner.conninfo,
            kwargs=owner.kwargs,
            min_size=1,
            max_size=1,
            connection_class=InstrumentedConnection,
            open=False,
        ) as pool:
            ledger = PgReportingLedgerStore(pool=pool, notifications=True)  # Database time.
            status = PgStatusNotificationStore(ledger)
            await status.create_schema()
            acquired = set()
            get, put = pool.getconn, pool.putconn

            async def getconn(*args, **kwargs):
                task = asyncio.current_task()
                assert task not in acquired, "nested connection acquisition while account locked"
                acquired.add(task)
                return await get(*args, **kwargs)

            async def putconn(connection):
                acquired.remove(asyncio.current_task())
                return await put(connection)

            monkeypatch.setattr(pool, "getconn", getconn)
            monkeypatch.setattr(pool, "putconn", putconn)
            config = configuration()
            await asyncio.wait_for(ledger.put_configuration(config), 5)
            obligation = await ledger.commit_obligation(obligation_for(config))
            revision, rows = revision_for(obligation)
            await ledger.commit_revision(revision, rows)
            await status.baseline(account_id="acct_a")
            queries.clear()
            await ledger.record_consumer_status(
                replace(statement(obligation), consumer_status="unreadable")
            )
            snapshot = await ledger.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer"))
            handler = ReportingStatusHandler(ledger, consumer_status_enabled=True)
            response = handler.render_snapshot(
                {}, caller=ReportingStatusCaller("acct_a", "buyer"), snapshot=snapshot
            )
            scope = ReportingStatusScope(
                "acct_a", config.generation_key, consumer_id="buyer", feed_purpose="analytics"
            )
            projected = project_status_scope(StatusProjectionInput(snapshot, scope))
            queries.clear()
            await asyncio.wait_for(status.project_one(account_id="acct_a"), 5)
            checkpoint = next(
                c for c in await status.checkpoints(account_id="acct_a") if c.scope == scope
            )
            assert response["health"] == projected.health == checkpoint.snapshot["health"]
            assert (
                response["issues"]
                == checkpoint.snapshot["issues"]
                == projected.canonical()["issues"]
            )
            assert len({pid for pid, _ in queries}) == 1
            sql = [query for _, query in queries]
            boundary = next(i for i, q in enumerate(sql) if "reporting_status_boundaries" in q)
            lock = next(i for i, q in enumerate(sql) if "pg_try_advisory_xact_lock" in q)
            cursor = next(
                i
                for i, q in enumerate(sql)
                if "reporting_status_accounts" in q and "FOR UPDATE" in q
            )
            scopes = next(
                i
                for i, q in enumerate(sql)
                if "reporting_status_scope_checkpoints" in q and "FOR UPDATE" in q
            )
            assert boundary < lock < cursor < scopes
            assert any("clock_timestamp()" in q for q in sql)
            assert not acquired


async def test_consumer_status_pre_lifecycle_crash_rolls_back_both_and_self_dirty_is_suppressed(
    status_harness, monkeypatch
):
    h = status_harness
    obligation, revision, _ = await h.seed(readable=True)
    await h.status.baseline(account_id="acct_a")
    outbox = NotificationHarness(h.reliable).outbox
    before = await outbox.read_status_dirty(account_id="acct_a")
    import adcp_reporting_storage.ledger.status_snapshot as snapshots

    import adcp.reporting.ledger.status_snapshot as memory_snapshots

    def crash_memory(*args, **kwargs):
        raise SimulatedCrash("consumer_status_pre_lifecycle")

    async def crash_pg(*args, **kwargs):
        raise SimulatedCrash("consumer_status_pre_lifecycle")

    record = replace(
        statement(obligation),
        consumer_status="unreadable",
        reporting_revision_id=revision.reporting_revision_id,
    )
    with monkeypatch.context() as patch:
        patch.setattr(memory_snapshots, "apply_memory_intents", crash_memory)
        patch.setattr(snapshots, "apply_intents_on", crash_pg)
        with pytest.raises(SimulatedCrash):
            await h.ledger.record_consumer_status_with_lifecycle(record)
    assert not await h.ledger.list_consumer_statuses(account_id="acct_a", consumer_id="buyer")
    assert await h.ledger.get_issue(account_id="acct_a", issue_key=mismatch_key(record)) is None
    assert await outbox.read_status_dirty(account_id="acct_a") == before
    await h.ledger.record_consumer_status_with_lifecycle(record)
    after = await outbox.read_status_dirty(account_id="acct_a")
    assert len(after) == len(before) + 1  # Lifecycle application creates no self-dirty row.
    await h.drain()
    assert await outbox.read_status_dirty(account_id="acct_a") == after
    status_operation_1 = await h.status.project_one(account_id="acct_a")
    assert not (status_operation_1).did_work


async def test_fanout_failure_cannot_advance_half_a_source_transaction(status_harness, monkeypatch):
    h = status_harness
    revisions = []
    for consumer in ("buyer", "auditor"):
        obligation, revision, _ = await h.seed(
            readable=True, config=configuration(consumer_id=consumer)
        )
        revisions.append(revision)
        await h.ledger.record_consumer_status(
            replace(
                statement(obligation, consumer),
                consumer_status="received",
                reporting_revision_id=revision.reporting_revision_id,
                observed_revision_content_sha256=revision.revision_content_sha256,
            )
        )
    await h.status.baseline(account_id="acct_a")
    before = await h.status.checkpoints(account_id="acct_a")
    async with h.ledger.transaction():
        for revision in revisions:
            await h.ledger.set_revision_readable(
                account_id="acct_a",
                reporting_revision_id=revision.reporting_revision_id,
                readable=False,
            )
    from adcp_reporting_storage.outbox import status_pg

    from adcp.reporting.outbox import status_memory

    called = 0
    original = status_pg.advance_checkpoint

    def fail(*args, **kwargs):
        nonlocal called
        called += 1
        if called == 3:
            raise SimulatedCrash("after_event_insert_pre_commit")
        return original(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(status_pg, "advance_checkpoint", fail)
        patch.setattr(status_memory, "advance_checkpoint", fail)
        patch.setattr(status_pg, "run_status_projection", run_projection_in_test_interpreter)
        with pytest.raises(SimulatedCrash):
            await h.status.project_one(account_id="acct_a")
    assert await h.status.checkpoints(account_id="acct_a") == before
    assert not await h.status.outbox.list_events(account_id="acct_a")
    cls = type(h.status)
    await h.reliable.restart()
    h.status = cls(h.ledger)
    status_operation_2 = await h.status.project_one(account_id="acct_a")
    assert (status_operation_2).events == 4
    status_operation_3 = await h.status.project_one(account_id="acct_a")
    assert not (status_operation_3).did_work
    assert {c.generation for c in await h.status.checkpoints(account_id="acct_a")} == {1}


async def test_expiry_during_checkpoint_event_work_still_commits_the_held_turn(
    status_harness, monkeypatch
):
    """#2051: a unit that outlives its lease commits instead of rolling back.

    The turn holds the account lock and the claimed row from its start, so no
    other sweeper can take the claim while it runs. Rolling back on expiry only
    repeated the same unit forever once it took longer than the lease.
    """
    h = status_harness
    obligation, _, _ = await h.seed()
    h.clock.now = obligation.period.expected_at - timedelta(seconds=1)
    await h.status.baseline(account_id="acct_a")
    h.clock.now = obligation.period.expected_at
    lease = await h.status.claim_due(account_id="acct_a", lease_seconds=30)
    assert lease is not None
    from adcp_reporting_storage.outbox import status_pg

    from adcp.reporting.outbox import status_memory

    original = status_pg.advance_checkpoint

    def expire(*args, **kwargs):
        result = original(*args, **kwargs)
        h.clock.now = lease.expires_at
        return result

    with monkeypatch.context() as patch:
        patch.setattr(status_pg, "advance_checkpoint", expire)
        patch.setattr(status_memory, "advance_checkpoint", expire)
        patch.setattr(status_pg, "run_status_projection", run_projection_in_test_interpreter)
        status_operation_6 = await h.status.complete_due(lease)
        assert (status_operation_6).events == 2
    assert len(await h.status.outbox.list_events(account_id="acct_a")) == 2
    checkpoints = await h.status.checkpoints(account_id="acct_a")
    assert all(c.generation == 1 and c.lease_token is None for c in checkpoints)
    status_operation_5 = await ReportingStatusSweeper(h.status).run_once(account_id="acct_a")
    assert not (status_operation_5).did_work


async def test_a_lease_expired_before_its_turn_starts_still_does_no_work(status_harness):
    h = status_harness
    obligation, _, _ = await h.seed()
    h.clock.now = obligation.period.expected_at - timedelta(seconds=1)
    await h.status.baseline(account_id="acct_a")
    h.clock.now = obligation.period.expected_at
    lease = await h.status.claim_due(account_id="acct_a", lease_seconds=30)
    assert lease is not None
    h.clock.now = lease.expires_at
    reclaimed = await h.status.claim_due(account_id="acct_a", lease_seconds=30)
    assert reclaimed is not None and reclaimed.token != lease.token
    status_operation_1 = await h.status.complete_due(lease)
    assert not (status_operation_1).did_work
    assert not await h.status.outbox.list_events(account_id="acct_a")
    status_operation_2 = await h.status.complete_due(reclaimed)
    assert (status_operation_2).events == 2


async def test_database_clock_unit_longer_than_its_lease_commits(monkeypatch):
    """#2051 against clock_timestamp(): the unit outlives a sub-second lease."""
    pytest.importorskip("psycopg")
    from adcp_reporting_storage.outbox import status_pg

    from .test_reporting_status_process_matrix import database_seed

    original = status_pg.advance_checkpoint
    slept = False

    def slow(*args, **kwargs):
        nonlocal slept
        if not slept:
            slept = True
            time.sleep(0.5)
        return original(*args, **kwargs)

    async with isolated_reporting_pool(autocommit=True) as pool:
        _, status, _, _ = await database_seed(pool, "zero_recovery")
        lease = await status.claim_due(account_id="acct_a", lease_seconds=0.25)
        assert lease is not None
        with monkeypatch.context() as patch:
            patch.setattr(status_pg, "advance_checkpoint", slow)
            patch.setattr(status_pg, "run_status_projection", run_projection_in_test_interpreter)
            status_operation_1 = await status.complete_due(lease)
        assert slept
        assert (status_operation_1).events == 2
        assert all(c.lease_token is None for c in await status.checkpoints(account_id="acct_a"))
        status_operation_2 = await ReportingStatusSweeper(status).run_once(account_id="acct_a")
        assert not (status_operation_2).did_work


async def test_database_clock_exact_expiry_reclaims_but_never_acknowledges():
    """Capture one real database instant into state and the production predicate.

    The connection instrumentation makes equality deterministic without replacing
    the clock with ManualClock or relying on a scheduling delay. The production
    claim and ACK statements retain their actual <= and > comparisons.
    """
    pytest.importorskip("psycopg")
    pytest.importorskip("psycopg_pool")
    from psycopg import AsyncConnection
    from psycopg_pool import AsyncConnectionPool

    from .test_reporting_status_process_matrix import database_seed

    fence = None
    captured = []

    class ExactBoundaryConnection(AsyncConnection):
        async def execute(self, query, params=None, **kwargs):
            nonlocal fence
            if fence is not None and query == "SELECT clock_timestamp()":
                lease, fence = fence, None
                cursor = await super().execute(
                    "WITH moment AS MATERIALIZED (SELECT clock_timestamp() AS at),"
                    " fenced AS (UPDATE reporting_status_scope_checkpoints SET"
                    " lease_expires_at=moment.at FROM moment WHERE account_id=%s"
                    " AND consumer_namespace=%s AND delivery_config_id=%s AND version=%s"
                    " AND scope_kind=%s AND obligation_namespace=%s AND offering_id=%s"
                    " AND lease_token=%s"
                    " RETURNING lease_expires_at) SELECT lease_expires_at FROM fenced",
                    (*lease.scope.checkpoint_key, lease.token),
                )
                row = await cursor.fetchone()
                assert row is not None
                captured.append(row[0])

                class ClockResult:
                    async def fetchone(self):
                        return row

                return ClockResult()
            return await super().execute(query, params, **kwargs)

    async with isolated_reporting_pool(autocommit=True) as owner:
        await database_seed(owner, "zero_recovery")
        async with AsyncConnectionPool(
            owner.conninfo,
            kwargs=owner.kwargs,
            min_size=1,
            max_size=1,
            connection_class=ExactBoundaryConnection,
            open=False,
        ) as pool:
            ledger = PgReportingLedgerStore(pool=pool, notifications=True)
            status = PgStatusNotificationStore(ledger)
            first = await status.claim_due(account_id="acct_a", lease_seconds=60)
            assert first is not None
            fence = first
            reclaimed = await status.claim_due(account_id="acct_a", lease_seconds=60)
            assert reclaimed is not None
            assert reclaimed.scope == first.scope and reclaimed.token != first.token
            status_operation_7 = await status.release_due(first)
            assert not status_operation_7
            fence = reclaimed
            status_operation_8 = await status.release_due(reclaimed)
            assert not status_operation_8
            checkpoint = next(
                c
                for c in await status.checkpoints(account_id="acct_a")
                if c.scope == reclaimed.scope
            )
            assert checkpoint.lease_token == reclaimed.token
            assert checkpoint.lease_expires_at == captured[-1]
            assert len(captured) == 2 and captured[0] <= captured[1]
            status_operation_9 = await ReportingStatusSweeper(status).run_once(account_id="acct_a")
            assert (status_operation_9).events == 2
            status_operation_10 = await ReportingStatusSweeper(status).run_once(account_id="acct_a")
            assert not (status_operation_10).did_work


@pytest.mark.parametrize("deadline", [False, True])
async def test_checkpoint_round_trips_do_not_starve_account_writer(
    deadline: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _status_backlog() as (ledger, status, clock, configs, obligations):
        clock.live = True
        if deadline:
            lease = await status.claim_due(account_id="acct_a")
            assert lease is not None
            turn = status.complete_due(lease)
        else:
            revision, rows = revision_for(obligations[0])
            await ledger.commit_revision(revision, rows)
            turn = status.project_one(account_id="acct_a")

        # Model per-statement latency on the server. Twelve separate checkpoint
        # updates exceed the writer's budget even though each fits comfortably.
        await _slow_checkpoint_updates(ledger)

        locked = asyncio.Event()
        commit = status._commit_prepared_status_on

        async def committing(connection: Any, prepared: Any) -> int | None:
            locked.set()
            return await commit(connection, prepared)

        monkeypatch.setattr(status, "_commit_prepared_status_on", committing)
        projection = asyncio.create_task(turn)
        try:
            await asyncio.wait_for(locked.wait(), 5)
            async with ledger.transaction(), ledger._connection() as writer:
                await writer.execute("SET LOCAL lock_timeout = '600ms'")
                if deadline:
                    config = configs[0]
                    period = derive_period(
                        config.schedule, account_timezone=config.account_timezone, ordinal=1
                    )
                    contender = replace(
                        obligations[0],
                        reporting_obligation_id="rpo-concurrent",
                        period=period,
                        scope_resolved_at=period.end,
                        automated_recovery_deadline_at=period.expected_at
                        + config.automated_recovery_window,
                        created_at=period.end,
                    )
                    write = ledger.commit_obligation_with_status
                    record = contender
                else:
                    write = ledger.record_consumer_status
                    record = statement(obligations[0])
                assert await write(record) == (record, True)
        finally:
            assert (await asyncio.wait_for(projection, 5)).did_work
        assert await write(record) == (record, False)
        assert (await status.project_one(account_id="acct_a")).did_work
        assert not (await status.project_one(account_id="acct_a")).did_work


async def test_incomplete_checkpoint_batch_rolls_back_the_whole_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.outbox import status_pg

    from adcp.reporting.outbox import ReportingNotificationError

    async with _status_backlog(count=2) as (ledger, status, _, _, obligations):
        before = await status.checkpoints(account_id="acct_a")
        revision, rows = revision_for(obligations[0])
        await ledger.commit_revision(revision, rows)
        monkeypatch.setattr(status_pg, "_CHECKPOINT_BATCH_SIZE", 2)
        async with ledger._pool.connection() as connection:
            await connection.execute(
                "CREATE FUNCTION omit_checkpoint() RETURNS trigger LANGUAGE plpgsql AS $$"
                " BEGIN RETURN NULL; END $$"
            )
            await connection.execute(
                "CREATE TRIGGER omit_checkpoint BEFORE UPDATE ON reporting_status_scope_checkpoints"
                " FOR EACH ROW WHEN (NEW.delivery_config_id='daily-1')"
                " EXECUTE FUNCTION omit_checkpoint()"
            )
        with pytest.raises(ReportingNotificationError, match="status_projection_fence_lost"):
            await status.project_one(account_id="acct_a")
        assert await status.checkpoints(account_id="acct_a") == before
        assert not await status.outbox.list_events(account_id="acct_a")
        async with ledger._pool.connection() as connection:
            await connection.execute(
                "DROP TRIGGER omit_checkpoint ON reporting_status_scope_checkpoints"
            )
        turn = await status.project_one(account_id="acct_a")
        assert turn.did_work and turn.events == 2
        assert not (await status.project_one(account_id="acct_a")).did_work
