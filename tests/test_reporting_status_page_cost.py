"""A ``get_reporting_status`` page costs a linear pass over the snapshot it renders.

Every page renders one captured snapshot: the scope header (health, issues,
scope) over the whole ledger, then each record on the page. Each periods record
used to be projected with a fresh walk of the whole snapshot, and each of those
walks matched every consumer status against every obligation, so one page cost
records-on-the-page x statuses x obligations and a full walk of a large ledger
grew with the cube of its size.

These tests pin two things: the current pages are byte-for-byte stable, and the
matching work behind one page grows linearly with the ledger.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from adcp.reporting.ledger import (
    ConsumerStatusIngest,
    InMemoryReportingLedgerStore,
    ReportingStatusHandler,
    delivery_models,
)
from adcp.reporting.ledger import status as status_module
from adcp.reporting.ledger import status_projection as projection_module
from adcp.reporting.ledger.consumer_status import consumer_mismatch_issue_key
from adcp.reporting.ledger.coverage import ReportingCoverageRecord
from adcp.reporting.ledger.models import (
    ConsumerStatusRecord,
    ReportingAdjustmentRecord,
    ReportingConfiguration,
    ReportingIssue,
    ReportingIssueLifecycle,
)
from adcp.reporting.ledger.notification_models import (
    ReportingNotificationError,
    ReportingStatusScope,
)
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_obligation_status_scopes,
    project_status_scope,
)
from adcp.reporting.ledger.store import decode_cursor, encode_cursor
from adcp.reporting.outbox.status import settled_replay
from adcp.validation import count_payload_nodes
from tests.test_reporting_ledger import (
    ACCOUNT,
    CALLER,
    _configuration,
    _obligation,
    _revision,
)

_NOW = datetime(2026, 9, 30, tzinfo=timezone.utc)
_PACING = "pacing_reporting"


def _period(obligation: Any) -> dict[str, str]:
    return {
        "start": obligation.period.start.isoformat().replace("+00:00", "Z"),
        "end": obligation.period.end.isoformat().replace("+00:00", "Z"),
        "source_timezone": "UTC",
    }


def _statement(obligation: Any, status_id: str, status: str, **extra: Any) -> dict[str, Any]:
    return {
        "reporting_status_id": status_id,
        "delivery_config_id": obligation.delivery_config_id,
        "delivery_config_version": obligation.delivery_config_version,
        "report_definition_id": obligation.report_definition_id,
        "period": _period(obligation),
        "consumer_status": status,
        "status_as_of": (obligation.period.end + timedelta(hours=3))
        .isoformat()
        .replace("+00:00", "Z"),
        **extra,
    }


async def _recorded(ingest: ConsumerStatusIngest, statements: list[dict[str, Any]]) -> None:
    result = await ingest.handle(
        {"statuses": statements}, account_id=ACCOUNT, consumer_id="buyer_1"
    )
    assert [item["result"] for item in result["results"]] == ["recorded"] * len(statements), result


async def _mixed_ledger() -> tuple[InMemoryReportingLedgerStore, str]:
    """Two generations with a late period, an adjustment, and agreeing and
    conflicting consumer statements, one filed before its obligation exists.

    Returns the store and a ``changes_checkpoint`` taken part way through, so
    incremental walks have records on both sides of it.
    """
    store = InMemoryReportingLedgerStore(clock=lambda: _NOW)
    analytics = _configuration(media_buy_ids=("mb_1", "mb_2"))
    pacing = _configuration(
        delivery_config_id=_PACING,
        feed_purpose="pacing",
        media_buy_ids=("mb_2", "mb_3"),
    )
    await store.put_configuration(analytics)
    await store.put_configuration(pacing)
    ingest = ConsumerStatusIngest(store, enabled=True, clock=store._clock)

    obligations: dict[str, Any] = {}
    revisions: dict[str, Any] = {}
    for ordinal in range(1, 9):
        obligation = await store.commit_obligation(_obligation(analytics, ordinal=ordinal))
        obligations[f"a{ordinal}"] = obligation
        revision, rows = _revision(obligation, reporting_revision_id=f"rpr_a{ordinal}")
        revisions[f"a{ordinal}"] = await store.commit_revision(revision, rows)
    for ordinal in range(1, 5):
        obligation = await store.commit_obligation(
            _obligation(pacing, ordinal=ordinal, reporting_obligation_id=f"rpo_p{ordinal}")
        )
        obligations[f"p{ordinal}"] = obligation
        if ordinal < 4:
            # The last pacing period has no revision: it is late.
            revision, rows = _revision(obligation, reporting_revision_id=f"rpr_p{ordinal}")
            revisions[f"p{ordinal}"] = await store.commit_revision(revision, rows)

    # An official revision is corrected by an adjustment.
    official = revisions["a2"]
    await store.commit_adjustment(
        ReportingAdjustmentRecord(
            reporting_adjustment_id="rpa_a2",
            account_id=ACCOUNT,
            adjusts_reporting_revision_id=official.reporting_revision_id,
            reason_code="source_correction",
            accounting_period_start=datetime(2026, 9, 2, tzinfo=timezone.utc),
            accounting_period_end=datetime(2026, 9, 3, tzinfo=timezone.utc),
            control_total_deltas=(("impressions", "1"),),
            correction_observed_at=datetime(2026, 9, 2, 6, tzinfo=timezone.utc),
            created_at=datetime(2026, 9, 2, 6, tzinfo=timezone.utc),
        )
    )

    statements = [
        # Agrees with the seller.
        _statement(
            obligations["a1"],
            "status_a1_received",
            "received",
            reporting_obligation_id="rpo_1",
            reporting_revision_id="rpr_a1",
            observed_revision_content_sha256=revisions["a1"].revision_content_sha256,
        ),
        # Disagrees: opens a consumer mismatch issue.
        _statement(
            obligations["a3"],
            "status_a3_mismatch",
            "content_mismatch",
            reporting_obligation_id="rpo_3",
            reporting_revision_id="rpr_a3",
            observed_revision_content_sha256=revisions["a3"].revision_content_sha256,
            mismatch_code="metric_missing",
        ),
        # Disagrees, and the seller waives it below.
        _statement(
            obligations["a5"],
            "status_a5_mismatch",
            "content_mismatch",
            reporting_obligation_id="rpo_5",
            reporting_revision_id="rpr_a5",
            observed_revision_content_sha256=revisions["a5"].revision_content_sha256,
            mismatch_code="metric_missing",
        ),
        # Names no obligation: attaches by generation and period.
        _statement(obligations["p2"], "status_p2_missing", "obligation_missing"),
        # For a period that never gets an obligation.
        _statement(_obligation(pacing, ordinal=12), "status_p12_missing", "obligation_missing"),
    ]
    await _recorded(ingest, statements)
    for name, state in (("a3", "acknowledged"), ("a5", "waived")):
        obligation = obligations[name]
        await store.set_issue_state(
            issue_key=consumer_mismatch_issue_key(
                account_id=ACCOUNT,
                consumer_id="buyer_1",
                delivery_config_id=obligation.delivery_config_id,
                delivery_config_version=obligation.delivery_config_version,
                report_definition_id=obligation.report_definition_id,
                period_start=obligation.period.start,
                period_end=obligation.period.end,
            ),
            account_id=ACCOUNT,
            state=state,  # type: ignore[arg-type]
            at=_NOW,
            external_ref=f"ticket-{name}",
        )

    checkpoint = (
        await ReportingStatusHandler(store, consumer_status_enabled=True).handle(
            {"view": "periods"}, caller=CALLER
        )
    )["changes_checkpoint"]

    # After the checkpoint: a statement for a period with no obligation yet,
    # then more obligations, one of which that statement now attaches to.
    future = _obligation(analytics, ordinal=10)
    later = [
        _statement(future, "status_a10_missing", "obligation_missing"),
        # A different diagnosis after the waiver is a new condition.
        _statement(
            obligations["a5"],
            "status_a5_restated",
            "content_mismatch",
            reporting_obligation_id="rpo_5",
            reporting_revision_id="rpr_a5",
            observed_revision_content_sha256=revisions["a5"].revision_content_sha256,
            mismatch_code="currency_mismatch",
            supersedes_reporting_status_id="status_a5_mismatch",
        ),
    ]
    await _recorded(ingest, later)
    for ordinal in (9, 10):
        obligation = await store.commit_obligation(_obligation(analytics, ordinal=ordinal))
        revision, rows = _revision(obligation, reporting_revision_id=f"rpr_a{ordinal}")
        await store.commit_revision(revision, rows)
    return store, checkpoint


async def _walk(handler: ReportingStatusHandler, request: dict[str, Any]) -> list[dict[str, Any]]:
    pages = [await handler.handle(request, caller=CALLER)]
    while pages[-1].get("pagination", {}).get("has_more"):
        pagination = {**request.get("pagination", {}), "cursor": pages[-1]["pagination"]["cursor"]}
        pages.append(await handler.handle({**request, "pagination": pagination}, caller=CALLER))
    return pages


async def _rendered() -> dict[str, list[dict[str, Any]]]:
    store, checkpoint = await _mixed_ledger()
    statuses = ReportingStatusHandler(store, consumer_status_enabled=True)
    plain = ReportingStatusHandler(store)
    small = ReportingStatusHandler(store, consumer_status_enabled=True, page_node_budget=400)
    return {
        "periods": await _walk(statuses, {"view": "periods", "pagination": {"max_results": 4}}),
        "periods_without_statuses": await _walk(
            plain, {"view": "periods", "pagination": {"max_results": 100}}
        ),
        "periods_node_budget": await _walk(
            small, {"view": "periods", "pagination": {"max_results": 10}}
        ),
        "periods_filtered": await _walk(
            statuses,
            {
                "view": "periods",
                "delivery_config_ids": [_PACING],
                "pagination": {"max_results": 2},
            },
        ),
        "periods_buy_horizon": await _walk(
            statuses,
            {
                "view": "periods",
                "media_buy_ids": ["mb_1"],
                "period": {"start": "2026-09-01T02:00:00Z", "end": "2026-09-01T07:00:00Z"},
                "pagination": {"max_results": 3},
            },
        ),
        "periods_incremental": await _walk(
            statuses,
            {"view": "periods", "changes_after": checkpoint, "pagination": {"max_results": 2}},
        ),
        "summary": await _walk(statuses, {"view": "summary"}),
        "summary_filtered": await _walk(
            statuses,
            {"view": "summary", "health": ["complete"], "finality": ["official"]},
        ),
        "revision": await _walk(statuses, {"view": "revision", "reporting_revision_id": "rpr_a2"}),
    }


def _digest(pages: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(pages, sort_keys=True).encode()).hexdigest()


# SHA-256 of each walk's pages as canonical JSON. Opaque cursor bindings
# participate in the digest alongside the public response fields.
_EXPECTED_PAGE_DIGESTS: dict[str, str] = {
    "periods": "4a7d661486adb190b583eff39fad2f3bd16106e020a922129eb26de91a167171",
    "periods_without_statuses": "0f303fb48d074e868e39389ec40ec2f085b13140ac9ddf190a7f67242a1d25a9",
    "periods_node_budget": "6a2b21a45008db685dd48c37d7e1fd90d1c1bbe5efeadba977abd5283307fae1",
    "periods_filtered": "ff4bfa1ae6027f96d1ef2e8f2f61c9e94a7fbe70fb3b7a2b5d3adc6b19d0ce6f",
    "periods_buy_horizon": "76f32a2cf248ffb659fa5b1c85d716f8d903fcdcd71b643a97ea6235b571799f",
    "periods_incremental": "533e0ccbc25fd0f5d92e9763de342ff5652505ebb3a7e7a07911aaf2ae914c35",
    "summary": "2495054b9eaf279492ffe9fcc02c33607d4758cc48a81799744e5fbd0a6568b7",
    "summary_filtered": "955e8ee3531ac6bfe77ebaa855666c3316f3cb2f6f764638f9ad472a445165c4",
    "revision": "d373d0d8dc601c7e0a7e61745bd7f1137a63d1c15b8af95fdfdcdef1a64fccbb",
}


async def test_pages_are_identical_to_the_unindexed_projection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    compact = await _rendered()
    monkeypatch.setattr(InMemoryReportingLedgerStore, "_compact_status_walks", False)
    rendered = await _rendered()
    assert {name: _digest(pages) for name, pages in rendered.items()} == _EXPECTED_PAGE_DIGESTS
    for name, pages in compact.items():
        for page, original in zip(pages, rendered[name], strict=True):
            for key in ("periods", "revisions", "adjustments", "consumer_statuses"):
                for record in page.get(key, ()):
                    assert status_module._record_nodes(record) == count_payload_nodes(record)
            if cursor := page.get("pagination", {}).get("cursor"):
                decoded = decode_cursor(cursor)
                assert decoded["walk"].startswith("rplw2_")
                decoded["walk"] = decode_cursor(original["pagination"]["cursor"])["walk"]
                page["pagination"]["cursor"] = encode_cursor(decoded)
    assert compact == rendered


async def _ledger_with_statuses(obligations: int) -> InMemoryReportingLedgerStore:
    """``obligations`` periods, each with a revision and the buyer's agreeing statement."""
    store = InMemoryReportingLedgerStore(clock=lambda: _NOW)
    configuration = _configuration()
    await store.put_configuration(configuration)
    statements = []
    for ordinal in range(1, obligations + 1):
        obligation = await store.commit_obligation(_obligation(configuration, ordinal=ordinal))
        revision, rows = _revision(obligation, reporting_revision_id=f"rpr_{ordinal}")
        revision = await store.commit_revision(revision, rows)
        statements.append(
            _statement(
                obligation,
                f"status_{ordinal:010d}",
                "received",
                reporting_obligation_id=obligation.reporting_obligation_id,
                reporting_revision_id=revision.reporting_revision_id,
                observed_revision_content_sha256=revision.revision_content_sha256,
            )
        )
    result = await ConsumerStatusIngest(
        store, enabled=True, clock=store._clock, time_budget_seconds=None
    ).handle({"statuses": statements}, account_id=ACCOUNT, consumer_id="buyer_1")
    assert {item["result"] for item in result["results"]} == {"recorded"}
    return store


