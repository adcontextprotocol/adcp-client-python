"""Inline and production services hold a status read at a close still in progress.

The read paths of both services render through the same status projection,
so each must keep ``ledger_as_of`` at a period end whose obligation the worker
has not committed yet, rather than report the read time without it.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from adcp.reporting.fixtures import redacted_capabilities
from adcp.reporting.ledger import ReportingStatusCaller
from adcp.reporting.service import ReliableReportingService
from adcp.reporting.testing import DeterministicReportingClock, ScriptedReportingAdapter
from adcp.server.base import ToolContext
from tests.test_reliable_reporting_service import (
    NOW,
    _account_context,
    _capability_offering,
    _configuration,
    _rows,
)

from ._generation_support import END
from ._production_support import production_harness
from ._projection_support import drain


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


async def test_inline_service_holds_a_read_at_an_uncommitted_close() -> None:
    clock = DeterministicReportingClock(NOW)
    service = ReliableReportingService.memory(
        account_context=_account_context,
        caller_resolver=lambda _request, _context: ReportingStatusCaller(
            account_id="account-redacted", consumer_id="buyer-1"
        ),
        clock=clock,
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(17), _rows(18)]),
        capability_offerings=[_capability_offering("gam")],
    )
    await service.configure(_configuration())
    await service.run_worker(now=NOW)

    boundary = datetime(2026, 11, 1, 4, tzinfo=timezone.utc)
    clock.set(boundary + timedelta(seconds=10))
    held = await service.get_reporting_status({"view": "periods"})
    assert held["ledger_as_of"] == _iso(boundary)
    assert {p["period"]["end"] for p in held["periods"]} == {_iso(boundary - timedelta(hours=1))}

    clock.set(boundary + timedelta(seconds=20))
    await service.run_worker(now=clock())
    closed = await service.get_reporting_status({"view": "periods"})
    assert closed["ledger_as_of"] == _iso(boundary + timedelta(seconds=20))
    assert _iso(boundary) in {p["period"]["end"] for p in closed["periods"]}


async def test_production_service_holds_a_read_at_an_uncommitted_close(tmp_path) -> None:
    async with production_harness("memory", tmp_path / "destination.sqlite", periods=2) as h:
        item = h.item
        await h.production.activate(account_id=item.config.account_id)
        await drain(h.projection, item.config.account_id)
        # [END, END + 1h) is owed once END + 1h passes; the worker has not run.
        boundary = END + timedelta(hours=1)
        h.clock.now = boundary + timedelta(seconds=10)
        context = ToolContext(caller_identity=item.binding.consumer_id)
        account = {"account_id": item.config.account_id}
        summary = await h.production.handler.get_reporting_status(
            {"account": account, "view": "summary"}, context
        )
        assert summary["ledger_as_of"] == _iso(boundary)
        periods = await h.production.handler.get_reporting_status(
            {"account": account, "view": "periods"}, context
        )
        assert periods["ledger_as_of"] == _iso(boundary)
        assert {p["period"]["end"] for p in periods["periods"]} == {_iso(END)}
