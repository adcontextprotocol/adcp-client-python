from __future__ import annotations

import asyncio
import json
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


async def seed_history(pool: AsyncConnectionPool) -> tuple[int, int, int]:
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
            " FROM reporting_obligations o CROSS JOIN generate_series(2,998) g"
            " WHERE o.reporting_obligation_id=%s",
            (obligation.reporting_obligation_id,),
        )
        await connection.execute(
            "INSERT INTO reporting_consumer_statuses"
            " SELECT (jsonb_populate_record(NULL::reporting_consumer_statuses,"
            " to_jsonb(s) || jsonb_build_object("
            " 'reporting_status_id', 'bulk-extra-' || g::text,"
            " 'period_start', s.period_start + g * interval '1 hour',"
            " 'period_end', s.period_end + g * interval '1 hour',"
            " 'reporting_obligation_id', NULL, 'superseded', TRUE))).*"
            " FROM reporting_consumer_statuses s CROSS JOIN generate_series(412,1499) g"
            " WHERE s.reporting_status_id=%s",
            (first_status.reporting_status_id,),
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


async def _measure_consumer_status_batch() -> dict[str, Any]:
    async with isolated_reporting_pool(autocommit=True) as owner:
        history = await seed_history(owner)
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
            request = {"statuses": [_statement_for_period(index) for index in range(1600, 1616)]}
            ingest = ConsumerStatusIngest(ledger, enabled=True)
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
            try:
                for attempts in range(1, 9):
                    token = _MEASURE_SYNC.set(True)
                    try:
                        result = await ingest.handle(
                            request, account_id=ACCOUNT, consumer_id="buyer_pg"
                        )
                    finally:
                        _MEASURE_SYNC.reset(token)
                    if all(
                        item["result"] in ("recorded", "unchanged") for item in result["results"]
                    ):
                        acknowledged = True
                        break
            finally:
                elapsed = time.perf_counter() - started
                finished.set()
                await reader
            holds = sorted(measured.holds)
            measurements = {
                "acknowledged": acknowledged,
                "attempts": attempts,
                "history": dict(
                    zip(("configurations", "consumer_statuses", "obligations"), history)
                ),
                "items": 16,
                "lock_occupancy_seconds": round(sum(holds), 3),
                "p95_lock_hold_seconds": round(holds[math.ceil(0.95 * len(holds)) - 1], 3),
                "checkout_failures": pool.get_stats().get("requests_errors", 0),
                "baseline_failures": baseline_failures,
                "baseline_reads": baseline_reads,
                "time_to_acknowledge_seconds": round(elapsed, 3),
            }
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
        str(Path(__file__).resolve()),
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
