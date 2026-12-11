"""The periods walk reuses the account projection without changing its wire bytes."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from adcp.reporting.canonical_json import canonical_json_utf8_v1
from adcp.reporting.ledger.models import ReportingIssueLifecycle
from adcp.reporting.ledger.notification_models import ReportingStatusScope
from adcp.reporting.ledger.status import (
    ReportingStatusCaller,
    ReportingStatusHandler,
    _issues_to_wire,
)
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_status_scope,
)
from adcp.reporting.ledger.status_snapshot import ReportingStatusWalk, ReportingStatusWalkPage
from tests.test_reporting_ledger import _configuration, _obligation, _revision

CALLER = ReportingStatusCaller("acct_1", "buyer_1")
AS_OF = datetime(2026, 9, 8, tzinfo=timezone.utc)
GOLDENS = Path(__file__).parents[2] / "fixtures"


class StatusWalkStore:
    """Retain one immutable snapshot and its cursor walks for handler tests."""

    def __init__(self, snapshot: ReportingStatusSnapshot) -> None:
        self.snapshot = snapshot
        self.walks: dict[str, ReportingStatusWalk] = {}

    async def read_status_snapshot(self, *, caller: Any) -> ReportingStatusSnapshot:
        assert caller == CALLER
        return self.snapshot

    async def record_consumer_status_with_lifecycle(self, status: Any) -> tuple[Any, bool]:
        raise AssertionError("status rendering must not record consumer state")

    async def save_status_walk(self, walk: ReportingStatusWalk, *, ttl: timedelta) -> None:
        assert ttl > timedelta(0)
        self.walks[walk.walk_id] = walk

    async def read_status_walk_page(
        self,
        *,
        caller: Any,
        walk_id: str,
        offset: int,
        limit: int,
    ) -> ReportingStatusWalkPage | None:
        assert caller == CALLER
        walk = self.walks.get(walk_id)
        if walk is None:
            return None
        page = replace(walk, records=walk.records[offset : offset + limit])
        return ReportingStatusWalkPage(page, len(walk.records))


def build_status_snapshot(
    *, periods_per_definition: int = 80, as_of: datetime = AS_OF
) -> ReportingStatusSnapshot:
    """Build several report definitions with complete, late and failed periods."""
    configurations = tuple(
        _configuration(
            delivery_config_id=f"delivery-{definition}",
            report_definition_id=f"delivery-v{definition}",
            feed_purpose=("analytics", "billing", "pacing", "analytics")[definition],
            required_finality=("official", "snapshot", "official", "snapshot")[definition],
            deactivated_at=datetime(2026, 9, 6, tzinfo=timezone.utc),
            media_buy_ids=(f"mb_{definition}",),
        )
        for definition in range(4)
    )
    obligations = []
    revisions = []
    changes = []
    sequence = 0
    for definition, configuration in enumerate(configurations):
        for period in range(1, periods_per_definition + 1):
            state = period % 5
            obligation = _obligation(
                configuration,
                ordinal=period,
                reporting_obligation_id=f"rpo_{definition}_{period:04d}",
                media_buy_ids=(f"mb_{definition}",),
            )
            if state == 1:
                boundary = replace(obligation.period, expected_at=as_of + timedelta(hours=1))
                obligation = replace(
                    obligation,
                    period=boundary,
                    automated_recovery_deadline_at=as_of + timedelta(hours=7),
                )
            elif state == 2:
                obligation = replace(
                    obligation,
                    automated_recovery_deadline_at=as_of + timedelta(hours=6),
                )
            obligations.append(obligation)
            sequence += 1
            changes.append(
                (sequence, "obligation", obligation.reporting_obligation_id, CALLER.consumer_id)
            )
            if state in {0, 4}:
                revision, _ = _revision(
                    obligation,
                    reporting_revision_id=f"rpr_{definition}_{period:04d}",
                    finality=configuration.required_finality,
                )
                if state == 4:
                    revision = replace(revision, readable=False)
                revisions.append(revision)
                sequence += 1
                changes.append(
                    (sequence, "revision", revision.reporting_revision_id, CALLER.consumer_id)
                )
    return ReportingStatusSnapshot(
        CALLER.account_id,
        as_of,
        configurations,
        tuple(obligations),
        tuple(revisions),
        changes=tuple(changes),
    )


@cache
def realistic_status_snapshot() -> ReportingStatusSnapshot:
    return build_status_snapshot()


def golden_bytes(name: str) -> bytes:
    content = (GOLDENS / name).read_bytes()
    assert content.endswith(b"\n")
    return content[:-1]


async def rendered_pages() -> tuple[dict[str, Any], dict[str, Any]]:
    handler = ReportingStatusHandler(
        StatusWalkStore(realistic_status_snapshot()),
        page_size=25,
        page_node_budget=None,
    )
    request: dict[str, Any] = {
        "view": "periods",
        "pagination": {"max_results": 25},
    }
    initial = await handler.handle(request, caller=CALLER)
    cursor = initial["pagination"]["cursor"]
    continuation = await handler.handle(
        {
            "view": "periods",
            "pagination": {"max_results": 25, "cursor": cursor},
        },
        caller=CALLER,
    )
    return initial, continuation


async def test_period_pages_remain_byte_for_byte_identical() -> None:
    initial, continuation = await rendered_pages()

    assert len(realistic_status_snapshot().obligations) == 320
    assert {period["health"] for period in initial["periods"]} == {
        "waiting",
        "delayed",
        "action_required",
        "complete",
    }
    assert canonical_json_utf8_v1(initial) == golden_bytes(
        "reporting-status-projection-initial.json"
    )
    assert canonical_json_utf8_v1(continuation) == golden_bytes(
        "reporting-status-projection-cursor.json"
    )


async def test_period_walk_projects_the_obligation_set_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp.reporting.ledger import status

    projections = 0
    project_status_scope = status.project_status_scope

    def counted_projection(*args: Any, **kwargs: Any) -> Any:
        nonlocal projections
        projections += 1
        return project_status_scope(*args, **kwargs)

    monkeypatch.setattr(status, "project_status_scope", counted_projection)

    await ReportingStatusHandler(
        StatusWalkStore(realistic_status_snapshot()),
        page_size=25,
        page_node_budget=None,
    ).handle(
        {"view": "periods", "pagination": {"max_results": 25}},
        caller=CALLER,
    )

    assert projections == 1


def test_period_reuse_preserves_exact_obligation_issue_scopes() -> None:
    snapshot = build_status_snapshot(periods_per_definition=2)
    configurations = tuple(
        replace(configuration, status_retention_days=1 if position == 0 else 400)
        for position, configuration in enumerate(snapshot.configurations)
    )
    lifecycle = ReportingIssueLifecycle(
        "provider-down",
        "issue-provider-down",
        CALLER.account_id,
        AS_OF - timedelta(hours=1),
        consumer_id=CALLER.consumer_id,
    )
    snapshot = replace(snapshot, configurations=configurations, lifecycles=(lifecycle,))
    period_start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    period_end = datetime(2026, 9, 3, tzinfo=timezone.utc)
    request = {
        "view": "periods",
        "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
    }

    response = ReportingStatusHandler(StatusWalkStore(snapshot)).render_snapshot(
        request,
        caller=CALLER,
        snapshot=snapshot,
    )
    periods = {item["reporting_obligation_id"]: item for item in response["periods"]}
    value = StatusProjectionInput(
        snapshot,
        ReportingStatusScope(CALLER.account_id, consumer_id=CALLER.consumer_id),
        period_start=period_start,
        period_end=period_end,
    )

    for obligation in snapshot.obligations:
        exact = project_status_scope(
            replace(value, scope=ReportingStatusScope.for_obligation(obligation)),
            find_next_due_at=False,
        )
        assert periods[obligation.reporting_obligation_id]["health"] == exact.health
        assert periods[obligation.reporting_obligation_id]["issues"] == _issues_to_wire(
            exact.issues
        )