def _large_account_snapshot() -> ReportingStatusSnapshot:
    configurations = []
    obligations = []
    revisions = []
    statuses = []
    changes = []
    sequence = 0
    for configuration_number in range(347):
        configuration = _configuration(
            delivery_config_id=f"config_{configuration_number:03d}",
            media_buy_ids=(f"mb_{configuration_number:03d}",),
        )
        configurations.append(configuration)
        for period_number in range(1, 9):
            obligation = _obligation(
                configuration,
                ordinal=period_number,
                reporting_obligation_id=f"obligation_{configuration_number}_{period_number}",
            )
            revision, _ = _revision(
                obligation,
                reporting_revision_id=f"revision_{configuration_number}_{period_number}",
            )
            obligations.append(obligation)
            revisions.append(revision)
            sequence += 1
            changes.append((sequence, "obligation", obligation.reporting_obligation_id, "buyer_1"))
            sequence += 1
            changes.append((sequence, "revision", revision.reporting_revision_id, "buyer_1"))
            if len(statuses) < 412:
                status = ConsumerStatusRecord(
                    reporting_status_id=f"status_{configuration_number}_{period_number}",
                    account_id=ACCOUNT,
                    consumer_id="buyer_1",
                    delivery_config_id=configuration.delivery_config_id,
                    delivery_config_version=configuration.delivery_config_version,
                    report_definition_id=configuration.report_definition_id,
                    period_start=obligation.period.start,
                    period_end=obligation.period.end,
                    period_source_timezone=obligation.period.source_timezone,
                    consumer_status="received",
                    status_as_of=obligation.period.expected_at,
                    recorded_at=obligation.period.expected_at,
                    reporting_obligation_id=obligation.reporting_obligation_id,
                    reporting_revision_id=revision.reporting_revision_id,
                    observed_revision_content_sha256=revision.revision_content_sha256,
                )
                statuses.append(status)
                sequence += 1
                changes.append((sequence, "consumer_status", status.reporting_status_id, "buyer_1"))
    return ReportingStatusSnapshot(
        ACCOUNT,
        datetime(2026, 9, 2, 12, tzinfo=timezone.utc),
        tuple(configurations),
        tuple(obligations),
        tuple(revisions),
        tuple(statuses),
        changes=tuple(changes),
    )


