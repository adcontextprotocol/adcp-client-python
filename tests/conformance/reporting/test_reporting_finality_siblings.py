"""Snapshot and official obligations for one logical slice, end to end.

A seller can hold two obligations for one account, report, reporting profile,
media buys and period that differ only in ``required_finality``: a provisional
(snapshot) pacing feed and an official billing feed. A revision does not name
its obligation -- ``core/reporting-revision.json``: one canonical revision "may
fan out through many caller/account-bound obligations" -- so without explicit
ownership the buyer joins revisions to obligations by logical slice, and both
obligations share one slice.

Each obligation must still read its own revision. ``complete`` requires "a
published revision at required_finality", and a snapshot-required obligation
"may therefore become complete from a snapshot revision"
(``core/reporting-obligation.json``). ``revision_missing`` means "the obligation
existed but no required revision was available"
(``core/reporting-consumer-status.json``). Before the fix the official revision
became the snapshot obligation's current revision too, both obligations were
diagnosed ``AMBIGUOUS_REVISION_OWNERSHIP`` and ``ASSOCIATED_HISTORY_INCOMPLETE``,
and ``reconcile_reporting_core`` refused to plan any status at all.

Driven through the SDK's own seller -- one :class:`ReportingProducer` per test
writing one ledger, with a snapshot generation and an official generation --
projected by :class:`ReportingStatusHandler`, reconciled by the SDK's buyer, and
posted back through the seller's :class:`ConsumerStatusIngest`. Every test runs
against the in-memory store and, with ``ADCP_PG_TEST_URL`` set, PostgreSQL.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import partial
from typing import Any

import pytest

from adcp.reporting import (
    ConsumerStatusPlanError,
    ReportingContentReading,
    ReportingReconciliationResult,
    ReportingRevisionRead,
    ReportingRevisionReadObligation,
    evaluate_reporting_ledger,
    plan_consumer_statuses,
    post_consumer_statuses,
    reconcile_reporting_core,
)
from adcp.reporting.fixtures import (
    OFFICIAL_OFFERING_ID,
    SNAPSHOT_OFFERING_ID,
    redacted_contract_identity,
)
from adcp.reporting.ledger import (
    ConsumerStatusIngest,
    InMemoryReportingLedgerStore,
    ProducerOfferings,
    ReportingConfiguration,
    ReportingDefinitionBinding,
    ReportingProducer,
    ReportingScheduleSpec,
    ReportingSourceFinalPolicy,
    ReportingStatusCaller,
    ReportingStatusHandler,
)
from adcp.reporting.ledger.producer import recompute_revision_content_sha256
from adcp.types import (
    GetMediaBuyDeliveryRequest,
    GetReportingStatusRequest,
    GetReportingStatusResponse,
    SyncReportingStatusResponse,
)
from adcp.types.core import TaskResult
from tests.conformance.reporting._generation_support import isolated_reporting_pool
from tests.test_reporting_source_availability import (
    END,
    EvidenceSource,
    _capabilities,
    _closing_capabilities,
    _harness,
)

ACCOUNT = "account-redacted"
CALLER = ReportingStatusCaller(account_id=ACCOUNT, consumer_id="buyer")
SNAPSHOT_CONFIG = "pacing-snapshot"
OFFICIAL_CONFIG = "billing-official"
RECOVERY = timedelta(hours=1)
#: The snapshot feed is due an hour after the period, the official close six.
SNAPSHOT_SLA, OFFICIAL_SLA = "PT1H", "PT6H"
FINALITY_POLICY = ReportingSourceFinalPolicy("delivery-final-v1", "delivery.is_final")
REQUEST = GetReportingStatusRequest.model_validate(
    {"account": {"account_id": ACCOUNT}, "view": "periods"}
)
#: Reasons a sibling at another finality must never cause.
SIBLING_REASONS = (
    "AMBIGUOUS_REVISION_OWNERSHIP",
    "AMBIGUOUS_REVISION_CHAIN",
    "ASSOCIATED_HISTORY_INCOMPLETE",
    "FINALITY_NOT_MET",
    "INCOMPLETE_REVISION_CHAIN",
)


@pytest.fixture(params=["memory", "postgres"])
async def store_factory(request: pytest.FixtureRequest) -> AsyncIterator[Any]:
    if request.param == "memory":
        yield InMemoryReportingLedgerStore
    else:
        async with isolated_reporting_pool() as pool:
            from adcp_reporting_storage import PgReportingLedgerStore

            yield partial(PgReportingLedgerStore, pool=pool)


class _StatusClient:
    """The seller's status projection and status ingest behind the buyer's client shape.

    Every response passes through the generated wire model, so a projection or
    an ingest result this SDK would refuse on the wire cannot pass here either.
    """

    def __init__(self, store: Any, clock: list[datetime]) -> None:
        self._status = ReportingStatusHandler(store, consumer_status_enabled=True)
        self._ingest = ConsumerStatusIngest(store, enabled=True, clock=lambda: clock[0])

    async def get_reporting_status(
        self, request: GetReportingStatusRequest
    ) -> TaskResult[GetReportingStatusResponse]:
        payload = await self._status.handle(
            request.model_dump(mode="json", exclude_none=True), caller=CALLER
        )
        return TaskResult(
            success=True,
            data=GetReportingStatusResponse.model_validate(payload),
            status="completed",
        )

    async def sync_reporting_status(self, request: Any) -> Any:
        response = await self._ingest.handle(
            request.model_dump(mode="json", exclude_none=True),
            account_id=ACCOUNT,
            consumer_id=CALLER.consumer_id,
        )
        return TaskResult(
            success=True,
            data=SyncReportingStatusResponse.model_validate(response),
            status="completed",
        )


@dataclass
class _Buyer:
    """The buyer: reads exactly the revisions a reconciliation names, then posts."""

    store: Any
    clock: list[datetime]
    client: _StatusClient
    reads: list[ReportingRevisionRead] = field(default_factory=list)
    wire_requests: list[dict[str, Any]] = field(default_factory=list)

    async def read(self, read: ReportingRevisionRead) -> ReportingContentReading:
        """An exact-revision reader that is told which obligation each read is for."""
        self.reads.append(read)
        # The obligation is local context. The request the seller would receive
        # selects the revision by its id alone.
        request = GetMediaBuyDeliveryRequest.model_validate(
            {
                "account": {"account_id": ACCOUNT},
                "reporting_revision_id": read.reporting_revision_id,
            }
        ).model_dump(mode="json", exclude_none=True)
        assert "reporting_obligation" not in str(request)
        assert read.reporting_obligation.reporting_obligation_id not in str(request)
        self.wire_requests.append(request)

        revision = await self.store.get_revision(
            account_id=ACCOUNT, reporting_revision_id=read.reporting_revision_id
        )
        assert revision is not None
        rows: list[dict[str, Any]] = []
        cursor = None
        while True:
            page = await self.store.read_revision_rows(
                account_id=ACCOUNT, reporting_revision_id=read.reporting_revision_id, cursor=cursor
            )
            rows.extend(page.rows)
            if not page.has_more:
                break
            cursor = page.cursor
        return ReportingContentReading(
            reporting_revision_id=read.reporting_revision_id,
            media_buy_ids=("media-buy-redacted",),
            metric_names=tuple(sorted({name for row in rows for name in row})),
            observed_revision_content_sha256=recompute_revision_content_sha256(revision, rows),
            first_consumable_at=self.clock[0],
        )

    async def reconcile(self) -> tuple[ReportingReconciliationResult, list[Any]]:
        """One buyer pass: find the reads due, read them, plan, and post."""
        listed = await reconcile_reporting_core(self.client, REQUEST, expected_periods=[])
        readings = {
            read.reporting_obligation.reporting_obligation_id: await self.read(read)
            for read in listed.revision_reads
        }
        result = await reconcile_reporting_core(
            self.client,
            REQUEST,
            expected_periods=[],
            now=self.clock[0],
            automated_recovery_window=RECOVERY,
            readings=readings,
        )
        posted = await post_consumer_statuses(
            self.client,
            result.consumer_status_plan,
            account_id=ACCOUNT,
            consumer_id=CALLER.consumer_id,
        )
        assert posted.ok, posted.failed
        return result, list(result.consumer_status_plan)

    async def statements(self) -> list[tuple[str, str, str | None]]:
        """The seller's recorded consumer statements, oldest first."""
        result = await self.client.get_reporting_status(REQUEST)
        assert result.data is not None
        return [
            (
                item.delivery_config_id,
                str(getattr(item.consumer_status, "value", item.consumer_status)),
                item.reporting_revision_id,
            )
            for item in sorted(
                result.data.consumer_statuses or [], key=lambda status: status.recorded_at
            )
        ]


