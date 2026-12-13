"""Producer failure drills over an isolated PostgreSQL reporting ledger."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

from adcp_reporting_storage.inline_storage import PgReportingSealStore, PgReportingStagingStore
from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

from adcp.reporting.fixtures import redacted_capabilities
from adcp.reporting.ledger import (
    ReportingRowCoverageError,
    ReportingStatusCaller,
    ReportingStatusHandler,
)
from adcp.reporting.service import ReliableReportingService
from adcp.reporting.testing import (
    DeterministicReportingClock,
    FaultInjectingReportingSealStore,
    FaultInjectingReportingStagingStore,
    ReportingFailurePlan,
    ScriptedReportingAdapter,
    capture_reporting_lifecycle,
)
from tests.test_reliable_reporting_service import (
    _account_context,
    _configuration,
    _rows,
)

from ._generation_support import isolated_reporting_pool

PERIOD_END = datetime(2026, 11, 1, 3, tzinfo=timezone.utc)
CALLER = ReportingStatusCaller("account-redacted", "buyer-1")


async def _service(
    pool: Any,
    clock: DeterministicReportingClock,
    adapter: ScriptedReportingAdapter,
    failures: ReportingFailurePlan,
) -> ReliableReportingService:
    ledger = PgReportingLedgerStore(pool=pool, clock=clock)
    staging = PgReportingStagingStore(pool=pool)
    await staging.create_schema()
    service = ReliableReportingService(
        store=ledger,
        account_context=_account_context,
        clock=clock,
        report_definition_versions={"a" * 64: "1.0"},
    )
    service.sources.register(
        "gam",
        adapter,
        staging=FaultInjectingReportingStagingStore(staging, failures),
        seals=FaultInjectingReportingSealStore(PgReportingSealStore(pool=pool), failures),
    )
    await service.configure(replace(_configuration(), deactivated_at=PERIOD_END))
    return service


async def _obligation(service: ReliableReportingService) -> Any:
    obligation = await service.store.find_obligation(
        account_id=CALLER.account_id,
        consumer_id=CALLER.consumer_id,
        delivery_config_id="gam-delivery",
        delivery_config_version=1,
        period_start=PERIOD_END - timedelta(hours=1),
        period_end=PERIOD_END,
    )
    assert obligation is not None
    return obligation


async def _summary(service: ReliableReportingService) -> dict[str, Any]:
    return await ReportingStatusHandler(service.store).handle({"view": "summary"}, caller=CALLER)


async def test_late_source_retry_publishes_after_expected_at_and_clears_overdue() -> None:
    async with isolated_reporting_pool() as pool:
        clock = DeterministicReportingClock(PERIOD_END + timedelta(minutes=1))
        failures = ReportingFailurePlan()
        failures.at("fetch.before", OSError("source answer withheld"))
        adapter = ScriptedReportingAdapter(redacted_capabilities(), [_rows(7)], failures=failures)
        service = await _service(pool, clock, adapter, failures)
        try:
            await service.run_worker()
            obligation = await _obligation(service)
            assert obligation.period.expected_at == PERIOD_END + timedelta(minutes=10)
            assert (
                await service.store.list_revisions(
                    account_id=CALLER.account_id,
                    reporting_obligation_id=obligation.reporting_obligation_id,
                )
                == ()
            )
            assert (await _summary(service))["health"] == "waiting"

            clock.set(obligation.period.expected_at + timedelta(minutes=1))
            overdue = await _summary(service)
            assert overdue["health"] == "delayed"
            assert [issue["code"] for issue in overdue["issues"]] == ["REPORT_OVERDUE"]

            clock.set(PERIOD_END + timedelta(minutes=31))
            failed = await service.run_worker()
            attempt = failed.configurations[_configuration().generation_key]
            assert attempt.slices_failed == [obligation.reporting_obligation_id]
            assert attempt.revisions_committed == []
            assert attempt.earliest_retry_at is not None
            assert (
                await service.store.list_revisions(
                    account_id=CALLER.account_id,
                    reporting_obligation_id=obligation.reporting_obligation_id,
                )
                == ()
            )

            clock.set(attempt.earliest_retry_at + timedelta(seconds=1))
            recovered = await service.run_worker()
            assert (
                len(recovered.configurations[_configuration().generation_key].revisions_committed)
                == 1
            )
            snapshot = await capture_reporting_lifecycle(
                service.store,
                account_id=CALLER.account_id,
                reporting_obligation_id=obligation.reporting_obligation_id,
                page_size=1,
            )
            assert len(snapshot.revisions) == 1
            assert obligation.period.expected_at < snapshot.revisions[0].created_at
            assert snapshot.revisions[0].created_at < obligation.automated_recovery_deadline_at
            assert snapshot.revisions[0].row_count == 1
            assert (await _summary(service))["health"] == "complete"
            failures.assert_consumed()
        finally:
            await service.close()


async def test_off_scope_source_row_is_refused_before_revision_publication() -> None:
    async with isolated_reporting_pool() as pool:
        clock = DeterministicReportingClock(PERIOD_END + timedelta(minutes=31))
        failures = ReportingFailurePlan()
        failures.at("fetch.before", None)
        invalid = [{**_rows(7)[0], "media_buy_id": "another-media-buy"}]
        adapter = ScriptedReportingAdapter(redacted_capabilities(), [invalid], failures=failures)
        service = await _service(pool, clock, adapter, failures)
        try:
            turn = await service.run_worker()
            obligation = await _obligation(service)
            error = turn.configuration_errors[_configuration().generation_key]
            assert isinstance(error, ReportingRowCoverageError)
            assert error.code == "ROW_COVERAGE_MISMATCH"
            assert (
                await service.store.list_revisions(
                    account_id=CALLER.account_id,
                    reporting_obligation_id=obligation.reporting_obligation_id,
                )
                == ()
            )
            failures.assert_consumed()
        finally:
            await service.close()


async def test_post_final_adjustment_preserves_official_revision_and_exact_rows() -> None:
    from adcp_reporting_storage import PgReportingReconciliationStore

    from adcp.reporting.ledger import (
        ReportingAdjustmentRecord,
        ReportingControlTotalRecord,
    )

    from ._generation_support import END, NOW
    from ._reconciliation_support import scenario

    async with isolated_reporting_pool() as pool:
        clock = DeterministicReportingClock(NOW)
        store = PgReportingReconciliationStore(pool=pool, clock=clock)
        await store.create_schema()
        official = await scenario(store)
        assert official.revision.finality == "official"
        assert official.revision.finality_basis == "source_final"
        await store.commit_materialization(official.outcome)
        accepted, recorded = await store.record_revision_receipt(official.receipt)
        assert recorded and accepted.status == "accepted"

        before = await capture_reporting_lifecycle(
            store,
            account_id=official.obligation.account_id,
            reporting_obligation_id=official.obligation.reporting_obligation_id,
            page_size=1,
        )
        adjustment = ReportingAdjustmentRecord(
            reporting_adjustment_id="adjustment-post-final",
            account_id=official.obligation.account_id,
            adjusts_reporting_revision_id=official.revision.reporting_revision_id,
            reason_code="source_correction",
            accounting_period_start=END,
            accounting_period_end=END + timedelta(days=30),
            control_total_deltas=(("spend", "-1.50"),),
            correction_observed_at=END + timedelta(seconds=5),
            created_at=END + timedelta(seconds=6),
            managed_control_total_deltas=(
                ReportingControlTotalRecord("spend", "-1.50", "decimal", "EUR"),
            ),
        )
        committed = await store.commit_adjustment(adjustment)
        assert committed.adjusts_reporting_revision_id == official.revision.reporting_revision_id
        assert await store.list_adjustments(
            account_id=official.obligation.account_id,
            reporting_revision_ids=(official.revision.reporting_revision_id,),
        ) == (committed,)
        assert (
            await capture_reporting_lifecycle(
                store,
                account_id=official.obligation.account_id,
                reporting_obligation_id=official.obligation.reporting_obligation_id,
                page_size=1,
            )
            == before
        )


async def test_corrected_to_zero_official_adjustment_stays_pending_on_replay() -> None:
    from adcp_reporting_storage import PgReportingReconciliationStore

    from adcp.reporting.ledger import ReportingAdjustmentRecord, ReportingControlTotalRecord
    from adcp.reporting.ledger.reconciliation_projection import project_reconciliation

    from ._generation_support import END, NOW
    from ._reconciliation_support import scenario

    async with isolated_reporting_pool() as pool:
        clock = DeterministicReportingClock(NOW)
        store = PgReportingReconciliationStore(pool=pool, clock=clock)
        await store.create_schema()
        official = await scenario(store)
        await store.commit_materialization(official.outcome)
        accepted, recorded = await store.record_revision_receipt(official.receipt)
        assert recorded and accepted.status == "accepted"
        before = await capture_reporting_lifecycle(
            store,
            account_id=official.obligation.account_id,
            reporting_obligation_id=official.obligation.reporting_obligation_id,
            page_size=1,
        )
        assert before.revisions[0].finality == "official"
        assert b'"impressions":5' in before.rows[0]
        assert b'"spend":"12.50"' in before.rows[0]

        adjustment = ReportingAdjustmentRecord(
            reporting_adjustment_id="adjustment-to-zero",
            account_id=official.obligation.account_id,
            adjusts_reporting_revision_id=official.revision.reporting_revision_id,
            reason_code="source_correction",
            accounting_period_start=END,
            accounting_period_end=END + timedelta(days=30),
            control_total_deltas=(("impressions", "-5"), ("spend", "-12.50")),
            correction_observed_at=END + timedelta(seconds=5),
            created_at=END + timedelta(seconds=6),
            managed_control_total_deltas=(
                ReportingControlTotalRecord("impressions", "-5", "integer"),
                ReportingControlTotalRecord("spend", "-12.50", "decimal", "EUR"),
            ),
        )
        committed = await store.commit_adjustment(adjustment)
        assert committed.control_total_deltas == adjustment.control_total_deltas
        assert await store.commit_adjustment(adjustment) == committed
        assert await store.list_adjustments(
            account_id=official.obligation.account_id,
            reporting_revision_ids=(official.revision.reporting_revision_id,),
        ) == (committed,)
        after = await capture_reporting_lifecycle(
            store,
            account_id=official.obligation.account_id,
            reporting_obligation_id=official.obligation.reporting_obligation_id,
            page_size=1,
        )
        assert after.revisions == before.revisions
        assert after.rows == before.rows

        private = await store.read_reconciliation_snapshot(caller=official.binding.principal)
        projection = project_reconciliation(
            official.obligation,
            after.revisions,
            (committed,),
            private.records,
            consumer_id=official.binding.consumer_id,
            as_of=NOW,
        )
        assert not projection.satisfied
        assert projection.wire["reconciliation_status"] == "pending"
        assert projection.wire["adjustment_receipt_count"] == 0
        assert projection.wire["pending_adjustment_count"] == 1
        assert not any(
            issue.code in {"REPORT_OVERDUE", "DUPLICATE_REVISION"} for issue in projection.issues
        )
