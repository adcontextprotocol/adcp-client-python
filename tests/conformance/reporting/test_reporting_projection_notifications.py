"""New status queue identity, old-worker exclusion and same-transaction rollback."""

import asyncio
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Event

import pytest

from adcp.reporting.ledger import revision_content_sha256
from adcp.reporting.ledger.notification_models import decode_status_scope
from adcp.reporting.outbox import (
    ReportingNotificationError,
    ReportingStatusScope,
    StatusDueLease,
    StatusTurn,
)
from adcp.reporting.outbox.status_memory import InMemoryReportingStatusOutbox
from adcp.reporting.projection.capture import decode_projection_input

from ._generation_support import END, configuration, obligation_for, revision_for
from ._projection_support import drain, projection_harness
from ._receipt_support import receipt_case, request_for
from .test_reporting_notification_outbox import statement
from .test_reporting_status_transactions import wait_for_account_lock_waiter


def _revision(obligation, *, empty, finality="snapshot", suffix="status"):
    revision, rows = revision_for(obligation, suffix=suffix)
    rows = [] if empty else rows
    totals = (("impressions", "7"),) if empty else revision.control_totals
    revision = replace(
        revision,
        finality=finality,
        finality_basis="source_final" if finality == "official" else None,
        finality_policy_id="policy-1" if finality == "official" else None,
        finalized_at=obligation.period.end if finality == "official" else None,
        observed_at=obligation.period.end,
        row_count=len(rows),
        control_totals=totals,
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id=revision.reporting_revision_id,
            row_count=len(rows),
            control_totals=totals,
            reporting_rows=rows,
        ),
    )
    return revision, rows


async def _projection_without_revision(h, *, overdue=False):
    now = datetime.now(timezone.utc)
    period_end = now - timedelta(hours=2) if overdue else now - timedelta(minutes=1)
    period_start = period_end - timedelta(hours=1)
    h.clock.now = now
    config = configuration()
    config = replace(
        config,
        activated_at=period_start,
        deactivated_at=period_end,
        schedule=replace(config.schedule, period_anchor=period_start),
    )
    await h.store.put_configuration(config)
    obligation = await h.store.commit_obligation(
        replace(obligation_for(config), created_at=period_end)
    )
    await h.projection.activate(account_id=obligation.account_id)
    return obligation


async def _events(h, account_id):
    return await h.projection.outbox.list_events(account_id=account_id)


def _slow_once(monkeypatch, module, name, *, release: Event | None = None):
    entered = Event()
    original = getattr(module, name)
    paused = False

    def pause():
        nonlocal paused
        if not paused:
            paused = True
            entered.set()
            if release is None:
                time.sleep(0.75)
            else:
                assert release.wait(5)

    def slow(*args, **kwargs):
        pause()
        return original(*args, **kwargs)

    async def slow_async(*args, **kwargs):
        await asyncio.to_thread(pause)
        return await original(*args, **kwargs)

    monkeypatch.setattr(module, name, slow_async if asyncio.iscoroutinefunction(original) else slow)
    return entered


def _measure_account_locks(monkeypatch, projection):
    held = []
    transaction = projection._transaction

    @asynccontextmanager
    async def measured(account_id, **options):
        async with transaction(account_id, **options) as connection:
            started = time.perf_counter()
            yield connection
        held.append(time.perf_counter() - started)

    monkeypatch.setattr(projection, "_transaction", measured)
    return held


async def _wait_for_projection_work(entered, task, *, timeout=0.5):
    deadline = asyncio.get_running_loop().time() + timeout
    while not entered.is_set():
        if task.done():
            await task
            raise AssertionError("projection completed before preparing its boundary")
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("projection did not begin preparing its boundary")
        await asyncio.sleep(0.01)


async def _write_status(h, case, *, suffix):
    value = replace(
        statement(case.obligation, consumer=case.binding.consumer_id, suffix=suffix),
        recorded_at=h.clock(),
        status_as_of=h.clock(),
    )
    await h.store.record_consumer_status(value)
    return value


async def _assert_projection_caught_up(h, account, status_id):
    async with h.pool.connection() as connection:
        row = await (
            await connection.execute(
                "SELECT cursor=max_sequence,current_input"
                " FROM reporting_projection_accounts WHERE account_id=%s",
                (account,),
            )
        ).fetchone()
    assert row[0]
    current = decode_projection_input(row[1])
    assert status_id in {status.reporting_status_id for status in current.core.statuses}


