"""Real PostgreSQL contention, rollback, fenced reacquisition, and retry limits."""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta

import pytest
from adcp_reporting_storage import PgReportingLedgerStore, PgReportingMaterializerStore

from adcp.reporting.ledger import LedgerConflictError, ProducerOfferings, ReportingProducer
from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller

from ._generation_support import (
    START,
    UncalledSource,
    configuration,
    isolated_reporting_pool,
    obligation_for,
    revision_for,
)
from ._production_support import production_harness
from .test_reporting_notification_outbox import statement
from .test_reporting_production_lock_order import source_turn
from .test_reporting_publication_time import public_outcome, setup


def producer(store):
    # No elapsed source period: every observable write is real lease bookkeeping.
    return ReportingProducer(
        source=UncalledSource(), store=store, offerings=ProducerOfferings(), clock=lambda: START
    )


@asynccontextmanager
async def lock_limit(pool, monkeypatch, value, *, setting="lock_timeout"):
    assert setting in {"lock_timeout", "statement_timeout"}
    checkout = pool.connection

    @asynccontextmanager
    async def connection(*args, **kwargs):
        async with checkout(*args, **kwargs) as connection:
            previous = (await (await connection.execute(f"SHOW {setting}")).fetchone())[0]
            await connection.execute("SELECT set_config(%s,%s,false)", (setting, value))
            try:
                yield connection
            finally:
                assert (await (await connection.execute(f"SHOW {setting}")).fetchone()) == (value,)
                await connection.execute("SELECT set_config(%s,%s,false)", (setting, previous))

    with monkeypatch.context() as patch:
        patch.setattr(pool, "connection", connection)
        yield


async def wait_for_blocker(connection, worker, blocked_by):
    for _ in range(300):
        pid = worker()
        if pid is not None:
            row = await (
                await connection.execute("SELECT %s=ANY(pg_blocking_pids(%s))", (blocked_by, pid))
            ).fetchone()
            if row[0]:
                return
        await asyncio.sleep(0.01)
    pytest.fail("the real PostgreSQL operation did not reach its expected lock wait")


@pytest.mark.parametrize("configured, effective", [("0", "5s"), ("10s", "5s"), ("5ms", "5ms")])
async def test_transaction_local_lock_cap_covers_advisory_and_skip_locked(
    configured, effective, monkeypatch
):
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingMaterializerStore(pool=pool)
        await store.create_schema()
        seen = []
        execute = psycopg.AsyncConnection.execute

        async def observe(connection, query, *args, **kwargs):
            if isinstance(query, str) and (
                query.startswith("SELECT pg_advisory_xact_lock(hashtext(%s))")
                or query.startswith("UPDATE reporting_configurations SET lease_worker_id")
            ):
                value = await (await execute(connection, "SHOW lock_timeout")).fetchone()
                seen.append(("SKIP LOCKED" in query, value[0]))
            return await execute(connection, query, *args, **kwargs)

        async with lock_limit(pool, monkeypatch, configured):
            with monkeypatch.context() as patch:
                patch.setattr(psycopg.AsyncConnection, "execute", observe)
                await store.put_configuration(configuration())
                lease = await store.lease_period_close(worker_id="cap", now=START, lease_seconds=60)
                assert lease is not None
                await store.release_period_close(lease, worker_id="cap")
        assert (False, effective) in seen and (True, effective) in seen
        assert all(value == effective for _, value in seen)


