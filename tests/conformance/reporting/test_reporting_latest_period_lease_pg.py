"""A period claim is exclusive across producer processes."""

from __future__ import annotations

import asyncio
import gc
import weakref
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from adcp.reporting.fixtures import OFFICIAL_OFFERING_ID
from adcp.reporting.ledger import LedgerConflictError, ReportingScheduleSpec, derive_period
from adcp.reporting.source import (
    ReportingSourceCapabilitiesV1,
    reporting_source_capabilities_sha256_v1,
)
from tests.test_reporting_producer_retry import FailingSource, producer
from tests.test_reporting_producer_retry import configuration as producer_configuration

from ._generation_support import (
    configuration,
    isolated_reporting_pool,
    obligation_for,
    revision_for,
)


def _subday_source() -> FailingSource:
    source = FailingSource(code="PARTIAL_RESULT")
    payload = source.capabilities.model_dump(mode="json")
    for offering in payload["offerings"]:
        if offering["offering_id"] == OFFICIAL_OFFERING_ID:
            offering["windowing"]["minimum_window"] = "PT5M"
    payload["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(payload)
    source.capabilities = ReportingSourceCapabilitiesV1.model_validate(payload)
    return source


async def test_inherited_period_lease_releases_pool_after_exit() -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    async def create_child() -> (
        tuple[asyncio.Task[None], asyncio.Event, weakref.ReferenceType[Any]]
    ):
        released = asyncio.Event()

        async def child() -> None:
            await released.wait()

        async with isolated_reporting_pool(max_size=1) as pool:
            store = PgReportingLedgerStore(pool=pool)
            await store.create_schema()
            pool_ref = weakref.ref(pool)
            config = configuration()
            period = obligation_for(config).period
            async with store.lease_reporting_period(config, period) as acquired:
                assert acquired
                inherited = asyncio.create_task(child())
        return inherited, released, pool_ref

    inherited, released, pool_ref = await create_child()
    try:
        gc.collect()
        assert not inherited.done()
        assert pool_ref() is None
    finally:
        released.set()
        await inherited


async def test_period_claim_is_exclusive_and_released_after_cancellation() -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    async with isolated_reporting_pool() as pool:
        first = PgReportingLedgerStore(pool=pool)
        second = PgReportingLedgerStore(pool=pool)
        await first.create_schema()
        config = configuration()
        period = obligation_for(config).period
        entered = asyncio.Event()
        remain = asyncio.Event()

        async def hold() -> None:
            async with first.lease_reporting_period(config, period) as acquired:
                assert acquired
                entered.set()
                await remain.wait()

        task = asyncio.create_task(hold())
        await entered.wait()
        async with second.lease_reporting_period(config, period) as acquired:
            assert not acquired
        next_period = derive_period(
            config.schedule, account_timezone=config.account_timezone, ordinal=1
        )
        async with second.lease_reporting_period(config, next_period) as acquired:
            assert acquired
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        async with second.lease_reporting_period(config, period) as acquired:
            assert acquired


@pytest.mark.parametrize("committed", [False, True])
@pytest.mark.parametrize("blocked_on", ["checkout", "delete"])
async def test_cancel_during_period_release_waits_for_immediate_reclaim(
    committed: bool, blocked_on: str
) -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    async with isolated_reporting_pool(max_size=1 if blocked_on == "checkout" else 2) as pool:
        first = PgReportingLedgerStore(pool=pool)
        second = PgReportingLedgerStore(pool=pool)
        await first.create_schema()
        config = configuration()
        await first.put_configuration(config)
        obligation = obligation_for(config)
        await first.commit_obligation(obligation)
        ready = asyncio.Event()
        release = asyncio.Event()

        async def publish() -> None:
            async with first.lease_reporting_period(
                config, obligation.period, lease_seconds=1500
            ) as acquired:
                assert acquired
                if committed:
                    revision, rows = revision_for(obligation, suffix="initial")
                    await first.commit_revision(revision, rows)
                ready.set()
                await release.wait()

        task = asyncio.create_task(publish())
        try:
            await asyncio.wait_for(ready.wait(), 5)
            async with pool.connection() as holder:
                if blocked_on == "delete":
                    await holder.execute(
                        "SELECT lease_key FROM adcp_reporting_period_leases FOR UPDATE"
                    )
                release.set()

                async def wait_for_contention() -> None:
                    while True:
                        if blocked_on == "checkout":
                            if pool.get_stats()["requests_waiting"]:
                                return
                        elif await (
                            await holder.execute(
                                "SELECT 1 FROM pg_stat_activity"
                                " WHERE pg_backend_pid() = ANY(pg_blocking_pids(pid))"
                            )
                        ).fetchone():
                            return
                        await asyncio.sleep(0.005)

                await asyncio.wait_for(wait_for_contention(), 5)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, 5)
        finally:
            release.set()
            await asyncio.gather(task, return_exceptions=True)

        async with second.lease_reporting_period(config, obligation.period) as acquired:
            assert acquired
            if not committed:
                revision, rows = revision_for(obligation, suffix="initial")
                await second.commit_revision(revision, rows)
        revisions = await second.list_revisions(
            account_id=obligation.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
        assert [revision.reporting_revision_id for revision in revisions] == ["rpr_acct_a_initial"]


@pytest.mark.parametrize("cancel_at", ["publication", "release", None])
async def test_period_release_failure_preserves_caller_cancellation(cancel_at: str | None) -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    async with isolated_reporting_pool(max_size=1) as pool:
        from psycopg.errors import RaiseException

        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()
        config = configuration()
        period = obligation_for(config).period
        async with pool.connection() as connection:
            await connection.execute(
                "CREATE FUNCTION reject_release() RETURNS trigger LANGUAGE plpgsql AS"
                " $$ BEGIN RAISE EXCEPTION 'period release failed'; END $$"
            )
            await connection.execute(
                "CREATE TRIGGER reject_release BEFORE DELETE ON adcp_reporting_period_leases"
                " FOR EACH ROW EXECUTE FUNCTION reject_release()"
            )

        async def publish() -> None:
            async with store.lease_reporting_period(config, period) as acquired:
                assert acquired
                if cancel_at == "publication":
                    raise asyncio.CancelledError
                if cancel_at == "release":
                    # Exit runs synchronously until it awaits the shielded transaction.
                    caller = asyncio.current_task()
                    assert caller is not None
                    asyncio.get_running_loop().call_soon(caller.cancel)

        task = asyncio.create_task(publish())
        if cancel_at is None:
            with pytest.raises(RaiseException, match="period release failed"):
                await task
        else:
            with pytest.raises(asyncio.CancelledError):
                await task
            assert task.cancelled()


async def test_expired_period_claim_rejects_stale_publication() -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    async with isolated_reporting_pool() as pool:
        first = PgReportingLedgerStore(pool=pool)
        second = PgReportingLedgerStore(pool=pool)
        await first.create_schema()
        config = configuration()
        await first.put_configuration(config)
        obligation = obligation_for(config)
        await first.commit_obligation(obligation)

        async with first.lease_reporting_period(
            config, obligation.period, lease_seconds=0.05
        ) as acquired:
            assert acquired
            await asyncio.sleep(0.1)
            async with second.lease_reporting_period(config, obligation.period) as recovered:
                assert recovered
                revision, rows = revision_for(obligation, suffix="recovered")
                await second.commit_revision(revision, rows)

            stale_revision, stale_rows = revision_for(obligation, suffix="stale")
            with pytest.raises(LedgerConflictError) as error:
                await first.commit_revision(stale_revision, stale_rows)
            assert error.value.code == "PERIOD_LEASE_LOST"

        revisions = await first.list_revisions(
            account_id=obligation.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
        assert [revision.reporting_revision_id for revision in revisions] == [
            "rpr_acct_a_recovered"
        ]


async def test_latest_period_can_publish_while_holding_the_postgres_claim() -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=timezone.utc)
    config = replace(
        producer_configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=now - timedelta(minutes=5, seconds=1),
    )
    async with isolated_reporting_pool() as pool:
        store = PgReportingLedgerStore(pool=pool)
        assert store.latest_period_batch_capacity == 7
        await store.create_schema()
        await store.put_configuration(config)
        worker = producer(
            _subday_source(),
            store,
            clock=lambda: now,
            read_jitter_window=timedelta(0),
        )

        turn = await asyncio.wait_for(worker.run_latest_closed_period(config, now=now), timeout=5)

        assert turn.latest_period is not None
        assert turn.latest_period.state == "not_ready"
        assert turn.latest_period.obligation_created_at == now
        assert turn.latest_period.period_end == datetime(2026, 11, 1, 4, 5, tzinfo=timezone.utc)


@pytest.mark.parametrize("latest", [False, True])
async def test_producer_period_claim_does_not_exhaust_a_single_connection_pool(
    latest: bool,
) -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=timezone.utc)
    config = replace(
        producer_configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=now - timedelta(minutes=5, seconds=1),
    )
    async with isolated_reporting_pool(max_size=1) as pool:
        store = PgReportingLedgerStore(pool=pool)
        assert store.latest_period_batch_capacity == 1
        await store.create_schema()
        await store.put_configuration(config)
        worker = producer(
            _subday_source(),
            store,
            clock=lambda: now,
            read_jitter_window=timedelta(0),
        )

        turn = await asyncio.wait_for(
            (
                worker.run_latest_closed_period(config, now=now)
                if latest
                else worker.run_configuration(config, now=now)
            ),
            timeout=3,
        )

        assert len(turn.obligations_committed) == 1
        assert len(turn.slices_failed) == 1


async def test_postgres_distinguishes_an_insert_from_a_replayed_obligation() -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    async with isolated_reporting_pool() as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()
        config = configuration()
        await store.put_configuration(config)
        obligation = obligation_for(config)

        first_record, first_inserted = await store.commit_obligation_with_status(obligation)
        second_record, second_inserted = await store.commit_obligation_with_status(obligation)

        assert first_record == second_record == obligation
        assert first_inserted is True
        assert second_inserted is False