async def test_v2_project_turn_builds_outside_the_account_lock(monkeypatch):
    from adcp_reporting_storage.projection import pg

    async with projection_harness("postgres", notifications=True, feedback=True) as h:
        case = await receipt_case(h)
        account = case.obligation.account_id
        await h.projection.activate(account_id=account)
        await h.store.ingest_receipt_batch(request_for(case), caller=case.binding.principal)
        held = _measure_account_locks(monkeypatch, h.projection)
        entered = _slow_once(monkeypatch, pg, "_prepare_status_boundary_in_worker")

        projection = asyncio.create_task(h.projection.project_one(account_id=account))
        await _wait_for_projection_work(entered, projection)
        write = asyncio.create_task(_write_status(h, case, suffix="project-concurrent"))

        written = await asyncio.wait_for(write, 0.5)
        assert not projection.done()
        assert (await asyncio.wait_for(projection, 2)).did_work
        assert held and max(held) < 0.5
        await drain(h.projection, account)
        await _assert_projection_caught_up(h, account, written.reporting_status_id)


async def test_v2_due_turn_builds_outside_the_account_lock(monkeypatch):
    from adcp_reporting_storage.projection import pg

    async with projection_harness("postgres", notifications=True, feedback=True) as h:
        case = await receipt_case(h)
        account = case.obligation.account_id
        await h.projection.activate(account_id=account)
        token = "due-turn-lock-probe"
        async with h.projection._transaction(account) as connection:
            row = await (
                await connection.execute(
                    "SELECT current_as_of,clock_timestamp()"
                    " FROM reporting_projection_accounts"
                    " WHERE account_id=%s",
                    (account,),
                )
            ).fetchone()
            assert row is not None
            due_at = max(row)
            h.clock.now = due_at
            selected = await (
                await connection.execute(
                    "SELECT account_id,consumer_namespace,delivery_config_id,version,"
                    " scope_kind,obligation_namespace,offering_id,scope"
                    " FROM reporting_status_scope_checkpoints"
                    " WHERE account_id=%s ORDER BY consumer_namespace,delivery_config_id,"
                    " version,scope_kind,obligation_namespace,offering_id LIMIT 1",
                    (account,),
                )
            ).fetchone()
            assert selected is not None
            scope = decode_status_scope(selected[7])
            expires_at = due_at + timedelta(seconds=30)
            await connection.execute(
                "UPDATE reporting_status_scope_checkpoints SET next_due_at=%s"
                " WHERE account_id=%s",
                (due_at, account),
            )
            claimed = await connection.execute(
                "UPDATE reporting_status_scope_checkpoints SET next_due_at=%s,"
                " lease_token=%s,lease_expires_at=%s WHERE account_id=%s"
                " AND consumer_namespace=%s AND delivery_config_id=%s AND version=%s"
                " AND scope_kind=%s AND obligation_namespace=%s AND offering_id=%s",
                (due_at, token, expires_at, *selected[:7]),
            )
            assert claimed.rowcount == 1
        lease = StatusDueLease(scope, token, expires_at, due_at)
        async with h.projection._transaction(account) as connection:
            assert await h.projection._held_on(connection, lease)
        held = _measure_account_locks(monkeypatch, h.projection)
        entered = _slow_once(monkeypatch, pg, "_prepare_status_boundary_in_worker")

        projection = asyncio.create_task(h.projection.complete_due(lease))
        await _wait_for_projection_work(entered, projection)
        write = asyncio.create_task(_write_status(h, case, suffix="due-concurrent"))

        written = await asyncio.wait_for(write, 0.5)
        assert not projection.done()
        turn = await asyncio.wait_for(projection, 2)
        assert turn.did_work
        assert held and max(held) < 0.5
        checkpoints = await h.projection.checkpoints(account_id=account)
        assert all(checkpoint.lease_token is None for checkpoint in checkpoints)
        await drain(h.projection, account)
        await _assert_projection_caught_up(h, account, written.reporting_status_id)


@pytest.mark.parametrize("resuming", [False, True])
async def test_activation_accepts_baseline_completed_by_worker(monkeypatch, resuming):
    async with projection_harness("postgres") as h:
        config = configuration()
        await h.store.put_configuration(config)
        account = config.account_id
        if resuming:
            assert await h.projection._begin_activation(account_id=account)
        project_one = h.projection.project_one

        async def worker_first(*, account_id, activation=False):
            if activation:
                assert not await h.projection.baseline_ready(account_id=account_id)
                assert (await h.projection.rebuild_one()).did_work
                assert await h.projection.baseline_ready(account_id=account_id)
            turn = await project_one(account_id=account_id, activation=activation)
            if activation:
                assert not turn.did_work
            return turn

        monkeypatch.setattr(h.projection, "project_one", worker_first)
        assert await h.projection.activate(account_id=account) is (not resuming)
        assert await h.projection.baseline_ready(account_id=account)


