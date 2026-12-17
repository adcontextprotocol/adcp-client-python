"""Finding a scope's next deadline reuses its snapshot's index (#2051).

``project_status_scope`` looks for the next deadline by reprojecting the scope
at each future candidate instant. Each reprojection used to rebuild the
snapshot's index and replan its lifecycle intents, so one status unit cost
scopes x deadline candidates full index builds. Records do not change between
candidates, only ``as_of`` does.

These tests pin two things: every result is identical to reprojecting a fresh
snapshot, and the index and intents are built once per snapshot however many
candidates the scopes walk.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from adcp.reporting.ledger import status_projection as projection_module
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    StatusProjectionResult,
    project_status_scope,
    projection_scopes,
)
from adcp.reporting.ledger.status_snapshot import memory_snapshot
from tests.test_reporting_ledger import ACCOUNT
from tests.test_reporting_status_page_cost import _ledger_with_statuses, _mixed_ledger


def _instants(snapshot: ReportingStatusSnapshot) -> list[Any]:
    """Before, inside and after the ledger's periods, so candidates lie ahead."""
    deadlines = sorted({o.period.expected_at for o in snapshot.obligations})
    return [
        deadlines[0] - timedelta(hours=1),
        deadlines[len(deadlines) // 2],
        deadlines[-1] + timedelta(minutes=1),
    ]


def _project_all(snapshot: ReportingStatusSnapshot) -> list[StatusProjectionResult]:
    return [
        project_status_scope(StatusProjectionInput(snapshot, scope))
        for scope in projection_scopes(snapshot)
    ]


class _CountedRecords(tuple):
    def __init__(self, _values: Any) -> None:
        self.scans = 0

    def __iter__(self):
        self.scans += 1
        return super().__iter__()


def _fresh(snapshot: ReportingStatusSnapshot, as_of: Any) -> ReportingStatusSnapshot:
    return replace(snapshot, as_of=as_of)


@pytest.mark.parametrize("ledger", ["mixed", "statuses"])
async def test_reused_index_projects_exactly_like_a_fresh_snapshot(
    ledger: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The mixed ledger has a pending lifecycle intent, so each instant plans
    # intents again; the statuses ledger has none, so its empty plan is shared.
    store = (await _mixed_ledger())[0] if ledger == "mixed" else await _ledger_with_statuses(12)
    captured = memory_snapshot(store, ACCOUNT)
    scheduled = 0
    for as_of in _instants(captured):
        reused = _project_all(replace(captured, as_of=as_of))
        with monkeypatch.context() as patch:
            patch.setattr(projection_module, "_snapshot_at", _fresh)
            expected = _project_all(replace(captured, as_of=as_of))
        assert reused == expected
        scheduled += sum(r.next_due_at is not None for r in expected)
    assert scheduled


async def _builds(obligations: int, monkeypatch: pytest.MonkeyPatch) -> tuple[int, int, int]:
    """Index builds, intent plans and next-deadline reprojections for one unit."""
    store = await _ledger_with_statuses(obligations)
    snapshot = memory_snapshot(store, ACCOUNT)
    snapshot = replace(snapshot, as_of=_instants(snapshot)[1])
    counts = {"indexes": 0, "intents": 0, "candidates": 0}
    index_init = projection_module._SnapshotIndex.__init__
    plan = projection_module._lifecycle_intents
    at = projection_module._snapshot_at

    def counted_index(self: Any, value: Any) -> None:
        counts["indexes"] += 1
        index_init(self, value)

    def counted_plan(value: Any, index: Any) -> Any:
        counts["intents"] += 1
        return plan(value, index)

    def counted_at(value: Any, as_of: Any) -> Any:
        counts["candidates"] += 1
        return at(value, as_of)

    with monkeypatch.context() as patch:
        patch.setattr(projection_module._SnapshotIndex, "__init__", counted_index)
        patch.setattr(projection_module, "_lifecycle_intents", counted_plan)
        patch.setattr(projection_module, "_snapshot_at", counted_at)
        _project_all(snapshot)
    return counts["indexes"], counts["intents"], counts["candidates"]


async def test_deadline_candidates_reuse_one_index(monkeypatch: pytest.MonkeyPatch) -> None:
    small = await _builds(10, monkeypatch)
    large = await _builds(20, monkeypatch)
    # Every scope walks at least one candidate, and more scopes walk more.
    assert large[2] > small[2] >= 10
    # One index and one intents plan per snapshot, however many candidates.
    assert small[:2] == large[:2] == (1, 1)


async def test_scope_deadlines_bound_account_scans_and_mismatch_outcomes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = await _ledger_with_statuses(100)
    captured = memory_snapshot(store, ACCOUNT)
    obligations = _CountedRecords(captured.obligations)
    snapshot = replace(captured, as_of=_instants(captured)[1], obligations=obligations)
    mismatch_calls = 0
    mismatch_key = projection_module.mismatch_key

    def counted_mismatch_key(status: Any) -> str:
        nonlocal mismatch_calls
        mismatch_calls += 1
        return mismatch_key(status)

    monkeypatch.setattr(projection_module, "mismatch_key", counted_mismatch_key)

    projected = _project_all(snapshot)

    assert len(projected) == len(projection_scopes(snapshot)) == 101
    assert obligations.scans <= 5
    assert mismatch_calls <= len(snapshot.statuses) * 3
