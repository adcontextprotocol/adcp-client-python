from dataclasses import replace
from datetime import datetime, timedelta, timezone

from adcp.reporting.ledger import ReportingScheduleSpec
from adcp.reporting.ledger.health import issue_id_for
from adcp.reporting.ledger.models import ReportingSubscriptionGeneration, first_ordinal_after
from adcp.reporting.ledger.notification_models import ReportingStatusScope
from adcp.reporting.ledger.schedule import committed_periods
from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_status_scope,
)
from adcp.reporting.ledger.store import InMemoryReportingLedgerStore
from tests.conformance.reporting._generation_support import configuration, obligation_for

UTC = timezone.utc
NOV_17 = datetime(2026, 11, 17, tzinfo=UTC)
DEC_14 = datetime(2026, 12, 14, tzinfo=UTC)
DEC_19 = datetime(2026, 12, 19, tzinfo=UTC)
CALLER = ReportingStatusCaller("acct_a", "buyer")


def _daily(config_id: str, version: int, start: datetime, end: datetime | None):
    return replace(
        configuration(),
        delivery_config_id=config_id,
        delivery_config_version=version,
        schedule=ReportingScheduleSpec("P1D", "P1D", period_anchor=NOV_17),
        activated_at=start,
        deactivated_at=end,
    )


def _subday(config_id: str, version: int, start: datetime):
    return replace(
        configuration(),
        delivery_config_id=config_id,
        delivery_config_version=version,
        schedule=ReportingScheduleSpec("PT5M", "PT5M", period_anchor=DEC_14),
        activated_at=start,
        deactivated_at=None,
    )


def _obligations(config, end: datetime):
    template = obligation_for(config)
    rows = []
    for period in committed_periods(config):
        if period.end > end:
            break
        rows.append(
            replace(
                template,
                reporting_obligation_id=(
                    f"rpo_{config.delivery_config_id}_{config.delivery_config_version}_"
                    f"{int(period.start.timestamp())}"
                ),
                period=period,
                scope_resolved_at=period.end,
                automated_recovery_deadline_at=period.expected_at
                + config.automated_recovery_window,
                created_at=period.end,
            )
        )
    return tuple(rows)


def _response(configurations, end, start=None, obligations=None, view="summary"):
    records = (
        tuple(row for config in configurations for row in _obligations(config, end))
        if obligations is None
        else obligations
    )
    snapshot = ReportingStatusSnapshot(
        "acct_a", end, configurations=tuple(configurations), obligations=records
    )
    request = {"period": {"end": end.isoformat()}, "view": view}
    if start is not None:
        request["period"]["start"] = start.isoformat()
    return ReportingStatusHandler(None).render_snapshot(request, caller=CALLER, snapshot=snapshot)


def _history_issues(response):
    return [issue for issue in response["issues"] if issue["code"] == "HISTORY_UNAVAILABLE"]


def test_mixed_v1_v8_retains_older_daily_history():
    end = DEC_14 + timedelta(hours=17)
    activation = DEC_14 + timedelta(hours=16, minutes=45, seconds=3)
    configs = (
        _daily("daily_v1", 1, NOV_17, activation),
        _daily("daily_v8", 8, activation, None),
        _subday("pacing_v8", 8, activation),
    )
    response = _response(configs, end, NOV_17)
    periods = _response(configs, end, NOV_17, view="periods")
    assert periods["scope"] == response["scope"]
    assert response["scope"]["coverage_complete"] is True
    assert response["scope"]["ledger_retained_from"] <= NOV_17.isoformat().replace("+00:00", "Z")
    assert _history_issues(response) == []


def test_multiple_versions_of_one_id_keep_each_owned_interval():
    second = NOV_17 + timedelta(days=2)
    end = NOV_17 + timedelta(days=4)
    configs = (
        _daily("daily", 1, NOV_17, second + timedelta(days=1)),
        _daily("daily", 2, second, None),
    )
    response = _response(configs, end, NOV_17)
    assert response["scope"]["coverage_complete"] is True
    assert {
        item["delivery_config_version"] for item in response["scope"]["delivery_config_generations"]
    } == {1, 2}
    assert _history_issues(response) == []


