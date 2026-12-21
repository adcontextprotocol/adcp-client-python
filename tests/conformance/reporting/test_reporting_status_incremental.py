from __future__ import annotations

import time
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

import pytest
from adcp_reporting_storage.outbox import status_pg, status_projection_worker
from adcp_reporting_storage.outbox.status_pg import (
    PgStatusNotificationStore,
    _prepare_status_boundary,
    _StatusBoundaryInput,
)

from adcp.reporting.ledger import ReportingScheduleSpec, derive_period
from adcp.reporting.ledger.models import ledger_asdict
from adcp.reporting.ledger.notification_models import ReportingStatusDirty, ReportingStatusEvidence
from adcp.reporting.ledger.period_close import DEFAULT_PERIOD_CLOSE_GRACE
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_status_scope,
    projection_scopes,
)
from adcp.reporting.outbox import ReportingStatusScope, ReportingStatusSweeper
from adcp.reporting.outbox.status import advance_checkpoint

from ._generation_support import START, configuration, obligation_for, revision_for
from ._reliable_support import reliable_factory
from .test_reporting_notification_outbox import statement
from .test_reporting_status_projection_process import _staging_sized_boundary


def _compare_to_full(boundary: _StatusBoundaryInput) -> list[ReportingStatusScope]:
    with (
        patch("adcp.reporting.outbox.status.uuid4", return_value="fixed-id"),
        patch.object(
            status_pg, "_checkpoint_batches", wraps=status_pg._checkpoint_batches
        ) as batches,
    ):
        full = _prepare_status_boundary(replace(boundary, rebuilding=True), None)
        with patch.object(status_pg, "project_status_scope", wraps=project_status_scope) as project:
            incremental = _prepare_status_boundary(boundary, None)
    original, updated = batches.call_args_list
    assert original.args == updated.args
    assert incremental == replace(
        full, rebuilding=boundary.rebuilding, checkpoint_batches=incremental.checkpoint_batches
    )
    return [call.args[0].scope for call in project.call_args_list]


@pytest.fixture
async def store():
    async with reliable_factory("postgres", notifications=True) as reliable:
        status = PgStatusNotificationStore(reliable.store)
        await status.create_schema()
        yield status, reliable.clock


async def test_only_new_obligation_and_revision_owner_and_parent_are_projected(store):
    status, clock = store
    clock.now = START + timedelta(hours=3)
    target = replace(configuration(), deactivated_at=None)
    other = replace(configuration(), delivery_config_id="other")
    for config in (target, other):
        await status.ledger.put_configuration(config)
    await status.ledger.commit_obligation(
        replace(obligation_for(other), reporting_obligation_id="other")
    )
    sibling_period = derive_period(
        target.schedule, account_timezone=target.account_timezone, ordinal=1
    )
    await status.ledger.commit_obligation(
        replace(
            obligation_for(target),
            reporting_obligation_id="sibling",
            period=sibling_period,
            scope_resolved_at=sibling_period.end,
            automated_recovery_deadline_at=sibling_period.expected_at
            + target.automated_recovery_window,
        )
    )
    await status.baseline(account_id="acct_a")
    obligation = await status.ledger.commit_obligation(obligation_for(target))
    revision, rows = revision_for(obligation)
    await status.ledger.commit_revision(revision, rows)
    await status.ledger.record_consumer_status(
        replace(
            statement(obligation),
            consumer_status="received",
            reporting_revision_id=revision.reporting_revision_id,
            observed_revision_content_sha256=revision.revision_content_sha256,
        )
    )
    for _ in range(3):
        boundary = await status._boundary_input("acct_a")
        assert boundary is not None
        selected = _compare_to_full(boundary)
        assert [(s.generation_key, s.reporting_obligation_id) for s in selected] == [
            (target.generation_key, None),
            (target.generation_key, obligation.reporting_obligation_id),
        ]
        assert (await status.project_one(account_id="acct_a")).did_work
    assert await status._boundary_input("acct_a") is None


async def test_owed_five_minute_close_reprojects_on_deadline_without_a_write(store):
    status, clock = store
    clock.now = START + timedelta(minutes=1)
    pacing = replace(
        configuration(),
        feed_purpose="pacing",
        schedule=ReportingScheduleSpec("PT5M", "PT5M", period_anchor=START),
        deactivated_at=None,
    )
    await status.ledger.put_configuration(pacing)
    await status.ledger.put_configuration(replace(configuration(), delivery_config_id="other"))
    await status.baseline(account_id="acct_a")
    assert await status._deadline_input("acct_a") is None
    clock.now = START + timedelta(minutes=5) + DEFAULT_PERIOD_CLOSE_GRACE
    boundary = await status._deadline_input("acct_a")
    assert boundary is not None
    assert [s.generation_key for s in _compare_to_full(boundary)] == [pacing.generation_key]
    turn = await ReportingStatusSweeper(status).run_once(account_id="acct_a")
    assert turn.events == 1
    (event,) = await status.outbox.list_events(account_id="acct_a")
    assert event.cause.health == "delayed"
    assert event.cause.issue_ids


