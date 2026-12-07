"""A revision whose owed content cannot be served or verified opens REVISION_UNREADABLE.

AdCP ``revision_unreadable``: the issue names the revision and the affected
obligation, the obligation is neither healthy nor complete while it is open,
and exact reads answer ``SERVICE_UNAVAILABLE`` -- never not-found and never
rows that fail the binding. A seller that finds the content lost on an exact
read opens the issue rather than waiting for an operator.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from adcp.exceptions import ADCPTaskError
from adcp.reporting._errors import installed_reporting_call
from adcp.reporting.fixtures import redacted_capabilities
from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ReportingConfiguration,
    ReportingObligationRecord,
    ReportingRevisionRecord,
    ReportingScheduleSpec,
    ReportingStatusCaller,
    ReportingStatusHandler,
    derive_period,
    revision_content_sha256,
)
from adcp.reporting.service import ReliableReportingService
from adcp.reporting.testing import DeterministicReportingClock, ScriptedReportingAdapter
from adcp.server.base import ToolContext
from adcp.validation.schema_loader import get_named_validator
from tests.test_reliable_reporting_service import (
    NOW,
    _account_context,
    _capability_offering,
    _configuration,
    _generation_key,
    _rows,
)

from ._generation_support import isolated_reporting_pool
from ._production_support import production_harness

ACCOUNT = "acct_a"
CALLER = ReportingStatusCaller(account_id=ACCOUNT, consumer_id="buyer")
HOURLY = ReportingScheduleSpec(period_duration="PT1H", delivery_sla="PT1H", alignment="utc")
START = datetime(2026, 9, 1, 1, tzinfo=timezone.utc)


def _configuration_a() -> ReportingConfiguration:
    return ReportingConfiguration(
        delivery_config_id="feed_a",
        delivery_config_version=1,
        account_id=ACCOUNT,
        consumer_id="buyer",
        report_definition_id="daily_delivery_v1",
        reporting_profile="paid_media_delivery",
        feed_purpose="analytics",
        schedule=HOURLY,
        required_finality="snapshot",
        activated_at=START,
        deactivated_at=START + timedelta(hours=1),
        media_buy_ids=("mb_1",),
    )


def _obligation(configuration: ReportingConfiguration) -> ReportingObligationRecord:
    from adcp.reporting.ledger.models import first_ordinal_after

    ordinal = first_ordinal_after(HOURLY, account_timezone="UTC", activated_at=START)
    period = derive_period(HOURLY, account_timezone="UTC", ordinal=ordinal)
    assert period.start == START
    return ReportingObligationRecord(
        reporting_obligation_id="rpo_unreadable",
        account_id=ACCOUNT,
        consumer_id="buyer",
        delivery_config_id=configuration.delivery_config_id,
        delivery_config_version=1,
        report_definition_id=configuration.report_definition_id,
        reporting_profile=configuration.reporting_profile,
        feed_purpose=configuration.feed_purpose,
        period=period,
        scope_resolved_at=period.end,
        media_buy_ids=("mb_1",),
        required_finality="snapshot",
        automated_recovery_deadline_at=period.expected_at + timedelta(hours=6),
        schedule=HOURLY,
        created_at=period.end,
        currency="USD",
    )


def _revision(
    obligation: ReportingObligationRecord, revision_id: str, *, created_at: datetime, **extra: Any
) -> tuple[ReportingRevisionRecord, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = [{"media_buy_id": "mb_1", "impressions": 5}]
    totals = (("impressions", "5"),)
    revision = ReportingRevisionRecord(
        reporting_revision_id=revision_id,
        account_id=ACCOUNT,
        reporting_obligation_id=obligation.reporting_obligation_id,
        finality="snapshot",
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id=revision_id,
            row_count=len(rows),
            control_totals=totals,
            reporting_rows=rows,
        ),
        row_count=len(rows),
        control_totals=totals,
        observed_at=created_at,
        data_through=obligation.period.end,
        created_at=created_at,
        **extra,
    )
    return revision, rows


class _Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


@asynccontextmanager
async def _ledger(backend: str, clock: _Clock) -> AsyncIterator[Any]:
    if backend == "memory":
        yield InMemoryReportingLedgerStore(clock=clock)
        return
    from adcp_reporting_storage import PgReportingLedgerStore

    async with isolated_reporting_pool() as pool:
        store = PgReportingLedgerStore(pool=pool, clock=clock)
        await store.create_schema()
        yield store


def _valid(response: dict[str, Any]) -> dict[str, Any]:
    validator = get_named_validator("media-buy/get-reporting-status-response.json")
    assert validator is not None
    assert not list(validator.iter_errors(response))
    return response


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_an_unreadable_revision_raises_revision_unreadable_naming_it(backend: str) -> None:
    clock = _Clock(START + timedelta(hours=1, minutes=30))
    async with _ledger(backend, clock) as store:
        configuration = _configuration_a()
        await store.put_configuration(configuration)
        obligation = await store.commit_obligation(_obligation(configuration))
        revision, rows = _revision(obligation, "rpr_lost", created_at=obligation.period.end)
        await store.commit_revision(revision, rows)
        handler = ReportingStatusHandler(store)
        assert (await handler.handle({"view": "summary"}, caller=CALLER))["health"] == "complete"

        await store.set_revision_readable(
            account_id=ACCOUNT, reporting_revision_id="rpr_lost", readable=False
        )
        summary = _valid(await handler.handle({"view": "summary"}, caller=CALLER))
        # Neither healthy nor complete while the issue is open.
        assert summary["health"] == "action_required"
        assert summary["obligation_counts"]["complete"] == 0
        (issue,) = summary["issues"]
        assert issue["code"] == "REVISION_UNREADABLE"
        assert issue["reporting_revision_id"] == "rpr_lost"
        assert issue["reporting_obligation_id"] == obligation.reporting_obligation_id
        assert (issue["severity"], issue["responsible_party"], issue["recommended_action"]) == (
            "action_required",
            "seller",
            "contact_seller",
        )
        # The revision stays listed.
        periods = await handler.handle({"view": "periods"}, caller=CALLER)
        assert [r["reporting_revision_id"] for r in periods["revisions"]] == ["rpr_lost"]

        await store.set_revision_readable(
            account_id=ACCOUNT, reporting_revision_id="rpr_lost", readable=True
        )
        repaired = await handler.handle({"view": "summary"}, caller=CALLER)
        assert (repaired["health"], repaired["issues"]) == ("complete", [])


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_a_superseded_revision_is_owed_until_its_retention_window_passes(
    backend: str,
) -> None:
    clock = _Clock(START + timedelta(hours=1, minutes=30))
    async with _ledger(backend, clock) as store:
        configuration = _configuration_a()
        await store.put_configuration(configuration)
        obligation = await store.commit_obligation(_obligation(configuration))
        first, rows = _revision(obligation, "rpr_first", created_at=obligation.period.end)
        await store.commit_revision(first, rows)
        second, rows = _revision(
            obligation,
            "rpr_second",
            created_at=obligation.period.end + timedelta(minutes=10),
            supersedes_reporting_revision_id="rpr_first",
        )
        await store.commit_revision(second, rows)
        await store.set_revision_readable(
            account_id=ACCOUNT, reporting_revision_id="rpr_first", readable=False
        )
        handler = ReportingStatusHandler(store)

        # The snapshot the current revision immediately supersedes is owed.
        summary = _valid(await handler.handle({"view": "summary"}, caller=CALLER))
        assert summary["health"] == "action_required"
        assert [(i["code"], i["reporting_revision_id"]) for i in summary["issues"]] == [
            ("REVISION_UNREADABLE", "rpr_first")
        ]

        # Two restatements later, and past the recovery window after it was
        # superseded, its content may be compacted: losing it is no issue.
        third, rows = _revision(
            obligation,
            "rpr_third",
            created_at=obligation.period.end + timedelta(minutes=20),
            supersedes_reporting_revision_id="rpr_second",
        )
        await store.commit_revision(third, rows)
        clock.now = obligation.period.end + timedelta(hours=7)
        settled = await handler.handle({"view": "summary"}, caller=CALLER)
        assert (settled["health"], settled["issues"]) == ("complete", [])


def _inline_service(clock: DeterministicReportingClock) -> ReliableReportingService:
    service = ReliableReportingService.memory(
        account_context=_account_context,
        caller_resolver=lambda _request, _context: ReportingStatusCaller(
            account_id="account-redacted", consumer_id="buyer-1"
        ),
        clock=clock,
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(17)]),
        capability_offerings=[_capability_offering("gam")],
    )
    return service


async def _exact(service: ReliableReportingService, revision_id: str) -> Any:
    return await installed_reporting_call(
        "get_media_buy_delivery",
        lambda: service.get_revision_content(
            {"reporting_revision_id": revision_id, "pagination": {"limit": 100}}
        ),
    )


async def test_inline_exact_read_never_serves_rows_that_fail_the_binding() -> None:
    clock = DeterministicReportingClock(NOW)
    service = _inline_service(clock)
    await service.configure(_configuration())
    turn = await service.run_worker(now=NOW)
    revision_id = turn.configurations[_generation_key("gam")].revisions_committed[0]
    assert (await _exact(service, revision_id))["reporting_rows"][0]["impressions"] == 17

    store = service.store
    assert isinstance(store, InMemoryReportingLedgerStore)
    store._rows[revision_id] = tuple({**row, "impressions": 99} for row in store._rows[revision_id])
    with pytest.raises(ADCPTaskError) as error:
        await _exact(service, revision_id)
    assert [e.code for e in error.value.errors] == ["SERVICE_UNAVAILABLE"]

    # The loss is recorded, so the next status read opens the issue.
    status = await service.get_reporting_status({"view": "summary"})
    assert status["health"] == "action_required"
    assert [(i["code"], i["reporting_revision_id"]) for i in status["issues"]] == [
        ("REVISION_UNREADABLE", revision_id)
    ]
    with pytest.raises(ADCPTaskError) as error:
        await _exact(service, revision_id)
    assert [e.code for e in error.value.errors] == ["SERVICE_UNAVAILABLE"]


async def test_inline_exact_read_of_a_revision_marked_unreadable_is_unavailable() -> None:
    clock = DeterministicReportingClock(NOW)
    service = _inline_service(clock)
    await service.configure(_configuration())
    turn = await service.run_worker(now=NOW)
    revision_id = turn.configurations[_generation_key("gam")].revisions_committed[0]
    await service.store.set_revision_readable(
        account_id="account-redacted", reporting_revision_id=revision_id, readable=False
    )
    with pytest.raises(ADCPTaskError) as error:
        await _exact(service, revision_id)
    assert [e.code for e in error.value.errors] == ["SERVICE_UNAVAILABLE"]


async def test_production_exact_read_records_lost_rows(tmp_path) -> None:
    async with production_harness("memory", tmp_path / "destination.sqlite", count=3) as h:
        item = h.item
        await h.production.activate(account_id=item.config.account_id)
        store = h.store
        revision_id = item.revision.reporting_revision_id
        store._rows[revision_id] = store._rows[revision_id][:-1]
        context = ToolContext(caller_identity=item.binding.consumer_id)
        account = {"account_id": item.config.account_id}
        with pytest.raises(ADCPTaskError) as error:
            await h.production.handler.get_media_buy_delivery(
                {"account": account, "reporting_revision_id": revision_id}, context
            )
        assert [e.code for e in error.value.errors] == ["SERVICE_UNAVAILABLE"]
        recorded = await store.get_revision(
            account_id=item.config.account_id, reporting_revision_id=revision_id
        )
        assert recorded is not None and recorded.readable is False
        assert replace(recorded, readable=True) == item.revision


def _many_rows(count: int) -> list[dict[str, Any]]:
    return [{"media_buy_id": "mb_1", "row": index, "impressions": 1} for index in range(count)]


async def _many_row_revision(
    store: InMemoryReportingLedgerStore, count: int
) -> ReportingRevisionRecord:
    configuration = _configuration_a()
    await store.put_configuration(configuration)
    obligation = await store.commit_obligation(_obligation(configuration))
    rows = _many_rows(count)
    totals = (("impressions", str(count)),)
    revision = ReportingRevisionRecord(
        reporting_revision_id="rpr_many",
        account_id=ACCOUNT,
        reporting_obligation_id=obligation.reporting_obligation_id,
        finality="snapshot",
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id="rpr_many",
            row_count=count,
            control_totals=totals,
            reporting_rows=rows,
        ),
        row_count=count,
        control_totals=totals,
        observed_at=obligation.period.end,
        data_through=obligation.period.end,
        created_at=obligation.period.end,
    )
    await store.commit_revision(revision, rows)
    return revision


async def test_verifying_a_walk_reads_every_page_the_store_serves() -> None:
    from adcp.reporting.ledger.revision_content import verify_revision_content
    from adcp.reporting.ledger.row_storage_errors import ReportingRowStoreError

    store = InMemoryReportingLedgerStore()
    revision = await _many_row_revision(store, 1201)
    first = await store.read_revision_rows(
        account_id=ACCOUNT, reporting_revision_id="rpr_many", limit=1
    )
    assert first.has_more
    await verify_revision_content(store, revision, first)

    # A row past the first page that no longer matches the binding is caught.
    stored = list(store._rows["rpr_many"])
    stored[1000] = {**stored[1000], "impressions": 2}
    store._rows["rpr_many"] = tuple(stored)
    with pytest.raises(ReportingRowStoreError) as error:
        await verify_revision_content(store, revision, first)
    assert error.value.code == "ROWS_INTEGRITY_FAILED"
