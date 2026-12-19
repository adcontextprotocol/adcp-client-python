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
from adcp.reporting.ledger.notification_models import ReportingStatusDirty, ReportingStatusEvidence
from adcp.reporting.ledger.period_close import DEFAULT_PERIOD_CLOSE_GRACE
from adcp.reporting.ledger.status_projection import StatusProjectionInput, project_status_scope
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
    assert len(_compare_to_full(replace(boundary, dirty=()))) == len(boundary.scopes)
    (change,) = boundary.dirty
    unrelated = replace(change, scope=replace(change.scope, generation_key=future.generation_key))
    assert len(_compare_to_full(replace(boundary, dirty=(unrelated,)))) == len(boundary.scopes)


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
    assert len(_compare_to_full(boundary)) == len(boundary.scopes) == 2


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
        for scope in initial.scopes
    )
    tick = replace(initial, checkpoints=checkpoints, baseline=False, requires_no_boundary=True)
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
