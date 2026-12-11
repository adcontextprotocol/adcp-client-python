"""A period claim is exclusive across producer processes."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from adcp.reporting.ledger import ReportingScheduleSpec, derive_period
from tests.test_reporting_producer_retry import FailingSource, producer
from tests.test_reporting_producer_retry import configuration as producer_configuration

from ._generation_support import configuration, isolated_reporting_pool, obligation_for


async def test_period_claim_is_exclusive_and_released_after_cancellation() -> None:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    async with isolated_reporting_pool() as pool:
        first = PgReportingLedgerStore(pool=pool)
        second = PgReportingLedgerStore(pool=pool)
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
        assert store.latest_period_batch_capacity == 3
        await store.create_schema()
        await store.put_configuration(config)
        worker = producer(
            FailingSource(code="PARTIAL_RESULT"),
            store,
            clock=lambda: now,
            read_jitter_window=timedelta(0),
        )

        turn = await asyncio.wait_for(worker.run_latest_closed_period(config, now=now), timeout=5)

        assert turn.latest_period is not None
        assert turn.latest_period.state == "not_ready"
        assert turn.latest_period.obligation_created_at == now
        assert turn.latest_period.period_end == datetime(2026, 11, 1, 4, 5, tzinfo=timezone.utc)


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