def test_midday_activation_owes_only_next_full_period_and_default_keeps_history():
    activation = DEC_14 + timedelta(hours=16, minutes=45, seconds=3, microseconds=796613)
    end = DEC_14 + timedelta(hours=17)
    subday = _subday("pacing_v8", 8, activation)
    first = first_ordinal_after(
        subday.schedule, account_timezone=subday.account_timezone, activated_at=activation
    )
    assert next(committed_periods(subday)).start == DEC_14 + timedelta(hours=16, minutes=50)
    assert next(
        committed_periods(_daily("daily_v8", 8, activation, None))
    ).start == DEC_14 + timedelta(days=1)
    assert first >= 0
    response = _response((subday, _daily("daily_v8", 8, activation, None)), end, DEC_14)
    assert response["scope"]["coverage_complete"] is True
    assert response["scope"]["ledger_retained_from"] == activation.isoformat().replace(
        "+00:00", "Z"
    )
    assert _history_issues(response) == []
    older = _daily("daily_v1", 1, NOV_17, activation)
    default_response = _response((older, subday), end)
    assert default_response["scope"]["period_start"] <= NOV_17.isoformat().replace("+00:00", "Z")
    assert default_response["scope"]["coverage_complete"] is True


def test_expired_owed_interval_fails_closed_for_affected_generation():
    old = replace(
        _daily("daily_v1", 1, NOV_17, NOV_17 + timedelta(days=2)), status_retention_days=7
    )
    current = _daily("daily_v8", 8, DEC_14, None)
    response = _response((old, current), DEC_19, NOV_17, obligations=())
    assert response["scope"]["coverage_complete"] is False
    assert {issue["delivery_config_id"] for issue in _history_issues(response)} == {"daily_v1"}
    assert _history_issues(response)[0]["issue_id"] == issue_id_for(
        "history-unavailable-v1",
        "acct_a",
        "daily_v1",
        1,
        NOV_17.isoformat(),
        DEC_19.isoformat(),
    )
    later = _response((old, current), DEC_19, DEC_14, obligations=())
    assert later["scope"]["coverage_complete"] is True
    assert later["scope"]["ledger_retained_from"] == response["scope"]["ledger_retained_from"]


def test_subscription_offerings_keep_distinct_generation_issues():
    first = replace(
        _daily("subscription", 1, NOV_17, NOV_17 + timedelta(days=1)),
        quarantined=True,
        subscription=ReportingSubscriptionGeneration("subscription", "first"),
    )
    second = replace(
        _daily("subscription", 1, NOV_17 + timedelta(days=1), NOV_17 + timedelta(days=2)),
        quarantined=True,
        subscription=ReportingSubscriptionGeneration("subscription", "second"),
    )
    response = _response((first, second), DEC_19, NOV_17, obligations=())
    issues = _history_issues(response)
    assert len(issues) == 2
    assert len({issue["issue_id"] for issue in issues}) == 2


def test_orphaned_obligation_version_fails_closed():
    second = NOV_17 + timedelta(days=1)
    missing = _daily("daily", 2, second, second + timedelta(days=1))
    configs = (
        _daily("daily", 1, NOV_17, second),
        _daily("daily", 3, second + timedelta(days=1), None),
    )
    obligations = (*_obligations(configs[0], DEC_14), *_obligations(missing, DEC_14))
    snapshot = ReportingStatusSnapshot(
        "acct_a", DEC_14, configurations=configs, obligations=obligations
    )
    result = project_status_scope(
        StatusProjectionInput(snapshot, ReportingStatusScope("acct_a"), period_start=NOV_17)
    )
    assert result.retention.coverage_complete is False
    assert any(
        issue.delivery_config_version == 2 for _, issue in result.retention.generation_issues
    )


