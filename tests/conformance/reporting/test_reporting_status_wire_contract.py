"""The authoritative read, pure projection and status wire share one invariant."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from adcp.reporting.ledger import (
    ReportingDeliveryEscalation,
    ReportingPeriodBoundary,
    ReportingScheduleSpec,
    derive_period,
)
from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller
from adcp.reporting.ledger.consumer_status import validate_consumer_status_timing
from adcp.reporting.ledger.models import first_ordinal_after
from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
from adcp.reporting.ledger.status_projection import StatusProjectionInput, project_status_scope
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.outbox import ReportingStatusScope
from adcp.validation.schema_loader import get_named_validator

from . import test_reporting_status_projection_contract as _contract
from ._generation_support import END, NOW, START, configuration, obligation_for, revision_for
from .test_reporting_notification_outbox import statement

status_harness = _contract.status_harness
CALLER = ReportingStatusCaller("acct_a", "buyer")


def validate_read(payload):
    validator = get_named_validator("media-buy/get-reporting-status-response.json")
    assert validator is not None
    errors = list(validator.iter_errors(payload))
    assert not errors, "\n".join(f"{list(e.absolute_path)}: {e.message}" for e in errors)
    if payload["view"] == "summary":
        assert_issue_invariant(payload["health"], payload["issues"])
    for period in payload.get("periods", []):
        assert_issue_invariant(period["health"], period.get("issues", []))


def assert_issue_invariant(health, issues):
    if health in {"delayed", "action_required"}:
        assert any(i["severity"] == health for i in issues)
    else:
        assert not issues


@pytest.mark.parametrize(
    "case",
    [
        "empty",
        "complete",
        "filtered_empty",
        "media",
        "action",
        "partial",
        "none",
        "unknown",
        "history",
    ],
)
async def test_whole_summary_and_periods_schema_including_empty_scope(status_harness, case):
    h = status_harness
    config = configuration()
    request = {}
    if case != "empty":
        await h.ledger.put_configuration(config)
        obligation = obligation_for(config)
        if case in {"partial", "none", "unknown"}:
            obligation = replace(obligation, coverage_status=case)
        await h.ledger.commit_obligation(obligation)
        if case not in {"action", "partial", "none", "unknown"}:
            await h.ledger.commit_revision(*revision_for(obligation))
    if case == "filtered_empty":
        request = {"feed_purposes": ["billing"]}
    elif case == "media":
        request = {"media_buy_ids": ["mb_acct_a"]}
    elif case == "history":
        request = {
            "period": {"start": (START - timedelta(days=1)).isoformat(), "end": END.isoformat()}
        }
    handler = ReportingStatusHandler(h.ledger, consumer_status_enabled=True)
    snapshot = await h.ledger.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer"))
    for view in ("summary", "periods"):
        response = handler.render_snapshot(
            {**request, "view": view}, caller=CALLER, snapshot=snapshot
        )
        validate_read(response)
        if view != "summary":
            continue
        assert "next_expected_at" not in response
        if case in {"empty", "filtered_empty"}:
            assert response["health"] == "complete"
            assert response["scope"]["scope_closed"] is True
            assert response["coverage"]["status"] == "full"
            assert response["coverage"]["evaluated_at"] == response["ledger_as_of"]
            assert response["obligation_counts"]["total"] == 0
        if case == "history":
            assert response["health"] == "complete"
            assert response["scope"]["coverage_complete"]
            assert not any(i["code"] == "HISTORY_UNAVAILABLE" for i in response["issues"])
        if case == "media":
            assert not response["scope"]["all_accessible_media_buys"]
            assert response["scope"]["media_buy_ids"] == ["mb_acct_a"]


@pytest.mark.parametrize(
    ("precision", "data_through"),
    [
        ("exact", END),
        ("lower_bound", END - timedelta(minutes=5)),
        ("unknown", None),
    ],
)
async def test_period_status_preserves_revision_data_through_precision(
    status_harness, precision, data_through
):
    h = status_harness
    config = configuration()
    await h.ledger.put_configuration(config)
    obligation = obligation_for(config)
    await h.ledger.commit_obligation(obligation)
    revision, rows = revision_for(obligation)
    await h.ledger.commit_revision(
        replace(
            revision,
            data_through=data_through,
            data_through_precision=precision,
        ),
        rows,
    )

    response = ReportingStatusHandler(h.ledger).render_snapshot(
        {"view": "periods"},
        caller=CALLER,
        snapshot=await h.ledger.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer")),
    )

    validate_read(response)
    assert response["revisions"][0]["data_through_precision"] == precision
    assert response["revisions"][0]["data_through"] == (
        data_through.isoformat().replace("+00:00", "Z") if data_through else None
    )


async def test_current_unreadable_leaf_cannot_be_masked_by_a_readable_superseded_revision(
    status_harness,
):
    h = status_harness
    obligation, first, _ = await h.seed(readable=True)
    await h.status.baseline(account_id="acct_a")
    replacement, rows = revision_for(obligation, suffix="replacement")
    replacement = replace(
        replacement,
        supersedes_reporting_revision_id=first.reporting_revision_id,
        created_at=NOW,
        observed_at=NOW,
        readable=False,
    )
    await h.ledger.commit_revision(replacement, rows)
    await h.drain()
    snapshot = await h.ledger.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer"))
    handler = ReportingStatusHandler(h.ledger)
    response = handler.render_snapshot({}, caller=CALLER, snapshot=snapshot)
    validate_read(response)
    assert response["health"] == "action_required"
    (event,) = await h.events()
    assert event.cause.issue_ids == tuple(sorted(i["issue_id"] for i in response["issues"]))
    assert [(i["code"], i["reporting_revision_id"]) for i in response["issues"]] == [
        ("REVISION_UNREADABLE", replacement.reporting_revision_id)
    ]


async def test_period_feed_media_filters_bind_cursor_and_match_connection_bound_page(
    status_harness,
):
    h = status_harness
    analytics = configuration()
    billing = replace(analytics, delivery_config_id="billing", feed_purpose="billing")
    for config in (analytics, billing):
        await h.ledger.put_configuration(config)
        obligation = replace(
            obligation_for(config), reporting_obligation_id=config.delivery_config_id
        )
        await h.ledger.commit_obligation(obligation)
        await h.ledger.commit_revision(*revision_for(obligation, suffix=config.delivery_config_id))
    request = {
        "view": "periods",
        "feed_purposes": ["billing"],
        "media_buy_ids": ["mb_acct_a"],
        "period": {"start": START.isoformat(), "end": END.isoformat()},
    }
    handler = ReportingStatusHandler(h.ledger, page_size=1)
    first = await handler.handle(request, caller=CALLER)
    validate_read(first)
    assert first["scope"]["feed_purposes"] == ["billing"]
    assert first["periods"][0]["delivery_config_id"] == "billing"
    cursor = first["pagination"]["cursor"]
    for change in (
        {"feed_purposes": ["analytics"]},
        {"media_buy_ids": ["other"]},
        {"period": {"start": START.isoformat(), "end": NOW.isoformat()}},
    ):
        with pytest.raises(LedgerConflictError, match="different snapshot"):
            await handler.handle(
                {**request, **change, "pagination": {"cursor": cursor}}, caller=CALLER
            )
    boundary = await h.ledger.open_snapshot(
        caller=OwnershipCaller("acct_a", "buyer"),
        filters_fingerprint="filter-contract",
    )
    page = await h.ledger.read_page(
        snapshot=boundary,
        consumer_id="buyer",
        delivery_config_ids=None,
        media_buy_ids=["mb_acct_a"],
        feed_purposes=["billing"],
        period_start=START,
        period_end=END,
        offset=0,
        limit=100,
        changes_after_sequence=None,
    )
    assert {o.delivery_config_id for o in page.obligations} == {"billing"}
    assert {r.reporting_revision_id for r in page.revisions} == {"rpr_acct_a_billing"}
    snapshot = await h.ledger.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer"))
    value = StatusProjectionInput(
        snapshot,
        ReportingStatusScope("acct_a"),
        feed_purposes=("billing",),
        media_buy_ids=("mb_acct_a",),
        period_start=START,
        period_end=END,
    )
    result = project_status_scope(value)
    assert [p.obligation for p in result.obligations] == list(page.obligations)
    assert project_status_scope(replace(value, period_end=NOW)).fingerprint != result.fingerprint


async def test_mixed_generation_retention_keeps_pre_activation_history(status_harness):
    h = status_harness
    h.clock.now = START + timedelta(days=30)
    older = replace(configuration(), status_retention_days=30)
    newer = replace(
        older,
        delivery_config_version=2,
        status_retention_days=7,
        activated_at=START + timedelta(days=25),
        deactivated_at=None,
    )
    for config in (older, newer):
        await h.ledger.put_configuration(config)
    handler = ReportingStatusHandler(h.ledger)
    response = await handler.handle(
        {"period": {"start": START.isoformat(), "end": h.clock().isoformat()}}, caller=CALLER
    )
    validate_read(response)
    assert response["scope"]["ledger_retained_from"] == START.isoformat().replace("+00:00", "Z")
    assert response["scope"]["coverage_complete"] is True
    assert response["health"] == "action_required"
    assert [issue["code"] for issue in response["issues"]].count("HISTORY_UNAVAILABLE") == 0
    assert [issue["code"] for issue in response["issues"]].count("PRODUCTION_FAILED") == 2


async def test_expired_older_generation_keeps_history_unavailable(status_harness):
    h = status_harness
    h.clock.now = START + timedelta(days=30)
    older = replace(configuration(), status_retention_days=7)
    newer = replace(
        older,
        delivery_config_version=2,
        status_retention_days=30,
        activated_at=START + timedelta(days=25),
        deactivated_at=None,
    )
    for config in (older, newer):
        await h.ledger.put_configuration(config)
    response = await ReportingStatusHandler(h.ledger).handle(
        {"period": {"start": START.isoformat(), "end": h.clock().isoformat()}}, caller=CALLER
    )
    validate_read(response)
    assert response["scope"]["coverage_complete"] is False
    assert {
        (issue["delivery_config_id"], issue["delivery_config_version"])
        for issue in response["issues"]
        if issue["code"] == "HISTORY_UNAVAILABLE"
    } == {(older.delivery_config_id, older.delivery_config_version)}


@pytest.mark.parametrize(
    "change,code",
    [
        ({"period_source_timezone": "America/New_York"}, "INVALID_STATUS_PERIOD"),
        ({"period_end": END + timedelta(minutes=1)}, "OBLIGATION_IDENTITY_MISMATCH"),
        ({"status_as_of": NOW + timedelta(seconds=1)}, "INVALID_STATUS_TIME"),
        ({"status_as_of": START - timedelta(seconds=1)}, "INVALID_STATUS_TIME"),
        ({"consumer_status": "revision_missing", "status_as_of": END}, "STATUS_NOT_DUE"),
    ],
)
async def test_ingest_validates_locked_calendar_and_observation(status_harness, change, code):
    h = status_harness
    obligation, _, _ = await h.seed()
    with pytest.raises(LedgerConflictError) as exc:
        await h.ledger.record_consumer_status(replace(statement(obligation), **change))
    assert exc.value.code == code
    assert not await h.ledger.list_consumer_statuses(account_id="acct_a", consumer_id="buyer")


def test_consumer_status_accepts_elapsed_period_in_repeated_local_hour():
    schedule = ReportingScheduleSpec(
        "PT5M",
        "PT5M",
        alignment="custom_timezone",
        period_timezone="America/New_York",
    )
    repeated_hour = datetime(2026, 11, 1, 6, tzinfo=timezone.utc)
    ordinal = first_ordinal_after(
        schedule,
        account_timezone="UTC",
        activated_at=repeated_hour,
    )
    period = derive_period(schedule, account_timezone="UTC", ordinal=ordinal)
    config = replace(
        configuration(),
        schedule=schedule,
        account_timezone="UTC",
        activated_at=period.start,
        deactivated_at=period.end,
    )
    record = replace(
        statement(obligation_for(config)),
        period_start=period.start,
        period_end=period.end,
        period_source_timezone=period.source_timezone,
        status_as_of=period.end,
        recorded_at=period.end,
    )

    validate_consumer_status_timing(record, config, as_of=period.end)


def test_consumer_status_accepts_frozen_legacy_period_across_repeated_local_hour():
    start = datetime(2026, 11, 1, 5, tzinfo=timezone.utc)
    end = datetime(2026, 11, 1, 7, tzinfo=timezone.utc)
    schedule = ReportingScheduleSpec(
        "PT1H",
        "PT5M",
        alignment="custom_timezone",
        period_timezone="America/New_York",
    )
    period = ReportingPeriodBoundary(
        period_key="2026-11-01T05:00:00Z_PT1H",
        start=start,
        end=end,
        source_timezone="America/New_York",
        expected_at=end + timedelta(minutes=5),
    )
    config = replace(
        configuration(),
        schedule=schedule,
        activated_at=start,
        deactivated_at=end,
    )
    record = replace(
        statement(obligation_for(config)),
        period_start=start,
        period_end=end,
        period_source_timezone=period.source_timezone,
        status_as_of=end,
        recorded_at=end,
    )

    validate_consumer_status_timing(record, config, as_of=end, accepted_period=period)


def test_escalation_wire_seconds_are_exact_integers():
    with pytest.raises(ValueError):
        ReportingDeliveryEscalation(consumer_mismatch_escalation=timedelta(microseconds=1))
