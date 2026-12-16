"""Connection ownership, atomic fanout and source/lifecycle failure boundaries."""

import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest
from adcp_reporting_storage import PgReportingLedgerStore, PgStatusNotificationStore
from adcp_reporting_storage.projection.pg import (
    PgReportingProjectionStore,
    PgReportingStatusProjection,
)

from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller
from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
from adcp.reporting.ledger.status_projection import (
    StatusProjectionInput,
    mismatch_key,
    project_status_scope,
)
from adcp.reporting.outbox import ReportingStatusScope, ReportingStatusSweeper

from . import test_reporting_status_projection_contract as _contract
from ._generation_support import (
    configuration,
    isolated_reporting_pool,
    obligation_for,
    revision_for,
)
from ._reliable_support import ManualClock, NotificationHarness, SimulatedCrash
from .test_reporting_notification_outbox import statement

status_harness = _contract.status_harness


@pytest.mark.parametrize("phase", ["claim", "replaced", "empty", "commit", "projection"])
async def test_busy_sweep_defers_without_advancing_or_acknowledging(phase, caplog):
    clock = ManualClock()
    async with isolated_reporting_pool(autocommit=True) as pool:
        if phase == "projection":
            ledger = PgReportingProjectionStore(pool=pool, notifications=True, clock=clock)
            status = PgReportingStatusProjection(ledger)
        else:
            ledger = PgReportingLedgerStore(pool=pool, notifications=True, clock=clock)
            status = PgStatusNotificationStore(ledger)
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
        if phase == "empty":
            # The sibling scope's sweep processes both deadlines, leaving only
            # our lease to acknowledge. Its identity must survive contention.
            sibling = await status.claim_due(account_id="acct_a")
            assert sibling is not None
            assert (await status.complete_due(sibling)).events == 2

        async def state():
            async with pool.connection() as reader:
                cursor = await (
                    await reader.execute(
                        "SELECT dirty_sequence FROM reporting_status_accounts"
                        " WHERE account_id='acct_a'"
                    )
                ).fetchone()
            return (
                cursor,
                await status.checkpoints(account_id="acct_a"),
                await status.outbox.list_events(account_id="acct_a"),
            )

        before = await state()
        caplog.set_level("INFO", logger="adcp_reporting_storage.outbox.status_pg")
        async with pool.connection() as holder, holder.transaction():
            await holder.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", ("adcp.reporting:acct_a",)
            )
            if lease is None:
                assert await status.claim_due(account_id="acct_a") is None
            else:
                assert not (await status.complete_due(lease)).did_work
            assert await state() == before

        deferred = [r for r in caplog.records if r.message == "reporting_sweep_deferred"]
        assert len(deferred) == 1
        assert deferred[0].deferrals == 1
        assert deferred[0].attempts == 3
        assert deferred[0].phase == ("claim" if lease is None else "complete")
        assert deferred[0].oldest_due_age_seconds == (None if phase == "empty" else 7)
        if phase == "replaced":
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
        assert (await status.complete_due(lease)).did_work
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
            await asyncio.wait_for(status.project_one(account_id="acct_a"), 5)
            handler = ReportingStatusHandler(ledger, consumer_status_enabled=True)
            response = handler.render_snapshot(
                {}, caller=ReportingStatusCaller("acct_a", "buyer"), snapshot=snapshot
            )
            scope = ReportingStatusScope(
                "acct_a", config.generation_key, consumer_id="buyer", feed_purpose="analytics"
            )
            projected = project_status_scope(StatusProjectionInput(snapshot, scope))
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
            lock = next(i for i, q in enumerate(sql) if "pg_advisory_xact_lock" in q)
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
            evidence = next(i for i, q in enumerate(sql) if "FROM reporting_consumer_statuses" in q)
            assert lock < cursor < scopes < evidence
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


async def test_expiry_during_checkpoint_event_work_rolls_back_the_entire_turn(
    status_harness, monkeypatch
):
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
        status_operation_6 = await h.status.complete_due(lease)
        assert not (status_operation_6).did_work
    assert not await h.status.outbox.list_events(account_id="acct_a")
    assert all(c.generation == 0 for c in await h.status.checkpoints(account_id="acct_a"))
    status_operation_4 = await ReportingStatusSweeper(h.status).run_once(account_id="acct_a")
    assert (status_operation_4).events == 2
    status_operation_5 = await ReportingStatusSweeper(h.status).run_once(account_id="acct_a")
    assert not (status_operation_5).did_work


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
                    " AND scope_kind=%s AND obligation_namespace=%s AND lease_token=%s"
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


async def test_checkpoint_round_trips_do_not_starve_account_writer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from typing import Any

    async with isolated_reporting_pool(autocommit=True) as pool:
        ledger = PgReportingLedgerStore(pool=pool, notifications=True)
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        for i in range(10):
            await ledger.put_configuration(
                replace(config, delivery_config_id=f"daily-{i}", media_buy_ids=(f"mb-{i}",))
            )
        obligation = await ledger.commit_obligation(obligation_for(config))
        await status.baseline(account_id="acct_a")
        revision, rows = revision_for(obligation)
        await ledger.commit_revision(revision, rows)
        record = replace(statement(obligation), consumer_status="unreadable")

        # Model per-statement latency on the server. Twelve separate checkpoint
        # updates exceed the writer's budget even though each fits comfortably.
        async with ledger._pool.connection() as connection:
            await connection.execute(
                "CREATE FUNCTION slow_checkpoint() RETURNS trigger LANGUAGE plpgsql AS $$"
                " BEGIN PERFORM pg_sleep(0.1); RETURN NULL; END $$"
            )
            await connection.execute(
                "CREATE TRIGGER slow_checkpoint BEFORE UPDATE ON reporting_status_scope_checkpoints"
                " FOR EACH STATEMENT EXECUTE FUNCTION slow_checkpoint()"
            )

        locked = asyncio.Event()
        apply = status._apply_on

        async def applying(*args: Any, **kwargs: Any) -> int:
            locked.set()
            return await apply(*args, **kwargs)

        monkeypatch.setattr(status, "_apply_on", applying)
        projection = asyncio.create_task(status.project_one(account_id="acct_a"))
        try:
            await asyncio.wait_for(locked.wait(), 5)
            async with ledger.transaction(), ledger._connection() as writer:
                await writer.execute("SET LOCAL lock_timeout = '600ms'")
                assert await ledger.record_consumer_status(record) == (record, True)
        finally:
            assert (await asyncio.wait_for(projection, 5)).did_work
        assert await ledger.record_consumer_status(record) == (record, False)
        assert (await status.project_one(account_id="acct_a")).did_work
        assert not (await status.project_one(account_id="acct_a")).did_work