async def test_missing_generation_remains_visible_on_status_read():
    first = _daily("daily", 1, NOV_17, NOV_17 + timedelta(days=1))
    missing = _daily("daily", 2, NOV_17 + timedelta(days=1), NOV_17 + timedelta(days=2))
    store = InMemoryReportingLedgerStore(clock=lambda: DEC_14)
    await store.put_configuration(first)
    await store.put_configuration(missing)
    obligation = _obligations(missing, DEC_14)[0]
    await store.commit_obligation(obligation)
    del store._configurations[missing.generation_key]

    snapshot = await store.read_status_snapshot(caller=CALLER)
    response = await ReportingStatusHandler(store).handle(
        {
            "view": "summary",
            "period": {"start": NOV_17.isoformat(), "end": DEC_14.isoformat()},
        },
        caller=CALLER,
    )

    assert snapshot.obligations == (obligation,)
    assert response["scope"]["coverage_complete"] is False
    assert {issue["delivery_config_version"] for issue in _history_issues(response)} == {2}


async def test_missing_generation_does_not_expose_another_consumer():
    other = replace(_daily("daily", 2, NOV_17, None), consumer_id="other")
    store = InMemoryReportingLedgerStore(clock=lambda: DEC_14)
    await store.put_configuration(other)
    await store.commit_obligation(_obligations(other, DEC_14)[0])
    del store._configurations[other.generation_key]

    snapshot = await store.read_status_snapshot(caller=CALLER)

    assert snapshot.obligations == ()


def test_unknown_lifecycle_fails_closed():
    active = _daily("daily", 1, DEC_14, None)
    unknown = replace(active, activated_at=None)
    response = _response((unknown,), DEC_19, DEC_14, obligations=_obligations(active, DEC_19))
    assert response["scope"]["coverage_complete"] is False
    assert _history_issues(response)


def test_never_activated_generation_has_no_missing_history():
    inactive = replace(_daily("daily", 1, NOV_17, None), activated_at=None)
    response = _response((inactive,), DEC_19, DEC_14, obligations=())
    assert response["scope"]["coverage_complete"] is True
    assert response["health"] == "complete"
    assert _history_issues(response) == []


def test_contradictory_lifecycle_fails_closed():
    invalid = _daily("daily", 1, NOV_17, NOV_17 - timedelta(days=1))
    response = _response((invalid,), DEC_19, NOV_17, obligations=())
    assert response["scope"]["coverage_complete"] is False
    assert _history_issues(response)


def test_missing_obligation_keeps_production_failure_separate_from_retention():
    config = _daily("daily", 1, DEC_14, None)
    response = _response((config,), DEC_19, DEC_14, obligations=())
    assert response["scope"]["coverage_complete"] is True
    assert any(issue["code"] == "PRODUCTION_FAILED" for issue in response["issues"])
    assert _history_issues(response) == []


def test_open_owed_set_keeps_scope_open_without_losing_retention_coverage():
    config = replace(
        _daily("subscription", 1, DEC_14, None),
        subscription=ReportingSubscriptionGeneration("subscription", "offering"),
    )
    response = _response((config,), DEC_19, DEC_14, obligations=())
    assert response["scope"]["coverage_complete"] is True
    assert response["scope"]["scope_closed"] is False
    assert _history_issues(response) == []


def test_missing_official_revision_keeps_health_incomplete():
    config = replace(_daily("official", 1, DEC_14, None), required_finality="official")
    response = _response((config,), DEC_19, DEC_14)
    assert response["scope"]["coverage_complete"] is True
    assert response["health"] != "complete"
    assert _history_issues(response) == []


def test_future_activation_does_not_move_the_default_period_past_the_snapshot():
    future = _daily("daily", 1, DEC_19 + timedelta(days=1), None)
    response = _response((future,), DEC_19)
    assert response["scope"]["period_start"] == DEC_19.isoformat().replace("+00:00", "Z")
    assert response["scope"]["ledger_retained_from"] == DEC_19.isoformat().replace("+00:00", "Z")