@pytest.mark.parametrize("held", ["account", "relation"])
async def test_default_lock_wait_is_bounded_and_rolls_back(held):
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingMaterializerStore(pool=pool)
        await store.create_schema()
        config = configuration()
        await store.put_configuration(config)
        async with pool.connection() as blocker, blocker.transaction():
            if held == "account":
                await blocker.execute(
                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                    (config.account_id,),
                )
                operation = store.put_configuration(config)
            else:
                # SKIP LOCKED cannot skip this relation lock, even for sampling.
                await blocker.execute(
                    "LOCK TABLE reporting_configurations IN ACCESS EXCLUSIVE MODE"
                )
                operation = store.lease_period_close(
                    worker_id="blocked", now=START, lease_seconds=60
                )
            with pytest.raises(psycopg.errors.LockNotAvailable):
                await asyncio.wait_for(operation, 8)
        assert await store.list_configurations(
            caller=OwnershipCaller(config.account_id, config.consumer_id)
        ) == (config,)
        turn = await asyncio.wait_for(producer(store).run_worker(), 3)
        assert turn.leased is not None
        async with pool.connection() as connection:
            assert await (
                await connection.execute(
                    "SELECT lease_worker_id,lease_expires_at FROM reporting_configurations"
                )
            ).fetchone() == (None, None)


@pytest.mark.parametrize("publication", ["obligation", "revision", "source", "inline_source"])
@pytest.mark.parametrize("timeout", ["lock_timeout", "statement_timeout"])
async def test_producer_keeps_account_lock_queue_position(publication, timeout, monkeypatch):
    from adcp_reporting_storage.inline_storage import PgReportingSealStore
    from adcp_reporting_storage.migrations import migrate

    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()
        seals = None
        if publication == "inline_source":
            await migrate(pool)
            seals = PgReportingSealStore(pool=pool)
            await seals.create_schema()
        config = configuration()
        await store.put_configuration(config)
        obligation = obligation_for(config)
        if publication == "revision":
            await store.commit_obligation(obligation)
            revision, rows = revision_for(obligation)

        async def publish():
            if publication == "obligation":
                return await store.commit_agent_obligation(config, obligation)
            if publication == "revision":
                return await store.commit_revision(revision, rows)
            async with store.source_publication(config.account_id, seals=seals):
                return True

        async with lock_limit(pool, monkeypatch, "30ms", setting=timeout):
            async with pool.connection() as blocker, blocker.transaction():
                await blocker.execute(
                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                    (config.account_id,),
                )
                pending = asyncio.create_task(publish())
                await asyncio.sleep(0.1)
                assert not pending.done()
            assert await asyncio.wait_for(pending, 3)


@pytest.mark.parametrize("operation", ["reserve", "observation"])
@pytest.mark.parametrize("timeout", ["lock_timeout", "statement_timeout"])
async def test_provisional_producer_keeps_account_lock_queue_position(
    operation, timeout, monkeypatch
):
    from tests.test_reporting_provisional_observations import latest
    from tests.test_reporting_settling import _capabilities, _harness, _revisions

    async with isolated_reporting_pool(autocommit=True) as pool:
        producer, store, _, _ = await _harness(
            _capabilities(restatement_window=None),
            store_factory=lambda clock: PgReportingLedgerStore(pool=pool, clock=clock),
        )
        await producer.run_worker()
        observation = await latest(store)
        (revision,) = await _revisions(store)
        rows = await store.read_revision_rows(
            account_id=revision.account_id, reporting_revision_id=revision.reporting_revision_id
        )

        async def publish():
            if operation == "reserve":
                return await store.reserve_provisional_acquisition(observation.acquisition)
            return await store.commit_provisional_observation(observation, revision, rows.rows)

        async with lock_limit(pool, monkeypatch, "30ms", setting=timeout):
            async with pool.connection() as blocker, blocker.transaction():
                await blocker.execute(
                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                    (observation.acquisition.account_id,),
                )
                pending = asyncio.create_task(publish())
                await asyncio.sleep(0.1)
                assert not pending.done()
            await asyncio.wait_for(pending, 3)


