"""A status read never takes a snapshot past a period whose obligation is not committed.

AdCP ``obligation_availability``: the obligation for a closed period must be
committed before any ``get_reporting_status`` ledger snapshot whose
``ledger_as_of`` is later than ``period.end``, and a snapshot at or before the
boundary must not expose it. The producer commits obligations on its own turn,
so a read that lands between the boundary and that turn holds its boundary at
the period end instead of reporting the read time with the obligation missing.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ProducerOfferings,
    ReportingConfiguration,
    ReportingProducer,
    ReportingRevisionRecord,
    ReportingScheduleSpec,
    ReportingStatusCaller,
    ReportingStatusHandler,
    revision_content_sha256,
)
from adcp.reporting.ledger.notification_models import ReportingStatusScope
from adcp.reporting.ledger.status_projection import (
    StatusProjectionInput,
    project_status_scope,
)
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.service import ReliableReportingService
from tests.test_reporting_ledger import _obligation
from tests.test_reliable_reporting_service import _account_context

from ._generation_support import isolated_reporting_pool

ACCOUNT = "acct_a"
CALLER = ReportingStatusCaller(account_id=ACCOUNT, consumer_id="buyer")
HOURLY = ReportingScheduleSpec(period_duration="PT1H", delivery_sla="PT1H", alignment="utc")


def _at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 9, 1, hour, minute, second, tzinfo=timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _configuration(delivery_config_id: str) -> ReportingConfiguration:
    return ReportingConfiguration(
        delivery_config_id=delivery_config_id,
        delivery_config_version=1,
        account_id=ACCOUNT,
        consumer_id="buyer",
        report_definition_id="daily_delivery_v1",
        reporting_profile="paid_media_delivery",
        feed_purpose="analytics",
        schedule=HOURLY,
        required_finality="snapshot",
        activated_at=_at(0, 20),
        media_buy_ids=("mb_1",),
    )


class _Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


class _NullSource:
    """Closing a period never touches the source."""

    @property
    def capabilities(self) -> Any:  # pragma: no cover - never reached
        raise AssertionError("period close must not touch the source")

    async def execute(self, request: Any, *, cancel: Any, heartbeat: Any = None) -> Any:
        raise AssertionError("period close must not touch the source")  # pragma: no cover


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


async def _install(store: Any, *ids: str) -> tuple[ReportingProducer, list[ReportingConfiguration]]:
    configurations = [_configuration(item) for item in ids]
    for configuration in configurations:
        await store.put_configuration(configuration)
    producer = ReportingProducer(source=_NullSource(), offerings=ProducerOfferings(), store=store)
    return producer, configurations


async def _periods(handler: ReportingStatusHandler, **request: Any) -> dict[str, Any]:
    pages: list[dict[str, Any]] = []
    cursor = None
    while True:
        body: dict[str, Any] = {"view": "periods", **request}
        if cursor is not None:
            body["pagination"] = {"cursor": cursor}
        page = await handler.handle(body, caller=CALLER)
        pages.append(page)
        cursor = page["pagination"].get("cursor")
        if not page["pagination"]["has_more"]:
            break
    merged = dict(pages[-1])
    for key in ("periods", "revisions", "adjustments"):
        merged[key] = [item for page in pages for item in page[key]]
    assert {page["ledger_snapshot_id"] for page in pages} == {pages[0]["ledger_snapshot_id"]}
    assert {page["ledger_as_of"] for page in pages} == {pages[0]["ledger_as_of"]}
    return merged


def _closed(periods: dict[str, Any]) -> set[tuple[str, str]]:
    return {(item["delivery_config_id"], item["period"]["end"]) for item in periods["periods"]}


def _revision(obligation_id: str, *, created_at: datetime) -> tuple[ReportingRevisionRecord, list]:
    rows: list[dict[str, Any]] = [{"media_buy_id": "mb_1", "impressions": 5}]
    totals = (("impressions", "5"),)
    revision = ReportingRevisionRecord(
        reporting_revision_id="rpr_after_boundary",
        account_id=ACCOUNT,
        reporting_obligation_id=obligation_id,
        finality="snapshot",
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id="rpr_after_boundary",
            row_count=len(rows),
            control_totals=totals,
            reporting_rows=rows,
        ),
        row_count=len(rows),
        control_totals=totals,
        observed_at=_at(2),
        data_through=_at(2),
        created_at=created_at,
    )
    return revision, rows


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_a_read_just_after_a_boundary_waits_for_the_obligation(backend: str) -> None:
    clock = _Clock(_at(2, 1))
    async with _ledger(backend, clock) as store:
        producer, (config,) = await _install(store, "feed_a")
        await producer.close_elapsed_periods(config, now=_at(2, 1))
        handler = ReportingStatusHandler(store)

        # 03:00 has passed but the worker has not run: [02:00, 03:00) is owed
        # and uncommitted. The snapshot stays at the boundary, where it is not
        # yet owed, rather than claiming 03:00:10 without it.
        clock.now = _at(3, 0, 10)
        summary = await handler.handle({"view": "summary"}, caller=CALLER)
        assert summary["ledger_as_of"] == _iso(_at(3))
        assert summary["obligation_counts"]["total"] == 1
        periods = await _periods(handler)
        assert periods["ledger_as_of"] == _iso(_at(3))
        assert _closed(periods) == {("feed_a", _iso(_at(2)))}

        await producer.close_elapsed_periods(config, now=clock.now)
        clock.now = _at(3, 0, 20)
        periods = await _periods(handler)
        assert periods["ledger_as_of"] == _iso(_at(3, 0, 20))
        assert _closed(periods) == {("feed_a", _iso(_at(2))), ("feed_a", _iso(_at(3)))}


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_records_committed_after_the_held_boundary_replay_after_the_close(
    backend: str,
) -> None:
    clock = _Clock(_at(2, 1))
    async with _ledger(backend, clock) as store:
        producer, (feed_a, feed_b) = await _install(store, "feed_a", "feed_b")
        for config in (feed_a, feed_b):
            await producer.close_elapsed_periods(config, now=_at(2, 1))
        handler = ReportingStatusHandler(store)

        # One generation closed 03:00, the other has not. A snapshot at 03:00
        # must expose neither [02:00, 03:00) obligation.
        clock.now = _at(3, 0, 5)
        await producer.close_elapsed_periods(feed_a, now=clock.now)
        clock.now = _at(3, 0, 10)
        held = await _periods(handler)
        assert held["ledger_as_of"] == _iso(_at(3))
        assert _closed(held) == {("feed_a", _iso(_at(2))), ("feed_b", _iso(_at(2)))}
        summary = await handler.handle({"view": "summary"}, caller=CALLER)
        assert summary["ledger_as_of"] == _iso(_at(3))
        assert summary["obligation_counts"]["total"] == 2

        # The checkpoint stops before what the held snapshot hid, so the next
        # incremental read returns feed_a's obligation instead of skipping it.
        await producer.close_elapsed_periods(feed_b, now=_at(3, 0, 20))
        clock.now = _at(3, 0, 30)
        later = await _periods(handler, changes_after=held["changes_checkpoint"])
        assert later["ledger_as_of"] == _iso(_at(3, 0, 30))
        assert {("feed_a", _iso(_at(3))), ("feed_b", _iso(_at(3)))} <= _closed(later)


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_a_revision_published_after_the_held_boundary_is_unavailable_not_unknown(
    backend: str,
) -> None:
    clock = _Clock(_at(2, 1))
    async with _ledger(backend, clock) as store:
        producer, (feed_a, feed_b) = await _install(store, "feed_a", "feed_b")
        closed = await producer.close_elapsed_periods(feed_a, now=_at(2, 1))
        await producer.close_elapsed_periods(feed_b, now=_at(2, 1))
        await producer.close_elapsed_periods(feed_a, now=_at(3, 0, 5))
        revision, rows = _revision(closed[0].reporting_obligation_id, created_at=_at(3, 0, 6))
        await store.commit_revision(revision, rows)
        handler = ReportingStatusHandler(store)

        clock.now = _at(3, 0, 10)
        held = await _periods(handler)
        assert held["revisions"] == []
        with pytest.raises(LedgerConflictError) as error:
            await handler.handle(
                {"view": "revision", "reporting_revision_id": revision.reporting_revision_id},
                caller=CALLER,
            )
        assert error.value.code == "REPORTING_STATUS_UNAVAILABLE"
        service = ReliableReportingService(
            store=store,
            account_context=_account_context,
            caller_resolver=lambda *_: CALLER,
            clock=clock,
        )
        foreign = ReliableReportingService(
            store=store,
            account_context=_account_context,
            caller_resolver=lambda *_: ReportingStatusCaller(ACCOUNT, "another-buyer"),
            clock=clock,
        )
        with pytest.raises(LedgerConflictError) as error:
            await foreign._get_revision_content(
                {"reporting_revision_id": revision.reporting_revision_id}, None
            )
        assert error.value.code == "REFERENCE_NOT_FOUND"
        with pytest.raises(LedgerConflictError) as error:
            await service._get_revision_content(
                {"reporting_revision_id": revision.reporting_revision_id}, None
            )
        assert error.value.code == "REPORTING_STATUS_UNAVAILABLE"

        await producer.close_elapsed_periods(feed_b, now=_at(3, 0, 20))
        clock.now = _at(3, 0, 30)
        exact = await handler.handle(
            {"view": "revision", "reporting_revision_id": revision.reporting_revision_id},
            caller=CALLER,
        )
        assert exact["revision"]["reporting_revision_id"] == revision.reporting_revision_id
        content = await service._get_revision_content(
            {"reporting_revision_id": revision.reporting_revision_id}, None
        )
        assert content["reporting_revision"] == exact["revision"]


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_a_close_stuck_after_the_grace_is_visible_and_escalates(
    backend: str,
) -> None:
    clock = _Clock(_at(1))
    async with _ledger(backend, clock) as store:
        producer, (config,) = await _install(store, "feed_a")

        # A close that has not happened minutes after its boundary is stuck,
        # not in progress: holding every read there would freeze the caller's
        # whole ledger and hide lateness everywhere else.
        clock.now = _at(2, 6)
        summary = await ReportingStatusHandler(store).handle({"view": "summary"}, caller=CALLER)
        assert summary["ledger_as_of"] == _iso(_at(2, 6))
        assert summary["health"] == "delayed"
        assert summary["scope"]["scope_closed"] is False
        assert summary["obligation_counts"]["total"] == 0
        (issue,) = summary["issues"]
        assert issue == {
            "issue_id": issue["issue_id"],
            "code": "PRODUCTION_FAILED",
            "severity": "delayed",
            "responsible_party": "seller",
            "recommended_action": "wait_for_retry",
            "delivery_config_id": "feed_a",
            "delivery_config_version": 1,
            "feed_purpose": "analytics",
            "period_start": _at(1).isoformat(),
            "period_end": _at(2).isoformat(),
            "expected_at": _at(3).isoformat(),
        }

        clock.now = _at(9)
        escalated = await ReportingStatusHandler(store).handle({"view": "summary"}, caller=CALLER)
        assert escalated["health"] == "action_required"
        assert escalated["scope"]["scope_closed"] is False
        (escalated_issue,) = escalated["issues"]
        assert escalated_issue["issue_id"] == issue["issue_id"]
        assert escalated_issue["severity"] == "action_required"
        assert escalated_issue["recommended_action"] == "contact_seller"

        clock.now = _at(2, 6)
        held = await ReportingStatusHandler(store, period_close_grace=timedelta(minutes=10)).handle(
            {"view": "summary"}, caller=CALLER
        )
        assert held["ledger_as_of"] == _iso(_at(2))

        clock.now = _at(2, 7)
        await producer.close_elapsed_periods(config, now=clock.now)
        recovered = await ReportingStatusHandler(store).handle({"view": "summary"}, caller=CALLER)
        assert recovered["health"] == "waiting"
        assert recovered["issues"] == []
        assert recovered["scope"]["scope_closed"] is True


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_a_later_period_filter_still_exposes_its_missing_obligation(backend: str) -> None:
    clock = _Clock(_at(4, 6))
    async with _ledger(backend, clock) as store:
        await _install(store, "feed_a")
        summary = await ReportingStatusHandler(store).handle(
            {
                "view": "summary",
                "period": {"start": _iso(_at(3)), "end": _iso(_at(4))},
            },
            caller=CALLER,
        )
        assert summary["health"] == "delayed"
        assert summary["scope"]["scope_closed"] is False
        (issue,) = summary["issues"]
        assert issue["code"] == "PRODUCTION_FAILED"
        assert (issue["period_start"], issue["period_end"]) == (
            _at(3).isoformat(),
            _at(4).isoformat(),
        )


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_a_later_committed_obligation_does_not_hide_an_earlier_gap(backend: str) -> None:
    clock = _Clock(_at(3, 6))
    async with _ledger(backend, clock) as store:
        _, (configuration,) = await _install(store, "feed_a")
        await store.commit_obligation(_obligation(configuration, ordinal=2))

        summary = await ReportingStatusHandler(store).handle({"view": "summary"}, caller=CALLER)
        assert summary["health"] == "delayed"
        (issue,) = summary["issues"]
        assert issue["code"] == "PRODUCTION_FAILED"
        assert (issue["period_start"], issue["period_end"]) == (
            _at(1).isoformat(),
            _at(2).isoformat(),
        )


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_status_projection_schedules_missing_period_visibility_before_close(
    backend: str,
) -> None:
    clock = _Clock(_at(1, 30))
    async with _ledger(backend, clock) as store:
        await _install(store, "feed_a")
        snapshot = await store.read_status_snapshot(caller=CALLER)
        result = project_status_scope(
            StatusProjectionInput(
                snapshot,
                ReportingStatusScope(ACCOUNT, consumer_id="buyer"),
            )
        )
        assert result.issues == ()
        assert result.next_due_at == _at(2, 5)
