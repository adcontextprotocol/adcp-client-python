"""The scheduled worker delivers notifications on their own loop, not after each pass.

A ``worker_interval`` pass reads every configuration's source in turn and can
take far longer than one source read. A revision committed early in a pass has
its ledger notification committed with it; the scheduled worker runs the
notification worker on its own short interval, so that notification goes out
while the pass is still reading the remaining configurations. ``run_worker()``
keeps running the notification worker once, after its pass.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import pytest

from adcp.reporting import service as service_module
from adcp.reporting.fixtures import redacted_capabilities
from adcp.reporting.ledger import InMemoryReportingLedgerStore
from adcp.reporting.outbox.memory import InMemoryReportingOutbox
from adcp.reporting.service import ReliableReportingService
from adcp.reporting.testing import ScriptedReportingAdapter
from tests.test_reliable_reporting_service import (
    NOW,
    _account_context,
    _capability_offering,
    _configuration,
    _rows,
)

from ._generation_support import isolated_reporting_pool

FAST_ACCOUNT = "account-fast"
SLOW_ACCOUNT = "account-slow"


@dataclass
class _Ledger:
    store: Any
    outbox: Any


@pytest.fixture(params=["memory", "postgres"])
async def ledger(request: pytest.FixtureRequest) -> AsyncIterator[_Ledger]:
    if request.param == "memory":
        store = InMemoryReportingLedgerStore(clock=lambda: NOW, notifications=True)
        yield _Ledger(store, InMemoryReportingOutbox(store))
        return
    from adcp_reporting_storage import PgReportingLedgerStore
    from adcp_reporting_storage.outbox.pg import PgReportingOutbox

    async with isolated_reporting_pool() as pool:
        yield _Ledger(
            PgReportingLedgerStore(pool=pool, clock=lambda: NOW, notifications=True),
            PgReportingOutbox(pool=pool, clock=lambda: NOW),
        )


@pytest.fixture(autouse=True)
def short_notification_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service_module, "_NOTIFICATION_INTERVAL", timedelta(milliseconds=20))


class _GatedAdapter(ScriptedReportingAdapter):
    """A source read that blocks until released: the long tail of a pass."""

    def __init__(self) -> None:
        super().__init__(redacted_capabilities(), [_rows(1)], asynchronous=True)
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.finished = False

    async def fetch_slice(self, request: Any) -> Any:
        self.entered.set()
        await self.release.wait()
        self.finished = True
        return await super().fetch_slice(request)


class _Doorbells:
    """Claims each committed ledger notification from the real outbox once.

    The claim is the outbox's leased claim, as ReportingNotificationWorker uses;
    an HTTP attempt is outside this test's scope.
    """

    def __init__(self, outbox: Any, *, hold: float = 0.0) -> None:
        self.outbox = outbox
        self.hold = hold
        self.claimed: list[tuple[str, str]] = []
        self.runs = 0
        self.running = 0
        self.overlap = 0
        self.claimed_event = asyncio.Event()
        self.on_run: Callable[[], None] | None = None

    async def run_once(self) -> int:
        self.runs += 1
        self.running += 1
        self.overlap = max(self.overlap, self.running)
        if self.on_run is not None:
            self.on_run()
        try:
            if self.hold:
                await asyncio.sleep(self.hold)
            sent = 0
            while True:
                account = await self.outbox.next_due_account(delivery=False, now=NOW)
                if account is None:
                    return sent
                lease = await self.outbox.claim_expansion(
                    account_id=account, now=NOW, lease_seconds=60
                )
                if lease is None:
                    return sent
                self.claimed.append((lease.account_id, lease.notification_id))
                await self.outbox.complete_expansion(lease, (), now=NOW)
                self.claimed_event.set()
                sent += 1
        finally:
            self.running -= 1


def _service(
    ledger: _Ledger,
    doorbells: Any,
    *,
    worker_interval: timedelta | None,
    errors: list[tuple[str, BaseException]] | None = None,
) -> ReliableReportingService:
    return ReliableReportingService(
        store=ledger.store,
        account_context=_account_context,
        clock=lambda: NOW,
        worker_interval=worker_interval,
        notification_worker=doorbells,
        notification_attempt_store=object(),
        worker_error_handler=(
            None if errors is None else lambda component, error: errors.append((component, error))
        ),
    )


async def _configure_fast_and_slow(service: ReliableReportingService) -> _GatedAdapter:
    """``fast`` sorts first and publishes at once; ``slow`` then holds the pass open."""
    slow = _GatedAdapter()
    service.sources.register(
        "fast",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(1)], asynchronous=True),
        capability_offerings=[_capability_offering("fast")],
    )
    service.sources.register("slow", slow, capability_offerings=[_capability_offering("slow")])
    await service.configure(_configuration("fast", account_id=FAST_ACCOUNT))
    await service.configure(_configuration("slow", account_id=SLOW_ACCOUNT))
    return slow


@pytest.mark.filterwarnings("ignore:Reliable Reporting cannot tell")
async def test_a_revision_published_mid_pass_is_notified_while_the_pass_still_runs(
    ledger: _Ledger,
) -> None:
    doorbells = _Doorbells(ledger.outbox)
    service = _service(ledger, doorbells, worker_interval=timedelta(hours=1))
    slow = await _configure_fast_and_slow(service)
    await service.start()
    try:
        await asyncio.wait_for(slow.entered.wait(), timeout=10)
        # The pass is parked in the slow source read; the fast configuration's
        # revision committed before it, and its notification goes out now.
        await asyncio.wait_for(doorbells.claimed_event.wait(), timeout=5)
        assert not slow.finished
        assert {account for account, _ in doorbells.claimed} == {FAST_ACCOUNT}
    finally:
        slow.release.set()
    try:
        # The slow revision is notified after its read, before the next pass.
        while {account for account, _ in doorbells.claimed} != {FAST_ACCOUNT, SLOW_ACCOUNT}:
            await asyncio.wait_for(doorbells.claimed_event.wait(), timeout=5)
            doorbells.claimed_event.clear()
        assert len(doorbells.claimed) == len(set(doorbells.claimed))
        assert doorbells.overlap == 1
        assert service.ready and service.failure is None
    finally:
        await service.close()


@pytest.mark.filterwarnings("ignore:Reliable Reporting cannot tell")
async def test_scheduled_and_end_of_pass_runs_never_overlap_or_claim_twice(
    ledger: _Ledger,
) -> None:
    # Each run holds long enough that the loop, the pass's own run and a
    # concurrent manual turn all contend for it.
    doorbells = _Doorbells(ledger.outbox, hold=0.03)
    service = _service(ledger, doorbells, worker_interval=timedelta(milliseconds=10))
    for index in range(3):
        route = f"r{index}"
        service.sources.register(
            route,
            ScriptedReportingAdapter(redacted_capabilities(), [_rows(1)], asynchronous=True),
            capability_offerings=[_capability_offering(route)],
        )
        await service.configure(_configuration(route, account_id=f"account-{index}"))
    await service.start()
    try:
        manual = [asyncio.create_task(service.run_worker()) for _ in range(3)]
        await asyncio.gather(*manual)
        while doorbells.runs < 8:
            await asyncio.sleep(0.01)
    finally:
        await service.close()
    assert doorbells.overlap == 1
    assert {account for account, _ in doorbells.claimed} == {
        "account-0",
        "account-1",
        "account-2",
    }
    assert len(doorbells.claimed) == len(set(doorbells.claimed))


@pytest.mark.filterwarnings("ignore:Reliable Reporting cannot tell")
async def test_run_worker_still_notifies_once_after_its_pass(ledger: _Ledger) -> None:
    doorbells = _Doorbells(ledger.outbox)
    service = _service(ledger, doorbells, worker_interval=None)
    slow = await _configure_fast_and_slow(service)
    slow.release.set()
    # Without a schedule, nothing runs the notification worker on its own.
    doorbells.on_run = lambda: assert_pass_finished(slow)
    try:
        turn = await service.run_worker()
        assert doorbells.runs == 1
        assert turn.extension_results == [2]
        assert {account for account, _ in doorbells.claimed} == {FAST_ACCOUNT, SLOW_ACCOUNT}
        await asyncio.sleep(0.1)
        assert doorbells.runs == 1
    finally:
        await service.close()


def assert_pass_finished(slow: _GatedAdapter) -> None:
    assert slow.finished, "run_worker ran the notification worker before its pass ended"


@pytest.mark.filterwarnings("ignore:Reliable Reporting cannot tell")
async def test_close_finishes_the_running_notification_run_and_starts_no_other(
    ledger: _Ledger,
) -> None:
    gate = asyncio.Event()
    entered = asyncio.Event()

    class Blocking:
        runs = 0

        async def run_once(self) -> None:
            self.runs += 1
            entered.set()
            await gate.wait()  # delivers nothing: the outbox keeps the work

    worker = Blocking()
    service = _service(ledger, worker, worker_interval=timedelta(hours=1))
    slow = await _configure_fast_and_slow(service)
    slow.release.set()
    await service.start()
    await asyncio.wait_for(entered.wait(), timeout=10)
    closing = asyncio.create_task(service.close())
    await asyncio.sleep(0.1)
    # Shutdown drains the run in progress instead of interrupting it.
    assert not closing.done()
    gate.set()
    await asyncio.wait_for(closing, timeout=10)
    assert worker.runs == 1
    assert service.failure is None
    # Undelivered notifications stay due for the next process's worker.
    assert await ledger.outbox.next_due_account(delivery=False, now=NOW) is not None


@pytest.mark.filterwarnings("ignore:Reliable Reporting cannot tell")
async def test_a_failing_notification_run_is_reported_and_retried_without_stopping(
    ledger: _Ledger,
) -> None:
    errors: list[tuple[str, BaseException]] = []
    failure = RuntimeError("notification store unavailable")
    doorbells = _Doorbells(ledger.outbox)

    class Flaky:
        runs = 0

        async def run_once(self) -> int:
            self.runs += 1
            if self.runs <= 3:
                raise failure
            return await doorbells.run_once()

    service = _service(ledger, Flaky(), worker_interval=timedelta(hours=1), errors=errors)
    slow = await _configure_fast_and_slow(service)
    await service.start()
    try:
        await asyncio.wait_for(slow.entered.wait(), timeout=10)
        await asyncio.wait_for(doorbells.claimed_event.wait(), timeout=5)
        assert not slow.finished
        assert errors[:3] == [("notification", failure)] * 3
        assert service.ready and service.failure is None
    finally:
        slow.release.set()
        await service.close()