async def test_provisional_producer_lock_wait_is_bounded():
    psycopg = pytest.importorskip("psycopg")
    from tests.test_reporting_provisional_observations import latest
    from tests.test_reporting_settling import _capabilities, _harness

    async with isolated_reporting_pool(autocommit=True) as pool:
        producer, store, _, _ = await _harness(
            _capabilities(restatement_window=None),
            store_factory=lambda clock: PgReportingLedgerStore(
                pool=pool, clock=clock, producer_lock_timeout=timedelta(milliseconds=100)
            ),
        )
        await producer.run_worker()
        acquisition = (await latest(store)).acquisition

        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute(
                "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                (acquisition.account_id,),
            )
            with pytest.raises(psycopg.errors.LockNotAvailable):
                await asyncio.wait_for(store.reserve_provisional_acquisition(acquisition), 2)
        assert await store.reserve_provisional_acquisition(acquisition) == acquisition


@pytest.mark.parametrize("operation", ["reserve", "observation"])
async def test_caller_owned_provisional_publication_keeps_its_lock_timeout(operation, monkeypatch):
    psycopg = pytest.importorskip("psycopg")
    from tests.test_reporting_provisional_observations import latest
    from tests.test_reporting_settling import _capabilities, _harness, _revisions

    async with isolated_reporting_pool(autocommit=True) as pool:
        producer, store, _, _ = await _harness(
            _capabilities(restatement_window=None),
            store_factory=lambda clock: PgReportingLedgerStore(pool=pool, clock=clock),
        )
        await producer.run_worker()
        observation = await latest(store)
        (revision,) = await _revisions(store)
        rows = await store.read_revision_rows(
            account_id=revision.account_id, reporting_revision_id=revision.reporting_revision_id
        )
        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute(
                "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                (observation.acquisition.account_id,),
            )
            async with lock_limit(pool, monkeypatch, "30ms"):
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    async with store.transaction():
                        if operation == "reserve":
                            await store.reserve_provisional_acquisition(observation.acquisition)
                        else:
                            await store.commit_provisional_observation(
                                observation, revision, rows.rows
                            )


@pytest.mark.parametrize("publication", ["obligation", "revision", "source"])
async def test_caller_owned_publication_keeps_its_lock_timeout(publication, monkeypatch):
    psycopg = pytest.importorskip("psycopg")

    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()
        config = configuration()
        await store.put_configuration(config)
        obligation = obligation_for(config)
        if publication == "revision":
            await store.commit_obligation(obligation)
            revision, rows = revision_for(obligation)

        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute(
                "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                (config.account_id,),
            )
            async with lock_limit(pool, monkeypatch, "30ms"):
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    async with store.transaction():
                        if publication == "obligation":
                            await store.commit_agent_obligation(config, obligation)
                        elif publication == "revision":
                            await store.commit_revision(revision, rows)
                        else:
                            async with store.source_publication(config.account_id):
                                pass