async def test_changed_and_due_scopes_share_a_boundary_and_missing_evidence_rebuilds(store):
    status, clock = store
    clock.now = START + timedelta(hours=1)
    target = configuration()
    owner = obligation_for(target)
    due = replace(target, delivery_config_id="due")
    future = replace(
        target,
        delivery_config_id="later",
        activated_at=START + timedelta(days=1),
        deactivated_at=None,
    )
    for config in (target, due, future):
        await status.ledger.put_configuration(config)
    await status.ledger.commit_obligation(owner)
    await status.baseline(account_id="acct_a")
    clock.advance(DEFAULT_PERIOD_CLOSE_GRACE)
    await status.ledger.commit_revision(*revision_for(owner))
    boundary = await status._boundary_input("acct_a")
    assert boundary is not None
    assert [s.generation_key for s in _compare_to_full(boundary)] == [
        target.generation_key,
        target.generation_key,
        due.generation_key,
    ]
    assert len(_compare_to_full(replace(boundary, dirty=()))) == len(
        projection_scopes(boundary.snapshot)
    )
    (change,) = boundary.dirty
    unrelated = replace(change, scope=replace(change.scope, generation_key=future.generation_key))
    assert len(_compare_to_full(replace(boundary, dirty=(unrelated,)))) == len(
        projection_scopes(boundary.snapshot)
    )


def test_retention_tracks_full_periods_and_expires_the_first_missing_close():
    config = replace(
        configuration(),
        activated_at=START + timedelta(minutes=2),
        deactivated_at=START + timedelta(minutes=11),
        schedule=ReportingScheduleSpec("PT5M", "PT5M", period_anchor=START),
        feed_purpose="pacing",
        status_retention_days=1,
    )
    scope = ReportingStatusScope("acct_a", config.generation_key)
    expiry = START + timedelta(days=1)

    def at(minutes, offset=timedelta(0)):
        snapshot = ReportingStatusSnapshot(
            "acct_a", expiry + timedelta(minutes=minutes) + offset, configurations=(config,)
        )
        return project_status_scope(StatusProjectionInput(snapshot, scope))

    before = at(5)
    assert before.retention.coverage_complete
    assert before.next_due_at == expiry + timedelta(minutes=5) + timedelta.resolution
    lost = at(5, timedelta.resolution)
    assert not lost.retention.coverage_complete
    assert lost.next_due_at == expiry + timedelta(minutes=10)
    second = at(10)
    assert [i.period_start for i in second.issues if i.code == "PRODUCTION_FAILED"] == [
        START + timedelta(minutes=10)
    ]
    assert second.next_due_at == expiry + timedelta(minutes=15)
    final = at(15)
    assert [i.code for i in final.issues] == ["HISTORY_UNAVAILABLE"]
    assert final.next_due_at is None


