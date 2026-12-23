from __future__ import annotations

import asyncio
import base64
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from adcp_reporting_storage import (
    PgReportingLedgerStore,
    PgReportingSealStore,
    PgReportingStagingStore,
)
from psycopg_pool import AsyncConnectionPool

import adcp
from adcp.reporting.ledger import (
    ReportingScheduleSpec,
    ReportingStatusCaller,
    ReportingStatusHandler,
)
from adcp.reporting.source import (
    ReportingSourceCapabilitiesV1,
    reporting_source_capabilities_sha256_v1,
)
from tests.test_reporting_settling import SOURCE_FINAL_POLICY, _capabilities, _harness


def capabilities() -> ReportingSourceCapabilitiesV1:
    payload = _capabilities(
        restatement_window="P3D",
        restatement_cadence="PT1H",
        official_close_lag="P3D",
        official_availability_lag="P3D",
        fastest_safe_cadence="PT1H",
    ).model_dump(mode="json")
    for offering in payload["offerings"]:
        offering["source_timezone"] = "Asia/Tokyo"
        offering["windowing"]["maximum_window"] = "P1D"
    payload["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(payload)
    return ReportingSourceCapabilitiesV1.model_validate(payload)


async def run(settings: dict[str, Any]) -> dict[str, Any]:
    start = datetime(2025, 12, 31, tzinfo=ZoneInfo("Asia/Tokyo")).astimezone(timezone.utc)
    end = datetime(2026, 1, 1, tzinfo=ZoneInfo("Asia/Tokyo")).astimezone(timezone.utc)
    phase = settings["phase"]
    now = end + timedelta(minutes=10 if phase == "seed" else 70)
    async with AsyncConnectionPool(
        settings["conninfo"], kwargs=settings["kwargs"], open=False
    ) as pool:
        producer, store, fetch, clock = await _harness(
            capabilities(),
            store_factory=lambda current: PgReportingLedgerStore(pool=pool, clock=current),
            finality_policy=SOURCE_FINAL_POLICY,
            schedule=ReportingScheduleSpec("P1D", "PT5M", "source_timezone", "Asia/Tokyo"),
            activated_at=start,
            deactivated_at=end,
            clock_at=now,
        )
        staging = PgReportingStagingStore(pool=pool)
        seals = PgReportingSealStore(pool=pool)
        await staging.create_schema()
        producer._source._staging = staging
        producer._source._seals = seals
        producer._object_reader = staging
        if phase == "continue":
            fetch.impressions = 11
        turn = await producer.run_worker()
        caller = ReportingStatusCaller("account-redacted", "buyer-settling")
        (configuration,) = await store.list_configurations(caller=caller)
        (obligation,) = await store.list_generation_obligations(configuration.generation_key)
        revisions = await store.list_revisions(
            account_id=configuration.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
        (request,) = fetch.requests
        seal = await producer._source._seals.get(
            account_id=configuration.account_id,
            source_execution_key=request.identity.source_execution_key,
        )
        assert seal is not None
        retained_seal = (
            await seals.get(
                account_id=configuration.account_id,
                source_execution_key=settings["retained_execution_key"],
            )
            if phase == "continue"
            else seal
        )
        assert retained_seal is not None
        status = await ReportingStatusHandler(store).handle({"view": "periods"}, caller=caller)
        return {
            "package_path": str(Path(adcp.__file__).resolve()),
            "phase": phase,
            "committed": len(turn.revisions_committed),
            "period_key": obligation.period.period_key,
            "request_key": request.period.period_key,
            "request_identity_key": request.identity.period_key,
            "manifest_bytes": base64.b64encode(seal.manifest_bytes).decode(),
            "retained_manifest_bytes": base64.b64encode(retained_seal.manifest_bytes).decode(),
            "manifest_sha256": seal.reference.manifest_sha256,
            "retained_manifest_sha256": retained_seal.reference.manifest_sha256,
            "source_execution_key": request.identity.source_execution_key,
            "revision_ids": [item.reporting_revision_id for item in revisions],
            "revision_fingerprints": [item.revision_content_sha256 for item in revisions],
            "period_ids": [item["reporting_obligation_id"] for item in status["periods"]],
            "status_revision_ids": [item["reporting_revision_id"] for item in status["revisions"]],
            "clock": clock[0].isoformat(),
        }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run(json.load(sys.stdin)))))
