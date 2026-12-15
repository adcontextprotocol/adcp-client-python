"""Slow account-lock observations retain the ledger's transaction boundaries."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from adcp_reporting_storage import PgReportingLedgerStore, PgStatusNotificationStore
from adcp_reporting_storage.ledger import pg, status_snapshot

from adcp.reporting.ledger import ReportingObligationRecord

from ._generation_support import configuration, obligation_for, revision_for
from ._reliable_support import reliable_factory
from .test_reporting_notification_outbox import statement


@asynccontextmanager
async def _status_store() -> (
    AsyncIterator[
        tuple[PgReportingLedgerStore, PgStatusNotificationStore, ReportingObligationRecord]
    ]
):
    async with reliable_factory("postgres", notifications=True) as reliable:
        ledger = reliable.store
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        config = configuration()
        await ledger.put_configuration(config)
        obligation = await ledger.commit_obligation(obligation_for(config))
        yield ledger, status, obligation


def _lock_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        record for record in caplog.records if record.getMessage() == "Reporting account lock slow"
    ]


async def test_consumer_status_reports_lock_hold_and_settlement(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with _status_store() as (ledger, _, obligation):
        original = status_snapshot.settle_snapshot_on

        async def slow_settlement(*args: object, **kwargs: object) -> object:
            await asyncio.sleep(0.03)
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_snapshot, "settle_snapshot_on", slow_settlement)
        monkeypatch.setattr(pg, "_ACCOUNT_LOCK_TIMING_THRESHOLD_MS", 10.0, raising=False)
        with caplog.at_level(logging.WARNING, logger="adcp_reporting_storage.ledger.pg"):
            await ledger.record_consumer_status(statement(obligation))

        records = _lock_records(caplog)
        assert [record.phase for record in records] == [
            "dirty_status_settlement",
            "consumer_status",
        ]
        account_hash = hashlib.sha256(b"acct_a").hexdigest()[:16]
        assert all(record.account_hash == account_hash for record in records)
        assert all(record.wait_ms >= 0 and record.hold_ms >= 10 for record in records)
        assert records[0].hold_complete is False
        assert records[1].hold_complete is True
        assert all(record.outcome == "acquired" for record in records)


async def test_consumer_status_reports_account_lock_wait(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from psycopg import AsyncConnection

    async with _status_store() as (ledger, _, obligation):
        attempted = asyncio.Event()
        original = pg.PgReportingLedgerStore._advisory_account_lock

        async def observed_wait(connection: Any, account_id: str, timing: Any) -> None:
            attempted.set()
            await original(connection, account_id, timing)

        monkeypatch.setattr(pg.PgReportingLedgerStore, "_advisory_account_lock", observed_wait)
        monkeypatch.setattr(pg, "_ACCOUNT_LOCK_TIMING_THRESHOLD_MS", 10.0, raising=False)
        async with await AsyncConnection.connect(os.environ["ADCP_PG_TEST_URL"]) as holder:
            async with holder.transaction():
                await holder.execute(
                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:acct_a'))"
                )
                with caplog.at_level(logging.WARNING, logger="adcp_reporting_storage.ledger.pg"):
                    write = asyncio.create_task(
                        ledger.record_consumer_status(statement(obligation))
                    )
                    await asyncio.wait_for(attempted.wait(), 5)
                    await asyncio.sleep(0.1)
                    assert not write.done()
            await asyncio.wait_for(write, 5)

        records = [record for record in _lock_records(caplog) if record.phase == "consumer_status"]
        assert len(records) == 1
        assert records[0].wait_ms >= 10
        assert records[0].hold_ms >= 0
        assert records[0].hold_complete is True


async def test_consumer_status_reports_failed_account_lock_wait(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from psycopg import AsyncConnection
    from psycopg.errors import LockNotAvailable

    async with _status_store() as (ledger, _, obligation):

        async def short_lock_wait(connection: Any) -> None:
            await connection.execute("SELECT set_config('lock_timeout', '30ms', true)")

        monkeypatch.setattr(pg.PgReportingLedgerStore, "_bound_lock_waits", short_lock_wait)
        monkeypatch.setattr(pg, "_ACCOUNT_LOCK_TIMING_THRESHOLD_MS", 10.0)
        async with await AsyncConnection.connect(os.environ["ADCP_PG_TEST_URL"]) as holder:
            async with holder.transaction():
                await holder.execute(
                    "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:acct_a'))"
                )
                with caplog.at_level(logging.WARNING, logger="adcp_reporting_storage.ledger.pg"):
                    with pytest.raises(LockNotAvailable):
                        await ledger.record_consumer_status(statement(obligation))

        records = [record for record in _lock_records(caplog) if record.phase == "consumer_status"]
        assert len(records) == 1
        assert records[0].wait_ms >= 10
        assert records[0].hold_ms == 0
        assert records[0].hold_complete is True
        assert records[0].outcome == "not_acquired"


async def test_status_projection_commit_reports_lock_hold(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with _status_store() as (ledger, status, obligation):
        await status.baseline(account_id="acct_a")
        revision, rows = revision_for(obligation)
        await ledger.commit_revision(revision, rows)
        original = status._commit_prepared_status_on

        async def slow_commit(*args: object, **kwargs: object) -> object:
            await asyncio.sleep(0.03)
            return await original(*args, **kwargs)

        monkeypatch.setattr(status, "_commit_prepared_status_on", slow_commit)
        monkeypatch.setattr(pg, "_ACCOUNT_LOCK_TIMING_THRESHOLD_MS", 10.0, raising=False)
        with caplog.at_level(logging.WARNING, logger="adcp_reporting_storage.ledger.pg"):
            assert (await status.project_one(account_id="acct_a")).did_work

        records = [
            record for record in _lock_records(caplog) if record.phase == "status_projection_commit"
        ]
        assert len(records) == 1
        assert records[0].wait_ms >= 0
        assert records[0].hold_ms >= 10
        assert records[0].hold_complete is True
