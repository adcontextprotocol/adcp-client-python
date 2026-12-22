from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import statistics
import sys
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("psycopg_pool")

from adcp_reporting_storage import PgReportingLedgerStore, PgStatusNotificationStore  # noqa: E402
from psycopg_pool import AsyncConnectionPool  # noqa: E402

from adcp.reporting.ledger import ConsumerStatusIngest

from ._generation_support import isolated_reporting_pool
from .test_pg_reporting_ledger import ACCOUNT, _configuration, _obligation, _statement_for_period
from .test_reporting_notification_outbox import statement

_MEASURE_SYNC: ContextVar[bool] = ContextVar("measure_sync", default=False)


class MeasuredConnection:
    def __init__(self, connection: Any, holds: list[float]) -> None:
        self.connection = connection
        self.holds = holds
        self.depth = 0
        self.lock_at: float | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(self.connection, name)

    @asynccontextmanager
    async def transaction(self):
        self.depth += 1
        try:
            async with self.connection.transaction():
                yield self
        finally:
            self.depth -= 1
            if self.depth == 0 and self.lock_at is not None:
                self.holds.append(time.perf_counter() - self.lock_at)
                self.lock_at = None

    async def execute(self, query: Any, params: Any = None, **kwargs: Any) -> Any:
        result = await self.connection.execute(query, params, **kwargs)
        if (
            _MEASURE_SYNC.get()
            and isinstance(query, str)
            and "pg_advisory_xact_lock" in query
            and self.lock_at is None
        ):
            self.lock_at = time.perf_counter()
        return result


class MeasuredPool:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self.pool = pool
        self.holds: list[float] = []

    def __getattr__(self, name: str) -> Any:
        return getattr(self.pool, name)

    @asynccontextmanager
    async def connection(self, *args: Any, **kwargs: Any):
        async with self.pool.connection(*args, **kwargs) as connection:
            yield MeasuredConnection(connection, self.holds)


async def seed_history(
    pool: AsyncConnectionPool, *, status_count: int = 1500, obligation_count: int = 998
) -> tuple[int, int, int]:
    ledger = PgReportingLedgerStore(pool=pool, notifications=True)
    status = PgStatusNotificationStore(ledger)
    await status.create_schema()
    config = _configuration()
    await ledger.put_configuration(config)
    obligation = await ledger.commit_obligation(_obligation(config))
    first_status = replace(
        statement(obligation, consumer=config.consumer_id),
        period_start=obligation.period.start,
        period_end=obligation.period.end,
    )
    await ledger.record_consumer_status(first_status)
    async with pool.connection() as connection:
        await connection.execute(
            "INSERT INTO reporting_configurations"
            " SELECT (jsonb_populate_record(NULL::reporting_configurations,"
            " to_jsonb(c) || jsonb_build_object("
            " 'delivery_config_id', 'daily-' || g::text,"
            " 'content_sha256', repeat('0', 64)))).*"
            " FROM reporting_configurations c CROSS JOIN generate_series(1,346) g"
            " WHERE c.account_id=%s AND c.delivery_config_id=%s",
            (config.account_id, config.delivery_config_id),
        )
        await connection.execute(
            "INSERT INTO reporting_consumer_statuses"
            " SELECT (jsonb_populate_record(NULL::reporting_consumer_statuses,"
            " to_jsonb(s) || jsonb_build_object("
            " 'reporting_status_id', 'bulk-' || g::text,"
            " 'period_start', s.period_start + g * interval '1 hour',"
            " 'period_end', s.period_end + g * interval '1 hour',"
            " 'reporting_obligation_id', NULL))).*"
            " FROM reporting_consumer_statuses s CROSS JOIN generate_series(1,411) g"
            " WHERE s.reporting_status_id=%s",
            (first_status.reporting_status_id,),
        )
        await connection.execute(
            "INSERT INTO reporting_obligations"
            " SELECT (jsonb_populate_record(NULL::reporting_obligations,"
            " to_jsonb(o) || jsonb_build_object("
            " 'reporting_obligation_id', 'bulk-obligation-' || g::text,"
            " 'period_key', 'bulk-period-' || g::text,"
            " 'period_start', o.period_start + g * interval '1 hour',"
            " 'period_end', o.period_end + g * interval '1 hour',"
            " 'expected_at', o.expected_at + g * interval '1 hour',"
            " 'scope_resolved_at', o.scope_resolved_at + g * interval '1 hour',"
            " 'automated_recovery_deadline_at',"
            " o.automated_recovery_deadline_at + g * interval '1 hour',"
            " 'created_at', o.created_at + g * interval '1 hour'))).*"
            " FROM reporting_obligations o CROSS JOIN generate_series(2,%s) g"
            " WHERE o.reporting_obligation_id=%s",
            (obligation_count, obligation.reporting_obligation_id),
        )
        await connection.execute(
            "INSERT INTO reporting_consumer_statuses"
            " SELECT (jsonb_populate_record(NULL::reporting_consumer_statuses,"
            " to_jsonb(s) || jsonb_build_object("
            " 'reporting_status_id', 'bulk-extra-' || g::text,"
            " 'period_start', s.period_start + g * interval '1 hour',"
            " 'period_end', s.period_end + g * interval '1 hour',"
            " 'reporting_obligation_id', NULL, 'superseded', TRUE))).*"
            " FROM reporting_consumer_statuses s CROSS JOIN generate_series(412,%s) g"
            " WHERE s.reporting_status_id=%s",
            (status_count - 1, first_status.reporting_status_id),
        )
        history = await (
            await connection.execute(
                "SELECT (SELECT count(*) FROM reporting_configurations),"
                " (SELECT count(*) FROM reporting_consumer_statuses),"
                " (SELECT count(*) FROM reporting_obligations)"
            )
        ).fetchone()
    await status.baseline(account_id=config.account_id)
    assert history is not None
    return history