def _configuration(
    delivery_config_id: str, required_finality: str, delivery_sla: str, *, official_close: bool
) -> ReportingConfiguration:
    return ReportingConfiguration(
        delivery_config_id=delivery_config_id,
        delivery_config_version=1,
        account_id=ACCOUNT,
        consumer_id=CALLER.consumer_id,
        report_definition_id="PAID_MEDIA_DAILY_V1",
        reporting_profile="paid_media_delivery",
        feed_purpose="analytics",
        schedule=ReportingScheduleSpec(
            period_duration="P1D", delivery_sla=delivery_sla, alignment="utc"
        ),
        required_finality=required_finality,  # type: ignore[arg-type]
        # The pacing generation pins no official finality rule: it never
        # closes officially, so no official revision is ever its own.
        definition=ReportingDefinitionBinding(
            **redacted_contract_identity.model_dump(
                exclude={"report_definition_id", "reporting_profile"}
            ),
            finality_policy=FINALITY_POLICY if official_close else None,
        ),
        automated_recovery_window=RECOVERY,
        activated_at=END - timedelta(days=1, minutes=10),
        media_buy_ids=("media-buy-redacted",),
    )


@dataclass
class _Seller:
    store: Any
    clock: list[datetime]
    producer: ReportingProducer
    configurations: dict[str, ReportingConfiguration]
    obligations: dict[str, Any]

    async def publish(self, delivery_config_id: str, *, at: datetime) -> Any:
        self.clock[0] = at
        revision = await self.producer.acquire_obligation(
            self.configurations[delivery_config_id], self.obligations[delivery_config_id]
        )
        assert revision is not None
        return revision


