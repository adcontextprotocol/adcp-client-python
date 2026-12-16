"""Complete responses and projections for one account across reporting boundaries."""

from __future__ import annotations

from dataclasses import asdict, replace
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest

from adcp.reporting.ledger import status
from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
from adcp.reporting.ledger.models import ReportingAdjustmentRecord
from adcp.reporting.ledger.notification_models import ReportingStatusScope
from adcp.reporting.ledger.status import (
    ReportingStatusCaller,
    ReportingStatusHandler,
    _encode_checkpoint,
)
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    _SnapshotIndex,
    lifecycle_intents,
    project_obligation_status_scopes,
    project_status_scope,
)
from adcp.reporting.ledger.store import InMemoryReportingLedgerStore
from adcp.reporting.materializer.capture import private_snapshot

from ._generation_support import END, NOW, START, configuration, obligation_for, revision_for
from .test_reporting_notification_outbox import statement


def history() -> ReportingStatusSnapshot:
    retired = replace(configuration(), deactivated_at=START)
    current = replace(configuration(), delivery_config_version=2)
    other = configuration(consumer_id="other")
    first = obligation_for(retired)
    second = replace(obligation_for(current), reporting_obligation_id="rpo_current")
    third = obligation_for(other)
    official, _ = revision_for(first, suffix="official")
    official = replace(
        official,
        finality="official",
        finality_basis="source_final",
        finality_policy_id="close",
        finalized_at=END,
    )
    original, _ = revision_for(second)
    restated, _ = revision_for(second, suffix="restated")
    restated = replace(
        restated,
        created_at=END + timedelta(minutes=1),
        supersedes_reporting_revision_id=original.reporting_revision_id,
    )
    correction = ReportingAdjustmentRecord(
        "adj_1",
        first.account_id,
        official.reporting_revision_id,
        "source_correction",
        END,
        END + timedelta(days=1),
        (("impressions", "-1"),),
        END,
        END,
    )
    statuses = (statement(second), statement(third, "other"))
    return ReportingStatusSnapshot(
        first.account_id,
        NOW,
        (retired, current, other),
        (first, second, third),
        (official, restated, original),
        statuses=statuses,
        consumer_ids=("buyer", "other"),
        adjustments=(correction,),
        changes=(
            (1, "obligation", first.reporting_obligation_id, "buyer"),
            (2, "revision", official.reporting_revision_id, "buyer"),
            (3, "obligation", third.reporting_obligation_id, "other"),
            (4, "obligation", second.reporting_obligation_id, "buyer"),
            (5, "revision", original.reporting_revision_id, "buyer"),
            (6, "consumer_status", statuses[1].reporting_status_id, "other"),
            (7, "revision", restated.reporting_revision_id, "buyer"),
            (8, "adjustment", correction.reporting_adjustment_id, "buyer"),
            (9, "consumer_status", statuses[0].reporting_status_id, "buyer"),
        ),
    )


def reads(snapshot: ReportingStatusSnapshot, consumer: str, enabled: bool) -> list[Any]:
    caller = ReportingStatusCaller(snapshot.account_id, consumer)
    handler = ReportingStatusHandler(
        InMemoryReportingLedgerStore(), page_size=1, consumer_status_enabled=enabled
    )
    scope = ReportingStatusScope(snapshot.account_id, consumer_id=consumer)
    projection = project_status_scope(
        StatusProjectionInput(snapshot, scope, consumer_status_enabled=enabled)
    )
    results: list[Any] = [asdict(projection)]
    requests: list[dict[str, Any]] = [
        {"view": "summary"},
        {"view": "periods"},
        {"view": "periods", "delivery_config_ids": ["absent"]},
        *(
            {"view": "periods", "changes_after": _encode_checkpoint(seq, caller=caller)}
            for seq in (3, 6, snapshot.max_sequence)
        ),
    ]
    if consumer == "buyer":
        requests.append({"view": "revision", "reporting_revision_id": "rpr_acct_a_official"})
    for request in requests:
        while True:
            response = handler.render_snapshot(request, caller=caller, snapshot=snapshot)
            results.append(response)
            cursor = response.get("pagination", {}).get("cursor")
            if not cursor:
                break
            request = {**request, "pagination": {"cursor": cursor}}
    return results


