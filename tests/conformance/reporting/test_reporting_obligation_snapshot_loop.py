"""Status projection leaves the event loop responsive after an obligation commit."""

import asyncio
import time
from dataclasses import replace
from datetime import datetime, timedelta
from threading import Event
from typing import Any

import pytest
from adcp_reporting_storage import PgReportingLedgerStore, PgStatusNotificationStore

from adcp.reporting.ledger.status_projection import ReportingStatusSnapshot

from ._generation_support import START, configuration, isolated_reporting_pool, obligation_for


async def test_large_account_obligation_commit_keeps_event_loop_responsive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot
    from adcp_reporting_storage.outbox import status_pg

    async with isolated_reporting_pool(autocommit=True) as pool:

        def clock() -> datetime:
            return START + timedelta(minutes=1)

        ledger = PgReportingLedgerStore(pool=pool, clock=clock, notifications=True)
        await ledger.create_schema()
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        setup = PgReportingLedgerStore(pool=pool, clock=clock, notifications=False)
        for ordinal in range(160):
            config = replace(configuration(), delivery_config_id=f"config-{ordinal}")
            await setup.put_configuration(config)
            await setup.commit_obligation(
                replace(obligation_for(config), reporting_obligation_id=f"obligation-{ordinal}")
            )
        await status.baseline(account_id="acct_a")

        started = Event()
        finished = Event()
        original = status_snapshot.snapshot_from_storage

        def decode_account(raw: dict[str, Any]) -> ReportingStatusSnapshot:
            if len(raw.get("obligations", ())) >= 160:
                started.set()
                deadline = time.perf_counter() + 0.35
                while time.perf_counter() < deadline:
                    pass
            try:
                return original(raw)
            finally:
                finished.set()

        monkeypatch.setattr(status_snapshot, "snapshot_from_storage", decode_account)
        monkeypatch.setattr(status_pg, "snapshot_from_storage", decode_account)
        ticks = 0
        stop = asyncio.Event()

        async def heartbeat() -> None:
            nonlocal ticks
            while not stop.is_set():
                if started.is_set() and not finished.is_set():
                    ticks += 1
                await asyncio.sleep(0.01)

        config = replace(configuration(), delivery_config_id="measured")
        await setup.put_configuration(config)
        committed = await asyncio.wait_for(
            ledger.commit_obligation(
                replace(obligation_for(config), reporting_obligation_id="measured-obligation")
            ),
            20,
        )
        assert committed.reporting_obligation_id == "measured-obligation"
        assert not started.is_set(), "obligation commit settled status inline"

        pulse = asyncio.create_task(heartbeat())
        try:
            projected = await asyncio.wait_for(status.project_one(account_id="acct_a"), 20)
        finally:
            stop.set()
            await pulse

        assert projected.did_work
        assert started.is_set() and finished.is_set()
        assert ticks >= 3, "status projection blocked readiness work on the event loop"