async def _seller(store_factory: Any, *configurations: ReportingConfiguration) -> _Seller:
    """One SDK seller ledger with one obligation per generation for the same period."""
    clock = [END + timedelta(seconds=30)]
    capabilities = _capabilities()
    store = store_factory(clock=lambda: clock[0])
    await store.create_schema()
    for configuration in configurations:
        await store.put_configuration(configuration)
    provider = EvidenceSource(capabilities, clock, [])
    producer = ReportingProducer(
        source=provider,
        offerings=ProducerOfferings(
            snapshot_offering_id=SNAPSHOT_OFFERING_ID,
            official_offering_id=OFFICIAL_OFFERING_ID,
            source_scope=dict(capabilities.source_scope),
            publication_namespace="reporting-source:fixture",
        ),
        store=store,
        object_reader=provider,
        clock=lambda: clock[0],
        read_jitter_window=timedelta(0),
    )
    obligations = {}
    for configuration in configurations:
        (obligation,) = await producer.close_elapsed_periods(configuration, now=clock[0])
        obligations[configuration.delivery_config_id] = obligation
    return _Seller(
        store,
        clock,
        producer,
        {item.delivery_config_id: item for item in configurations},
        obligations,
    )


async def _siblings(store_factory: Any) -> tuple[_Seller, _Buyer]:
    seller = await _seller(
        store_factory,
        _configuration(SNAPSHOT_CONFIG, "snapshot", SNAPSHOT_SLA, official_close=False),
        _configuration(OFFICIAL_CONFIG, "official", OFFICIAL_SLA, official_close=True),
    )
    return seller, _Buyer(seller.store, seller.clock, _StatusClient(seller.store, seller.clock))


def _outcome(result: ReportingReconciliationResult, obligation: Any) -> Any:
    return next(
        item
        for item in result.obligations
        if item.reporting_obligation_id == obligation.reporting_obligation_id
    )


def _read_for(revision: Any, obligation: Any) -> ReportingRevisionRead:
    return ReportingRevisionRead(
        revision.reporting_revision_id,
        ReportingRevisionReadObligation(
            reporting_obligation_id=obligation.reporting_obligation_id,
            delivery_config_id=obligation.delivery_config_id,
            delivery_config_version=1,
        ),
    )