async def test_stuck_account_holder_retries_without_blocking_other_configurations():
    psycopg = pytest.importorskip("psycopg")
    from adcp.reporting.fixtures import redacted_capabilities
    from adcp.reporting.ledger import WorkerTurn
    from adcp.reporting.service import ReliableReportingService
    from adcp.reporting.testing import ScriptedReportingAdapter
    from tests.test_reliable_reporting_service import (
        NOW,
        _account_context,
        _capability_offering,
        _configuration,
        _rows,
    )

    first_failed = asyncio.Event()
    other_finished = asyncio.Event()
    retry_finished = asyncio.Event()
    failed = _configuration(account_id="account-a")
    other = _configuration(account_id="account-b")
    obligation = obligation_for(failed)
    other_obligation = obligation_for(other)
    attempts = 0

    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool, producer_lock_timeout=timedelta(milliseconds=100))
        await store.create_schema()

        async def capture(_component: str, error: BaseException) -> None:
            if isinstance(error, psycopg.errors.LockNotAvailable):
                first_failed.set()

        service = ReliableReportingService(
            store=store,
            account_context=_account_context,
            clock=lambda: NOW,
            worker_interval=timedelta(hours=1),
            worker_error_handler=capture,
        )
        service.sources.register(
            "gam",
            ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)]),
            capability_offerings=[_capability_offering("gam")],
        )
        await service.configure(failed)
        await service.configure(other)
        await service.initialize()

        async def contested(*args, **kwargs) -> WorkerTurn:
            nonlocal attempts
            attempts += 1
            await store.commit_agent_obligation(failed, obligation)
            retry_finished.set()
            return WorkerTurn()

        async def unaffected(*args, **kwargs) -> WorkerTurn:
            await store.commit_agent_obligation(other, other_obligation)
            other_finished.set()
            return WorkerTurn()

        service._bindings[failed.generation_key].producer.run_configuration = contested
        service._bindings[other.generation_key].producer.run_configuration = unaffected
        try:
            async with pool.connection() as blocker, blocker.transaction():
                await blocker.execute(
                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                    (failed.account_id,),
                )
                await service.start()
                await asyncio.wait_for(first_failed.wait(), 5)
                await asyncio.wait_for(other_finished.wait(), 5)
                assert failed.generation_key in service._lock_retry_tasks
                assert not retry_finished.is_set()
                assert (
                    await store.get_obligation(
                        account_id=other.account_id,
                        reporting_obligation_id=other_obligation.reporting_obligation_id,
                    )
                    == other_obligation
                )
                assert (
                    await store.get_obligation(
                        account_id=failed.account_id,
                        reporting_obligation_id=obligation.reporting_obligation_id,
                    )
                    is None
                )
            await asyncio.wait_for(retry_finished.wait(), 10)
            assert attempts >= 2
            assert (
                await store.get_obligation(
                    account_id=failed.account_id,
                    reporting_obligation_id=obligation.reporting_obligation_id,
                )
                == obligation
            )
        finally:
            await service.close()


async def test_cancelled_producer_wait_rolls_back_and_releases_connection():
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()
        config = configuration()
        await store.put_configuration(config)
        obligation = obligation_for(config)
        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute(
                "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                (config.account_id,),
            )
            pending = asyncio.create_task(store.commit_agent_obligation(config, obligation))
            await asyncio.sleep(0.1)
            assert not pending.done()
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(pending, 3)
        async with pool.connection() as connection:
            count = await (
                await connection.execute("SELECT count(*) FROM reporting_obligations")
            ).fetchone()
            assert count == (0,)
        assert await asyncio.wait_for(store.commit_agent_obligation(config, obligation), 3)