def all_wire_statuses(value, result, **kwargs):
    return project_obligation_status_scopes(value, result)


def fresh_view(snapshot, caller):
    return replace(private_snapshot(snapshot, caller))


@pytest.mark.parametrize("consumer", ["buyer", "other"])
@pytest.mark.parametrize("enabled", [False, True])
def test_complete_reads_on_visible_evidence(consumer: str, enabled: bool) -> None:
    snapshot = history()
    principal = ReportingDeliveryPrincipal(snapshot.account_id, consumer)
    visible = private_snapshot(snapshot, principal)

    with (
        patch("adcp.reporting.materializer.capture.private_snapshot", fresh_view),
        patch.object(status, "project_obligation_status_scopes", all_wire_statuses),
    ):
        expected = reads(replace(visible), consumer, enabled)
    lifecycle_intents(visible)
    assert reads(visible, consumer, enabled) == expected


@pytest.mark.parametrize(
    ("lower", "wire_ids"),
    [(0, ["rpo_acct_a", "rpo_current"]), (2, ["rpo_current"]), (4, []), (9, [])],
)
def test_wire_health_only_for_obligations_in_the_complete_walk(
    lower, wire_ids, monkeypatch, caplog
) -> None:
    import logging

    snapshot = history()
    caller = ReportingStatusCaller(snapshot.account_id, "buyer")
    handler = ReportingStatusHandler(
        InMemoryReportingLedgerStore(), page_size=1, consumer_status_enabled=True
    )
    request = {"view": "periods", "changes_after": _encode_checkpoint(lower, caller=caller)}
    with patch.object(status, "project_obligation_status_scopes", all_wire_statuses):
        expected = handler._render_snapshot_result(
            request,
            caller=caller,
            snapshot=snapshot,
            materialize_walk=True,
            revision_ownership=True,
        )

    evaluated = []
    candidates = _SnapshotIndex.live_issue_candidates

    def record_scope(index, scope):
        evaluated.append(scope.reporting_obligation_id)
        return candidates(index, scope)

    monkeypatch.setattr(_SnapshotIndex, "live_issue_candidates", record_scope)
    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        actual = handler._render_snapshot_result(
            request,
            caller=caller,
            snapshot=snapshot,
            materialize_walk=True,
            revision_ownership=True,
        )
    assert actual == expected
    assert evaluated == wire_ids
    response, walk = actual
    assert walk is not None and walk.walk_id
    assert len(walk.records) == response["pagination"]["total_count"]
    (timing,) = [r for r in caplog.records if r.msg == "reporting_status_render"]
    assert timing.selected_count == len(walk.records)
    assert timing.projection_cpu_ms >= 0 and timing.walk_cpu_ms >= 0


async def test_postgres_snapshot_phase_counts(caplog) -> None:
    import logging

    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

    from ._generation_support import isolated_reporting_pool

    async with isolated_reporting_pool() as pool:
        store = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await store.create_schema()
        await store.put_configuration(configuration())
        await store.commit_obligation(obligation_for(configuration()))
        with caplog.at_level(logging.INFO, logger="adcp_reporting_storage.ledger.status_snapshot"):
            await store.read_status_snapshot(caller=ReportingStatusCaller("acct_a", "buyer"))
    (fetch,) = [r for r in caplog.records if r.msg == "reporting_status_snapshot"]
    assert fetch.row_counts["reporting_obligations"] == 1
    assert fetch.row_counts["reporting_configurations"] == 1
    assert fetch.row_counts["reporting_revisions"] == 0
    assert fetch.decode_ms >= 0 and fetch.fetch_ms >= 0
    assert fetch.lifecycle_ms >= 0
