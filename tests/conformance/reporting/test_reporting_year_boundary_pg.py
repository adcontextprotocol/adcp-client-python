from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from adcp_reporting_storage import PgReportingLedgerStore

from adcp.reporting.fixtures import OFFICIAL_OFFERING_ID
from adcp.reporting.ledger import ConsumerStatusRecord, ReportingScheduleSpec, ReportingStatusCaller
from adcp.reporting.service import _current_daily_due
from adcp.reporting.source import (
    ReportingSourceCapabilitiesV1,
    reporting_source_capabilities_sha256_v1,
)
from tests.conformance.reporting._generation_support import isolated_reporting_pool
from tests.conformance.reporting._receipt_support import receipt_case, receipt_harness, request_for
from tests.test_reporting_settling import SOURCE_FINAL_POLICY, _capabilities, _harness


@pytest.mark.parametrize("zone_name", ["America/New_York", "Asia/Tokyo"])
async def test_daily_year_boundary_publication_and_replay(zone_name: str) -> None:
    zone = ZoneInfo(zone_name)
    dec_31 = datetime(2026, 12, 31, tzinfo=zone).astimezone(timezone.utc)
    jan_1 = datetime(2027, 1, 1, tzinfo=zone).astimezone(timezone.utc)
    jan_2 = datetime(2027, 1, 2, tzinfo=zone).astimezone(timezone.utc)
    payload = _capabilities(
        restatement_window="P3D",
        restatement_cadence="PT1H",
        official_close_lag="PT3H",
        fastest_safe_cadence="PT1H",
    ).model_dump(mode="json")
    for offering in payload["offerings"]:
        offering["source_timezone"] = zone_name
        offering["windowing"]["maximum_window"] = "P1D"
        if offering["offering_id"] == OFFICIAL_OFFERING_ID:
            offering["source_local_ready_time"] = "03:00"
    payload["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(payload)
    capabilities = ReportingSourceCapabilitiesV1.model_validate(payload)
    schedule = ReportingScheduleSpec("P1D", "PT5M", "source_timezone", zone_name)

    async with isolated_reporting_pool() as pool:
        producer, store, fetch, clock = await _harness(
            capabilities,
            store_factory=lambda clock: PgReportingLedgerStore(
                pool=pool, notifications=True, clock=clock
            ),
            finality_policy=SOURCE_FINAL_POLICY,
            schedule=schedule,
            activated_at=dec_31,
            deactivated_at=jan_2,
            clock_at=jan_1 + timedelta(minutes=10),
            max_periods_per_turn=2,
        )
        (configuration,) = await store.list_configurations(
            caller=ReportingStatusCaller("account-redacted", "buyer-settling")
        )
        assert not _current_daily_due(configuration, now=jan_1 + timedelta(minutes=4))
        assert _current_daily_due(configuration, now=clock[0])
        obligations = await producer.close_elapsed_periods(configuration, now=clock[0])
        assert len(obligations) == 1
        dec_obligation = obligations[0]
        assert (dec_obligation.period.start, dec_obligation.period.end) == (dec_31, jan_1)
        assert dec_obligation.period.source_timezone == zone_name
        assert dec_obligation.period.period_key.startswith("2026-12-31")

        first = await producer.run_worker()
        assert len(first.revisions_committed) == 1
        dec_revisions = await store.list_revisions(
            account_id=configuration.account_id,
            reporting_obligation_id=dec_obligation.reporting_obligation_id,
        )
        assert [revision.finality for revision in dec_revisions] == ["snapshot"]
        assert fetch.requests[0].period.source_local_date == "2026-12-31"
        status = ConsumerStatusRecord(
            reporting_status_id=f"received-{zone_name.rsplit('/', 1)[-1].lower()}",
            account_id=configuration.account_id,
            consumer_id=configuration.consumer_id,
            delivery_config_id=configuration.delivery_config_id,
            delivery_config_version=configuration.delivery_config_version,
            report_definition_id=configuration.report_definition_id,
            period_start=dec_31,
            period_end=jan_1,
            period_source_timezone=zone_name,
            consumer_status="received",
            status_as_of=clock[0],
            recorded_at=clock[0],
            reporting_obligation_id=dec_obligation.reporting_obligation_id,
            reporting_revision_id=dec_revisions[0].reporting_revision_id,
            observed_revision_content_sha256=dec_revisions[0].revision_content_sha256,
        )
        assert (await store.record_consumer_status(status))[1]
        assert not (await store.record_consumer_status(status))[1]

        clock[0] = jan_1 + timedelta(hours=1, minutes=10)
        unchanged = await producer.run_worker()
        assert unchanged.revisions_committed == []
        assert (
            len(
                await store.list_revisions(
                    account_id=configuration.account_id,
                    reporting_obligation_id=dec_obligation.reporting_obligation_id,
                )
            )
            == 1
        )
        async with pool.connection() as connection:
            counts = await (
                await connection.execute("SELECT count(*) FROM reporting_consumer_statuses")
            ).fetchone()
        assert counts == (1,)
        checkpoint = await store.get_restatement_checkpoint(
            account_id=configuration.account_id,
            reporting_obligation_id=dec_obligation.reporting_obligation_id,
        )
        assert checkpoint is not None and checkpoint.next_observation == 2

        fetch.impressions = 11
        clock[0] = jan_1 + timedelta(hours=2, minutes=10)
        correction = await producer.run_worker()
        assert len(correction.revisions_committed) == 1
        dec_revisions = await store.list_revisions(
            account_id=configuration.account_id,
            reporting_obligation_id=dec_obligation.reporting_obligation_id,
        )
        assert len(dec_revisions) == 2
        assert (
            dec_revisions[1].supersedes_reporting_revision_id
            == dec_revisions[0].reporting_revision_id
        )
        assert all(
            revision.reporting_obligation_id == dec_obligation.reporting_obligation_id
            for revision in dec_revisions
        )
        assert all(revision.finality == "snapshot" for revision in dec_revisions)
        assert not (await store.record_consumer_status(status))[1]
        checkpoint = await store.get_restatement_checkpoint(
            account_id=configuration.account_id,
            reporting_obligation_id=dec_obligation.reporting_obligation_id,
        )
        assert checkpoint is not None and checkpoint.next_observation == 3

        clock[0] = jan_1 + timedelta(hours=3, minutes=10)
        closed = await producer.run_worker()
        assert len(closed.revisions_committed) == 1
        dec_revisions = await store.list_revisions(
            account_id=configuration.account_id,
            reporting_obligation_id=dec_obligation.reporting_obligation_id,
        )
        assert [revision.finality for revision in dec_revisions] == [
            "snapshot",
            "snapshot",
            "official",
        ]
        assert dec_revisions[0].revision_content_sha256 != dec_revisions[1].revision_content_sha256
        assert dec_revisions[0].reporting_revision_id != dec_revisions[1].reporting_revision_id

        clock[0] = jan_2 + timedelta(minutes=10)
        jan_obligations = await producer.close_elapsed_periods(configuration, now=clock[0])
        assert len(jan_obligations) == 1
        assert (jan_obligations[0].period.start, jan_obligations[0].period.end) == (jan_1, jan_2)
        assert jan_obligations[0].period.period_key.startswith("2027-01-01")
        assert await producer.close_elapsed_periods(configuration, now=clock[0]) == []
        jan_first = await producer.run_worker()
        assert len(jan_first.revisions_committed) == 1
        assert fetch.requests[-1].period.source_local_date == "2027-01-01"
        assert (
            len(
                await store.list_revisions(
                    account_id=configuration.account_id,
                    reporting_obligation_id=jan_obligations[0].reporting_obligation_id,
                )
            )
            == 1
        )


@pytest.mark.parametrize("zone_name", ["America/New_York", "Asia/Tokyo"])
async def test_daily_year_boundary_receipt_replay(zone_name: str) -> None:
    dec_31 = datetime(2025, 12, 31, tzinfo=ZoneInfo(zone_name)).astimezone(timezone.utc)
    jan_1 = datetime(2026, 1, 1, tzinfo=ZoneInfo(zone_name)).astimezone(timezone.utc)
    async with receipt_harness("postgres") as harness:
        scenario = await receipt_case(harness, period_start=dec_31, source_timezone=zone_name)
        assert scenario.obligation.period.start == dec_31
        assert scenario.obligation.period.end == jan_1
        assert scenario.obligation.period.period_key.startswith("2025-12-31")
        request = request_for(scenario)
        first = await harness.store.ingest_receipt_batch(request, caller=scenario.binding.principal)
        assert first["results"][0]["result"] == "recorded"
        replay = await harness.store.ingest_receipt_batch(
            request, caller=scenario.binding.principal
        )
        assert replay == first
        async with harness.pool.connection() as connection:
            (receipts,) = await (
                await connection.execute(
                    "SELECT count(*) FROM reporting_reconciliation_records"
                    " WHERE namespace='receipt'"
                )
            ).fetchone()
        assert receipts == 1