async def test_large_account_publication_progresses_after_status_settlement(monkeypatch):
    from adcp_reporting_storage.ledger import status_snapshot
    from adcp_reporting_storage.migrations import migrate

    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool, notifications=True)
        await store.create_schema()
        await migrate(pool)
        config = configuration()
        for index in range(347):
            current = config if index == 0 else replace(config, delivery_config_id=f"daily-{index}")
            await store.put_configuration(current)
        obligation = obligation_for(config)
        await store.commit_obligation(obligation)
        first_status = statement(obligation)
        await store.record_consumer_status(first_status)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO reporting_consumer_statuses"
                " SELECT (jsonb_populate_record(NULL::reporting_consumer_statuses,"
                " to_jsonb(s) || jsonb_build_object("
                " 'reporting_status_id', 'bulk-' || g::text,"
                " 'period_start', s.period_start + g * interval '1 hour',"
                " 'period_end', s.period_end + g * interval '1 hour',"
                " 'reporting_obligation_id', NULL))).*"
                " FROM reporting_consumer_statuses s CROSS JOIN generate_series(1,411) g"
                " WHERE s.reporting_status_id = %s",
                (first_status.reporting_status_id,),
            )
            counts = await (
                await connection.execute(
                    "SELECT (SELECT count(*) FROM reporting_configurations),"
                    " (SELECT count(*) FROM reporting_consumer_statuses)"
                )
            ).fetchone()
            assert counts == (347, 412)

        entered, release = asyncio.Event(), asyncio.Event()
        original = status_snapshot.settle_snapshot_on
        holder_pid = None

        async def settle(*args, **kwargs):
            nonlocal holder_pid
            holder_pid = args[1].info.backend_pid
            entered.set()
            await release.wait()
            return await original(*args, **kwargs)

        revision, rows = revision_for(obligation)
        second_status = replace(
            first_status,
            reporting_status_id="consumer-status-buyer-second",
            supersedes_reporting_status_id=first_status.reporting_status_id,
        )
        monkeypatch.setattr(status_snapshot, "settle_snapshot_on", settle)
        status_work = asyncio.create_task(store.record_consumer_status(second_status))
        try:
            await asyncio.wait_for(entered.wait(), 15)
            snapshot = await asyncio.wait_for(
                store.read_status_snapshot(
                    caller=OwnershipCaller(config.account_id, config.consumer_id)
                ),
                15,
            )
            assert len(snapshot.configurations) == 347
            assert len(snapshot.statuses) == 412
            publisher_pid = None
            lock_account = PgReportingLedgerStore._lock_account

            async def observe_lock(connection, *args, **kwargs):
                nonlocal publisher_pid
                if asyncio.current_task() is publication:
                    publisher_pid = connection.info.backend_pid
                return await lock_account(connection, *args, **kwargs)

            monkeypatch.setattr(PgReportingLedgerStore, "_lock_account", staticmethod(observe_lock))
            publication = asyncio.create_task(store.commit_revision(revision, rows))
            async with pool.connection() as check:
                await wait_for_blocker(check, lambda: publisher_pid, holder_pid)
            assert not publication.done()
        finally:
            release.set()
        await asyncio.wait_for(status_work, 30)
        assert (await asyncio.wait_for(publication, 30)).reporting_revision_id == (
            revision.reporting_revision_id
        )
        assert (await store.commit_revision(revision, rows)).reporting_revision_id == (
            revision.reporting_revision_id
        )
        async with pool.connection() as connection:
            changes = await (
                await connection.execute(
                    "SELECT record_kind, record_id, seq FROM reporting_ledger_changes"
                    " WHERE account_id=%s AND record_kind IN ('consumer_status', 'revision')"
                    " ORDER BY seq",
                    (config.account_id,),
                )
            ).fetchall()
        assert changes[-1][:2] == ("revision", revision.reporting_revision_id)
        assert sum(kind == "revision" for kind, _, _ in changes) == 1
        assert len({seq for _, _, seq in changes}) == len(changes)


@pytest.mark.parametrize("marker_available", [True, False])
async def test_inline_seal_reports_only_lock_contention_as_retryable(monkeypatch, marker_available):
    from adcp_reporting_storage.inline_storage import PgReportingSealStore
    from adcp_reporting_storage.migrations import migrate
    from adcp_reporting_storage.outbox.status_pg import PgStatusNotificationStore

    from adcp.reporting.inline_storage import InlineStorageError, _InlineStorageLockContentionError

    if not marker_available:
        from adcp.reporting import inline_storage as sdk_inline_storage

        monkeypatch.delattr(sdk_inline_storage, "_InlineStorageLockContentionError")

    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool, notifications=True)
        await store.create_schema()
        await migrate(pool)
        await PgStatusNotificationStore(store).create_schema()
        seals = PgReportingSealStore(pool=pool)
        await seals.create_schema()
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO reporting_status_accounts (account_id) VALUES (%s)", ("acct_a",)
            )
        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute(
                "SELECT 1 FROM reporting_status_accounts WHERE account_id=%s FOR UPDATE",
                ("acct_a",),
            )
            async with lock_limit(pool, monkeypatch, "30ms"):
                with pytest.raises(InlineStorageError) as caught:
                    async with store.source_publication("acct_a", seals=seals):
                        pass
        assert caught.value.code == "RESOURCE_UNAVAILABLE"
        if marker_available:
            assert isinstance(caught.value, _InlineStorageLockContentionError)
        else:
            assert type(caught.value) is InlineStorageError
        assert caught.value.__context__ is None


