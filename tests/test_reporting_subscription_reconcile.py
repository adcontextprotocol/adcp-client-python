"""The buyer's ``client.reporting.reconcile()`` and ``explain()`` against a managed seller.

The seller is the SDK's managed path, installed in process; the buyer reads it
only through wire tasks, so roster, grants and buys are all wire-sourced.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from adcp.reporting import PrincipalRef
from adcp.reporting.subscriptions import diff_coverage_traces
from adcp.reporting.subscriptions.facade import ReportingClient
from adcp.types import GetReportingStatusRequest
from adcp.types.core import TaskResult, TaskStatus
from tests.reporting_inprocess import InProcessBuyer
from tests.test_reporting_subscription_managed import (
    ACCOUNT,
    AGENCY,
    OFFERING,
    START,
    _ctx,
    _World,
)

pytestmark = pytest.mark.asyncio


def _buyer(world: _World) -> tuple[ReportingClient, InProcessBuyer]:
    client = InProcessBuyer(world.platform, _ctx)
    return ReportingClient(client), client


async def _delivered_world() -> _World:
    world = _World()
    await world.subscribe()
    world.clock.set(START + timedelta(hours=3, minutes=30))
    turn = await world.service.run_worker()
    assert turn.subscription_obligations_written == 2
    return world


async def test_reconcile_derives_the_roster_and_reports_delivered_periods() -> None:
    world = await _delivered_world()
    reporting, _ = _buyer(world)
    report = await reporting.reconcile(now=world.clock())
    assert report.definitive, report.issues
    assert [item.to_dict() for item in report.accounts] == [
        {"account_id": ACCOUNT, "subscription_ids": ["analytics-hourly"], "status": "reconciled"}
    ]
    assert report.account_ids == (ACCOUNT,)
    assert report.to_dict()["accounts"][0]["status"] == "reconciled"
    assert report.summary.owed == report.summary.delivered == 2
    first = report.periods[0]
    assert first.to_dict() | {"message": None} == {
        "account_id": ACCOUNT,
        "subscription_id": "analytics-hourly",
        "subscription_version": 1,
        "offering_id": OFFERING["offering_id"],
        "report_definition_id": first.report_definition_id,
        "media_buy_ids": ["media-buy-a1"],
        "period": {
            "start": "2026-11-01T01:00:00Z",
            "end": "2026-11-01T02:00:00Z",
            "timezone": "UTC",
        },
        "status": "delivered",
        "reason": "owed",
        "responsible_party": "none",
        "message": None,
        "expected_at": "2026-11-01T02:10:00Z",
        "reporting_obligation_id": first.reporting_obligation_id,
        "reporting_revision_id": first.reporting_revision_id,
        "finality": first.finality,
    }
    assert first.message.startswith("Owed: media-buy-a1 under")
    assert first.reporting_obligation_id and first.reporting_revision_id


async def test_a_missing_obligation_is_the_seller_after_grace_and_pending_before() -> None:
    world = _World()
    await world.subscribe()
    reporting, _ = _buyer(world)
    # No worker turn ran: the seller planned nothing.
    within = await reporting.reconcile(now=START + timedelta(hours=2, minutes=30))
    assert [line.status for line in within.periods] == ["pending"]
    later = await reporting.reconcile(now=START + timedelta(hours=3, minutes=30))
    assert [(line.status, line.responsible_party) for line in later.periods] == [
        ("missing_obligation", "seller"),
        ("pending", "none"),
    ]
    assert later.summary.missing_obligation == 1 and later.summary.pending == 1
    # A zero grace is the caller's explicit choice.
    strict = await reporting.reconcile(now=START + timedelta(hours=3), grace=timedelta(0))
    assert [line.status for line in strict.periods] == ["missing_obligation"] * 2


async def test_include_not_owed_lists_the_rest_of_the_flight_with_reasons() -> None:
    world = _World()
    world.seller.buys[0]["confirmed_at"] = "2026-11-01T02:30:00Z"
    await world.subscribe()
    world.clock.set(START + timedelta(hours=3, minutes=30))
    await world.service.run_worker()
    reporting, _ = _buyer(world)
    report = await reporting.reconcile(now=world.clock(), include_not_owed=True)
    assert [(line.period["start"], line.status, line.reason) for line in report.periods] == [
        ("2026-11-01T01:00:00Z", "not_owed", "before_confirmation"),
        ("2026-11-01T02:00:00Z", "delivered", "owed"),
    ]
    assert report.summary.not_owed == 1 and report.summary.owed == 1


async def test_since_and_explicit_accounts_narrow_the_report() -> None:
    world = await _delivered_world()
    reporting, _ = _buyer(world)
    report = await reporting.reconcile(now=world.clock(), since="2026-11-01T02:00:00Z")
    assert [line.period["start"] for line in report.periods] == ["2026-11-01T02:00:00Z"]
    other = await reporting.reconcile(now=world.clock(), subscription_id="not-this-one")
    assert other.accounts == () and other.periods == ()
    unknown = await reporting.reconcile(now=world.clock(), accounts=["account-unknown"])
    assert not unknown.definitive and unknown.periods == ()
    assert [issue.code for issue in unknown.issues] == ["SUBSCRIPTION_ACCOUNT_NOT_COVERED"]


async def test_a_partial_roster_is_never_a_smaller_success() -> None:
    world = await _delivered_world()
    reporting, client = _buyer(world)
    client.fail.add("list_accounts")
    report = await reporting.reconcile(now=world.clock())
    assert not report.definitive
    assert "SUBSCRIPTION_ROSTER_UNAVAILABLE" in {issue.code for issue in report.issues}
    roster = report.accounts[0]
    assert (roster.account_id, roster.status) == ("*", "failed")
    assert roster.error is not None and roster.error.task == "list_accounts"
    assert "*" not in report.account_ids


async def test_an_account_whose_reads_fail_is_failed_with_the_task() -> None:
    world = await _delivered_world()
    reporting, client = _buyer(world)
    client.fail.add("get_reporting_status")
    report = await reporting.reconcile(now=world.clock())
    assert not report.definitive
    (entry,) = report.accounts
    assert (entry.account_id, entry.status) == (ACCOUNT, "failed")
    assert entry.error is not None
    assert (entry.error.task, entry.error.code) == ("get_reporting_status", "TASK_FAILED")
    assert entry.to_dict()["error"]["task"] == "get_reporting_status"


async def test_a_failed_principal_read_is_an_issue_for_reconcile_and_raises_for_explain() -> None:
    from adcp.reporting.subscriptions import ReportingSubscriptionError

    world = await _delivered_world()
    reporting, client = _buyer(world)
    client.fail.add("get_principal")
    report = await reporting.reconcile(now=world.clock())
    assert not report.definitive and report.periods == ()
    assert [issue.code for issue in report.issues] == ["SUBSCRIPTION_PRINCIPAL_UNAVAILABLE"]
    assert [(item.account_id, item.status) for item in report.accounts] == [("*", "failed")]
    with pytest.raises(ReportingSubscriptionError):
        await reporting.explain(account_id=ACCOUNT, period="2026-11-01", now=world.clock())


async def test_a_lost_account_reads_from_the_last_facts_and_withholds() -> None:
    world = _World()
    await world.subscribe()
    reporting, _ = _buyer(world)
    world.clock.set(START + timedelta(hours=2, minutes=5))
    # The buyer read the account while authorized.
    first = await reporting.reconcile(now=world.clock())
    assert first.account_ids == (ACCOUNT,)
    # The 01:00 period ended at 02:00 and is due 02:10; authority is lost before that.
    del world.seller.accounts[ACCOUNT]
    await world.service.touch(account_id=ACCOUNT)
    await world.service.drain_subscription_triggers()
    report = await reporting.reconcile(now=world.clock())
    (entry,) = report.accounts
    assert (entry.account_id, entry.status) == (ACCOUNT, "unauthorized")
    assert entry.unauthorized_at == "2026-11-01T02:05:00Z"
    assert entry.withheld_period_count is not None and entry.error is None
    assert entry.subscription_ids == ("analytics-hourly",)
    assert [(line.status, line.reason) for line in report.periods] == [
        ("withheld", "owed:withheld")
    ]
    assert report.periods[0].responsible_party == "none"


async def test_buyer_and_seller_explain_one_period_identically() -> None:
    world = await _delivered_world()
    reporting, _ = _buyer(world)
    buyer = await reporting.explain(
        account_id=ACCOUNT, period="2026-11-01T01:30:00Z", now=world.clock()
    )
    seller = await world.service.explain_coverage(
        PrincipalRef(None, AGENCY), ACCOUNT, period="2026-11-01T01:30:00Z"
    )
    assert [trace.side for trace in buyer] == ["buyer"]
    assert (buyer[0].verdict, buyer[0].reason) == ("owed", "owed")
    assert buyer[0].inputs_digest == seller[0].inputs_digest
    assert diff_coverage_traces(buyer[0], seller[0]) is None
    day = await reporting.explain(account_id=ACCOUNT, period="2026-11-01", now=world.clock())
    assert [trace.reason for trace in day][:2] == ["outside_flight", "owed"]
    with pytest.raises(KeyError):
        await reporting.explain(account_id=ACCOUNT, period="2026-11-01", subscription_id="missing")


async def test_the_cli_reconciles_and_explains_against_an_agent(monkeypatch, capsys) -> None:
    import asyncio
    import json

    from adcp.reporting import cli

    world = await _delivered_world()
    reporting, _ = _buyer(world)

    class Agent:
        def __init__(self) -> None:
            self.reporting = reporting

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

    monkeypatch.setattr(cli, "_agent_client", lambda identifier: Agent())
    loop = asyncio.get_running_loop()
    code = await loop.run_in_executor(None, cli.main, ["reconcile", "--agent", "seller", "--json"])
    assert code == 0
    document = json.loads(capsys.readouterr().out)
    assert document["summary"]["owed"] == 2
    argv = ["explain", "--agent", "seller", "--account", ACCOUNT, "--period", "2026-11-01"]
    assert await loop.run_in_executor(None, cli.main, argv) == 0
    assert "[owed]" in capsys.readouterr().out


async def test_the_fleet_reconciles_each_seller_and_names_the_unreadable_ones() -> None:
    from adcp.reporting.subscriptions import ReportingSubscriptionError
    from adcp.reporting.subscriptions.facade import FleetReportingClient

    world = await _delivered_world()
    healthy = InProcessBuyer(world.platform, _ctx)
    broken = InProcessBuyer(world.platform, _ctx)
    broken.fail.add("get_principal")
    partial = InProcessBuyer(world.platform, _ctx)
    partial.fail.add("get_reporting_status")
    fleet = FleetReportingClient({"a": healthy, "b": broken, "c": partial})
    report = await fleet.reconcile(now=world.clock(), concurrency=2)
    assert sorted(report.by_seller) == ["a", "c"]
    assert report.by_seller["a"].definitive and not report.by_seller["c"].definitive
    assert [(issue.agent_id, issue.code) for issue in report.issues] == [
        ("b", "SUBSCRIPTION_PRINCIPAL_UNAVAILABLE")
    ]
    assert not report.definitive
    assert report.summary.owed == 4 and report.summary.delivered == 2
    assert report.to_dict()["issues"][0]["agent_id"] == "b"
    only = await fleet.reconcile(now=world.clock(), agent_ids=["a"])
    assert list(only.by_seller) == ["a"] and only.definitive and only.issues == ()
    with pytest.raises(ReportingSubscriptionError, match="concurrency"):
        await fleet.reconcile(concurrency=0)
    with pytest.raises(ReportingSubscriptionError, match="Unknown agent ids"):
        await fleet.reconcile(agent_ids=["z"])


async def test_the_multi_agent_client_exposes_the_fleet() -> None:
    from adcp.client import ADCPMultiAgentClient
    from adcp.reporting.subscriptions.facade import FleetReportingClient
    from adcp.types.core import AgentConfig, Protocol

    multi = ADCPMultiAgentClient(
        [
            AgentConfig(id="s1", agent_uri="https://s1.example/mcp", protocol=Protocol.MCP),
            AgentConfig(id="s2", agent_uri="https://s2.example/mcp", protocol=Protocol.MCP),
        ]
    )
    fleet = multi.reporting
    assert isinstance(fleet, FleetReportingClient)
    assert fleet._reporting("s1") is multi.agent("s1").reporting


# -- read_timeout -------------------------------------------------------------------------

_FAST = timedelta(milliseconds=50)


async def test_a_hung_seller_times_out_in_the_fleet_and_frees_its_slot() -> None:
    import asyncio

    from adcp.reporting.subscriptions.facade import FleetReportingClient

    world = await _delivered_world()
    hung = InProcessBuyer(world.platform, _ctx)
    hung.hang.add("get_principal")
    fleet = FleetReportingClient(
        {
            "hung": hung,
            "a": InProcessBuyer(world.platform, _ctx),
            "b": InProcessBuyer(world.platform, _ctx),
        }
    )
    # One slot and the hung seller first: the others still run once it times out.
    report = await asyncio.wait_for(
        fleet.reconcile(now=world.clock(), concurrency=1, read_timeout=_FAST), timeout=10
    )
    assert sorted(report.by_seller) == ["a", "b"]
    assert all(item.definitive for item in report.by_seller.values())
    ((agent_id, code, message),) = [
        (issue.agent_id, issue.code, issue.message) for issue in report.issues
    ]
    assert (agent_id, code) == ("hung", "SUBSCRIPTION_PRINCIPAL_UNAVAILABLE")
    assert "get_principal did not answer within read_timeout" in message
    assert not report.definitive
    assert report.summary.owed == 4


async def test_a_read_that_does_not_answer_fails_its_account_as_timeout() -> None:
    world = await _delivered_world()
    reporting, client = _buyer(world)
    client.hang.add("get_media_buys")
    report = await reporting.reconcile(now=world.clock(), read_timeout=_FAST)
    assert not report.definitive
    (entry,) = report.accounts
    assert (entry.account_id, entry.status) == (ACCOUNT, "failed")
    assert entry.error is not None
    assert (entry.error.task, entry.error.code) == ("get_media_buys", "TIMEOUT")
    assert "read_timeout" in entry.error.message
    assert [issue.code for issue in report.issues] == ["SUBSCRIPTION_ACCOUNT_UNREADABLE"]


async def test_a_principal_read_that_does_not_answer_is_reported_and_raises_for_explain() -> None:
    from adcp.reporting.subscriptions import ReportingSubscriptionError

    world = await _delivered_world()
    reporting, client = _buyer(world)
    client.hang.add("get_principal")
    report = await reporting.reconcile(now=world.clock(), read_timeout=_FAST)
    assert not report.definitive and report.periods == ()
    (issue,) = report.issues
    assert issue.code == "SUBSCRIPTION_PRINCIPAL_UNAVAILABLE"
    assert "read_timeout" in issue.message
    (roster,) = report.accounts
    assert roster.error is not None
    assert (roster.account_id, roster.error.task, roster.error.code) == (
        "*",
        "get_principal",
        "TIMEOUT",
    )
    with pytest.raises(ReportingSubscriptionError, match="read_timeout") as raised:
        await reporting.explain(
            account_id=ACCOUNT, period="2026-11-01", now=world.clock(), read_timeout=_FAST
        )
    assert raised.value.code == "TIMEOUT" and raised.value.recovery == "transient"


async def test_read_timeout_none_disables_the_bound_and_non_positive_is_refused() -> None:
    import asyncio

    from adcp.reporting.subscriptions import ReportingSubscriptionError
    from adcp.reporting.subscriptions.facade import FleetReportingClient

    world = await _delivered_world()
    reporting, client = _buyer(world)
    unbounded = await reporting.reconcile(now=world.clock(), read_timeout=None)
    assert unbounded.definitive
    client.hang.add("get_principal")
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(reporting.reconcile(now=world.clock(), read_timeout=None), 0.2)
    fleet = FleetReportingClient({"a": InProcessBuyer(world.platform, _ctx)})
    for bad in (timedelta(0), timedelta(seconds=-1), 30):
        with pytest.raises(ReportingSubscriptionError, match="read_timeout") as raised:
            await reporting.reconcile(read_timeout=bad)  # type: ignore[arg-type]
        assert raised.value.code == "INVALID_REQUEST"
        # Refused before any seller is read, never one issue per seller.
        with pytest.raises(ReportingSubscriptionError, match="read_timeout"):
            await fleet.reconcile(read_timeout=bad)  # type: ignore[arg-type]
        with pytest.raises(ReportingSubscriptionError, match="read_timeout"):
            await reporting.explain(
                account_id=ACCOUNT,
                period="2026-11-01",
                read_timeout=bad,  # type: ignore[arg-type]
            )


async def test_a_read_that_ignores_cancellation_still_releases_the_run() -> None:
    import asyncio

    from adcp.reporting.subscriptions.reconcile import _BoundedClient, _ReadTimeoutError

    finished = asyncio.Event()

    class Stubborn:
        agent_config = "kept"

        async def get_principal(self, request: object) -> str:
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                await asyncio.sleep(0.2)  # unwinds slowly instead of stopping
            finally:
                finished.set()
            return "late"

        async def list_accounts(self, request: object) -> object:
            raise TimeoutError("the transport's own timeout")

    bounded = _BoundedClient(Stubborn(), 0.05)
    assert bounded.agent_config == "kept"
    started = asyncio.get_running_loop().time()
    with pytest.raises(_ReadTimeoutError, match="get_principal did not answer"):
        await bounded.get_principal({})
    assert asyncio.get_running_loop().time() - started < 0.2
    # A client's own TimeoutError is its own failure, not read_timeout's.
    with pytest.raises(TimeoutError, match="transport"):
        await bounded.list_accounts({})
    await asyncio.wait_for(finished.wait(), 1)


class _BuyerAcrossServerVersions(InProcessBuyer):
    def __init__(self, platform, context) -> None:
        super().__init__(platform, context)
        self.mismatches = 1
        self.cursors: list[str | None] = []

    async def get_reporting_status(self, request):
        params = request.model_dump(mode="json", exclude_none=True)
        if params["view"] != "periods":
            return await super().get_reporting_status(request)
        cursor = params.get("pagination", {}).get("cursor")
        self.cursors.append(cursor)
        if cursor and self.mismatches:
            self.mismatches -= 1
            return TaskResult(
                status=TaskStatus.FAILED,
                success=False,
                error="restart the walk",
                adcp_error={"code": "CURSOR_SNAPSHOT_MISMATCH", "message": "restart the walk"},
            )
        params["pagination"] = {**params.get("pagination", {}), "max_results": 1}
        return await super().get_reporting_status(GetReportingStatusRequest.model_validate(params))


async def test_the_synchronous_cli_restarts_a_walk_that_crosses_server_versions(
    monkeypatch, capsys
) -> None:
    import asyncio
    import json

    from adcp.reporting import cli

    world = await _delivered_world()
    buyer = _BuyerAcrossServerVersions(world.platform, _ctx)

    class Agent:
        def __init__(self) -> None:
            self.reporting = ReportingClient(buyer)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

    monkeypatch.setattr(cli, "_agent_client", lambda identifier: Agent())
    loop = asyncio.get_running_loop()
    code = await loop.run_in_executor(None, cli.main, ["reconcile", "--agent", "seller", "--json"])
    assert code == 0
    document = json.loads(capsys.readouterr().out)
    assert buyer.mismatches == 0
    assert "SUBSCRIPTION_LEDGER_UNAVAILABLE" not in [item["code"] for item in document["issues"]]
    assert document["summary"]["delivered"] == 2
    assert buyer.cursors.count(None) == 2