async def _measure_consumer_status_batch(
    *,
    item_count: int = 16,
    max_turns: int = 8,
    verify_replay: bool = False,
    status_count: int = 1500,
    obligation_count: int = 998,
    chunk_size: int | None = None,
    caplog: pytest.LogCaptureFixture | None = None,
) -> dict[str, Any]:
    if caplog is not None:
        caplog.set_level(logging.INFO, logger="adcp.reporting.ledger.consumer_status")
    async with isolated_reporting_pool(autocommit=True) as owner:
        history = await seed_history(
            owner, status_count=status_count, obligation_count=obligation_count
        )
        async with AsyncConnectionPool(
            owner.conninfo,
            kwargs=owner.kwargs,
            min_size=2,
            max_size=4,
            timeout=2,
            open=False,
        ) as pool:
            measured = MeasuredPool(pool)
            ledger = PgReportingLedgerStore(pool=measured, notifications=True)
            status = PgStatusNotificationStore(ledger)
            request = {
                "statuses": [
                    _statement_for_period(index) for index in range(1600, 1600 + item_count)
                ]
            }
            ingest = (
                ConsumerStatusIngest(ledger, enabled=True)
                if chunk_size is None
                else ConsumerStatusIngest(ledger, enabled=True, chunk_size=chunk_size)
            )
            finished = asyncio.Event()
            baseline_failures = 0
            baseline_reads = 0

            async def read_baselines() -> None:
                nonlocal baseline_failures, baseline_reads
                while not finished.is_set():
                    try:
                        await status.baseline(account_id=ACCOUNT)
                    except Exception:
                        baseline_failures += 1
                    baseline_reads += 1
                    await asyncio.sleep(0.02)

            reader = asyncio.create_task(read_baselines())
            started = time.perf_counter()
            attempts = 0
            acknowledged = False
            turns: list[dict[str, Any]] = []
            previous_progress: set[str] = set()
            try:
                for attempts in range(1, max_turns + 1):
                    token = _MEASURE_SYNC.set(True)
                    turn_started = time.perf_counter()
                    try:
                        result = await ingest.handle(
                            request, account_id=ACCOUNT, consumer_id="buyer_pg"
                        )
                    finally:
                        _MEASURE_SYNC.reset(token)
                    progress = {
                        item["consumer_status"]["reporting_status_id"]
                        for item in result["results"]
                        if item["result"] in ("recorded", "unchanged")
                    }
                    assert previous_progress <= progress
                    previous_progress = progress
                    turns.append(
                        {
                            "elapsed_seconds": round(time.perf_counter() - turn_started, 3),
                            "recorded": sum(
                                item["result"] == "recorded" for item in result["results"]
                            ),
                            "unchanged": sum(
                                item["result"] == "unchanged" for item in result["results"]
                            ),
                            "failed": sum(item["result"] == "failed" for item in result["results"]),
                            "progress": len(progress),
                        }
                    )
                    if all(
                        item["result"] in ("recorded", "unchanged") for item in result["results"]
                    ):
                        acknowledged = True
                        break
            finally:
                elapsed = time.perf_counter() - started
                finished.set()
                await reader
            replay: dict[str, Any] | None = None
            if verify_replay and acknowledged:
                replay_started = time.perf_counter()
                repeated = await ingest.handle(request, account_id=ACCOUNT, consumer_id="buyer_pg")
                replay_progress = {
                    item["consumer_status"]["reporting_status_id"]
                    for item in repeated["results"]
                    if item["result"] in ("recorded", "unchanged")
                }
                assert previous_progress <= replay_progress
                replay = {
                    "elapsed_seconds": round(time.perf_counter() - replay_started, 3),
                    "unchanged": sum(item["result"] == "unchanged" for item in repeated["results"]),
                    "failed": sum(item["result"] == "failed" for item in repeated["results"]),
                    "progress": len(replay_progress),
                }
            holds = sorted(measured.holds)
            measurements = {
                "acknowledged": acknowledged,
                "attempts": attempts,
                "history": dict(
                    zip(("configurations", "consumer_statuses", "obligations"), history)
                ),
                "items": item_count,
                "turns": turns,
                "lock_occupancy_seconds": round(sum(holds), 3),
                "p95_lock_hold_seconds": round(holds[math.ceil(0.95 * len(holds)) - 1], 3),
                "checkout_failures": pool.get_stats().get("requests_errors", 0),
                "baseline_failures": baseline_failures,
                "baseline_reads": baseline_reads,
                "time_to_acknowledge_seconds": round(elapsed, 3),
            }
            if replay is not None:
                measurements["replay"] = replay
            if caplog is not None:
                measurements["phase_timings"] = [
                    {
                        key: value
                        for key, value in record.__dict__.items()
                        if key.startswith("status_sync_")
                    }
                    for record in caplog.records
                    if record.msg == "reporting_consumer_status_timing"
                ]
            print(json.dumps(measurements), flush=True)
            assert measurements["acknowledged"]
            assert measurements["checkout_failures"] == 0
            assert measurements["baseline_failures"] == 0
            return measurements


