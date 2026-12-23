from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, cast
from zoneinfo import ZoneInfo

import pytest
from adcp_reporting_storage import PgReportingLedgerStore

from adcp.reporting.conformance import validate_reporting_revision_sequence
from adcp.reporting.inline_source import InlineReportingSource
from adcp.reporting.ledger import (
    ReportingScheduleSpec,
    ReportingStatusCaller,
    ReportingStatusHandler,
)
from adcp.reporting.ledger.models import period_key_for_start
from adcp.reporting.source import (
    ReportingSourceCapabilitiesV1,
    SourceBatchManifestV1,
    reporting_source_capabilities_sha256_v1,
)
from tests.conformance.reporting._generation_support import isolated_reporting_pool
from tests.conformance.reporting.test_reporting_storage_published_upgrade_pg import _environment
from tests.test_reporting_settling import SOURCE_FINAL_POLICY, _capabilities, _harness


@asynccontextmanager
async def _storage(backend: str):
    if backend == "postgres":
        async with isolated_reporting_pool() as pool:
            yield pool
    else:
        yield None


def _tokyo_capabilities() -> ReportingSourceCapabilitiesV1:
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


@pytest.mark.parametrize("backend", ["memory", "postgres"])
async def test_in_flight_period_keeps_its_persisted_source_identity(
    backend: str, tmp_path: Path
) -> None:
    start = datetime(2025, 12, 31, tzinfo=ZoneInfo("Asia/Tokyo")).astimezone(timezone.utc)
    end = datetime(2026, 1, 1, tzinfo=ZoneInfo("Asia/Tokyo")).astimezone(timezone.utc)
    next_end = datetime(2026, 1, 2, tzinfo=ZoneInfo("Asia/Tokyo")).astimezone(timezone.utc)
    old_key = f"{start.strftime('%Y-%m-%dT%H:%M:%SZ')}_P1D"
    new_key = period_key_for_start(start, "Asia/Tokyo", "P1D")
    assert old_key != new_key
    schedule = ReportingScheduleSpec("P1D", "PT5M", "source_timezone", "Asia/Tokyo")
    setup = {
        "finality_policy": SOURCE_FINAL_POLICY,
        "schedule": schedule,
        "activated_at": start,
        "deactivated_at": next_end,
        "clock_at": end + timedelta(minutes=10),
        "max_periods_per_turn": 2,
    }
    template_producer, template_store, _, template_clock = await _harness(
        _tokyo_capabilities(), **setup
    )
    caller = ReportingStatusCaller("account-redacted", "buyer-settling")
    (template_configuration,) = await template_store.list_configurations(caller=caller)
    (candidate,) = await template_producer.close_elapsed_periods(
        template_configuration, now=template_clock[0]
    )
    assert candidate.period.period_key == new_key
    retained = replace(candidate, period=replace(candidate.period, period_key=old_key))

    async with _storage(backend) as pool:
        producer, store, fetch, clock = await _harness(
            _tokyo_capabilities(),
            store_factory=(
                (lambda now: PgReportingLedgerStore(pool=pool, clock=now))
                if pool is not None
                else None
            ),
            **setup,
        )
        (configuration,) = await store.list_configurations(caller=caller)
        obligation = await store.commit_obligation(retained)
        assert obligation.period.period_key == old_key
        assert (await store.commit_obligation(candidate)).period.period_key == old_key
        assert await producer.close_elapsed_periods(configuration, now=clock[0]) == []
        source = producer._source
        assert isinstance(source, InlineReportingSource)

        first_turn = await producer.run_worker()
        assert len(first_turn.revisions_committed) == 1
        first_request = fetch.requests[0]
        first_seal = await source._seals.get(
            account_id=configuration.account_id,
            source_execution_key=first_request.identity.source_execution_key,
        )
        assert first_seal is not None
        first_bytes = first_seal.manifest_bytes
        first_manifest = SourceBatchManifestV1.model_validate_json(first_bytes)
        (first_revision,) = await store.list_revisions(
            account_id=configuration.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )

        fetch.impressions = 11
        clock[0] += timedelta(hours=1)
        second_turn = await producer.run_worker()
        assert len(second_turn.revisions_committed) == 1
        second_request = fetch.requests[-1]
        second_seal = await source._seals.get(
            account_id=configuration.account_id,
            source_execution_key=second_request.identity.source_execution_key,
        )
        assert second_seal is not None
        second_manifest = SourceBatchManifestV1.model_validate_json(second_seal.manifest_bytes)
        revisions = await store.list_revisions(
            account_id=configuration.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
        assert len(revisions) == 2
        assert revisions[1].supersedes_reporting_revision_id == first_revision.reporting_revision_id
        assert revisions[0] == first_revision
        assert first_manifest.period.period_key == second_manifest.period.period_key == old_key
        assert first_request.period.period_key == second_request.period.period_key == old_key
        assert first_request.identity.period_key == second_request.identity.period_key == old_key
        validate_reporting_revision_sequence([first_manifest, second_manifest])
        replay = await source.execute(first_request, cancel=asyncio.Event())
        assert replay.manifest_bytes == first_bytes
        assert first_seal.manifest_bytes == first_bytes
        assert SourceBatchManifestV1.model_validate_json(first_bytes).content_fingerprint == (
            first_manifest.content_fingerprint
        )
        assert len(await store.list_generation_obligations(configuration.generation_key)) == 1

        status = await ReportingStatusHandler(store).handle({"view": "periods"}, caller=caller)
        assert [item["reporting_revision_id"] for item in status["revisions"]] == [
            item.reporting_revision_id for item in revisions
        ]
        assert [item["reporting_obligation_id"] for item in status["periods"]] == [
            obligation.reporting_obligation_id
        ]

        manifest_bytes = json.dumps(
            [first_manifest.model_dump(mode="json"), second_manifest.model_dump(mode="json")]
        )
        manifest_path = tmp_path / "period-key-manifests.json"
        manifest_path.write_text(manifest_bytes)
        output = os.environ.get("ADCP_PERIOD_KEY_MANIFEST_OUTPUT")
        if output:
            Path(output).write_text(manifest_bytes)
        sdk_dir = os.environ.get("ADCP_JS_SDK_DIR")
        if sdk_dir:
            node = shutil.which("node")
            assert node is not None
            js_check = await asyncio.to_thread(
                subprocess.run,
                [
                    node,
                    str(Path(__file__).with_name("period_key_js_consumer.cjs")),
                    str(manifest_path),
                    new_key,
                ],
                env=os.environ.copy(),
                capture_output=True,
                text=True,
                timeout=60,
            )
            assert js_check.returncode == 0, js_check.stderr

        clock[0] = next_end + timedelta(minutes=10)
        (next_obligation,) = await producer.close_elapsed_periods(configuration, now=clock[0])
        assert next_obligation.period.period_key == period_key_for_start(end, "Asia/Tokyo", "P1D")
        assert len(await store.list_generation_obligations(configuration.generation_key)) == 2


async def test_published_period_continues_with_candidate(tmp_path: Path) -> None:
    published = _environment(
        tmp_path,
        "published",
        "adcp[pg]==10.6.0",
        "adcp-reporting-storage[pg]==0.2.0b35",
        "pytest",
    )
    environment = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    root = Path(__file__).resolve().parents[3]

    def execute(python: Path, settings: dict[str, Any]) -> dict[str, Any]:
        completed = subprocess.run(
            [str(python), "-m", "tests.conformance.reporting._period_key_installed"],
            input=json.dumps(settings),
            cwd=root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert completed.returncode == 0, completed.stderr[-4000:]
        return cast(dict[str, Any], json.loads(completed.stdout))

    async with isolated_reporting_pool() as pool:
        settings = {"conninfo": pool.conninfo, "kwargs": pool.kwargs}
        before = await asyncio.to_thread(execute, published, {**settings, "phase": "seed"})
        after = await asyncio.to_thread(
            execute,
            Path(sys.executable),
            {
                **settings,
                "phase": "continue",
                "retained_execution_key": before["source_execution_key"],
            },
        )
        old_key = "2025-12-30T15:00:00Z_P1D"
        assert str(published.parent.parent) in before["package_path"]
        assert before["package_path"] != after["package_path"]
        assert before["committed"] == after["committed"] == 1
        assert before["period_key"] == after["period_key"] == old_key
        assert before["request_key"] == after["request_key"] == old_key
        assert before["request_identity_key"] == after["request_identity_key"] == old_key
        assert len(before["revision_ids"]) == 1
        assert len(after["revision_ids"]) == 2
        assert after["revision_ids"][0] == before["revision_ids"][0]
        assert after["revision_fingerprints"][0] == before["revision_fingerprints"][0]
        assert after["retained_manifest_bytes"] == before["manifest_bytes"]
        assert after["retained_manifest_sha256"] == before["manifest_sha256"]
        assert after["period_ids"] == before["period_ids"]
        assert after["status_revision_ids"] == after["revision_ids"]
        manifests = [
            SourceBatchManifestV1.model_validate_json(base64.b64decode(item["manifest_bytes"]))
            for item in (before, after)
        ]
        assert all(manifest.period.period_key == old_key for manifest in manifests)
        assert all(manifest.identity.period_key == old_key for manifest in manifests)
        assert all(
            manifest.identity.reporting_obligation_id == before["period_ids"][0]
            for manifest in manifests
        )
        validate_reporting_revision_sequence(manifests)