def _plan_rows(plan: list[Any]) -> list[tuple[str, str, str | None]]:
    return [
        (intent.delivery_config_id, intent.consumer_status, intent.reporting_revision_id)
        for intent in plan
    ]


async def test_each_obligation_reads_and_acknowledges_its_own_revision(
    store_factory: Any,
) -> None:
    seller, buyer = await _siblings(store_factory)
    snapshot_obligation = seller.obligations[SNAPSHOT_CONFIG]
    official_obligation = seller.obligations[OFFICIAL_CONFIG]

    # The pacing feed publishes at its expected_at; the official close is not due yet.
    snapshot = await seller.publish(SNAPSHOT_CONFIG, at=END + timedelta(hours=1))
    assert snapshot.finality == "snapshot"

    # Past the snapshot obligation's deadline (expected_at + recovery).
    buyer.clock[0] = END + timedelta(hours=2)
    early, plan = await buyer.reconcile()
    assert _plan_rows(plan) == [(SNAPSHOT_CONFIG, "received", snapshot.reporting_revision_id)]
    # The official obligation has no official revision: the snapshot is not its
    # own, and its deadline has not passed, so nothing is planned for it yet.
    official_early = _outcome(early, official_obligation)
    assert official_early.reporting_revision_id is None
    assert "MISSING_CURRENT_REVISION" in official_early.reasons
    assert _outcome(early, snapshot_obligation).definitive
    assert buyer.reads == [_read_for(snapshot, snapshot_obligation)]

    # The official close publishes.
    official = await seller.publish(OFFICIAL_CONFIG, at=END + timedelta(hours=6))
    assert official.finality == "official"
    assert official.supersedes_reporting_revision_id is None

    # Both obligations are past their deadline, so a wrong revision_missing
    # would be planned now.
    buyer.reads.clear()
    buyer.clock[0] = END + timedelta(hours=8)
    late, plan = await buyer.reconcile()
    assert len(late.ledger.revisions) == 2, "the buyer sees both revisions in the one slice"
    # The snapshot obligation's received stands; only the official one is new.
    assert _plan_rows(plan) == [(OFFICIAL_CONFIG, "received", official.reporting_revision_id)]
    assert plan[0].observed_revision_content_sha256 == official.revision_content_sha256

    # Each obligation selects its own revision, with complete history, and the
    # Core reconciler holds both satisfied.
    for obligation, revision in (
        (snapshot_obligation, snapshot),
        (official_obligation, official),
    ):
        outcome = _outcome(late, obligation)
        assert outcome.reporting_revision_id == revision.reporting_revision_id
        assert outcome.definitive, outcome.reasons
        assert not set(SIBLING_REASONS) & set(outcome.reasons)

    # Every read names the obligation it is for, and each revision is read only
    # for its own obligation. The wire request is the revision id alone.
    assert sorted(buyer.reads, key=lambda read: read.reporting_revision_id) == sorted(
        [_read_for(snapshot, snapshot_obligation), _read_for(official, official_obligation)],
        key=lambda read: read.reporting_revision_id,
    )
    assert {tuple(sorted(request)) for request in buyer.wire_requests} == {
        ("account", "reporting_revision_id")
    }

    # The seller's chains: one received per obligation, nothing superseded.
    statements = await buyer.statements()
    assert statements == [
        (SNAPSHOT_CONFIG, "received", snapshot.reporting_revision_id),
        (OFFICIAL_CONFIG, "received", official.reporting_revision_id),
    ]

    # And it stays said.
    buyer.clock[0] = END + timedelta(hours=9)
    _, again = await buyer.reconcile()
    assert again == []
    assert await buyer.statements() == statements