async def _run_benchmark_sample(source_root: Path) -> dict[str, Any]:
    environment = os.environ.copy()
    environment["ADCP_REPORTING_BENCHMARK_SAMPLE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(
        (str(source_root / "src"), str(source_root / "packages/adcp-reporting-storage/src"))
    )
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "pytest",
        f"{Path(__file__).resolve()}::test_staging_sized_consumer_status_batch_benchmark",
        "-q",
        "-s",
        "--tb=short",
        cwd=str(Path(__file__).resolve().parents[3]),
        env=environment,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output, _ = await process.communicate()
    transcript = output.decode()
    assert process.returncode == 0, transcript
    samples: list[dict[str, Any]] = [
        json.loads(line) for line in transcript.splitlines() if line.startswith('{"acknowledged":')
    ]
    assert len(samples) == 1, transcript
    return samples[0]


def _median(samples: list[dict[str, Any]], metric: str) -> float:
    return float(statistics.median(sample[metric] for sample in samples))


async def test_staging_sized_consumer_status_batch_benchmark() -> None:
    if os.environ.get("ADCP_REPORTING_SYNC_BENCHMARK") != "1":
        pytest.skip("opt-in PostgreSQL benchmark")
    if os.environ.get("ADCP_REPORTING_BENCHMARK_SAMPLE") == "1":
        await _measure_consumer_status_batch()
        return
    baseline_source = os.environ.get("ADCP_REPORTING_BENCHMARK_BASE_SOURCE")
    if baseline_source is None:
        pytest.skip("ADCP_REPORTING_BENCHMARK_BASE_SOURCE is required")
    baseline_root = Path(baseline_source).resolve(strict=True)
    projection_root = Path(__file__).resolve().parents[3]
    pairs = []
    for _ in range(3):
        pair = {
            "baseline": await _run_benchmark_sample(baseline_root),
            "projection": await _run_benchmark_sample(projection_root),
        }
        pairs.append(pair)
        print(json.dumps({"pair": len(pairs), "measurements": pair}), flush=True)
    baseline = [pair["baseline"] for pair in pairs]
    projection = [pair["projection"] for pair in pairs]
    medians = {
        metric: {
            "baseline": _median(baseline, metric),
            "projection": _median(projection, metric),
        }
        for metric in (
            "p95_lock_hold_seconds",
            "lock_occupancy_seconds",
            "time_to_acknowledge_seconds",
        )
    }
    print(json.dumps({"pairs": pairs, "medians": medians}), flush=True)
    for sample in baseline + projection:
        assert sample["acknowledged"]
        assert sample["items"] == 16
        assert sample["checkout_failures"] == 0
        assert sample["baseline_failures"] == 0
    for values in medians.values():
        assert values["projection"] < values["baseline"]


async def test_staging_sized_65_statuses_drain_within_turn_budget(
    caplog: pytest.LogCaptureFixture,
) -> None:
    measurements = await _measure_consumer_status_batch(
        item_count=65,
        max_turns=1,
        verify_replay=True,
        status_count=10_000,
        obligation_count=10_000,
        caplog=caplog,
    )
    assert measurements["history"] == {
        "configurations": 347,
        "consumer_statuses": 10_000,
        "obligations": 10_000,
    }
    assert measurements["time_to_acknowledge_seconds"] < 10
    assert measurements["turns"][0]["elapsed_seconds"] < 30
    assert (
        sum(measurements["turns"][0][outcome] for outcome in ("recorded", "unchanged", "failed"))
        == 65
    )
    assert measurements["turns"][0]["progress"] == 65
    assert measurements["replay"]["unchanged"] == 65
    assert measurements["replay"]["failed"] == 0
    assert measurements["replay"]["progress"] == 65
    assert measurements["replay"]["elapsed_seconds"] < 30
    assert measurements["p95_lock_hold_seconds"] < 1.2
    assert measurements["checkout_failures"] == 0
    assert len(measurements["phase_timings"]) == 2
    for phase in measurements["phase_timings"]:
        assert phase["status_sync_items"] == 65
        assert len(phase["status_sync_item_validation_ms"]) == 65
        assert len(phase["status_sync_item_replay_ms"]) == 65
        assert set(phase["status_sync_snapshot_sql_ms"]) >= {
            "configurations",
            "obligations",
            "statuses",
            "changes",
        }