def _staging_sized_account_snapshot() -> ReportingStatusSnapshot:
    configurations = tuple(
        _configuration(
            delivery_config_id=f"staging_config_{number:03d}",
            media_buy_ids=(f"staging_buy_{number:03d}",),
        )
        for number in range(353)
    )
    obligations = tuple(
        _obligation(
            configurations[number % len(configurations)],
            ordinal=number // len(configurations) + 1,
            reporting_obligation_id=f"staging_obligation_{number:04d}",
        )
        for number in range(3_725)
    )
    revisions = tuple(
        _revision(
            obligation,
            reporting_revision_id=f"staging_revision_{number:04d}",
        )[0]
        for number, obligation in enumerate(obligations[:1_514])
    )
    statuses = []
    for number, obligation in enumerate(obligations[:3_717]):
        revision = revisions[number] if number < len(revisions) else None
        statuses.append(
            ConsumerStatusRecord(
                reporting_status_id=f"staging_status_{number:04d}",
                account_id=ACCOUNT,
                consumer_id="buyer_1",
                delivery_config_id=obligation.delivery_config_id,
                delivery_config_version=obligation.delivery_config_version,
                report_definition_id=obligation.report_definition_id,
                period_start=obligation.period.start,
                period_end=obligation.period.end,
                period_source_timezone=obligation.period.source_timezone,
                consumer_status="received" if revision is not None else "revision_missing",
                status_as_of=obligation.period.expected_at,
                recorded_at=obligation.period.expected_at,
                reporting_obligation_id=obligation.reporting_obligation_id,
                reporting_revision_id=(
                    revision.reporting_revision_id if revision is not None else None
                ),
                observed_revision_content_sha256=(
                    revision.revision_content_sha256 if revision is not None else None
                ),
            )
        )
    statuses.extend(
        replace(
            status,
            reporting_status_id=f"staging_superseded_{number:04d}",
            superseded=True,
        )
        for number, status in enumerate(statuses[:624])
    )
    changes = tuple(
        (number, kind, record_id, "buyer_1")
        for number, (kind, record_id) in enumerate(
            (
                *(("obligation", item.reporting_obligation_id) for item in obligations),
                *(("revision", item.reporting_revision_id) for item in revisions),
                *(("consumer_status", item.reporting_status_id) for item in statuses),
            ),
            start=1,
        )
    )
    return ReportingStatusSnapshot(
        ACCOUNT,
        datetime(2026, 9, 2, 12, tzinfo=timezone.utc),
        configurations,
        obligations,
        revisions,
        tuple(statuses),
        consumer_ids=("buyer_1",),
        changes=changes,
    )