async def test_a_seller_that_fans_one_chain_out_to_both_obligations(store_factory: Any) -> None:
    seller, buyer = await _siblings(store_factory)
    snapshot = await seller.publish(SNAPSHOT_CONFIG, at=END + timedelta(hours=1))
    official = await seller.publish(OFFICIAL_CONFIG, at=END + timedelta(hours=6))
    buyer.clock[0] = END + timedelta(hours=8)
    loaded = await reconcile_reporting_core(buyer.client, REQUEST, expected_periods=[])

    # core/reporting-revision.json: one canonical revision may fan out to many
    # obligations. Model that seller from the SDK seller's ledger: the official
    # close names the snapshot it replaces, and both obligations count the
    # whole slice.
    revisions = {item.reporting_revision_id: item for item in loaded.ledger.revisions}
    wire_snapshot = revisions[snapshot.reporting_revision_id]
    wire_official = revisions[official.reporting_revision_id].model_copy(
        update={"supersedes_reporting_revision_id": snapshot.reporting_revision_id}
    )
    obligations = [
        item.model_copy(update={"revision_count": 2}) for item in loaded.ledger.obligations
    ]
    ledger = replace(
        loaded.ledger, obligations=obligations, revisions=[wire_snapshot, wire_official]
    )

    result = evaluate_reporting_ledger(ledger)
    by_config = {item.delivery_config_id: item for item in obligations}
    for config, revision in ((SNAPSHOT_CONFIG, wire_snapshot), (OFFICIAL_CONFIG, wire_official)):
        outcome = _outcome(result, by_config[config])
        assert outcome.reporting_revision_id == revision.reporting_revision_id, config
        assert not set(SIBLING_REASONS) & set(outcome.reasons), (config, outcome.reasons)

    # The planner accepts the slice count and the fan-out predecessor too, given
    # each obligation's own revisions and the slice they share.
    slice_revisions = [wire_snapshot, wire_official]
    own = {
        by_config[SNAPSHOT_CONFIG].reporting_obligation_id: [wire_snapshot],
        by_config[OFFICIAL_CONFIG].reporting_obligation_id: [wire_official],
    }
    readings = {
        obligation_id: ReportingContentReading(
            reporting_revision_id=revision.reporting_revision_id,
            media_buy_ids=("media-buy-redacted",),
            observed_revision_content_sha256=revision.revision_content_sha256,
            first_consumable_at=buyer.clock[0],
        )
        for obligation_id, (revision,) in own.items()
    }
    plan = plan_consumer_statuses(
        obligations,
        now=buyer.clock[0],
        automated_recovery_window=RECOVERY,
        readings=readings,
        revisions=revisions,
        obligation_revisions=own,
        revision_slices={obligation_id: slice_revisions for obligation_id in own},
    )
    assert sorted(_plan_rows(plan)) == sorted(
        [
            (SNAPSHOT_CONFIG, "received", wire_snapshot.reporting_revision_id),
            (OFFICIAL_CONFIG, "received", wire_official.reporting_revision_id),
        ]
    )
    # Without the slice the declared count is not this obligation's history.
    with pytest.raises(ConsumerStatusPlanError, match="revision_count"):
        plan_consumer_statuses(
            obligations,
            now=buyer.clock[0],
            automated_recovery_window=RECOVERY,
            readings=readings,
            revisions=revisions,
            obligation_revisions=own,
        )