async def test_activation_defers_when_idle_turn_leaves_baseline_incomplete(monkeypatch):
    async with projection_harness("postgres") as h:
        config = configuration()
        await h.store.put_configuration(config)

        async def idle_turn(*, account_id, activation):
            assert activation
            return StatusTurn(False)

        monkeypatch.setattr(h.projection, "project_one", idle_turn)
        with pytest.raises(ReportingNotificationError, match="status_baseline_deferred"):
            await h.projection.activate(account_id=config.account_id)
        assert not await h.projection.baseline_ready(account_id=config.account_id)


async def test_v2_activation_replay_builds_outside_the_account_lock(monkeypatch):
    from adcp_reporting_storage.projection import pg

    async with projection_harness("postgres", notifications=True, feedback=True) as h:
        case = await receipt_case(h)
        account = case.obligation.account_id
        await h.store.ingest_receipt_batch(request_for(case), caller=case.binding.principal)
        held = _measure_account_locks(monkeypatch, h.projection)
        entered = _slow_once(monkeypatch, pg, "project_boundary")

        activation = asyncio.create_task(h.projection.activate(account_id=account))
        await _wait_for_projection_work(entered, activation)
        write = asyncio.create_task(_write_status(h, case, suffix="activation-concurrent"))

        written = await asyncio.wait_for(write, 0.5)
        assert not activation.done()
        assert await asyncio.wait_for(activation, 3)
        assert held and max(held) < 0.5
        await drain(h.projection, account)
        await _assert_projection_caught_up(h, account, written.reporting_status_id)


async def test_v2_activation_replay_waits_for_busy_account(monkeypatch):
    from adcp_reporting_storage.projection import pg

    async with projection_harness("postgres", notifications=True, feedback=True) as h:
        case = await receipt_case(h)
        account = case.obligation.account_id
        await h.store.ingest_receipt_batch(request_for(case), caller=case.binding.principal)
        proceed = Event()
        entered = _slow_once(monkeypatch, pg, "project_boundary", release=proceed)

        activation = asyncio.create_task(h.projection.activate(account_id=account))
        try:
            await _wait_for_projection_work(entered, activation, timeout=3)
            async with h.pool.connection() as holder, holder.transaction():
                await holder.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))",
                    (f"adcp.reporting:{account}",),
                )
                proceed.set()
                await wait_for_account_lock_waiter(h.pool, activation)
            assert await asyncio.wait_for(activation, 5)
            assert await h.projection.baseline_ready(account_id=account)
        finally:
            proceed.set()
            if not activation.done():
                activation.cancel()
                await asyncio.gather(activation, return_exceptions=True)


@pytest.mark.parametrize("backend", ["memory", "postgres"])
@pytest.mark.parametrize("fault", [False, True])
async def test_status_queue_isolation_and_atomic_projection(backend, fault, monkeypatch):
    async with projection_harness(backend, notifications=True) as h:
        case = await receipt_case(h)
        account = case.obligation.account_id
        if h.pool is None:
            old = InMemoryReportingStatusOutbox(h.store)
        else:
            from adcp_reporting_storage.outbox.status_pg import PgReportingStatusOutbox

            old = PgReportingStatusOutbox(pool=h.pool)
        assert await old.list_events(account_id=account) == ()
        original_readiness = await h.queue()
        await h.projection.activate(account_id=account)
        assert await h.projection.outbox.list_events(account_id=account) == ()
        await h.store.ingest_receipt_batch(request_for(case), caller=case.binding.principal)
        before = await h.image()
        if fault:
            if h.pool is None:
                original = h.projection._enqueue_status

                def fail(event):
                    original(event)
                    raise RuntimeError("injected status enqueue failure")

                method = "_enqueue_status"
            else:
                original = h.projection._enqueue_status_on

                async def fail(connection, event):
                    await original(connection, event)
                    raise RuntimeError("injected status enqueue failure")

                method = "_enqueue_status_on"
            with monkeypatch.context() as patch:
                patch.setattr(h.projection, method, fail)
                with pytest.raises(RuntimeError, match="injected status enqueue failure"):
                    await h.projection.project_one(account_id=account)
            assert await h.image() == before
        turn = await h.projection.project_one(account_id=account)
        assert turn.did_work and turn.events > 0
        events = await h.projection.outbox.list_events(account_id=account)
        assert len(events) == turn.events
        assert all(e.notification_type == "reporting.status_changed" for e in events)
        assert await old.list_events(account_id=account) == ()
        production_operation_1 = await old.claim_expansion(
            account_id=account, now=h.clock(), lease_seconds=30
        )
        assert production_operation_1 is None
        assert await h.queue() == original_readiness
        # Persist a real expansion lease, then verify a competing incarnation
        # cannot claim it and a separately constructed new outbox resumes it.
        current = h.projection.outbox
        lease = await current.claim_expansion(account_id=account, now=h.clock(), lease_seconds=30)
        assert lease is not None
        restarted = type(current)(h.store) if h.pool is None else type(current)(pool=h.pool)
        await restarted.complete_expansion(lease, (), now=h.clock())
        assert await current.list_events(account_id=account) == events
        assert await h.queue() == original_readiness
        await h.store.ingest_receipt_batch(request_for(case), caller=case.binding.principal)
        production_operation_2 = await h.projection.project_one(account_id=account)
        assert not (production_operation_2).did_work
        assert await current.list_events(account_id=account) == events


