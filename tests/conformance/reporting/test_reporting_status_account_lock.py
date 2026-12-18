"""Status reads and capability readiness never queue behind an account's writers.

Writers serialize on the per-account advisory lock. Read-only status paths
(capability readiness, ``get_reporting_status`` and exact revision reads)
answer from one committed snapshot instead, so a reporting burst cannot make
buyer discovery or status polling time out on that lock.
"""

from __future__ import annotations

import asyncio
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from time import monotonic

import pytest
from adcp_reporting_storage import PgStatusNotificationStore

from adcp.reporting.ledger import ReportingDeliveryEscalation
from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller
from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.outbox import ReportingNotificationError
from adcp.reporting.service import ReliableReportingService
from tests.test_reliable_reporting_service import _account_context

from ._reliable_support import reliable_factory
from .test_reporting_status_capabilities import ReportingPlatform, support_for
from .test_reporting_status_projection_contract import StatusHarness

# A read that waited for the writer would take the 5 s bounded lock wait.
_NO_WAIT_SECONDS = 2.0
_ACCOUNT_LOCK = "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:acct_a'))"
_CALLER = OwnershipCaller("acct_a", "buyer")


@pytest.fixture
async def pg_status() -> AsyncIterator[StatusHarness]:
    async with reliable_factory("postgres", notifications=True) as reliable:
        status = PgStatusNotificationStore(reliable.store)
        await status.create_schema()
        yield StatusHarness(reliable, status)


@asynccontextmanager
async def _external(statement: str) -> AsyncIterator[None]:
    """Another session holds ``statement``'s lock until the block exits."""
    from psycopg import AsyncConnection

    async with await AsyncConnection.connect(os.environ["ADCP_PG_TEST_URL"]) as connection:
        async with connection.transaction():
            await connection.execute(statement)
            yield


@asynccontextmanager
async def _writer_in_flight(h: StatusHarness, revision_id: str) -> AsyncIterator[None]:
    """A real ledger writer that has written and holds the account lock, uncommitted."""
    written, release = asyncio.Event(), asyncio.Event()

    async def write() -> None:
        async with h.ledger.transaction():
            await h.ledger.set_revision_readable(
                account_id="acct_a", reporting_revision_id=revision_id, readable=False
            )
            written.set()
            await release.wait()

    task = asyncio.create_task(write())
    try:
        await asyncio.wait_for(written.wait(), _NO_WAIT_SECONDS)
        yield
    finally:
        release.set()
        await task


async def _quick(awaitable):
    started = monotonic()
    result = await asyncio.wait_for(awaitable, _NO_WAIT_SECONDS)
    assert monotonic() - started < _NO_WAIT_SECONDS
    return result


def _readable(snapshot) -> dict[str, bool]:
    return {r.reporting_revision_id: r.readable for r in snapshot.revisions}


async def test_capability_readiness_does_not_wait_on_the_account_lock(pg_status):
    h = pg_status
    escalation = ReportingDeliveryEscalation()
    h.status = PgStatusNotificationStore(h.ledger, escalation=escalation)
    await h.seed(readable=True)
    await h.status.baseline(account_id="acct_a")
    _, support = await support_for(h)
    support = replace(support, handler=None)
    service = ReliableReportingService(
        store=h.ledger,
        account_context=_account_context,
        consumer_status_enabled=True,
        escalation=escalation,
    )
    from adcp.decisioning.serve import create_adcp_server_from_platform

    handler, executor, _ = create_adcp_server_from_platform(
        service.install(ReportingPlatform()), reporting_status=support, validate_at_init=False
    )
    try:
        assert await support.durable()
        async with _external(_ACCOUNT_LOCK):
            assert await _quick(h.status.baseline_ready(account_id="acct_a"))
            assert await _quick(support.account_ready(account_id="acct_a"))
            assert await _quick(support.durable())
            assert await _quick(support.advertised_notifications()) == {
                "status_task": "get_reporting_status",
                "status_notification": "reporting.status_changed",
            }
    finally:
        executor.shutdown(wait=True)
        await service.close()


@pytest.mark.parametrize("pool_timeout", [30.0, 0.1])
async def test_capability_readiness_bounds_pool_checkout_and_omits_claims(
    monkeypatch, pool_timeout
):
    from adcp_reporting_storage import PgReportingLedgerStore

    psycopg_pool = pytest.importorskip("psycopg_pool")
    pool = psycopg_pool.AsyncConnectionPool(open=False, timeout=pool_timeout)
    waits = []

    async def exhausted(*, timeout=None):
        waits.append(timeout)
        raise psycopg_pool.PoolTimeout("pool exhausted")

    monkeypatch.setattr(pool, "getconn", exhausted)
    ledger = PgReportingLedgerStore(pool=pool, notifications=True)
    status = PgStatusNotificationStore(ledger)
    async with reliable_factory("memory", notifications=True) as reliable:
        h = StatusHarness(replace(reliable, store=ledger), status)
        _, support = await support_for(h)
        assert await support.advertised_notifications() == {}
        for probe in (status.baseline_ready, status.managed_delivery_recorded):
            with pytest.raises(ReportingNotificationError, match="^status_storage_busy$"):
                await probe(account_id="acct_a")

    assert waits == [min(1.0, pool_timeout)] * 3
    assert pool.timeout == pool_timeout