async def test_without_a_sibling_an_official_close_still_wins_for_a_snapshot_obligation(
    store_factory: Any,
) -> None:
    # One snapshot-required obligation whose generation pins the official
    # finality rule, so the SDK seller closes its chain officially.
    raw = _closing_capabilities().model_dump(mode="json")
    raw["offerings"][0]["restatement_window"] = "P400D"
    raw["offerings"][1]["source_local_ready_time"] = "00:00"
    raw["offerings"][1]["expected_availability_lag"] = "PT0S"
    from adcp.reporting.source import (
        ReportingSourceCapabilitiesV1,
        reporting_source_capabilities_sha256_v1,
    )

    raw["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(raw)
    producer, store, config, obligation, _, clock = await _harness(
        store_factory,
        capabilities=ReportingSourceCapabilitiesV1.model_validate(raw),
        finality_policy=FINALITY_POLICY,
    )
    clock[0] = END + timedelta(hours=1)
    await producer.run_configuration(config, now=clock[0])
    clock[0] += timedelta(days=1)
    await producer.run_configuration(config, now=clock[0])
    history = await store.list_revisions(
        account_id=ACCOUNT, reporting_obligation_id=obligation.reporting_obligation_id
    )
    assert [item.finality for item in history] == ["snapshot", "official"]

    buyer = _Buyer(store, clock, _StatusClient(store, clock))
    result, plan = await buyer.reconcile()
    outcome = _outcome(result, obligation)
    assert outcome.reporting_revision_id == history[-1].reporting_revision_id
    assert not set(SIBLING_REASONS) & set(outcome.reasons)
    # The day that elapsed meanwhile closed the next period too; it is not this test's.
    assert _read_for(history[-1], obligation) in buyer.reads
    assert not any(
        read.reporting_obligation.reporting_obligation_id == obligation.reporting_obligation_id
        and read.reporting_revision_id != history[-1].reporting_revision_id
        for read in buyer.reads
    )
    assert [
        (intent.consumer_status, intent.reporting_revision_id)
        for intent in plan
        if intent.reporting_obligation_id == obligation.reporting_obligation_id
    ] == [("received", history[-1].reporting_revision_id)]


async def test_one_obligation_per_slice_selects_reads_and_posts_as_before(
    store_factory: Any,
) -> None:
    seller = await _seller(
        store_factory,
        _configuration(SNAPSHOT_CONFIG, "snapshot", SNAPSHOT_SLA, official_close=False),
    )
    buyer = _Buyer(seller.store, seller.clock, _StatusClient(seller.store, seller.clock))
    obligation = seller.obligations[SNAPSHOT_CONFIG]
    revision = await seller.publish(SNAPSHOT_CONFIG, at=END + timedelta(hours=1))

    buyer.clock[0] = END + timedelta(hours=3)
    result, plan = await buyer.reconcile()
    assert _plan_rows(plan) == [(SNAPSHOT_CONFIG, "received", revision.reporting_revision_id)]
    (outcome,) = result.obligations
    assert outcome.reporting_revision_id == revision.reporting_revision_id
    assert outcome.definitive, outcome.reasons
    assert buyer.reads == [_read_for(revision, obligation)]
    assert await buyer.statements() == [
        (SNAPSHOT_CONFIG, "received", revision.reporting_revision_id)
    ]


async def test_obligations_of_one_finality_still_share_every_revision(
    store_factory: Any,
) -> None:
    # Unchanged: with no finality to tell them apart, a revision of a slice that
    # two snapshot obligations share is ambiguous without explicit ownership.
    seller = await _seller(
        store_factory,
        _configuration(SNAPSHOT_CONFIG, "snapshot", SNAPSHOT_SLA, official_close=False),
        _configuration("pacing-snapshot-2", "snapshot", SNAPSHOT_SLA, official_close=False),
    )
    await seller.publish(SNAPSHOT_CONFIG, at=END + timedelta(hours=1))
    client = _StatusClient(seller.store, seller.clock)
    result = await reconcile_reporting_core(client, REQUEST, expected_periods=[])
    assert len(result.obligations) == 2
    for outcome in result.obligations:
        assert "AMBIGUOUS_REVISION_OWNERSHIP" in outcome.reasons


async def test_only_an_official_close_may_name_the_siblings_snapshot(store_factory: Any) -> None:
    # The slice resolves an official revision's snapshot predecessor. Nothing
    # else is excused: a snapshot naming the official sibling names a terminal
    # revision (core/reporting-revision.json: an official revision "MUST NOT be
    # named here"), and its own chain still reports the missing link.
    seller, buyer = await _siblings(store_factory)
    snapshot = await seller.publish(SNAPSHOT_CONFIG, at=END + timedelta(hours=1))
    official = await seller.publish(OFFICIAL_CONFIG, at=END + timedelta(hours=6))
    loaded = await reconcile_reporting_core(buyer.client, REQUEST, expected_periods=[])
    revisions = [
        (
            item.model_copy(
                update={"supersedes_reporting_revision_id": official.reporting_revision_id}
            )
            if item.reporting_revision_id == snapshot.reporting_revision_id
            else item
        )
        for item in loaded.ledger.revisions
    ]
    result = evaluate_reporting_ledger(replace(loaded.ledger, revisions=revisions))
    snapshot_outcome = _outcome(result, seller.obligations[SNAPSHOT_CONFIG])
    assert snapshot_outcome.reporting_revision_id is None
    assert "INCOMPLETE_REVISION_CHAIN" in snapshot_outcome.reasons
    official_outcome = _outcome(result, seller.obligations[OFFICIAL_CONFIG])
    assert official_outcome.reporting_revision_id == official.reporting_revision_id
