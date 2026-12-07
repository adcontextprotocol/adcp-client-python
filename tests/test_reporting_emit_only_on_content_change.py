"""``restatement_policy.emit_only_on_content_change``: unchanged re-reads publish nothing.

AdCP 3.2 pins the flag to ``true`` on every Reliable Reporting definition. A
scheduled snapshot re-read whose content matches the obligation's current
snapshot commits no revision, ledger change or notification. It still records
its observation, so the restatement schedule, stabilized finality and
``get_reporting_status`` behave exactly as they do when content changes.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from functools import partial
from typing import Any

import pytest
from adcp_reporting_storage import PgReportingLedgerStore

from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ReportingStabilizedPolicy,
    ReportingStatusCaller,
    ReportingStatusHandler,
)
from tests.conformance.reporting._generation_support import isolated_reporting_pool
from tests.test_reporting_official_finality import _stabilized_harness
from tests.test_reporting_settling import (
    ACCOUNT,
    SOURCE_FINAL_POLICY,
    _capabilities,
    _harness,
    _only_obligation,
    _revisions,
)
from tests.test_reporting_source_availability import END

CONSUMER = "buyer-settling"


@pytest.fixture(params=["memory", "postgres"])
async def store_factory(request: pytest.FixtureRequest) -> AsyncIterator[Any]:
    if request.param == "memory":
        yield partial(InMemoryReportingLedgerStore, notifications=True)
    else:
        async with isolated_reporting_pool() as pool:
            yield partial(PgReportingLedgerStore, pool=pool, notifications=True)


@pytest.fixture
def make_harness(store_factory: Any) -> Any:
    async def build(capabilities: Any, **kwargs: Any) -> tuple[Any, ...]:
        return await _harness(
            capabilities, store_factory=lambda clock: store_factory(clock=clock), **kwargs
        )

    return build


async def _observations(store: Any) -> tuple[Any, ...]:
    obligation = await _only_obligation(store)
    return await store.list_provisional_observations(
        account_id=ACCOUNT,
        reporting_obligation_id=obligation.reporting_obligation_id,
        limit=100,
    )


async def _revision_effects(store: Any) -> tuple[int, int, int]:
    """Revisions, revision change-feed entries and notification events, ledger-wide."""
    if isinstance(store, PgReportingLedgerStore):
        async with store._pool.connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT (SELECT count(*) FROM reporting_revisions),"
                    " (SELECT count(*) FROM reporting_ledger_changes"
                    "  WHERE record_kind='revision'),"
                    " (SELECT count(*) FROM reporting_notification_events)"
                )
            ).fetchone()
        assert row is not None
        return int(row[0]), int(row[1]), int(row[2])
    return (
        len(store._revisions),
        sum(change[2] == "revision" for change in store._changes),
        len(store._notification_state.events),
    )


async def test_identical_rereads_commit_exactly_one_revision(make_harness: Any) -> None:
    producer, store, fetch, clock = await make_harness(
        _capabilities(restatement_window="P3D", restatement_cadence="PT1H")
    )
    first = await producer.run_worker()
    (original,) = await _revisions(store)
    assert first.revisions_committed == [original.reporting_revision_id]
    effects = await _revision_effects(store)

    rereads = 5
    for _ in range(rereads):
        clock[0] += timedelta(hours=1)
        turn = await producer.run_worker()
        assert turn.revisions_committed == []

    assert len(fetch.calls) == rereads + 1
    assert await _revisions(store) == (original,)
    assert await _revision_effects(store) == effects
    # Every read is still a durable observation against the retained revision,
    # so the restatement schedule advanced exactly as for a changed read.
    observations = await _observations(store)
    assert [item.acquisition.ordinal for item in observations] == list(range(rereads + 1))
    assert {item.revision_id for item in observations} == {original.reporting_revision_id}
    assert observations[-1].checked_at == clock[0]
    assert observations[-1].next_due_at == clock[0] + timedelta(hours=1)
    checkpoint = await store.get_restatement_checkpoint(
        account_id=ACCOUNT, reporting_obligation_id=original.reporting_obligation_id
    )
    assert checkpoint is not None and checkpoint.next_observation == rereads + 1


async def test_hourly_restatement_window_publishes_only_the_changed_hour(
    make_harness: Any,
) -> None:
    producer, store, fetch, clock = await make_harness(
        _capabilities(restatement_window="PT6H", restatement_cadence="PT1H")
    )
    obligation_end = None
    reads = 0
    for hour in range(12):
        if hour == 3:
            fetch.impressions = 25
        await producer.run_worker()
        if obligation_end is None:
            obligation_end = (await _only_obligation(store)).period.end
        observations = await _observations(store)
        reads = len(observations)
        clock[0] += timedelta(hours=1)

    assert obligation_end is not None
    revisions = await _revisions(store)
    assert [revision.finality for revision in revisions] == ["snapshot", "snapshot"]
    original, changed = revisions
    assert changed.supersedes_reporting_revision_id == original.reporting_revision_id
    assert changed.control_totals != original.control_totals

    observations = await _observations(store)
    # One read per hour until the window boundary, then nothing further is due.
    # One read per hour while the window is open, then a final inclusive read at
    # its boundary; nothing further is due.
    boundary = obligation_end + timedelta(hours=6)
    assert {item.provisional_until for item in observations} == {boundary}
    assert all(item.checked_at < boundary for item in observations[:-1])
    assert observations[-1].checked_at >= boundary
    assert observations[-1].next_due_at is None
    assert reads == len(observations) >= 6
    published = [item.revision_id for item in observations]
    assert published[:3] == [original.reporting_revision_id] * 3
    assert published[3:] == [changed.reporting_revision_id] * (len(published) - 3)

    await producer.run_worker()
    assert len(await _observations(store)) == reads


async def test_skipped_emits_keep_status_fresh_and_healthy(make_harness: Any) -> None:
    producer, store, fetch, clock = await make_harness(
        _capabilities(restatement_window="P3D", restatement_cadence="PT1H")
    )
    caller = ReportingStatusCaller(account_id=ACCOUNT, consumer_id=CONSUMER)
    await producer.run_worker()
    (original,) = await _revisions(store)
    baseline = await ReportingStatusHandler(store).handle({"view": "periods"}, caller=caller)
    for _ in range(4):
        clock[0] += timedelta(hours=1)
        await producer.run_worker()
    assert await _revisions(store) == (original,)

    # Long after the last emitted revision, the obligation stays satisfied: health
    # depends on a qualifying revision, never on a fresh revision per re-read.
    clock[0] += timedelta(days=1)
    status = await ReportingStatusHandler(store).handle({"view": "periods"}, caller=caller)
    period = next(
        item
        for item in status["periods"]
        if item["reporting_obligation_id"] == original.reporting_obligation_id
    )
    before = next(
        item
        for item in baseline["periods"]
        if item["reporting_obligation_id"] == original.reporting_obligation_id
    )
    assert period["health"] == before["health"]
    assert period["health"] in {"healthy", "complete"}
    assert period["production_status"] == "published"
    assert period["revision_count"] == 1
    assert period["issues"] == []
    revision = next(
        item
        for item in status["revisions"]
        if item["reporting_revision_id"] == original.reporting_revision_id
    )
    assert revision["data_through"] is not None
    assert (
        revision["data_through"]
        == next(
            item
            for item in baseline["revisions"]
            if item["reporting_revision_id"] == original.reporting_revision_id
        )["data_through"]
    )


async def test_identical_official_close_still_publishes(make_harness: Any) -> None:
    producer, store, fetch, clock = await make_harness(
        _capabilities(
            restatement_window="P3D",
            restatement_cadence="PT1H",
            official_close_lag="P3D",
            official_availability_lag="P3D",
        ),
        finality_policy=SOURCE_FINAL_POLICY,
    )
    await producer.run_worker()
    clock[0] += timedelta(hours=1)
    assert (await producer.run_worker()).revisions_committed == []
    (snapshot,) = await _revisions(store)

    obligation = await _only_obligation(store)
    clock[0] = obligation.period.end + timedelta(days=3)
    closed = await producer.run_worker()

    revisions = await _revisions(store)
    assert [revision.finality for revision in revisions] == ["snapshot", "official"]
    official = revisions[-1]
    assert closed.revisions_committed == [official.reporting_revision_id]
    # Same content, different finality: the official close is never suppressed.
    assert (official.row_count, official.control_totals) == (
        snapshot.row_count,
        snapshot.control_totals,
    )
    assert official.supersedes_reporting_revision_id is None
    assert official.finality_basis == "source_final"


async def test_stabilized_identical_rereads_close_official_on_schedule(
    store_factory: Any,
) -> None:
    producer, store, config, obligation, calls, clock = await _stabilized_harness(store_factory)
    policy = obligation.definition.finality_policy
    assert isinstance(policy, ReportingStabilizedPolicy) and policy.unchanged_for == "PT12H"
    owner = dict(
        account_id=config.account_id, reporting_obligation_id=obligation.reporting_obligation_id
    )
    for hour in (1, 7):
        clock[0] = END + timedelta(hours=hour)
        turn = await producer.run_configuration(config)
        revisions = await store.list_revisions(**owner)
        assert [revision.finality for revision in revisions] == ["snapshot"]
        assert turn.revisions_committed == (
            [] if hour == 7 else [revisions[0].reporting_revision_id]
        )

    clock[0] = END + timedelta(hours=13)
    turn = await producer.run_configuration(config)

    revisions = await store.list_revisions(**owner)
    snapshots = [revision for revision in revisions if revision.finality == "snapshot"]
    officials = [revision for revision in revisions if revision.finality == "official"]
    assert len(snapshots) == 1 and len(officials) == 1
    (snapshot,), (official,) = snapshots, officials
    assert turn.revisions_committed == [official.reporting_revision_id]
    assert official.finality_basis == "stabilized"
    # Twelve unchanged hours after the first read at END+1h.
    assert official.finalized_at == END + timedelta(hours=13)
    history = await store.list_provisional_observations(**owner, limit=10)
    assert [item.checked_at for item in history] == [END + timedelta(hours=h) for h in (1, 7, 13)]
    assert {item.revision_id for item in history} == {snapshot.reporting_revision_id}
    assert len(calls) == 3