async def test_capability_readiness_reports_busy_storage_as_not_ready(pg_status):
    h = pg_status
    await h.seed(readable=True)
    await h.status.baseline(account_id="acct_a")
    _, support = await support_for(h)
    schema = re.search(r"search_path=(\w+)", h.ledger._pool.kwargs["options"]).group(1)
    lock = f"LOCK TABLE {schema}.reporting_status_accounts IN ACCESS EXCLUSIVE MODE"
    async with _external(lock):
        # DDL-strength relation locks still bound the read; the store reports
        # them as busy, and the capability probe treats busy as "not ready".
        with pytest.raises(ReportingNotificationError, match="^status_storage_busy$"):
            await h.status.baseline_ready(account_id="acct_a")
        assert not await support._account_ready(
            account_id="acct_a", surface=await support.resolve_account_surface(), queue_ready=True
        )
    assert await h.status.baseline_ready(account_id="acct_a")


async def test_status_read_does_not_wait_on_an_in_flight_writer(pg_status):
    h = pg_status
    _, revision, _ = await h.seed(readable=True)
    revision_id = revision.reporting_revision_id
    before = await h.ledger.read_status_snapshot(caller=_CALLER)
    assert _readable(before) == {revision_id: True}
    status = ReportingStatusHandler(h.ledger, consumer_status_enabled=True)
    caller = ReportingStatusCaller("acct_a", "buyer")
    expected_view = await status.handle({}, caller=caller)
    async with _writer_in_flight(h, revision_id):
        during = await _quick(h.ledger.read_status_snapshot(caller=_CALLER))
        # The uncommitted write is invisible as a whole: the snapshot is the
        # last committed writer boundary, identical to the read before it.
        assert during == before
        assert await _quick(status.handle({}, caller=caller)) == expected_view
        revision_view = await _quick(
            status.handle({"view": "revision", "reporting_revision_id": revision_id}, caller=caller)
        )
        assert revision_view["revision"]["reporting_revision_id"] == revision_id
    after = await h.ledger.read_status_snapshot(caller=_CALLER)
    assert _readable(after) == {revision_id: False}
    assert after.as_of >= before.as_of


async def test_owed_lifecycle_behind_a_busy_writer_is_read_without_account_lock(
    pg_status, monkeypatch
):
    from adcp_reporting_storage.ledger import status_snapshot

    from adcp.reporting.outbox.status import settled_replay

    from .test_reporting_issue_events_pg import _seed_mismatch

    h = pg_status
    await _seed_mismatch(h.ledger, h.clock)
    snapshot = await h.ledger.read_status_snapshot(caller=_CALLER)
    decode = status_snapshot._snapshot_from_text_rows
    called = False

    def owed(*args, **kwargs):
        nonlocal called
        called = True
        captured = decode(*args, **kwargs)
        return replace(captured, lifecycles=())

    monkeypatch.setattr(status_snapshot, "_snapshot_from_text_rows", owed)
    async with _external(_ACCOUNT_LOCK):
        projected = await _quick(h.ledger.read_status_snapshot(caller=_CALLER))
    assert called
    assert projected == settled_replay(replace(snapshot, lifecycles=()))


async def test_status_read_keeps_persisted_retirement_time_until_settlement(pg_status, monkeypatch):
    from adcp_reporting_storage.ledger import status_snapshot

    from .test_reporting_issue_events_pg import _seed_mismatch

    h = pg_status
    await _seed_mismatch(h.ledger, h.clock)
    persisted = await h.ledger.read_status_snapshot(caller=_CALLER)
    assert len(persisted.lifecycles) == 1 and persisted.lifecycles[0].retired_at is None
    decode = status_snapshot._snapshot_from_text_rows
    called = False

    def owed(*args, **kwargs):
        nonlocal called
        called = True
        captured = decode(*args, **kwargs)
        return replace(
            captured,
            revisions=tuple(replace(revision, readable=False) for revision in captured.revisions),
        )

    monkeypatch.setattr(status_snapshot, "_snapshot_from_text_rows", owed)
    async with _external(_ACCOUNT_LOCK):
        projected = await _quick(h.ledger.read_status_snapshot(caller=_CALLER))
    assert called
    assert projected.lifecycles == persisted.lifecycles


async def test_cancelled_status_read_is_a_retryable_error(pg_status, monkeypatch):
    from adcp_reporting_storage.ledger import status_snapshot
    from psycopg.errors import QueryCanceled

    h = pg_status
    await h.seed(readable=True)

    async def statement_timeout(*args, **kwargs):
        raise QueryCanceled("canceling statement due to statement timeout")

    monkeypatch.setattr(status_snapshot, "read_snapshot_rows_on", statement_timeout)
    with pytest.raises(LedgerConflictError) as raised:
        await h.ledger.read_status_snapshot(caller=_CALLER)
    assert raised.value.code == "REPORTING_STATUS_UNAVAILABLE"


async def test_account_writers_still_serialize(pg_status):
    h = pg_status
    _, revision, _ = await h.seed(readable=True)
    revision_id = revision.reporting_revision_id
    async with _writer_in_flight(h, revision_id):
        second = asyncio.create_task(
            h.ledger.set_revision_readable(
                account_id="acct_a", reporting_revision_id=revision_id, readable=True
            )
        )
        await asyncio.sleep(0.5)
        assert not second.done()  # Blocked on the first writer's account lock.
    await asyncio.wait_for(second, _NO_WAIT_SECONDS)
    snapshot = await h.ledger.read_status_snapshot(caller=_CALLER)
    assert _readable(snapshot) == {revision_id: True}  # Applied in lock order.