async def test_inline_seal_acquires_account_before_table_locks(monkeypatch):
    from adcp_reporting_storage.inline_storage import PgReportingSealStore
    from adcp_reporting_storage.migrations import migrate
    from adcp_reporting_storage.outbox.status_pg import PgStatusNotificationStore

    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool, notifications=True)
        await store.create_schema()
        await migrate(pool)
        await PgStatusNotificationStore(store).create_schema()
        seals = PgReportingSealStore(pool=pool)
        await seals.create_schema()
        attempted_table_lock = asyncio.Event()
        execute = psycopg.AsyncConnection.execute

        async def observe(connection, query, *args, **kwargs):
            if isinstance(query, str) and query.startswith("LOCK TABLE reporting_inline_objects"):
                attempted_table_lock.set()
            return await execute(connection, query, *args, **kwargs)

        async def publication():
            async with store.source_publication("acct_a", seals=seals):
                return True

        with monkeypatch.context() as patch:
            patch.setattr(psycopg.AsyncConnection, "execute", observe)
            async with pool.connection() as blocker, blocker.transaction():
                await blocker.execute("LOCK TABLE reporting_inline_seals IN ACCESS EXCLUSIVE MODE")
                pending = asyncio.create_task(publication())
                await asyncio.wait_for(attempted_table_lock.wait(), 5)
                async with pool.connection() as probe, probe.transaction():
                    available = await (
                        await probe.execute(
                            "SELECT pg_try_advisory_xact_lock(hashtext('adcp.reporting:acct_a'))"
                        )
                    ).fetchone()
                    assert available == (False,)
            assert await asyncio.wait_for(pending, 5)


@pytest.mark.parametrize("caller_transaction, attempts", [(False, 3), (True, 1)])
async def test_lock_timeout_retries_are_bounded_and_outer_transaction_stays_owned(
    caller_transaction, attempts, monkeypatch
):
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingMaterializerStore(pool=pool)
        await store.create_schema()
        await store.put_configuration(configuration())
        failures = []
        execute = psycopg.AsyncConnection.execute

        async def observe(connection, query, *args, **kwargs):
            try:
                return await execute(connection, query, *args, **kwargs)
            except psycopg.errors.LockNotAvailable:
                failures.append(connection.info.backend_pid)
                raise

        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute("LOCK TABLE reporting_configurations IN ACCESS EXCLUSIVE MODE")
            async with lock_limit(pool, monkeypatch, "30ms"):
                with monkeypatch.context() as patch:
                    patch.setattr(psycopg.AsyncConnection, "execute", observe)
                    with pytest.raises(psycopg.errors.LockNotAvailable):
                        if caller_transaction:

                            async def run_in_owned_transaction():
                                async with store.transaction():
                                    await producer(store).run_worker()

                            # Python 3.10 wait_for creates a child Task. The
                            # transaction and worker must share that Task.
                            await asyncio.wait_for(run_in_owned_transaction(), 3)
                        else:
                            await asyncio.wait_for(producer(store).run_worker(), 3)
        assert len(failures) == attempts
        assert (await producer(store).run_worker()).leased is not None