@pytest.mark.parametrize("backend", ["memory", "postgres"])
@pytest.mark.parametrize(
    ("empty", "finality", "concurrent_issue", "overdue", "expected_events"),
    [
        pytest.param(True, "snapshot", False, False, 0, id="empty-first-snapshot"),
        pytest.param(True, "snapshot", True, False, 2, id="empty-first-snapshot-with-issue"),
        pytest.param(False, "snapshot", False, False, 2, id="non-empty-first-snapshot"),
        pytest.param(True, "official", False, False, 2, id="empty-first-official"),
        pytest.param(True, "snapshot", False, True, 2, id="empty-first-snapshot-recovery"),
    ],
)
async def test_first_revision_status_notification_vectors(
    backend, empty, finality, concurrent_issue, overdue, expected_events
):
    async with projection_harness(backend, notifications=True) as h:
        obligation = await _projection_without_revision(h, overdue=overdue)
        revision, rows = _revision(obligation, empty=empty, finality=finality)
        async with h.store.transaction():
            await h.store.commit_revision(revision, rows)
            if concurrent_issue:
                await h.store.ensure_issue_opened(
                    account_id=obligation.account_id,
                    consumer_id="buyer",
                    issue_key="concurrent-provider-issue",
                    observed_at=h.clock(),
                    status_scope=ReportingStatusScope.for_obligation(obligation),
                )

        turn = await h.projection.project_one(account_id=obligation.account_id)

        assert turn.did_work and turn.events == expected_events
        assert len(await _events(h, obligation.account_id)) == expected_events
        if empty and finality == "snapshot" and not concurrent_issue and not overdue:
            checkpoints = await h.projection.checkpoints(account_id=obligation.account_id)
            assert {checkpoint.generation for checkpoint in checkpoints} == {2}


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_empty_non_first_snapshot_status_change_fires(backend):
    async with projection_harness(backend, notifications=True) as h:
        h.clock.now = END
        config = configuration()
        await h.store.put_configuration(config)
        obligation = await h.store.commit_obligation(obligation_for(config))
        first, first_rows = _revision(obligation, empty=False, suffix="first")
        await h.store.commit_revision(first, first_rows)
        await h.store.set_revision_readable(
            account_id=obligation.account_id,
            reporting_revision_id=first.reporting_revision_id,
            readable=False,
        )
        await h.projection.activate(account_id=obligation.account_id)
        later, later_rows = _revision(obligation, empty=True, suffix="later")
        later = replace(later, supersedes_reporting_revision_id=first.reporting_revision_id)

        await h.store.commit_revision(later, later_rows)
        turn = await h.projection.project_one(account_id=obligation.account_id)

        assert turn.did_work and turn.events == 2
        events = await _events(h, obligation.account_id)
        assert len(events) == 2
        assert {event.cause.previous_health for event in events} == {"action_required"}


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_empty_first_snapshot_retry_preserves_firstness(backend, monkeypatch):
    async with projection_harness(backend, notifications=True) as h:
        obligation = await _projection_without_revision(h)
        revision, rows = _revision(obligation, empty=True)
        await h.store.commit_revision(revision, rows)

        with monkeypatch.context() as patch:
            if backend == "memory":
                original = h.projection._apply_value

                def fail(*args, **kwargs):
                    original(*args, **kwargs)
                    raise RuntimeError("injected projection failure")

            else:
                original = h.projection._commit_prepared_status_on

                async def fail(*args, **kwargs):
                    await original(*args, **kwargs)
                    raise RuntimeError("injected projection failure")

            patch.setattr(
                h.projection,
                "_apply_value" if backend == "memory" else "_commit_prepared_status_on",
                fail,
            )
            with pytest.raises(RuntimeError, match="injected projection failure"):
                await h.projection.project_one(account_id=obligation.account_id)

        turn = await h.projection.project_one(account_id=obligation.account_id)

        assert turn.did_work and turn.events == 0
        assert await _events(h, obligation.account_id) == ()
        checkpoints = await h.projection.checkpoints(account_id=obligation.account_id)
        assert {checkpoint.generation for checkpoint in checkpoints} == {2}
