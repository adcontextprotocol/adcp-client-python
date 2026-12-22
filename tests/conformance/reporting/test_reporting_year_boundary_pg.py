from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from adcp_reporting_storage import PgReportingLedgerStore

from adcp.reporting.fixtures import OFFICIAL_OFFERING_ID
from adcp.reporting.ledger import (
    ConsumerStatusRecord,
    ReportingScheduleSpec,
    ReportingStatusCaller,
    ReportingStatusHandler,
)
from adcp.reporting.ledger.models import period_key_for_start
from adcp.reporting.ledger.store import RestatementCheckpoint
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


async def test_tokyo_period_key_upgrade_replays_persisted_identities() -> None:
    zone_name = "Asia/Tokyo"
    dec_31 = datetime(2025, 12, 31, tzinfo=ZoneInfo(zone_name)).astimezone(timezone.utc)
    jan_1 = datetime(2026, 1, 1, tzinfo=ZoneInfo(zone_name)).astimezone(timezone.utc)
    old_key = "2025-12-30T15:00:00Z_P1D"
    assert old_key == f"{dec_31.strftime('%Y-%m-%dT%H:%M:%SZ')}_P1D"

    async with receipt_harness("postgres") as harness:
        item = await receipt_case(
            harness,
            period_start=dec_31,
            source_timezone=zone_name,
            period_key=old_key,
        )
        assert item.obligation.period.period_key == old_key
        checkpoint = RestatementCheckpoint(
            item.obligation.account_id,
            item.obligation.reporting_obligation_id,
            jan_1 + timedelta(minutes=5),
            2,
        )
        assert await harness.store.record_restatement_checkpoint(checkpoint) == checkpoint
        request = request_for(item)
        receipt_result = await harness.store.ingest_receipt_batch(
            request, caller=item.binding.principal
        )
        assert receipt_result["results"][0]["result"] == "recorded"
        receipt = await harness.store.get_receipt(item.receipt.key)
        assert receipt is not None
        revisions = await harness.store.list_revisions(
            account_id=item.obligation.account_id,
            reporting_obligation_id=item.obligation.reporting_obligation_id,
        )
        assert [revision.reporting_revision_id for revision in revisions] == [
            item.revision.reporting_revision_id
        ]

        producer, _, _, _ = await _harness(
            _capabilities(restatement_window="P3D"),
            store_factory=lambda _: harness.store,
            schedule=ReportingScheduleSpec("P1D", "PT1H", "source_timezone", zone_name),
            activated_at=dec_31,
            deactivated_at=jan_1,
            clock_at=jan_1 + timedelta(minutes=10),
        )
        (configuration,) = await harness.store.list_configurations(
            caller=ReportingStatusCaller(item.obligation.account_id, item.obligation.consumer_id)
        )
        current_key = period_key_for_start(dec_31, zone_name, "P1D")
        assert current_key == "2025-12-31T00:00:00p0900_P1D"
        candidate = replace(
            item.obligation,
            period=replace(item.obligation.period, period_key=current_key),
        )
        stored = await harness.store.commit_obligation(candidate)
        assert stored.reporting_obligation_id == item.obligation.reporting_obligation_id
        assert stored.period.period_key == old_key
        assert (
            await producer.close_elapsed_periods(configuration, now=jan_1 + timedelta(minutes=10))
            == []
        )
        source_slice = producer._build_slice(
            configuration,
            stored,
            OFFICIAL_OFFERING_ID,
            now=jan_1 + timedelta(minutes=10),
            observation=checkpoint.next_observation,
        )
        assert (
            source_slice.identity.reporting_obligation_id == item.obligation.reporting_obligation_id
        )
        assert source_slice.identity.period_key == old_key
        assert source_slice.period.period_key == old_key
        assert source_slice.period.source_local_date == "2025-12-31"
        assert (
            await harness.store.list_revisions(
                account_id=item.obligation.account_id,
                reporting_obligation_id=item.obligation.reporting_obligation_id,
            )
            == revisions
        )
        assert (
            await harness.store.get_restatement_checkpoint(
                account_id=item.obligation.account_id,
                reporting_obligation_id=item.obligation.reporting_obligation_id,
            )
            == checkpoint
        )
        assert await harness.store.get_receipt(item.receipt.key) == receipt
        assert (
            await harness.store.ingest_receipt_batch(request, caller=item.binding.principal)
            == receipt_result
        )
        harness.clock.now = jan_1 + timedelta(minutes=10)
        status = await ReportingStatusHandler(harness.store).handle(
            {"view": "periods"},
            caller=ReportingStatusCaller(item.obligation.account_id, item.obligation.consumer_id),
        )
        assert [period["reporting_obligation_id"] for period in status["periods"]] == [
            item.obligation.reporting_obligation_id
        ]
        assert [revision["reporting_revision_id"] for revision in status["revisions"]] == [
            item.revision.reporting_revision_id
        ]
        async with harness.pool.connection() as connection:
            counts = await (
                await connection.execute(
                    "SELECT (SELECT count(*) FROM reporting_obligations),"
                    " (SELECT count(*) FROM reporting_revisions),"
                    " (SELECT count(*) FROM reporting_restatement_checkpoints),"
                    " (SELECT count(*) FROM reporting_reconciliation_records"
                    " WHERE namespace='receipt')"
                )
            ).fetchone()
        assert counts == (1, 1, 1, 1)