@pytest.mark.parametrize("competitor_wins", [False, True])
async def test_real_deadlock_rolls_back_before_retry_and_cannot_steal_a_new_lease(
    competitor_wins, monkeypatch
):
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingMaterializerStore(pool=pool)
        await store.create_schema()
        config = configuration()
        await store.put_configuration(config)
        first = await store.lease_period_close(worker_id="seed-rank", now=START, lease_seconds=60)
        assert first is not None
        await store.release_period_close(first, worker_id="seed-rank")
        async with pool.connection() as connection:
            original_rank = await (
                await connection.execute("SELECT * FROM adcp_reporting_configuration_lease_turns")
            ).fetchall()
        locked, cycle, retrying, resume = (asyncio.Event() for _ in range(4))
        pids, failures = {}, []
        worker = None
        execute = psycopg.AsyncConnection.execute

        async def observe(connection, query, *args, **kwargs):
            if asyncio.current_task() is worker:
                pids["worker"] = connection.info.backend_pid
                if isinstance(query, str) and query.startswith("SELECT c.account_id") and failures:
                    retrying.set()
                    await asyncio.wait_for(resume.wait(), 5)
                if isinstance(query, str) and query.startswith(
                    "INSERT INTO adcp_reporting_configuration_lease_turns"
                ):
                    # Select the worker as the real server-detected victim; the
                    # blocker keeps PostgreSQL's normal, longer detection timer.
                    await execute(connection, "SET LOCAL deadlock_timeout = '50ms'")
            try:
                return await execute(connection, query, *args, **kwargs)
            except psycopg.errors.DeadlockDetected:
                failures.append(connection.info.backend_pid)
                raise

        async def conflicting_writer():
            async with pool.connection() as connection, connection.transaction():
                pids["blocker"] = connection.info.backend_pid
                await connection.execute(
                    "SELECT 1 FROM adcp_reporting_configuration_lease_turns FOR UPDATE"
                )
                locked.set()
                await asyncio.wait_for(cycle.wait(), 5)
                await connection.execute(
                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                    (config.account_id,),
                )

        with monkeypatch.context() as patch:
            patch.setattr(psycopg.AsyncConnection, "execute", observe)
            blocker = asyncio.create_task(conflicting_writer())
            winner = None
            try:
                await asyncio.wait_for(locked.wait(), 5)
                worker = asyncio.create_task(producer(store).run_worker())
                async with pool.connection() as observer:
                    await wait_for_blocker(observer, lambda: pids.get("worker"), pids["blocker"])
                victim = pids["worker"]
                cycle.set()
                await asyncio.wait_for(blocker, 5)
                await asyncio.wait_for(retrying.wait(), 5)
                assert failures == [victim]
                async with pool.connection() as connection:
                    # The cancelled acquisition committed neither lease nor rank.
                    assert await (
                        await connection.execute(
                            "SELECT lease_worker_id,lease_expires_at FROM reporting_configurations"
                        )
                    ).fetchone() == (None, None)
                    assert (
                        await (
                            await connection.execute(
                                "SELECT * FROM adcp_reporting_configuration_lease_turns"
                            )
                        ).fetchall()
                        == original_rank
                    )
                if competitor_wins:
                    winner = await store.lease_period_close(
                        worker_id="winner", now=START, lease_seconds=60
                    )
                    assert winner is not None
                resume.set()
                turn = await asyncio.wait_for(worker, 5)
                assert (turn.leased is None) == competitor_wins
                if winner is not None:
                    async with pool.connection() as connection:
                        assert await (
                            await connection.execute(
                                "SELECT lease_worker_id,lease_expires_at"
                                " FROM reporting_configurations"
                            )
                        ).fetchone() == ("winner", winner.lease_expires_at)
                    await store.release_period_close(winner, worker_id="winner")
            finally:
                cycle.set()
                resume.set()
                tasks = [task for task in (blocker, worker) if task is not None]
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        assert (await producer(store).run_worker()).leased is not None


async def test_production_lease_skips_a_locked_configuration_without_advancing_its_rank(tmp_path):
    async with production_harness("postgres", tmp_path / "destination.sqlite", periods=1) as h:
        await h.production.activate(account_id=h.item.config.account_id)
        async with h.pool.connection() as blocker, blocker.transaction():
            before = await (
                await blocker.execute("SELECT * FROM adcp_reporting_configuration_lease_turns")
            ).fetchall()
            await blocker.execute("SELECT 1 FROM reporting_configurations FOR UPDATE")
            turn = await asyncio.wait_for(source_turn(h.production), 3)
            assert turn.leased is None
            assert (
                await (
                    await blocker.execute("SELECT * FROM adcp_reporting_configuration_lease_turns")
                ).fetchall()
                == before
            )
        assert (await asyncio.wait_for(source_turn(h.production), 5)).leased is not None


