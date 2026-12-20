import asyncio
from datetime import timedelta

import pytest
from adcp_reporting_storage import PgReportingLedgerStore

from tests.conformance.reporting._generation_support import (
    configuration,
    isolated_reporting_pool,
    obligation_for,
)
from tests.conformance.reporting.test_reporting_production_lock_retry import lock_limit


async def test_latest_close_waits_past_five_seconds_while_another_account_progresses() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        first, other = configuration("latest_blocked"), configuration("latest_free")
        obligation, independent = obligation_for(first), obligation_for(other)
        store = PgReportingLedgerStore(pool=pool, clock=lambda: obligation.created_at)
        await store.create_schema()
        await store.put_configuration(first)
        await store.put_configuration(other)
        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute(
                "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                (first.account_id,),
            )
            pending = asyncio.create_task(store.commit_obligation_with_status(obligation))
            for _ in range(300):
                waiting = await (
                    await blocker.execute(
                        "SELECT EXISTS (SELECT FROM pg_locks WHERE locktype='advisory'"
                        " AND NOT granted AND pg_backend_pid()=ANY(pg_blocking_pids(pid)))"
                    )
                ).fetchone()
                if waiting == (True,):
                    break
                await asyncio.sleep(0.01)
            else:
                pytest.fail("latest close did not queue for the account lock")
            assert await asyncio.wait_for(store.commit_obligation_with_status(independent), 3) == (
                independent,
                True,
            )
            await asyncio.sleep(5.1)
            assert not pending.done()
        assert await asyncio.wait_for(pending, 3) == (obligation, True)
        assert await store.commit_obligation_with_status(obligation) == (obligation, False)


@pytest.mark.parametrize(
    ("operation", "producer_ms", "elapsed_ms"),
    [
        ("latest", 150, 0),
        ("latest", 120_000, 119_850),
        ("latest", 120_000, 121_000),
        ("caller", 120_000, 0),
        ("ordinary", 120_000, 0),
    ],
)
async def test_obligation_lock_wait_is_bounded(
    operation: str, producer_ms: int, elapsed_ms: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        config = configuration("latest_timeout")
        obligation = obligation_for(config)
        store = PgReportingLedgerStore(
            pool=pool,
            clock=lambda: obligation.period.end + timedelta(milliseconds=elapsed_ms),
            producer_lock_timeout=timedelta(milliseconds=producer_ms),
        )
        await store.create_schema()
        await store.put_configuration(config)

        async def commit() -> None:
            if operation == "caller":
                async with store.transaction():
                    await store.commit_obligation_with_status(obligation)
            elif operation == "ordinary":
                await store.commit_obligation(obligation)
            else:
                await store.commit_obligation_with_status(obligation)

        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute(
                "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                (config.account_id,),
            )
            limit = "0" if operation == "latest" else "50ms"
            async with lock_limit(pool, monkeypatch, limit):
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    await asyncio.wait_for(commit(), 2)
        assert await store.commit_obligation_with_status(obligation) == (obligation, True)


@pytest.mark.parametrize("setting", ["lock_timeout", "statement_timeout"])
async def test_latest_close_restores_timeout_before_ledger_access(
    setting: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    psycopg = pytest.importorskip("psycopg")
    async with isolated_reporting_pool(autocommit=True) as pool:
        config = configuration("latest_timeout")
        obligation = obligation_for(config)
        store = PgReportingLedgerStore(pool=pool, clock=lambda: obligation.created_at)
        await store.create_schema()
        await store.put_configuration(config)
        error = (
            psycopg.errors.LockNotAvailable
            if setting == "lock_timeout"
            else psycopg.errors.QueryCanceled
        )
        async with pool.connection() as blocker, blocker.transaction():
            await blocker.execute("LOCK TABLE reporting_obligations IN ACCESS EXCLUSIVE MODE")
            async with lock_limit(pool, monkeypatch, "50ms", setting=setting):
                with pytest.raises(error):
                    await asyncio.wait_for(store.commit_obligation_with_status(obligation), 2)