@pytest.mark.parametrize("pending_revision", [False, True])
async def test_retention_expiry_rechecks_dormant_generation_after_restart(store, pending_revision):
    status, clock = store
    retired = replace(configuration(), status_retention_days=1)
    other = replace(configuration(), delivery_config_id="other")
    clock.now = START + timedelta(hours=10)
    for config in (retired, other):
        await status.ledger.put_configuration(config)
    closed = await status.ledger.commit_obligation(obligation_for(retired))
    await status.ledger.commit_revision(*revision_for(closed))
    await status.baseline(account_id="acct_a")
    initial = await status.checkpoints(account_id="acct_a")
    retired_scopes = {c.scope for c in initial if c.scope.generation_key == retired.generation_key}
    assert len(retired_scopes) == 2
    expiry = START + timedelta(days=1)
    first_loss = expiry + timedelta.resolution
    assert {c.next_due_at for c in initial if c.scope in retired_scopes} == {first_loss}

    clock.now = expiry
    owner = await status.ledger.commit_obligation(
        replace(obligation_for(other), reporting_obligation_id="other")
    )
    before = await status._boundary_input("acct_a")
    assert before is not None
    assert retired_scopes.isdisjoint(_compare_to_full(before))
    assert (await status.project_one(account_id="acct_a")).did_work
    assert await status.claim_due(account_id="acct_a") is None
    for scope in retired_scopes:
        assert project_status_scope(
            StatusProjectionInput(before.snapshot, scope)
        ).retention.coverage_complete

    restarted = PgStatusNotificationStore(status.ledger)
    clock.now = first_loss
    lease = await restarted.claim_due(account_id="acct_a")
    assert lease is not None and lease.scope in retired_scopes and lease.due_at == first_loss
    if pending_revision:
        await status.ledger.commit_revision(*revision_for(owner, suffix="other"))
        boundary = await restarted._boundary_input("acct_a")
    else:
        boundary = await restarted._deadline_input("acct_a")
    assert boundary is not None
    assert retired_scopes.issubset(_compare_to_full(boundary))
    assert (await restarted.complete_due(lease)).did_work
    persisted = {c.scope: c for c in await restarted.checkpoints(account_id="acct_a")}
    for scope in retired_scopes:
        full = project_status_scope(StatusProjectionInput(boundary.snapshot, scope))
        assert not full.retention.coverage_complete
        assert persisted[scope].snapshot == full.canonical()
        assert persisted[scope].fingerprint == full.fingerprint
        assert [issue["code"] for issue in persisted[scope].snapshot["issues"]] == [
            "HISTORY_UNAVAILABLE"
        ]
        assert persisted[scope].next_due_at == expiry + timedelta(hours=1)
        assert persisted[scope].lease_token is None
    assert await restarted.claim_due(account_id="acct_a") is None
    if not pending_revision:
        clock.advance(timedelta(minutes=1))
        await status.ledger.commit_revision(*revision_for(owner, suffix="other"))
        moving = await restarted._boundary_input("acct_a")
        assert moving is not None
        assert retired_scopes.issubset(_compare_to_full(moving))
        assert (await restarted.project_one(account_id="acct_a")).did_work
    clock.now = expiry + timedelta(hours=1)
    assert (await ReportingStatusSweeper(restarted).run_once(account_id="acct_a")).events == 2
    final = await restarted.checkpoints(account_id="acct_a")
    assert all(c.next_due_at is None for c in final if c.scope in retired_scopes)
    assert await restarted.claim_due(account_id="acct_a") is None
    clock.advance(timedelta(hours=1))
    await status.ledger.put_configuration(replace(other, delivery_config_id="later"))
    after = await restarted._boundary_input("acct_a")
    assert after is not None
    assert retired_scopes.isdisjoint(_compare_to_full(after))


async def test_unscoped_change_forces_full_projection(store):
    status, clock = store
    await status.ledger.put_configuration(configuration())
    await status.ledger.commit_obligation(obligation_for(configuration()))
    await status.baseline(account_id="acct_a")
    await status.outbox.mark_status_dirty(
        ReportingStatusScope("acct_a"), reason="issue", now=clock()
    )
    boundary = await status._boundary_input("acct_a")
    assert boundary is not None
    assert len(_compare_to_full(boundary)) == len(projection_scopes(boundary.snapshot)) == 2


@pytest.mark.parametrize("change", [False, True])
def test_staging_size_projection_cpu_and_scope_count(record_property, change):
    initial = _staging_sized_boundary()
    checkpoints = tuple(
        advance_checkpoint(
            None,
            project_status_scope(StatusProjectionInput(initial.snapshot, scope)),
            fired_at=initial.fired_at,
            source_sequence=initial.cursor,
            baseline=True,
        )[0]
        for scope in projection_scopes(initial.snapshot)
    )
    rows = tuple(
        (
            ledger_asdict(c.scope),
            c.fingerprint,
            c.generation,
            c.snapshot,
            c.next_due_at,
            c.source_sequence,
            c.baseline,
            c.publishable,
            c.lease_token,
            c.lease_expires_at,
            c.selector_semantics_version,
            c.selector_writer_floor,
            True,
        )
        for c in checkpoints
    )
    tick = replace(initial, checkpoint_rows=rows, baseline=False, requires_no_boundary=True)
    if change:
        owner = tick.snapshot.obligations[0]
        revision, _ = revision_for(owner)
        dirty = ReportingStatusDirty(
            tick.cursor + 1,
            ReportingStatusScope.for_obligation(owner),
            "revision",
            tick.fired_at,
            revision.reporting_revision_id,
            1,
            after=ReportingStatusEvidence("revision", revision.reporting_revision_id),
        )
        tick = replace(
            tick,
            through=dirty.sequence,
            dirty=(dirty,),
            requires_no_boundary=False,
            snapshot=replace(tick.snapshot, revisions=(revision,)),
        )
    measurements = []
    with patch("adcp.reporting.outbox.status.uuid4", return_value="fixed-id"):
        for label, boundary in (("full", replace(tick, rebuilding=True)), ("incremental", tick)):
            started = time.process_time()
            result = status_projection_worker._run_projection(
                _prepare_status_boundary, (boundary, None)
            )
            cpu = time.process_time() - started
            measurements.append(result)
            record_property(f"{label}_scopes", result.scopes)
            record_property(f"{label}_cpu_seconds", cpu)
            print(f"{label} scopes={result.scopes} cpu_seconds={cpu:.6f}")
    before, after = measurements
    assert after.value == replace(before.value, rebuilding=False)
    assert before.scopes == 1176
    assert after.scopes == (2 if change else 0)
