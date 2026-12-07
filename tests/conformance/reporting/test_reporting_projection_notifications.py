"""New status queue identity, old-worker exclusion and same-transaction rollback."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from adcp.reporting.ledger import revision_content_sha256
from adcp.reporting.outbox import ReportingStatusScope
from adcp.reporting.outbox.status_memory import InMemoryReportingStatusOutbox

from ._generation_support import END, configuration, obligation_for, revision_for
from ._projection_support import projection_harness
from ._receipt_support import receipt_case, request_for


def _revision(obligation, *, empty, finality="snapshot", suffix="status"):
    revision, rows = revision_for(obligation, suffix=suffix)
    rows = [] if empty else rows
    totals = (("impressions", "7"),) if empty else revision.control_totals
    revision = replace(
        revision,
        finality=finality,
        finality_basis="source_final" if finality == "official" else None,
        finality_policy_id="policy-1" if finality == "official" else None,
        finalized_at=obligation.period.end if finality == "official" else None,
        observed_at=obligation.period.end,
        row_count=len(rows),
        control_totals=totals,
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id=revision.reporting_revision_id,
            row_count=len(rows),
            control_totals=totals,
            reporting_rows=rows,
        ),
    )
    return revision, rows


async def _projection_without_revision(h, *, overdue=False):
    now = datetime.now(timezone.utc)
    period_end = now - timedelta(hours=2) if overdue else now - timedelta(minutes=1)
    period_start = period_end - timedelta(hours=1)
    h.clock.now = now
    config = configuration()
    config = replace(
        config,
        activated_at=period_start,
        deactivated_at=period_end,
        schedule=replace(config.schedule, period_anchor=period_start),
    )
    await h.store.put_configuration(config)
    obligation = await h.store.commit_obligation(
        replace(obligation_for(config), created_at=period_end)
    )
    await h.projection.activate(account_id=obligation.account_id)
    return obligation


async def _events(h, account_id):
    return await h.projection.outbox.list_events(account_id=account_id)


@pytest.mark.parametrize("backend", ["memory", "postgres"])
@pytest.mark.parametrize("fault", [False, True])
async def test_status_queue_isolation_and_atomic_projection(backend, fault, monkeypatch):
    async with projection_harness(backend, notifications=True) as h:
        case = await receipt_case(h)
        account = case.obligation.account_id
        if h.pool is None:
            old = InMemoryReportingStatusOutbox(h.store)
        else:
            from adcp_reporting_storage.outbox.status_pg import PgReportingStatusOutbox

            old = PgReportingStatusOutbox(pool=h.pool)
        assert await old.list_events(account_id=account) == ()
        original_readiness = await h.queue()
        await h.projection.activate(account_id=account)
        assert await h.projection.outbox.list_events(account_id=account) == ()
        await h.store.ingest_receipt_batch(request_for(case), caller=case.binding.principal)
        before = await h.image()
        if fault:
            if h.pool is None:
                original = h.projection._enqueue_status

                def fail(event):
                    original(event)
                    raise RuntimeError("injected status enqueue failure")

                method = "_enqueue_status"
            else:
                original = h.projection._enqueue_status_on

                async def fail(connection, event):
                    await original(connection, event)
                    raise RuntimeError("injected status enqueue failure")

                method = "_enqueue_status_on"
            with monkeypatch.context() as patch:
                patch.setattr(h.projection, method, fail)
                with pytest.raises(RuntimeError, match="injected status enqueue failure"):
                    await h.projection.project_one(account_id=account)
            assert await h.image() == before
        turn = await h.projection.project_one(account_id=account)
        assert turn.did_work and turn.events > 0
        events = await h.projection.outbox.list_events(account_id=account)
        assert len(events) == turn.events
        assert all(e.notification_type == "reporting.status_changed" for e in events)
        assert await old.list_events(account_id=account) == ()
        production_operation_1 = await old.claim_expansion(
            account_id=account, now=h.clock(), lease_seconds=30
        )
        assert production_operation_1 is None
        assert await h.queue() == original_readiness
        # Persist a real expansion lease, then verify a competing incarnation
        # cannot claim it and a separately constructed new outbox resumes it.
        current = h.projection.outbox
        lease = await current.claim_expansion(account_id=account, now=h.clock(), lease_seconds=30)
        assert lease is not None
        restarted = type(current)(h.store) if h.pool is None else type(current)(pool=h.pool)
        await restarted.complete_expansion(lease, (), now=h.clock())
        assert await current.list_events(account_id=account) == events
        assert await h.queue() == original_readiness
        await h.store.ingest_receipt_batch(request_for(case), caller=case.binding.principal)
        production_operation_2 = await h.projection.project_one(account_id=account)
        assert not (production_operation_2).did_work
        assert await current.list_events(account_id=account) == events


@pytest.mark.parametrize("backend", ["memory", "postgres"])
@pytest.mark.parametrize(
    ("empty", "finality", "concurrent_issue", "overdue", "expected_events"),
    [
        pytest.param(True, "snapshot", False, False, 0, id="empty-first-snapshot"),
        pytest.param(True, "snapshot", True, False, 2, id="empty-first-snapshot-with-issue"),
        pytest.param(False, "snapshot", False, False, 2, id="non-empty-first-snapshot"),
        pytest.param(True, "official", False, False, 2, id="empty-first-official"),
        pytest.param(True, "snapshot", False, True, 2, id="empty-first-snapshot-recovery"),
    ],
)
async def test_first_revision_status_notification_vectors(
    backend, empty, finality, concurrent_issue, overdue, expected_events
):
    async with projection_harness(backend, notifications=True) as h:
        obligation = await _projection_without_revision(h, overdue=overdue)
        revision, rows = _revision(obligation, empty=empty, finality=finality)
        async with h.store.transaction():
            await h.store.commit_revision(revision, rows)
            if concurrent_issue:
                await h.store.ensure_issue_opened(
                    account_id=obligation.account_id,
                    consumer_id="buyer",
                    issue_key="concurrent-provider-issue",
                    observed_at=h.clock(),
                    status_scope=ReportingStatusScope.for_obligation(obligation),
                )

        turn = await h.projection.project_one(account_id=obligation.account_id)

        assert turn.did_work and turn.events == expected_events
        assert len(await _events(h, obligation.account_id)) == expected_events
        if empty and finality == "snapshot" and not concurrent_issue and not overdue:
            checkpoints = await h.projection.checkpoints(account_id=obligation.account_id)
            assert {checkpoint.generation for checkpoint in checkpoints} == {2}


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_empty_non_first_snapshot_status_change_fires(backend):
    async with projection_harness(backend, notifications=True) as h:
        h.clock.now = END
        config = configuration()
        await h.store.put_configuration(config)
        obligation = await h.store.commit_obligation(obligation_for(config))
        first, first_rows = _revision(obligation, empty=False, suffix="first")
        await h.store.commit_revision(first, first_rows)
        await h.store.set_revision_readable(
            account_id=obligation.account_id,
            reporting_revision_id=first.reporting_revision_id,
            readable=False,
        )
        await h.projection.activate(account_id=obligation.account_id)
        later, later_rows = _revision(obligation, empty=True, suffix="later")
        later = replace(later, supersedes_reporting_revision_id=first.reporting_revision_id)

        await h.store.commit_revision(later, later_rows)
        turn = await h.projection.project_one(account_id=obligation.account_id)

        assert turn.did_work and turn.events == 2
        events = await _events(h, obligation.account_id)
        assert len(events) == 2
        assert {event.cause.previous_health for event in events} == {"action_required"}


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_empty_first_snapshot_retry_preserves_firstness(backend, monkeypatch):
    async with projection_harness(backend, notifications=True) as h:
        obligation = await _projection_without_revision(h)
        revision, rows = _revision(obligation, empty=True)
        await h.store.commit_revision(revision, rows)

        with monkeypatch.context() as patch:
            if backend == "memory":
                original = h.projection._apply_value

                def fail(*args, **kwargs):
                    original(*args, **kwargs)
                    raise RuntimeError("injected projection failure")

            else:
                original = h.projection._apply_value_on

                async def fail(*args, **kwargs):
                    await original(*args, **kwargs)
                    raise RuntimeError("injected projection failure")

            patch.setattr(
                h.projection,
                "_apply_value" if backend == "memory" else "_apply_value_on",
                fail,
            )
            with pytest.raises(RuntimeError, match="injected projection failure"):
                await h.projection.project_one(account_id=obligation.account_id)

        turn = await h.projection.project_one(account_id=obligation.account_id)

        assert turn.did_work and turn.events == 0
        assert await _events(h, obligation.account_id) == ()
        checkpoints = await h.projection.checkpoints(account_id=obligation.account_id)
        assert {checkpoint.generation for checkpoint in checkpoints} == {2}