async def test_cancelled_work_transaction_releases_and_reacquires_before_publication(
    tmp_path, monkeypatch
):
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()
        config, source, reader, _, factory = await setup(store, tmp_path / "source")
        failed, unlock, locked = (asyncio.Event() for _ in range(3))
        failures, leases = [], []
        execute = psycopg.AsyncConnection.execute

        async def observe(connection, query, *args, **kwargs):
            try:
                result = await execute(connection, query, *args, **kwargs)
            except psycopg.errors.LockNotAvailable:
                failures.append(connection.info.backend_pid)
                failed.set()
                raise
            if isinstance(query, str) and query.startswith(
                "UPDATE reporting_configurations SET lease_worker_id = %s"
            ):
                leases.append(connection.info.backend_pid)
            return result

        async def blocking_writer():
            async with pool.connection() as connection, connection.transaction():
                await connection.execute(
                    "LOCK TABLE reporting_obligations IN ACCESS EXCLUSIVE MODE"
                )
                locked.set()
                await asyncio.wait_for(unlock.wait(), 5)

        async with lock_limit(pool, monkeypatch, "100ms"):
            with monkeypatch.context() as patch:
                patch.setattr(psycopg.AsyncConnection, "execute", observe)
                blocker = asyncio.create_task(blocking_writer())
                worker = None
                try:
                    await asyncio.wait_for(locked.wait(), 5)
                    worker = asyncio.create_task(factory().run_worker())
                    await asyncio.wait_for(failed.wait(), 5)
                    unlock.set()
                    await asyncio.wait_for(blocker, 5)
                    turn = await asyncio.wait_for(worker, 5)
                finally:
                    unlock.set()
                    tasks = [task for task in (blocker, worker) if task is not None]
                    for task in tasks:
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        assert len(failures) == 1 and len(leases) == 2
        assert len(turn.obligations_committed) == len(turn.revisions_committed) == 1
        assert len(source.executions) == reader.calls == 1
        outcome = await public_outcome(store, config)
        assert outcome.definitive
        assert len(outcome.ledger.revisions) == 1
        assert not (await factory().run_worker()).revisions_committed
        assert len(source.executions) == 1
        assert (await public_outcome(store, config)).ledger.revisions == outcome.ledger.revisions


@pytest.mark.parametrize("kind", ["conflict", "unknown", "cancel", "release_exhausted"])
async def test_non_lock_failure_is_not_retried_or_masked_by_release_contention(kind, monkeypatch):
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingMaterializerStore(pool=pool)
        await store.create_schema()
        await store.put_configuration(configuration())
        worker = producer(store)
        error = {
            "conflict": LedgerConflictError("REVISION_IMMUTABLE", "changed content"),
            "unknown": RuntimeError("not a retryable database failure"),
            "cancel": asyncio.CancelledError(),
            "release_exhausted": None,
        }[kind]
        calls, releases = [], []
        release = store.release_period_close

        async def fail_work(*args, **kwargs):
            calls.append(1)
            if error is not None:
                raise error

        async def fail_release(lease, **kwargs):
            releases.append(lease)
            raise psycopg.errors.LockNotAvailable()

        with monkeypatch.context() as patch:
            patch.setattr(worker, "_close_elapsed_periods", fail_work)
            patch.setattr(store, "release_period_close", fail_release)
            with pytest.raises(
                type(error) if error is not None else psycopg.errors.LockNotAvailable
            ) as raised:
                await worker.run_worker()
            if error is not None:
                assert raised.value is error
        assert len(calls) == 1 and len(releases) == 3
        assert len(set(releases)) == 1
        await release(releases[0], worker_id=worker._worker_id)