def test_staging_sized_periods_walk_reuses_immutable_type_hints(
    monkeypatch: pytest.MonkeyPatch, record_property
) -> None:
    lookups = 0
    get_type_hints = delivery_models.get_type_hints

    def counted_get_type_hints(value: object) -> dict[str, Any]:
        nonlocal lookups
        lookups += 1
        return get_type_hints(value)

    monkeypatch.setattr(delivery_models, "get_type_hints", counted_get_type_hints)
    delivery_models._TYPE_HINTS.clear()
    snapshot = _staging_sized_account_snapshot()
    handler = ReportingStatusHandler(None, consumer_status_enabled=True)

    started = time.perf_counter()
    snapshot = settled_replay(snapshot)
    response, walk = handler._render_snapshot_result(
        {"view": "periods"},
        caller=CALLER,
        snapshot=snapshot,
        materialize_walk=True,
    )
    elapsed = time.perf_counter() - started

    record_property("staging_status_walk_seconds", elapsed)
    assert response["pagination"]["total_count"] == 9_580
    assert walk is not None
    assert len(walk.records) == 9_580
    assert lookups < 20


def test_large_account_periods_render_scales_with_ledger(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = _large_account_snapshot()
    generation_key = ReportingConfiguration.generation_key.fget
    assert generation_key is not None
    lookups = 0

    def counted_generation_key(configuration: ReportingConfiguration) -> Any:
        nonlocal lookups
        lookups += 1
        return generation_key(configuration)

    handler = ReportingStatusHandler(None, consumer_status_enabled=True)
    with monkeypatch.context() as patch:
        patch.setattr(ReportingConfiguration, "generation_key", property(counted_generation_key))
        page = handler.render_snapshot({"view": "periods"}, caller=CALLER, snapshot=snapshot)

    assert page["pagination"]["total_count"] == 5964
    assert len(snapshot.statuses) == 412
    assert hashlib.sha256(json.dumps(page, sort_keys=True).encode()).hexdigest() == (
        "edeae7540593457a565df2c2b0d7d1eea24c143b878ab939a44669d61c54b5e9"
    )
    assert lookups < 20_000


def test_large_account_obligation_issue_projection_scans_only_matching_scopes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configuration = _configuration()
    obligations = tuple(
        _obligation(
            configuration,
            ordinal=number + 1,
            reporting_obligation_id=f"obligation_{number:04d}",
        )
        for number in range(2_300)
    )
    lifecycles = tuple(
        ReportingIssueLifecycle(
            issue_key=f"provider_issue_{number:04d}",
            issue_id=f"issue_{number:04d}",
            account_id=ACCOUNT,
            opened_at=obligations[number].period.end,
            consumer_id="buyer_1",
        )
        for number in range(400)
    )
    snapshot = ReportingStatusSnapshot(
        ACCOUNT,
        obligations[-1].period.end,
        configurations=(configuration,),
        obligations=obligations,
        lifecycles=lifecycles,
        issue_scopes=tuple(
            (issue.issue_id, ReportingStatusScope.for_obligation(obligations[number]))
            for number, issue in enumerate(lifecycles)
        ),
    )
    value = StatusProjectionInput(
        snapshot,
        ReportingStatusScope(
            ACCOUNT,
            configuration.generation_key,
            consumer_id="buyer_1",
            feed_purpose="analytics",
        ),
    )
    result = project_status_scope(value, find_next_due_at=False)
    selections = 0
    selected = projection_module._selected

    def counted_selection(scope: ReportingStatusScope, target: ReportingStatusScope) -> bool:
        nonlocal selections
        selections += 1
        return selected(scope, target)

    with monkeypatch.context() as patch:
        patch.setattr(projection_module, "_selected", counted_selection)
        scoped = project_obligation_status_scopes(value, result)

    assert len(scoped) == 2_300
    assert (
        sum(
            issue.code == "CONFIGURATION_REQUIRED"
            for _health, issues in scoped.values()
            for issue in issues
        )
        == 400
    )
    assert selections == 400


@pytest.mark.parametrize("obligations", [24, 72])
async def test_missing_obligation_statements_do_not_multiply_walk_work(
    monkeypatch: pytest.MonkeyPatch, obligations: int
) -> None:
    configuration = _configuration()
    store = InMemoryReportingLedgerStore(clock=lambda: _NOW)
    await store.put_configuration(configuration)
    for ordinal in range(1, obligations + 1):
        await store.commit_obligation(_obligation(configuration, ordinal=ordinal))
    statements = [
        _statement(
            _obligation(configuration, ordinal=ordinal),
            f"status_{ordinal:010d}",
            "obligation_missing",
        )
        for ordinal in range(obligations + 1, obligations + obligations // 3 + 1)
    ]
    await _recorded(ConsumerStatusIngest(store, enabled=True, clock=store._clock), statements)
    handler = ReportingStatusHandler(store, consumer_status_enabled=True)
    request: dict[str, Any] = {"view": "periods", "pagination": {"max_results": 16}}
    selections = 0
    selected = projection_module._selected

    def counted_selection(scope: ReportingStatusScope, target: ReportingStatusScope) -> bool:
        nonlocal selections
        selections += 1
        return selected(scope, target)

    monkeypatch.setattr(projection_module, "_selected", counted_selection)
    page = await handler.handle(request, caller=CALLER)
    assert selections <= len(statements)
    assert sum(i["code"] == "CONSUMER_STATUS_MISMATCH" for i in page["issues"]) == len(statements)
    assert page["pagination"]["total_count"] == obligations + len(statements)

    def unexpected_load(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("a saved page must not reload the snapshot")

    rendered = []
    render_record = status_module._render_frozen_record

    def counted_record(record: Any) -> dict[str, Any]:
        rendered.append(record.ordinal)
        return render_record(record)

    monkeypatch.setattr(handler, "_load", unexpected_load)
    monkeypatch.setattr(status_module, "_render_frozen_record", counted_record)
    for offset in range(16, obligations + len(statements), 16):
        request["pagination"]["cursor"] = page["pagination"]["cursor"]
        rendered.clear()
        page = await handler.handle(request, caller=CALLER)
        assert rendered == list(range(offset, offset + 16))
    assert not page["pagination"]["has_more"]


def test_periods_render_reuses_byte_identical_coverage_per_obligation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    full_configuration = _configuration(delivery_config_id="full", media_buy_ids=("mb_full",))
    partial_configuration = _configuration(
        delivery_config_id="partial",
        media_buy_ids=("mb_partial_covered", "mb_partial_unknown"),
    )
    unknown_configuration = _configuration(
        delivery_config_id="unknown", media_buy_ids=("mb_unknown",)
    )
    full = _obligation(
        full_configuration,
        reporting_obligation_id="obligation_full",
        coverage_status="full",
    )
    partial = _obligation(
        partial_configuration,
        reporting_obligation_id="obligation_partial",
        coverage_status="partial",
        coverage=ReportingCoverageRecord(
            status="partial",
            evaluated_at=full.period.end,
            media_buy_ids=("mb_partial_covered", "mb_partial_unknown"),
            fully_covered_media_buy_ids=("mb_partial_covered",),
            unknown_media_buy_ids=("mb_partial_unknown",),
        ),
    )
    unknown = _obligation(
        unknown_configuration,
        reporting_obligation_id="obligation_unknown",
        coverage_status="unknown",
    )
    obligations = (full, partial, unknown)
    revisions = tuple(
        _revision(obligation, reporting_revision_id=f"revision_{name}")[0]
        for name, obligation in zip(("full", "partial", "unknown"), obligations, strict=True)
    )
    changes = tuple(
        change
        for ordinal, (obligation, revision) in enumerate(zip(obligations, revisions, strict=True))
        for change in (
            (ordinal * 2 + 1, "obligation", obligation.reporting_obligation_id, "buyer_1"),
            (ordinal * 2 + 2, "revision", revision.reporting_revision_id, "buyer_1"),
        )
    )
    snapshot = ReportingStatusSnapshot(
        ACCOUNT,
        full.period.end,
        configurations=(full_configuration, partial_configuration, unknown_configuration),
        obligations=obligations,
        revisions=revisions,
        changes=changes,
    )
    coverage_calls = 0
    obligation_coverage = status_module._obligation_coverage

    def counted_coverage(obligation: Any) -> dict[str, Any]:
        nonlocal coverage_calls
        coverage_calls += 1
        return obligation_coverage(obligation)

    with monkeypatch.context() as patch:
        patch.setattr(status_module, "_obligation_coverage", counted_coverage)
        page = ReportingStatusHandler(None).render_snapshot(
            {"view": "periods"}, caller=CALLER, snapshot=snapshot
        )

    full_coverage = {
        "status": "full",
        "evaluated_at": full.period.end.isoformat().replace("+00:00", "Z"),
        "media_buy_ids": ["mb_full"],
        "fully_covered_media_buy_ids": ["mb_full"],
        "partially_covered_media_buy_ids": [],
        "unsupported_media_buy_ids": [],
        "unknown_media_buy_ids": [],
        "package_ids": [],
        "covered_package_ids": [],
        "unsupported_package_ids": [],
        "unknown_package_ids": [],
        "limitations": [],
    }
    partial_coverage = {
        "status": "partial",
        "evaluated_at": full.period.end.isoformat().replace("+00:00", "Z"),
        "media_buy_ids": ["mb_partial_covered", "mb_partial_unknown"],
        "fully_covered_media_buy_ids": ["mb_partial_covered"],
        "partially_covered_media_buy_ids": [],
        "unsupported_media_buy_ids": [],
        "unknown_media_buy_ids": ["mb_partial_unknown"],
        "package_ids": [],
        "covered_package_ids": [],
        "unsupported_package_ids": [],
        "unknown_package_ids": [],
        "limitations": [],
    }
    unknown_coverage = {
        "status": "unknown",
        "evaluated_at": unknown.period.end.isoformat().replace("+00:00", "Z"),
        "media_buy_ids": ["mb_unknown"],
        "fully_covered_media_buy_ids": [],
        "partially_covered_media_buy_ids": [],
        "unsupported_media_buy_ids": [],
        "unknown_media_buy_ids": ["mb_unknown"],
        "package_ids": [],
        "covered_package_ids": [],
        "unsupported_package_ids": [],
        "unknown_package_ids": [],
        "limitations": [],
    }
    expected = {
        "full": full_coverage,
        "partial": partial_coverage,
        "unknown": unknown_coverage,
    }
    assert {
        period["reporting_obligation_id"].removeprefix("obligation_"): period["coverage"]
        for period in page["periods"]
    } == expected
    assert {
        revision["reporting_revision_id"].removeprefix("revision_"): revision["coverage"]
        for revision in page["revisions"]
    } == expected
    assert coverage_calls == len(obligations)


async def _second_page_work(obligations: int, monkeypatch: pytest.MonkeyPatch) -> tuple[int, int]:
    """Generation keys derived, and snapshot indexes built, serving page two.

    A generation key is derived for every status-to-obligation comparison, so
    it counts the matching work. Page two of ten records is the same slice
    whatever the ledger size, and is reached through a cursor.
    """
    store = await _ledger_with_statuses(obligations)
    handler = ReportingStatusHandler(store, consumer_status_enabled=True)
    request: dict[str, Any] = {"view": "periods", "pagination": {"max_results": 10}}
    first = await handler.handle(request, caller=CALLER)
    cursor = first["pagination"]["cursor"]

    counts = {"keys": 0, "indexes": 0}
    key_init = projection_module.ReportingConfigurationGenerationKey.__post_init__
    index_init = projection_module._SnapshotIndex.__init__

    def counted_key(self: Any) -> None:
        counts["keys"] += 1
        key_init(self)

    def counted_index(self: Any, snapshot: Any) -> None:
        counts["indexes"] += 1
        index_init(self, snapshot)

    with monkeypatch.context() as patch:
        patch.setattr(
            projection_module.ReportingConfigurationGenerationKey, "__post_init__", counted_key
        )
        patch.setattr(projection_module._SnapshotIndex, "__init__", counted_index)
        page = await handler.handle(
            {**request, "pagination": {"max_results": 10, "cursor": cursor}}, caller=CALLER
        )
    assert sum(len(page[key]) for key in ("periods", "revisions", "consumer_statuses")) == 10
    return counts["keys"], counts["indexes"]


async def test_a_page_costs_a_linear_pass_over_its_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    small_keys, small_indexes = await _second_page_work(20, monkeypatch)
    large_keys, large_indexes = await _second_page_work(40, monkeypatch)

    # The snapshot the store reads and the private view the page renders: each
    # is indexed once, however many records the page projects.
    assert small_indexes == large_indexes <= 2
    # Twice the ledger is about twice the work for the same ten-record page.
    # Rescanning per record made it four times (statuses x obligations).
    assert large_keys <= 2.25 * small_keys


def _buy_read_snapshot(snapshot: ReportingStatusSnapshot, count: int) -> ReportingStatusSnapshot:
    configurations = snapshot.configurations[:count]
    ids = {c.delivery_config_id for c in configurations}
    obligations = tuple(o for o in snapshot.obligations if o.delivery_config_id in ids)
    owned = {o.reporting_obligation_id for o in obligations}
    revisions = tuple(r for r in snapshot.revisions if r.reporting_obligation_id in owned)
    statuses = tuple(s for s in snapshot.statuses if s.delivery_config_id in ids)
    visible = (
        owned
        | {r.reporting_revision_id for r in revisions}
        | {s.reporting_status_id for s in statuses}
    )
    return replace(
        snapshot,
        configurations=configurations,
        obligations=obligations,
        revisions=revisions,
        statuses=statuses,
        changes=tuple(change for change in snapshot.changes if change[2] in visible),
    )


@pytest.fixture(scope="module")
def buy_read_snapshot() -> ReportingStatusSnapshot:
    return _buy_read_snapshot(_staging_sized_account_snapshot(), 98)


def test_single_buy_summary_and_cursor_bytes(buy_read_snapshot: ReportingStatusSnapshot) -> None:
    snapshot = buy_read_snapshot
    assert len(projection_module.projection_scopes(snapshot)) == 1_176
    handler = ReportingStatusHandler(InMemoryReportingLedgerStore(), consumer_status_enabled=True)
    for view, expected in (
        ("summary", "30ee518f86fa04a524764c526e010a7199e22d8997294542345288d49488f37c"),
        ("periods", "d8bd301c310fe264ab80a5d6b1ede86cbaae63a17c299d84e17f145662df3acc"),
    ):
        request: dict[str, Any] = {
            "view": view,
            "media_buy_ids": ["staging_buy_000"],
            "pagination": {"max_results": 3},
        }
        pages = []
        while True:
            page = handler.render_snapshot(request, caller=CALLER, snapshot=snapshot)
            pages.append(page)
            if not page.get("pagination", {}).get("has_more"):
                break
            request["pagination"]["cursor"] = page["pagination"]["cursor"]
        assert (
            hashlib.sha256(json.dumps(pages, separators=(",", ":")).encode()).hexdigest()
            == expected
        )


def test_single_buy_projection_work_excludes_unrelated_scopes(
    monkeypatch: pytest.MonkeyPatch, buy_read_snapshot: ReportingStatusSnapshot
) -> None:
    handler = ReportingStatusHandler(InMemoryReportingLedgerStore(), consumer_status_enabled=True)
    conflicts = projection_module.consumer_statement_conflicts
    wire = status_module._obligation_to_wire
    evaluated: list[str] = []
    rendered: list[str] = []

    def track_conflict(*, current: ConsumerStatusRecord, **kwargs: Any) -> bool:
        evaluated.append(current.reporting_status_id)
        return conflicts(current=current, **kwargs)

    def track_wire(obligation: Any, **kwargs: Any) -> dict[str, Any]:
        rendered.append(obligation.reporting_obligation_id)
        return wire(obligation, **kwargs)

    monkeypatch.setattr(projection_module, "consumer_statement_conflicts", track_conflict)
    monkeypatch.setattr(status_module, "_obligation_to_wire", track_wire)
    request = {
        "view": "periods",
        "media_buy_ids": ["staging_buy_000"],
        "pagination": {"max_results": 3},
    }
    for count in (1, 98):
        evaluated.clear()
        rendered.clear()
        selected = _buy_read_snapshot(buy_read_snapshot, count)
        page = handler.render_snapshot(request, caller=CALLER, snapshot=selected)
        assert page["pagination"]["total_count"] == 29
        assert rendered == [o["reporting_obligation_id"] for o in page["periods"]]
        assert evaluated == [
            s.reporting_status_id
            for s in selected.statuses
            if s.delivery_config_id == "staging_config_000" and not s.superseded
        ]


def test_status_index_validates_once_per_distinct_generation(
    monkeypatch: pytest.MonkeyPatch, buy_read_snapshot: ReportingStatusSnapshot
) -> None:
    snapshot = _buy_read_snapshot(buy_read_snapshot, 1)
    other = replace(snapshot.statuses[0], offering_id="other", reporting_obligation_id=None)
    snapshot = replace(snapshot, statuses=(*snapshot.statuses, other))
    validated = []
    key = projection_module.ReportingConfigurationGenerationKey
    validate = key.__post_init__

    def track_validation(generation: Any) -> None:
        validate(generation)
        validated.append(generation)

    monkeypatch.setattr(key, "__post_init__", track_validation)
    index = snapshot._index
    assert len(index.closed_periods) == 1
    assert index.owner_at(len(snapshot.statuses) - 1) is None
    assert len(validated) == len(set(validated)) == 2


def test_clean_replay_does_not_build_mismatch_keys(
    monkeypatch: pytest.MonkeyPatch, buy_read_snapshot: ReportingStatusSnapshot
) -> None:
    snapshot = replace(buy_read_snapshot)
    mismatch = projection_module.mismatch_key
    evaluated = []

    def track_mismatch(status: ConsumerStatusRecord) -> str:
        evaluated.append(status.reporting_status_id)
        return mismatch(status)

    monkeypatch.setattr(projection_module, "mismatch_key", track_mismatch)
    assert settled_replay(snapshot) is snapshot
    assert evaluated == []


def test_issue_sort_only_compares_payloads_for_repeated_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = ReportingIssue("a", "REPORT_OVERDUE", "delayed", "seller", "contact_seller")
    second = replace(first, issue_id="b")
    encoded: list[str] = []
    to_wire = ReportingIssue.to_wire

    def track_payload(issue: ReportingIssue) -> dict[str, Any]:
        encoded.append(issue.issue_id)
        return to_wire(issue)

    monkeypatch.setattr(ReportingIssue, "to_wire", track_payload)
    assert projection_module._sorted_issues([second, first, replace(second)]) == (first, second)
    assert encoded == ["b", "b"]
    with pytest.raises(ReportingNotificationError, match="conflicting_projected_issue"):
        projection_module._sorted_issues([first, replace(first, severity="action_required")])


def test_first_page_of_a_large_walk_renders_only_the_requested_slice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = settled_replay(_staging_sized_account_snapshot())
    handler = ReportingStatusHandler(
        InMemoryReportingLedgerStore(), consumer_status_enabled=True, page_node_budget=None
    )
    rendered = []

    def track(name: str) -> None:
        render = getattr(status_module, name)

        def counted(*args: Any, **kwargs: Any) -> Any:
            rendered.append(name)
            return render(*args, **kwargs)

        monkeypatch.setattr(status_module, name, counted)

    for kind in ("obligation", "revision", "adjustment", "consumer_status"):
        track(f"_{kind}_to_wire")
    response, walk = handler._render_snapshot_result(
        {"view": "periods", "pagination": {"max_results": 25}},
        caller=CALLER,
        snapshot=snapshot,
        materialize_walk=True,
    )
    assert response["pagination"]["total_count"] == 9_580
    assert walk is not None
    assert len(response["periods"]) == 25
    assert rendered == ["_obligation_to_wire"] * 25


def test_retained_history_issues_are_reused_per_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = settled_replay(_staging_sized_account_snapshot())
    handler = ReportingStatusHandler(None, consumer_status_enabled=True, page_node_budget=None)
    calls = 0
    prove_status_retention = projection_module.prove_status_retention

    def counted(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        return prove_status_retention(*args, **kwargs)

    monkeypatch.setattr(projection_module, "prove_status_retention", counted)
    response, walk = handler._render_snapshot_result(
        {
            "view": "periods",
            "period": {"start": "2026-08-15T00:00:00Z"},
            "pagination": {"max_results": 100},
        },
        caller=CALLER,
        snapshot=snapshot,
        materialize_walk=True,
    )

    assert calls == 1
    assert (
        hashlib.sha256(
            json.dumps(response, sort_keys=True, separators=(",", ":"), default=str).encode()
        ).hexdigest()
        == "178edb0fe0380eed3146aaec0674701bb4efb6605aa98736255b0eb0e2f85de0"
    )
    assert walk is not None
    assert walk.walk_id == "rplw2_3de4bce44b511a3c7e0e9f2855ccd531"


def test_obligation_scopes_skip_lifecycle_work_when_none_is_retained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configuration = _configuration()
    snapshot = ReportingStatusSnapshot(
        ACCOUNT,
        _NOW,
        configurations=(configuration,),
        obligations=tuple(
            _obligation(configuration, ordinal=index, reporting_obligation_id=f"rpo_{index}")
            for index in range(1, 51)
        ),
    )
    value = StatusProjectionInput(snapshot, ReportingStatusScope(ACCOUNT, consumer_id="buyer_1"))
    result = project_status_scope(value, find_next_due_at=False)
    expected = project_obligation_status_scopes(value, result)
    scopes = 0
    for_obligation = ReportingStatusScope.for_obligation

    def counted_scope(
        cls: type[ReportingStatusScope], obligation: Any, consumer_id: str | None = None
    ) -> ReportingStatusScope:
        nonlocal scopes
        scopes += 1
        return for_obligation(obligation, consumer_id)

    def unexpected_candidates(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("no live issue can require an issue lookup")

    monkeypatch.setattr(ReportingStatusScope, "for_obligation", classmethod(counted_scope))
    monkeypatch.setattr(
        projection_module._SnapshotIndex, "live_issue_candidates", unexpected_candidates
    )
    assert project_obligation_status_scopes(value, result) == expected
    assert scopes == len(result.obligations)
    invalid = replace(snapshot.obligations[-1], reporting_obligation_id="bad id")
    invalid_snapshot = replace(snapshot, obligations=(*snapshot.obligations[:-1], invalid))
    invalid_value = StatusProjectionInput(
        invalid_snapshot, ReportingStatusScope(ACCOUNT, consumer_id="buyer_1")
    )
    invalid_result = project_status_scope(invalid_value, find_next_due_at=False)
    with pytest.raises(ValueError):
        project_obligation_status_scopes(invalid_value, invalid_result)


@pytest.mark.parametrize(
    ("field", "invalid_value", "error"),
    [
        ("reporting_obligation_id", "bad id", ValueError),
        ("reporting_obligation_id", "x" * 256, ValueError),
        ("reporting_obligation_id", "https://seller.example/obligation", ValueError),
        ("feed_purpose", "unsupported", ReportingNotificationError),
    ],
)
@pytest.mark.parametrize("with_live_issue", [False, True])
@pytest.mark.parametrize("renderer", ["page", "compact"])
def test_periods_render_rejects_invalid_obligation_scopes(
    field: str,
    invalid_value: str,
    error: type[Exception],
    with_live_issue: bool,
    renderer: str,
) -> None:
    configuration = _configuration()
    valid = _obligation(configuration, ordinal=1, reporting_obligation_id="rpo_valid")
    invalid_fields = {"reporting_obligation_id": "rpo_invalid", field: invalid_value}
    invalid = _obligation(configuration, ordinal=2, **invalid_fields)
    issue = ReportingIssueLifecycle(
        issue_key="provider_issue",
        issue_id="issue_provider",
        account_id=ACCOUNT,
        opened_at=valid.period.end,
        consumer_id=CALLER.consumer_id,
    )
    issue_scopes = (
        ((issue.issue_id, ReportingStatusScope.for_obligation(valid, CALLER.consumer_id)),)
        if with_live_issue
        else ()
    )
    snapshot = ReportingStatusSnapshot(
        ACCOUNT,
        _NOW,
        configurations=(configuration,),
        obligations=(valid, invalid),
        lifecycles=(issue,) if with_live_issue else (),
        issue_scopes=issue_scopes,
        changes=(
            (1, "obligation", valid.reporting_obligation_id, CALLER.consumer_id),
            (2, "obligation", invalid.reporting_obligation_id, CALLER.consumer_id),
        ),
    )
    request = {"view": "periods", "pagination": {"max_results": 1}}
    handler = ReportingStatusHandler(None, consumer_status_enabled=True, page_node_budget=None)

    if renderer == "page":
        first = handler.render_snapshot(request, caller=CALLER, snapshot=snapshot)
        assert first["pagination"]["has_more"]
        request = {
            "view": "periods",
            "pagination": {"max_results": 1, "cursor": first["pagination"]["cursor"]},
        }
        with pytest.raises(error):
            handler.render_snapshot(request, caller=CALLER, snapshot=snapshot)
    else:
        with pytest.raises(error):
            handler._render_snapshot_result(
                request, caller=CALLER, snapshot=snapshot, materialize_walk=True
            )
