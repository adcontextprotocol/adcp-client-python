"""One semantic contract for the memory reference and the durable C participant."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields, replace
from datetime import timedelta
from types import ModuleType

import pytest
from adcp_reporting_storage import PgStatusNotificationStore

from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ReportingAdjustmentRecord,
    ReportingSubscriptionGeneration,
    revision_content_sha256,
    status_projection,
)
from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller
from adcp.reporting.ledger.period_close import DEFAULT_PERIOD_CLOSE_GRACE
from adcp.reporting.ledger.status import ReportingStatusCaller, ReportingStatusHandler
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_status_scope,
    projection_scopes,
    with_replay_lifecycles,
)
from adcp.reporting.outbox import (
    InMemoryStatusNotificationStore,
    ReportingStatusScope,
    ReportingStatusSweeper,
    StatusChanged,
    validate_notification_payload,
)
from adcp.reporting.outbox.status import (
    StatusCheckpoint,
    StatusRevisionTransition,
    advance_checkpoint,
)

from ._generation_support import END, START, configuration, obligation_for, revision_for
from ._reliable_support import NotificationHarness, reliable_factory
from .test_reporting_notification_outbox import statement

RETENTION_DEADLINE = (
    START + timedelta(days=configuration().status_retention_days) + timedelta.resolution
)


@dataclass
class StatusHarness:
    reliable: object
    status: object

    @property
    def ledger(self):
        return self.reliable.store

    @property
    def clock(self):
        return self.reliable.clock

    async def seed(self, *, readable=False, config=None):
        config = config or configuration()
        await self.ledger.put_configuration(config)
        obligation = await self.ledger.commit_obligation(obligation_for(config))
        revision, rows = revision_for(obligation)
        if readable:
            await self.ledger.commit_revision(revision, rows)
        return obligation, revision, rows

    async def drain(self):
        for _ in range(80):
            turn = await self.status.project_one(account_id="acct_a")
            if not turn.did_work:
                return
        pytest.fail("dirty cursor failed to become idle")

    async def events(self, *, obligation=True, consumer="buyer"):
        return tuple(
            sorted(
                (
                    e
                    for e in await self.status.outbox.list_events(account_id="acct_a")
                    if bool(e.cause.scope.reporting_obligation_id) == obligation
                    and e.consumer_namespace == consumer
                ),
                key=lambda e: e.cause.checkpoint_generation,
            )
        )


@pytest.fixture(params=["memory", "postgres"])
async def status_harness(request):
    async with reliable_factory(request.param, notifications=True) as reliable:
        cls = (
            InMemoryStatusNotificationStore
            if isinstance(reliable.store, InMemoryReportingLedgerStore)
            else PgStatusNotificationStore
        )
        status = cls(reliable.store)
        await status.create_schema()
        yield StatusHarness(reliable, status)


async def test_baseline_previous_health_and_ordered_readability_cycles(status_harness):
    h = status_harness
    _, revision, _ = await h.seed(readable=True)
    status_operation_1 = await h.status.baseline(account_id="acct_a")
    assert status_operation_1
    status_operation_2 = await h.status.baseline(account_id="acct_a")
    assert not status_operation_2
    assert await h.status.baseline_ready(account_id="acct_a")
    assert not await h.status.outbox.list_events(account_id="acct_a")
    for readable in (False, True, False, True):
        h.clock.advance()
        await h.ledger.set_revision_readable(
            account_id="acct_a",
            reporting_revision_id=revision.reporting_revision_id,
            readable=readable,
        )
    await h.drain()
    for aggregate in (True, False):
        events = await h.events(obligation=aggregate)
        assert [e.cause.health for e in events] == [
            "action_required",
            "complete",
            "action_required",
            "complete",
        ]
        assert [e.cause.previous_health for e in events] == [
            "complete",
            "action_required",
            "complete",
            "action_required",
        ]
        assert [e.cause.checkpoint_generation for e in events] == [1, 2, 3, 4]
        assert len({e.notification_id for e in events}) == 4
        for event in events:
            assert isinstance(event.cause, StatusChanged)
            payload = json.loads(event.body(subscriber_id="buyer", idempotency_key="1" * 32))
            validate_notification_payload(payload)
            assert ("reporting_obligation_id" in payload) == aggregate
            assert payload.get("issue_ids", "absent") is not None


async def test_one_source_transaction_never_exposes_intermediate_rows(status_harness):
    h = status_harness
    _, revision, _ = await h.seed(readable=True)
    await h.status.baseline(account_id="acct_a")
    async with h.ledger.transaction():
        for readable in (False, True):
            await h.ledger.set_revision_readable(
                account_id="acct_a",
                reporting_revision_id=revision.reporting_revision_id,
                readable=readable,
            )
    turn = await h.status.project_one(account_id="acct_a")
    assert turn.did_work and turn.events == 0
    status_operation_3 = await h.status.project_one(account_id="acct_a")
    assert not (status_operation_3).did_work
    assert not await h.events()


@pytest.mark.parametrize("concurrent_issue", [False, True])
async def test_empty_first_snapshot_status_change_requires_an_informative_change(
    status_harness, concurrent_issue
):
    h = status_harness
    h.clock.now = END
    obligation, revision, _ = await h.seed()
    await h.status.baseline(account_id=obligation.account_id)
    totals = (("impressions", "7"),)
    revision = replace(
        revision,
        row_count=0,
        control_totals=totals,
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id=revision.reporting_revision_id,
            row_count=0,
            control_totals=totals,
            reporting_rows=[],
        ),
    )
    async with h.ledger.transaction():
        await h.ledger.commit_revision(revision, [])
        if concurrent_issue:
            await h.ledger.ensure_issue_opened(
                account_id=obligation.account_id,
                consumer_id="buyer",
                issue_key="concurrent-provider-issue",
                observed_at=h.clock(),
                status_scope=ReportingStatusScope.for_obligation(obligation),
            )

    await h.drain()

    expected = 2 if concurrent_issue else 0
    assert len(await h.status.outbox.list_events(account_id=obligation.account_id)) == expected
    if not concurrent_issue:
        checkpoints = await h.status.checkpoints(account_id=obligation.account_id)
        assert {checkpoint.generation for checkpoint in checkpoints} == {1}


def test_empty_snapshot_status_change_uses_complete_commit_history() -> None:
    config = configuration()
    obligation = obligation_for(config)
    first, _ = revision_for(obligation, suffix="retained")
    later, _ = revision_for(obligation, suffix="later")
    totals = (("impressions", "7"),)
    later = replace(
        later,
        row_count=0,
        control_totals=totals,
        supersedes_reporting_revision_id=None,
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id=later.reporting_revision_id,
            row_count=0,
            control_totals=totals,
            reporting_rows=[],
        ),
    )
    scope = ReportingStatusScope.for_obligation(obligation)
    result = project_status_scope(
        StatusProjectionInput(
            ReportingStatusSnapshot(
                account_id=obligation.account_id,
                as_of=END,
                configurations=(config,),
                obligations=(obligation,),
                revisions=(first, later),
            ),
            scope,
        )
    )
    result = replace(result, health="healthy", issues=(), fingerprint="f" * 64)
    previous = StatusCheckpoint(
        scope,
        "0" * 64,
        0,
        {"health": "waiting", "issues": []},
        obligation.period.expected_at,
        1,
        False,
        True,
    )

    _, event = advance_checkpoint(
        previous,
        result,
        fired_at=END,
        source_sequence=2,
        revision_transition=StatusRevisionTransition(later.reporting_revision_id, END),
    )

    assert event is not None


@pytest.mark.parametrize("zero_recovery", [False, True])
@pytest.mark.parametrize("zero_sla", [False, True])
async def test_exact_expected_recovery_and_second_turn_idle(
    status_harness, zero_recovery, zero_sla
):
    h = status_harness
    config = configuration()
    if zero_recovery:
        config = replace(config, automated_recovery_window=timedelta(0))
    if zero_sla:
        config = replace(config, schedule=replace(config.schedule, delivery_sla="PT0S"))
    obligation, _, _ = await h.seed(config=config)
    h.clock.now = obligation.period.expected_at - timedelta(microseconds=1)
    await h.status.baseline(account_id="acct_a")
    sweepers = (ReportingStatusSweeper(h.status), ReportingStatusSweeper(h.status))
    status_operation_4 = await sweepers[0].run_once(account_id="acct_a")
    assert not (status_operation_4).did_work
    h.clock.now = obligation.period.expected_at
    status_operation_5 = await sweepers[0].run_once(account_id="acct_a")
    assert (status_operation_5).did_work
    status_operation_6 = await sweepers[1].run_once(account_id="acct_a")
    assert not (status_operation_6).did_work
    first = (await h.events())[0]
    assert first.cause.previous_health == "waiting"
    assert first.cause.health == ("action_required" if zero_recovery else "delayed")
    h.clock.now = obligation.automated_recovery_deadline_at
    second = await sweepers[1].run_once(account_id="acct_a")
    assert second.did_work is (not zero_recovery)
    assert [e.cause.health for e in await h.events()] == (
        ["action_required"] if zero_recovery else ["delayed", "action_required"]
    )
    status_operation_7 = await sweepers[0].run_once(account_id="acct_a")
    assert not (status_operation_7).did_work
    assert {c.next_due_at for c in await h.status.checkpoints(account_id="acct_a")} == {
        RETENTION_DEADLINE
    }
    h.clock.now += timedelta(microseconds=1)
    status_operation_8 = await sweepers[1].run_once(account_id="acct_a")
    assert not (status_operation_8).did_work


async def test_new_scope_initial_fire_is_distinct_from_migration_baseline(status_harness):
    h = status_harness
    await h.status.baseline(account_id="acct_a")
    config = replace(configuration(), automated_recovery_window=timedelta(0))
    await h.seed(config=config)
    await h.drain()
    (event,) = await h.events()
    assert event.cause.health == "action_required"
    assert event.cause.previous_health is None
    payload = json.loads(event.body(subscriber_id="buyer", idempotency_key="2" * 32))
    assert "previous_health" not in payload
    assert payload["issue_ids"]


async def test_sweeper_publishes_a_missing_period_at_the_close_grace(status_harness):
    h = status_harness
    config = replace(configuration(), deactivated_at=None)
    h.clock.now = START + timedelta(minutes=30)
    await h.ledger.put_configuration(config)
    await h.status.baseline(account_id="acct_a")
    visible_at = END + DEFAULT_PERIOD_CLOSE_GRACE
    assert any(
        checkpoint.next_due_at == visible_at
        for checkpoint in await h.status.checkpoints(account_id="acct_a")
    )

    h.clock.now = visible_at
    turn = await ReportingStatusSweeper(h.status).run_once(account_id="acct_a")
    assert turn.did_work
    events = await h.events(obligation=False)
    assert any(event.cause.health == "delayed" and event.cause.issue_ids for event in events)


async def test_pure_handler_event_parity_and_feed_purpose_filter(status_harness):
    h = status_harness
    obligation, revision, _ = await h.seed(readable=True)
    await h.status.baseline(account_id="acct_a")
    await h.ledger.set_revision_readable(
        account_id="acct_a", reporting_revision_id=revision.reporting_revision_id, readable=False
    )
    await h.drain()
    snapshot = await h.ledger.read_status_snapshot(caller=OwnershipCaller("acct_a", "buyer"))
    caller = ReportingStatusCaller("acct_a", "buyer")
    handler = ReportingStatusHandler(h.ledger)
    summary = handler.render_snapshot({"view": "summary"}, caller=caller, snapshot=snapshot)
    result = project_status_scope(
        StatusProjectionInput(snapshot, ReportingStatusScope.for_obligation(obligation))
    )
    event = (await h.events())[-1]
    assert summary["health"] == result.health == event.cause.health
    assert summary["issues"] == [i.to_wire() for i in result.issues]
    assert event.cause.issue_ids == result.issue_ids
    filtered = handler.render_snapshot(
        {"view": "periods", "feed_purposes": ["billing"]}, caller=caller, snapshot=snapshot
    )
    assert filtered["periods"] == filtered["revisions"] == []


async def test_colliding_private_generations_receive_only_their_own_changes(status_harness):
    h = status_harness
    revisions = {}
    for consumer in ("buyer", "auditor"):
        obligation, revision, _ = await h.seed(
            readable=True, config=configuration(consumer_id=consumer)
        )
        revisions[consumer] = revision
        await h.ledger.record_consumer_status(
            replace(
                statement(obligation, consumer),
                reporting_status_id=f"statement-{consumer}",
                consumer_status="received",
                reporting_revision_id=revision.reporting_revision_id,
                observed_revision_content_sha256=revision.revision_content_sha256,
            )
        )
    await h.status.baseline(account_id="acct_a")
    for consumer in ("buyer", "auditor"):
        for readable in (False, True):
            h.clock.advance()
            await h.ledger.set_revision_readable(
                account_id="acct_a",
                reporting_revision_id=revisions[consumer].reporting_revision_id,
                readable=readable,
            )
        await h.drain()
        for obligation_scope in (False, True):
            events = await h.events(consumer=consumer, obligation=obligation_scope)
            assert [e.cause.health for e in events] == ["action_required", "complete"]
            assert all(e.consumer_namespace == consumer for e in events)
        if consumer == "buyer":
            assert not await h.events(consumer="auditor")
    assert not await h.events(consumer="")


async def test_full_issue_semantics_and_seventeenth_issue_change(status_harness):
    h = status_harness
    obligation, _, _ = await h.seed(readable=True)
    scope = ReportingStatusScope.for_obligation(obligation, "buyer")
    issues = []
    for n in range(18):
        issues.append(
            await h.ledger.ensure_issue_opened(
                issue_key=f"opaque-{n}",
                account_id="acct_a",
                consumer_id="buyer",
                observed_at=h.clock(),
                status_scope=scope,
            )
        )
    await h.status.baseline(account_id="acct_a")
    last = sorted(issues, key=lambda i: i.issue_id)[-1]
    await h.ledger.set_issue_state(
        issue_key=last.issue_key, account_id="acct_a", state="acknowledged", at=h.clock()
    )
    await h.drain()
    (event,) = await h.events(consumer="buyer")
    assert event.cause.previous_health == event.cause.health == "action_required"
    assert len(event.cause.issue_ids) == 16 and last.issue_id not in event.cause.issue_ids
    assert not await h.events(consumer="auditor")
    assert not await h.events(consumer="")


async def test_partial_coverage_has_a_public_schema_valid_issue(status_harness):
    h = status_harness
    config = configuration()
    await h.status.baseline(account_id="acct_a")
    await h.ledger.put_configuration(config)
    obligation = replace(obligation_for(config), coverage_status="partial")
    await h.ledger.commit_obligation(obligation)
    await h.drain()
    summary = await ReportingStatusHandler(h.ledger).handle(
        {"view": "summary"}, caller=ReportingStatusCaller("acct_a", "buyer")
    )
    coverage = next(i for i in summary["issues"] if i["code"] == "REPORTING_COVERAGE_INCOMPLETE")
    assert coverage["issue_id"] in (await h.events())[-1].cause.issue_ids
    assert await h.status.baseline_ready(account_id="acct_a")


async def test_each_resolved_offering_of_a_subscription_version_has_its_own_checkpoint(
    status_harness,
):
    """One subscription version, one account and owner, two resolved offerings.

    A reporting subscription keeps one generation per resolved offering of a
    version (adcp-client-python#1729), so each offering's configuration and
    obligations keep their own status checkpoint and event history.
    """
    h = status_harness
    obligations = {}
    for offering in ("pkg-a", "pkg-b"):
        config = replace(
            configuration(),
            subscription=ReportingSubscriptionGeneration("daily", offering),
        )
        await h.ledger.put_configuration(config)
        obligations[offering] = await h.ledger.commit_obligation(
            replace(
                obligation_for(config),
                reporting_obligation_id=f"rpo_acct_a_{offering}",
                offering_id=offering,
            )
        )
    await h.status.baseline(account_id="acct_a")
    checkpoints = await h.status.checkpoints(account_id="acct_a")
    assert sorted(
        (
            c.scope.generation_key.offering_id,
            c.scope.reporting_obligation_id is not None,
        )
        for c in checkpoints
    ) == [("pkg-a", False), ("pkg-a", True), ("pkg-b", False), ("pkg-b", True)]
    assert len({c.scope.checkpoint_key for c in checkpoints}) == 4
    # Each offering's configuration scope advances and publishes on its own.
    h.clock.now = max(o.automated_recovery_deadline_at for o in obligations.values())
    await h.drain()
    await ReportingStatusSweeper(h.status).run_once(account_id="acct_a")
    events = await h.events(obligation=False)
    assert sorted(e.cause.scope.generation_key.offering_id for e in events) == ["pkg-a", "pkg-b"]
    assert len({e.cause_id for e in events}) == 2
    assert len({e.notification_id for e in events}) == 2


def test_account_level_checkpoint_identity_is_unchanged():
    """Persisted status ids derived from an account-level checkpoint stay byte-identical."""
    import hashlib

    from adcp.reporting.canonical_json import canonical_json_utf8_v1

    config = configuration()
    scope = ReportingStatusScope("acct_a", config.generation_key, feed_purpose="analytics")
    assert scope.checkpoint_key[-1] == ""
    legacy = hashlib.sha256(canonical_json_utf8_v1(scope.checkpoint_key[:6])).hexdigest()
    assert scope.checkpoint_digest == legacy
    subscription = replace(config, subscription=ReportingSubscriptionGeneration("daily", "pkg"))
    offering = ReportingStatusScope("acct_a", subscription.generation_key, feed_purpose="analytics")
    assert offering.checkpoint_key[:6] == scope.checkpoint_key[:6]
    assert offering.checkpoint_key[-1] == "pkg"
    assert offering.checkpoint_digest != scope.checkpoint_digest


class _CountedRecords(tuple):
    scans = 0

    def __iter__(self):
        self.scans += 1
        return super().__iter__()


def test_scope_fanout_bounds_account_scans() -> None:
    config = replace(configuration(), deactivated_at=START)
    obligation = obligation_for(config)
    revision, _ = revision_for(obligation)
    revisions = _CountedRecords((revision,))
    configs = _CountedRecords((config,))
    obligations = _CountedRecords((obligation,))
    snapshot = ReportingStatusSnapshot("acct_a", END, configs, obligations, revisions)
    single = StatusProjectionInput(snapshot, ReportingStatusScope.for_obligation(obligation))
    broad = replace(single, scope=replace(single.scope, reporting_obligation_id=None))
    project_status_scope(single)
    # Only the revision buckets need an account scan for an obligation.
    assert revisions.scans == 1
    for _ in range(3):
        project_status_scope(single)
    assert revisions.scans == 1
    config_scans = configs.scans
    for _ in range(3):
        project_status_scope(broad, find_next_due_at=False)
    assert revisions.scans <= 2
    assert configs.scans == config_scans
    # One pass for indexing, one for closed periods, one selection per broad view.
    assert obligations.scans <= 5


def _projection_history() -> tuple[ReportingStatusSnapshot, ...]:
    current = replace(configuration(), delivery_config_version=2, deactivated_at=None)
    retired = replace(configuration(), deactivated_at=START)
    pending = configuration(consumer_id="other")
    first = obligation_for(retired)
    second = replace(obligation_for(current), reporting_obligation_id="rpo_current")
    original, _ = revision_for(second)
    restatement, _ = revision_for(second, suffix="restated")
    restatement = replace(
        restatement,
        created_at=END + timedelta(minutes=1),
        supersedes_reporting_revision_id=original.reporting_revision_id,
    )
    official, _ = revision_for(first, suffix="official")
    official = replace(
        official,
        finality="official",
        finality_basis="source_final",
        finality_policy_id="close",
        finalized_at=END,
        readable=False,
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
    initial = ReportingStatusSnapshot(
        first.account_id,
        END,
        (retired, current, pending),
        (first, second, obligation_for(pending)),
        (original,),
    )
    revised = replace(
        initial,
        as_of=END + timedelta(hours=2),
        revisions=(restatement, official, original),
        adjustments=(correction,),
        statuses=(statement(second), statement(second, consumer="other")),
    )
    return initial, revised, replace(revised, as_of=END + timedelta(days=2))


def _assert_replay_equivalence(reference: ModuleType) -> None:
    """Compare every result field against isolated projections from a reference module."""
    prior = None
    for captured in _projection_history():
        snapshot = with_replay_lifecycles(captured, prior)
        records = {f.name: getattr(snapshot, f.name) for f in fields(snapshot)}
        for scope in (*projection_scopes(snapshot), ReportingStatusScope(snapshot.account_id)):
            for enabled in (True, False):
                for history in (None, ()):
                    value = StatusProjectionInput(
                        snapshot, scope, consumer_status_enabled=enabled, reconciliation=history
                    )
                    for request in (
                        value,
                        replace(
                            value, period_start=START, period_end=END, media_buy_ids=("mb_acct_a",)
                        ),
                        replace(value, delivery_config_ids=("missing",)),
                    ):
                        isolated = reference.ReportingStatusSnapshot(**records)
                        expected = reference.project_status_scope(
                            replace(request, snapshot=isolated)
                        )
                        assert asdict(project_status_scope(request)) == asdict(expected)
        prior = snapshot


def test_snapshot_fanout_preserves_complete_projections_across_replay() -> None:
    _assert_replay_equivalence(status_projection)
    initial, revised, _ = _projection_history()
    single = ReportingStatusScope.for_obligation(initial.obligations[0])
    broad = replace(single, reporting_obligation_id=None)
    assert not project_status_scope(StatusProjectionInput(initial, broad)).obligations
    assert project_status_scope(StatusProjectionInput(initial, single)).health == "complete"
    for scope in (single, broad):
        assert (
            project_status_scope(StatusProjectionInput(revised, scope)).health == "action_required"
        )


@pytest.mark.parametrize("via_service", [False, True])
async def test_reporting_task_timings(status_harness, caplog, via_service: bool) -> None:
    from adcp.reporting.ledger.producer import ProducerOfferings, ReportingProducer
    from adcp.reporting.outbox import (
        ReportingStatusProjector,
        ReportingStatusService,
        ReportingStatusSupport,
    )

    from ._generation_support import UncalledSource

    h = status_harness
    h.clock.now = START
    config = configuration()
    await h.ledger.put_configuration(config)
    await h.status.baseline(account_id=config.account_id)
    projector = ReportingStatusProjector(h.status)
    sweeper = ReportingStatusSweeper(h.status)
    service = ReportingStatusService(
        ReportingStatusSupport(
            store=h.status,
            worker=NotificationHarness(h.reliable).worker(),
            projector=projector,
            sweeper=sweeper,
            account_ids=(config.account_id,),
            account_surface_complete=True,
        )
    )
    project = service.project_dirty_once if via_service else projector.run_once
    sweep = service.sweep_due_once if via_service else sweeper.run_once
    producer = ReportingProducer(
        source=UncalledSource(), offerings=ProducerOfferings(), store=h.ledger
    )
    with caplog.at_level("INFO"):
        await producer.run_configuration(config, now=START)
        h.clock.now = END
        await h.ledger.commit_obligation(obligation_for(config))
        await project(account_id=config.account_id)
        h.clock.now = END + timedelta(days=1)
        await sweep(account_id=config.account_id)
    records = [record for record in caplog.records if record.msg == "reporting_task_timing"]
    assert [record.phase for record in records] == ["acquisition", "projection", "sweep"]
    for record in records:
        assert record.elapsed_ms >= 0
        assert not hasattr(record, "account_id")
    for record in records[1:]:
        assert record.projection_cpu_ms > 0
        assert record.scopes > 0
