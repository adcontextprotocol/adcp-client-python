"""Versioned complete forecasts preserve activation, due times and captured state."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from itertools import islice
from zoneinfo import ZoneInfo

import pytest

from adcp.reporting.ledger import (
    ConsumerStatusRecord,
    ProducerOfferings,
    ReportingProducer,
    ReportingScheduleSpec,
)
from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller
from adcp.reporting.ledger.consumer_status import validate_consumer_status_timing
from adcp.reporting.ledger.models import period_key_for_start
from adcp.reporting.ledger.notification_models import ReportingStatusScope
from adcp.reporting.ledger.producer import _source_local_date
from adcp.reporting.ledger.schedule import committed_periods, next_reporting_expectation
from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
from adcp.reporting.ledger.status_projection import StatusProjectionInput, project_status_scope
from adcp.types import GetReportingStatusResponse
from adcp.validation.schema_loader import get_validator
from tests._release_lanes import frozen_input_available

from ._generation_support import START, UncalledSource, configuration, revision_for
from ._reliable_support import reliable_factory


@pytest.fixture(
    params=[("memory", False), ("memory", True), ("postgres", False), ("postgres", True)]
)
async def schedules(request):
    backend, notifications = request.param
    async with reliable_factory(backend, notifications=notifications) as harness:
        yield harness


def hour(value):
    return START + timedelta(hours=value)


@pytest.mark.parametrize(
    "activation,deactivation,now,legacy_due,rc6_start,closed",
    [
        (0, None, 0.5, 2, 1, 0),  # mid-period, no obligation or coverage yet
        (0, None, 1, 2, 2, 1),  # closes at 01:00, due at 02:00
        (0, None, 1.5, 2, 2, 1),
        (0, None, 2, 3, 3, 2),  # strictly future expectation at the exact SLA
        (0, None, 2.5, 3, 3, 2),
        (3, None, 0.5, 5, 3, 0),  # already committed future activation
        (0.5, None, 0.5, 3, 1, 0),  # first full period only
        (1, None, 1, 3, 2, 0),
        (0, 3, 0.5, 2, 1, 0),  # future deactivation
        (0, 1, 2, None, None, 1),  # stop exactly at the next start
        (0, 0.5, 0.5, 2, None, 0),  # begun full period remains owed
        (0, 0.5, 2, None, None, 1),
        (1, 1, 0.5, None, None, 0),  # no committed active interval
        (None, None, 0.5, None, None, 0),
    ],
)
@pytest.mark.parametrize("adcp_version", ["3.2-rc.3", "3.2-rc.6"])
async def test_complete_forecast_retains_versioned_activation_and_due_boundaries(
    schedules, activation, deactivation, now, legacy_due, rc6_start, closed, adcp_version
):
    h = schedules
    h.clock.now = hour(now)
    config = replace(
        configuration(),
        activated_at=hour(activation) if activation is not None else None,
        deactivated_at=hour(deactivation) if deactivation is not None else None,
    )
    await h.store.put_configuration(config)
    producer = ReportingProducer(
        source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
    )
    obligations = await producer.close_elapsed_periods(config, now=h.clock())
    assert len(obligations) == closed
    production_operation_1 = await producer.close_elapsed_periods(config, now=h.clock())
    assert production_operation_1 == []
    # Completing all existing evidence must not erase tomorrow's commitment.
    for obligation in obligations:
        revision, rows = revision_for(obligation, suffix=obligation.reporting_obligation_id)
        await h.store.commit_revision(revision, rows)
    handler = ReportingStatusHandler(h.store)
    for consumer in ("buyer",):
        raw = await handler.handle(
            {"adcp_version": adcp_version}, caller=ReportingStatusCaller("acct_a", consumer)
        )
        GetReportingStatusResponse.model_validate(raw)
        if frozen_input_available(adcp_version):
            validator = get_validator("get_reporting_status", "sync", version=adcp_version)
            assert validator is not None
            validator.validate(raw)
        assert raw["health"] == "complete"
        assert raw["obligation_counts"]["total"] == closed
        # Complete rc.6 forecasts name the next start, never the obligation due time.
        expected = rc6_start if adcp_version == "3.2-rc.6" else legacy_due
        assert raw.get("next_expected_at") == (
            hour(expected).isoformat().replace("+00:00", "Z") if expected is not None else None
        )
        if not closed:
            assert raw["coverage"]["media_buy_ids"] == []
            assert raw["issues"] == []


@pytest.mark.parametrize("adcp_version,expected_minute", [("3.2-rc.3", 10), ("3.2-rc.6", 0)])
async def test_nearest_generation_and_account_filters_use_captured_not_current_configuration(
    schedules, adcp_version, expected_minute
):
    h = schedules
    h.clock.now = hour(0.5)
    first = replace(configuration(), deactivated_at=None)
    second = replace(
        first, delivery_config_version=2, schedule=replace(first.schedule, delivery_sla="PT10M")
    )
    foreign = replace(
        first, account_id="acct_b", schedule=replace(first.schedule, delivery_sla="PT0S")
    )
    await h.store.put_configuration(first)
    await h.store.put_configuration(second)
    await h.store.put_configuration(foreign)
    handler = ReportingStatusHandler(h.store)
    caller = ReportingStatusCaller("acct_a", "buyer")
    captured = await h.store.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer"))
    expected = hour(1) + timedelta(minutes=expected_minute)
    request = {"adcp_version": adcp_version}
    original = handler.render_snapshot(request, caller=caller, snapshot=captured)
    assert original["next_expected_at"] == expected.isoformat().replace("+00:00", "Z")
    await h.store.put_configuration(replace(second, deactivated_at=hour(0)))
    h.clock.now = hour(5)
    assert handler.render_snapshot(request, caller=caller, snapshot=captured) == original
    for filters in (
        {"delivery_config_ids": ["absent"]},
        {"feed_purposes": ["billing"]},
        {"media_buy_ids": ["foreign-buy"]},
        {"period": {"start": hour(-2).isoformat(), "end": hour(0).isoformat()}},
    ):
        assert "next_expected_at" not in handler.render_snapshot(
            {**request, **filters}, caller=caller, snapshot=captured
        )


async def test_successor_generation_retires_frozen_obligations_at_the_cutover(schedules):
    h = schedules
    predecessor = replace(configuration(), deactivated_at=None)
    await h.store.put_configuration(predecessor)
    producer = ReportingProducer(
        source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
    )
    predecessor_obligations = await producer.close_elapsed_periods(predecessor, now=hour(3))
    cutover = predecessor_obligations[-1].period.start
    await h.store.put_configuration(replace(predecessor, deactivated_at=cutover))
    successor = replace(
        predecessor,
        delivery_config_version=2,
        activated_at=cutover,
        deactivated_at=hour(3),
    )
    await h.store.put_configuration(successor)
    successor_obligations = await producer.close_elapsed_periods(successor, now=hour(3))

    for obligation in (*predecessor_obligations[:-1], *successor_obligations):
        revision, rows = revision_for(obligation, suffix=obligation.reporting_obligation_id)
        await h.store.commit_revision(revision, rows)

    h.clock.now = hour(10)
    raw = await ReportingStatusHandler(h.store).handle(
        {"adcp_version": "3.2-rc.6"},
        caller=ReportingStatusCaller("acct_a", "buyer"),
    )
    assert raw["health"] == "complete"
    assert raw["obligation_counts"]["total"] == len(predecessor_obligations)
    assert not any(issue["code"] == "REPORT_OVERDUE" for issue in raw["issues"])


async def test_active_successor_owns_missing_periods_after_the_cutover(schedules):
    h = schedules
    predecessor = replace(configuration(), deactivated_at=None)
    await h.store.put_configuration(predecessor)
    producer = ReportingProducer(
        source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
    )
    predecessor_obligations = await producer.close_elapsed_periods(predecessor, now=hour(3))
    cutover = predecessor_obligations[-1].period.start
    await h.store.put_configuration(replace(predecessor, deactivated_at=cutover))
    successor = replace(
        predecessor,
        delivery_config_version=2,
        activated_at=cutover,
        deactivated_at=None,
    )
    await h.store.put_configuration(successor)
    successor_obligations = await producer.close_elapsed_periods(successor, now=hour(3))

    for obligation in (*predecessor_obligations[:-1], *successor_obligations):
        revision, rows = revision_for(obligation, suffix=obligation.reporting_obligation_id)
        await h.store.commit_revision(revision, rows)

    h.clock.now = hour(10)
    raw = await ReportingStatusHandler(h.store).handle(
        {"adcp_version": "3.2-rc.6"},
        caller=ReportingStatusCaller("acct_a", "buyer"),
    )
    assert raw["obligation_counts"]["total"] == len(predecessor_obligations)
    assert not any(issue["code"] == "REPORT_OVERDUE" for issue in raw["issues"])
    assert {(issue["code"], issue["delivery_config_version"]) for issue in raw["issues"]} == {
        ("PRODUCTION_FAILED", 2)
    }


async def test_exact_cutover_obligation_lookup_is_resolvable_but_not_owed(schedules):
    h = schedules
    predecessor = replace(configuration(), deactivated_at=None)
    await h.store.put_configuration(predecessor)
    producer = ReportingProducer(
        source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
    )
    obligations = await producer.close_elapsed_periods(predecessor, now=hour(3))
    superseded = obligations[-1]
    await h.store.put_configuration(replace(predecessor, deactivated_at=superseded.period.start))
    h.clock.now = hour(10)
    snapshot = await h.store.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer"))

    result = project_status_scope(
        StatusProjectionInput(
            snapshot,
            ReportingStatusScope.for_obligation(superseded, "buyer"),
        )
    )

    assert [item.obligation for item in result.obligations] == [superseded]
    assert result.health == "complete"
    assert result.obligations[0].projection.production_status == "not_due"
    assert result.issues == ()


async def test_generation_cutover_retains_committed_official_evidence(schedules):
    h = schedules
    configuration_record = replace(configuration(), deactivated_at=None)
    await h.store.put_configuration(configuration_record)
    producer = ReportingProducer(
        source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
    )
    obligations = await producer.close_elapsed_periods(configuration_record, now=hour(4))
    cutover = obligations[-2].period.start

    for obligation in obligations[:-1]:
        revision, rows = revision_for(obligation, suffix=obligation.reporting_obligation_id)
        if obligation.period.start == cutover:
            revision = replace(
                revision,
                finality="official",
                finality_basis="source_final",
                finality_policy_id="policy-v1",
                finalized_at=obligation.period.end,
            )
        await h.store.commit_revision(revision, rows)
    await h.store.put_configuration(replace(configuration_record, deactivated_at=cutover))

    h.clock.now = hour(10)
    raw = await ReportingStatusHandler(h.store).handle(
        {"adcp_version": "3.2-rc.6"},
        caller=ReportingStatusCaller("acct_a", "buyer"),
    )
    assert raw["health"] == "complete"
    assert raw["obligation_counts"]["total"] == len(obligations) - 1
    assert not any(issue["code"] == "REPORT_OVERDUE" for issue in raw["issues"])


@pytest.mark.parametrize(
    "date,hours", [("2026-03-08T05:00:00+00:00", 23), ("2026-11-01T04:00:00+00:00", 25)]
)
def test_civil_days_across_dst_preserve_the_captured_timezone_and_sla(date, hours):
    start = datetime.fromisoformat(date)
    config = replace(
        configuration(),
        activated_at=start,
        deactivated_at=start + timedelta(days=3),
        account_timezone="America/New_York",
        schedule=ReportingScheduleSpec("P1D", "PT1H", "account_timezone", period_anchor=start),
    )
    first = next(committed_periods(config))
    assert first.start == start
    assert first.end - first.start == timedelta(hours=hours)
    assert (
        next_reporting_expectation((config,), (), as_of=start + timedelta(hours=1))
        == first.expected_at
    )
    assert next_reporting_expectation((config,), (), as_of=first.expected_at) > first.expected_at


@pytest.mark.parametrize(
    "zone_name,local_date,start,end",
    [
        (
            "America/New_York",
            "2026-03-08",
            "2026-03-08T05:00:00+00:00",
            "2026-03-09T04:00:00+00:00",
        ),
        (
            "America/New_York",
            "2026-11-01",
            "2026-11-01T04:00:00+00:00",
            "2026-11-02T05:00:00+00:00",
        ),
        ("Asia/Kolkata", "2026-09-15", "2026-09-14T18:30:00+00:00", "2026-09-15T18:30:00+00:00"),
    ],
)
def test_source_timezone_daily_periods_are_local_midnights_with_stable_identity(
    zone_name, local_date, start, end
):
    first_start = datetime.fromisoformat(start)
    first_end = datetime.fromisoformat(end)
    config = replace(
        configuration(),
        account_timezone="UTC",
        activated_at=first_start,
        deactivated_at=first_end,
        schedule=ReportingScheduleSpec("P1D", "PT1H", "source_timezone", zone_name),
    )
    first = next(committed_periods(config))
    assert first.start == first_start
    assert first.end == first_end
    assert first.start.astimezone(ZoneInfo(zone_name)).date().isoformat() == local_date
    assert _source_local_date(first.start, first.source_timezone) == local_date
    assert first.source_timezone == zone_name
    assert first.period_key.startswith(local_date)
    assert first.expected_at == first_end + timedelta(hours=1)
    assert next(committed_periods(config)).period_key == first.period_key
    assert next_reporting_expectation((config,), (), as_of=first_start) == first.expected_at


def test_repeated_local_hour_has_distinct_period_keys() -> None:
    first = period_key_for_start(
        datetime(2026, 11, 1, 5, tzinfo=timezone.utc), "America/New_York", "PT1H"
    )
    second = period_key_for_start(
        datetime(2026, 11, 1, 6, tzinfo=timezone.utc), "America/New_York", "PT1H"
    )
    assert first == "2026-11-01T01:00:00m0400_PT1H"
    assert second == "2026-11-01T01:00:00m0500_PT1H"


async def test_source_timezone_period_close_retry_keeps_the_same_identity(schedules):
    h = schedules
    start = datetime(2026, 3, 8, 5, tzinfo=timezone.utc)
    end = datetime(2026, 3, 9, 4, tzinfo=timezone.utc)
    config = replace(
        configuration(),
        activated_at=start,
        deactivated_at=end,
        schedule=ReportingScheduleSpec("P1D", "PT1H", "source_timezone", "America/New_York"),
    )
    h.clock.now = end + timedelta(hours=1)
    await h.store.put_configuration(config)
    producer = ReportingProducer(
        source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
    )
    first = await producer.close_elapsed_periods(config, now=h.clock())
    assert len(first) == 1
    assert first[0].period == next(committed_periods(config))
    assert await producer.close_elapsed_periods(config, now=h.clock()) == []


async def test_source_timezone_period_status_preserves_its_schedule_calendar():
    adcp_version = "3.3"
    start = datetime(2026, 9, 14, 18, 30, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    async with reliable_factory("memory") as h:
        h.clock.now = end + timedelta(hours=1)
        config = replace(
            configuration(),
            account_timezone="UTC",
            activated_at=start,
            deactivated_at=end,
            schedule=ReportingScheduleSpec("P1D", "PT1H", "source_timezone", "Asia/Kolkata"),
        )
        await h.store.put_configuration(config)
        producer = ReportingProducer(
            source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
        )
        assert len(await producer.close_elapsed_periods(config, now=h.clock())) == 1

        raw = await ReportingStatusHandler(h.store).handle(
            {"view": "periods", "adcp_version": adcp_version},
            caller=ReportingStatusCaller("acct_a", "buyer"),
        )
        GetReportingStatusResponse.model_validate(raw)
        if frozen_input_available(adcp_version):
            validator = get_validator("get_reporting_status", "sync", version=adcp_version)
            assert validator is not None
            validator.validate(raw)
        assert raw["periods"][0]["schedule"] == {
            "period_duration": "P1D",
            "alignment": "source_timezone",
            "period_timezone": "Asia/Kolkata",
            "delivery_sla": "PT1H",
        }


@pytest.mark.parametrize("adcp_version", ["3.2-rc.3", "3.2-rc.6"])
async def test_utc_v1_period_status_keeps_its_schedule(adcp_version):
    async with reliable_factory("memory") as h:
        h.clock.now = START + timedelta(hours=3)
        config = configuration()
        await h.store.put_configuration(config)
        producer = ReportingProducer(
            source=UncalledSource(), offerings=ProducerOfferings(), store=h.store
        )
        assert len(await producer.close_elapsed_periods(config, now=h.clock())) == 1

        raw = await ReportingStatusHandler(h.store).handle(
            {"view": "periods", "adcp_version": adcp_version},
            caller=ReportingStatusCaller("acct_a", "buyer"),
        )
        if frozen_input_available(adcp_version):
            validator = get_validator("get_reporting_status", "sync", version=adcp_version)
            assert validator is not None
            validator.validate(raw)
        assert raw["periods"][0]["schedule"] == {
            "period_duration": "PT1H",
            "alignment": "utc",
            "delivery_sla": "PT1H",
        }


@pytest.mark.parametrize(
    "alignment,zone_name",
    [
        ("utc", None),
        ("account_timezone", None),
        ("custom_timezone", "America/New_York"),
    ],
)
def test_captured_clock_phase_is_unchanged_for_existing_alignments(alignment, zone_name):
    schedule = ReportingScheduleSpec("P1D", "PT1H", alignment, zone_name)
    config = replace(
        configuration(),
        account_timezone="America/New_York",
        activated_at=datetime(2026, 3, 8, tzinfo=timezone.utc),
        deactivated_at=datetime(2026, 3, 11, tzinfo=timezone.utc),
        schedule=schedule,
    )
    first = next(committed_periods(config))
    assert first.start == datetime(2026, 3, 8, tzinfo=timezone.utc)
    assert first.end == datetime(
        2026,
        3,
        9 if alignment == "utc" else 8,
        0 if alignment == "utc" else 23,
        tzinfo=timezone.utc,
    )


def test_consumer_status_uses_the_source_timezone_calendar():
    start = datetime(2026, 3, 8, 5, tzinfo=timezone.utc)
    config = replace(
        configuration(),
        activated_at=start,
        deactivated_at=None,
        schedule=ReportingScheduleSpec("P1D", "PT1H", "source_timezone", "America/New_York"),
    )
    period = next(committed_periods(config))
    statement = ConsumerStatusRecord(
        reporting_status_id="status_source_day",
        account_id=config.account_id,
        consumer_id=config.consumer_id,
        delivery_config_id=config.delivery_config_id,
        delivery_config_version=config.delivery_config_version,
        report_definition_id=config.report_definition_id,
        period_start=period.start,
        period_end=period.end,
        period_source_timezone=period.source_timezone,
        consumer_status="obligation_missing",
        status_as_of=period.expected_at,
        recorded_at=period.expected_at,
    )
    validate_consumer_status_timing(statement, config, as_of=period.expected_at)


@pytest.mark.parametrize(
    "schedule",
    [
        ReportingScheduleSpec("P1D", "PT1H", "source_timezone"),
        ReportingScheduleSpec(
            "P1D",
            "PT1H",
            "source_timezone",
            "America/New_York",
            datetime(2026, 1, 1, tzinfo=timezone.utc),
        ),
    ],
)
def test_source_timezone_schedule_requires_a_resolved_zone_and_no_anchor(schedule):
    with pytest.raises(ValueError):
        next(committed_periods(replace(configuration(), schedule=schedule)))


@pytest.mark.parametrize("duration", ["PT1H", "PT10M"])
def test_nonexistent_civil_slots_are_skipped_without_duplicate_or_reordered_periods(duration):
    start = datetime(2026, 3, 8, 5, tzinfo=timezone.utc)
    config = replace(
        configuration(),
        activated_at=start,
        deactivated_at=start + timedelta(hours=5),
        schedule=ReportingScheduleSpec(
            duration, "PT0S", "custom_timezone", "America/New_York", start
        ),
    )
    periods = list(committed_periods(config))
    assert all(a.end == b.start for a, b in zip(periods, periods[1:]))
    assert len({p.period_key for p in periods}) == len(periods)
    for period in periods:
        near = period.start + (period.end - period.start) / 2
        assert next_reporting_expectation((config,), (), as_of=near) == period.expected_at


def test_empty_scope_and_explicit_anchor_before_or_after_activation():
    assert next_reporting_expectation((), (), as_of=START) is None
    config = replace(
        configuration(),
        deactivated_at=None,
        schedule=replace(configuration().schedule, period_anchor=hour(10)),
    )
    assert [p.start for p in islice(committed_periods(config), 2)] == [START, hour(1)]
    offset = START.astimezone(timezone(timedelta(hours=5, minutes=30)))
    assert next_reporting_expectation((config,), (), as_of=offset) == hour(2)
