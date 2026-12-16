"""Time buyer periods reads on one committed synthetic PostgreSQL account.

Set ADCP_PG_TEST_URL to a local test database and run
python -m scripts.benchmark_reporting_status_read from the checkout.
The fixture uses an isolated schema. Setup and settlement are outside the timer.
Use a dedicated database because account advisory locks span schemas.
With --readers 2 both requests share one Python event loop. Fetch includes
driver decoding and I/O waits. Decode maps JSON rows to ledger records.
Projection covers the aggregate and walk covers the remaining render work.
No page is saved. Use --delta 1 to measure a single changed consumer status.
"""

from __future__ import annotations

import argparse
import asyncio
import os
from contextvars import ContextVar
from dataclasses import replace
from datetime import timedelta
from statistics import median
from time import perf_counter, thread_time
from typing import Any
from unittest.mock import patch
from urllib.parse import urlsplit

from adcp_reporting_storage.ledger import status_snapshot as storage
from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore
from adcp_reporting_storage.ledger.status_snapshot import settle_snapshot_on
from adcp_reporting_storage.outbox.pg import PgReportingOutbox

from adcp.reporting.ledger import derive_period, status
from adcp.reporting.ledger.status import (
    ReportingStatusCaller,
    ReportingStatusHandler,
    _encode_checkpoint,
)
from adcp.reporting.ledger.status_projection import ReportingStatusSnapshot, projection_scopes
from tests.conformance.reporting._generation_support import (
    START,
    configuration,
    isolated_reporting_pool,
    obligation_for,
    revision_for,
)

AS_OF = START + timedelta(hours=10)
CALLER = ReportingStatusCaller("acct_a", "buyer")


async def seed(store: PgReportingLedgerStore) -> None:
    """242 configurations and 1,638 hourly obligations approximate 1,880 scopes."""
    async with store.transaction():
        number = 0
        for index in range(242):
            hours = 7 if index < 186 else 6
            config = replace(
                configuration(),
                delivery_config_id=f"delivery_{index}",
                deactivated_at=START + timedelta(hours=hours),
            )
            await store.put_configuration(config)
            template = obligation_for(config)
            for ordinal in range(hours):
                period = derive_period(
                    config.schedule, account_timezone=config.account_timezone, ordinal=ordinal
                )
                number += 1
                obligation = await store.commit_obligation(
                    replace(
                        template,
                        reporting_obligation_id=f"rpo_{number}",
                        period=period,
                        created_at=period.end,
                        scope_resolved_at=period.end,
                        automated_recovery_deadline_at=period.expected_at
                        + config.automated_recovery_window,
                    )
                )
                if number <= 330:
                    revision, rows = revision_for(obligation, suffix=str(number))
                    await store.commit_revision(
                        replace(revision, observed_at=period.end, created_at=period.end), rows
                    )

        # Bulk-load statement chains and settle once, at the source commit boundary.
        async with store._connection() as connection:
            await connection.execute(
                """
                INSERT INTO reporting_consumer_statuses (
                    reporting_status_id, account_id, consumer_id, delivery_config_id,
                    delivery_config_version, report_definition_id, period_start, period_end,
                    period_source_timezone, consumer_status, status_as_of, recorded_at,
                    reporting_obligation_id, superseded, supersedes_reporting_status_id,
                    content_sha256
                )
                SELECT 'status_' || n || '_' || generation, account_id, consumer_id,
                    delivery_config_id, delivery_config_version, report_definition_id,
                    period_start, period_end, 'UTC',
                    CASE WHEN n <= 302 THEN 'revision_missing' ELSE 'unavailable' END,
                    period_end + generation * interval '1 hour', %s,
                    reporting_obligation_id, n <= 297 AND generation = 1,
                    CASE WHEN generation = 2 THEN 'status_' || n || '_1' END,
                    repeat('a', 64)
                FROM (SELECT *, split_part(reporting_obligation_id, '_', 2)::int AS n
                      FROM reporting_obligations) AS o
                CROSS JOIN generate_series(1, CASE WHEN n <= 297 THEN 2 ELSE 1 END) generation
                """,
                (AS_OF,),
            )
            await connection.execute(
                """
                INSERT INTO reporting_ledger_changes (
                    account_id, consumer_id, record_kind, record_id, committed_at
                )
                SELECT account_id, consumer_id, 'consumer_status', reporting_status_id, %s
                FROM reporting_consumer_statuses ORDER BY reporting_status_id
                """,
                (AS_OF,),
            )
            snapshot = await settle_snapshot_on(store, connection, account_id=CALLER.account_id)
            assert len(projection_scopes(snapshot)) == 1880


TIMES: ContextVar[dict[str, float]] = ContextVar("times")


async def sample(store: PgReportingLedgerStore, request: dict[str, Any]) -> dict[str, float]:
    handler = ReportingStatusHandler(store, consumer_status_enabled=True)
    times: dict[str, float] = {}
    TIMES.set(times)
    start = perf_counter()
    snapshot = await store.read_status_snapshot(caller=CALLER)
    loaded = perf_counter()
    if hasattr(handler, "_render_snapshot_result"):
        response, _ = handler._render_snapshot_result(
            request, snapshot=snapshot, caller=CALLER, materialize_walk=True
        )
    else:
        response = handler.render_snapshot(request, snapshot=snapshot, caller=CALLER)
    finish = perf_counter()
    times["walk_cpu"] = thread_time() - times.pop("projected_cpu")
    times["walk"] = finish - times.pop("projected_at")
    times["load"] = loaded - start
    times["render"] = finish - loaded
    times["total"] = finish - start
    times["selected"] = response["pagination"]["total_count"]
    return times


async def measure(
    store: PgReportingLedgerStore, runs: int, readers: int, deltas: tuple[int | None, ...]
) -> None:
    captured = await store.read_status_snapshot(caller=CALLER)
    checkpoint = captured.max_sequence
    assert len(projection_scopes(captured)) == 1880
    rows: dict[str, int] = {}
    read = storage.read_snapshot_on
    decode = storage.snapshot_from_storage
    lifecycle = storage.lifecycle_intents
    project = status.project_status_scope

    async def fetch(*args: Any, **kwargs: Any) -> ReportingStatusSnapshot:
        times = TIMES.get()
        assert "fetch" not in times, "expected one snapshot per request"
        before = perf_counter()
        result = await read(*args, **kwargs)
        times["fetch"] = perf_counter() - before - times["decode"]
        return result

    def capture(raw: dict[str, Any]) -> ReportingStatusSnapshot:
        counts = {name: len(value) for name, value in raw.items() if isinstance(value, list)}
        if not rows:
            rows.update(counts)
            print("evidence rows", rows, flush=True)
        assert counts == rows
        before = perf_counter()
        result = decode(raw)
        TIMES.get()["decode"] = perf_counter() - before
        return result

    def plan(snapshot: ReportingStatusSnapshot) -> Any:
        before = perf_counter()
        result = lifecycle(snapshot)
        assert not result, "expected a settled source boundary"
        TIMES.get()["lifecycle"] = perf_counter() - before
        return result

    def project_account(*args: Any, **kwargs: Any) -> Any:
        times = TIMES.get()
        before = perf_counter()
        cpu = thread_time()
        result = project(*args, **kwargs)
        if "projection" not in times:
            times["projection_cpu"] = thread_time() - cpu
            times["projection"] = perf_counter() - before
            times["projected_at"] = perf_counter()
            times["projected_cpu"] = thread_time()
        return result

    with (
        patch.object(storage, "read_snapshot_on", fetch),
        patch.object(storage, "snapshot_from_storage", capture),
        patch.object(storage, "lifecycle_intents", plan),
        patch.object(status, "project_status_scope", project_account),
    ):
        for delta in deltas:
            request: dict[str, Any] = {"view": "periods"}
            if delta is not None:
                request["changes_after"] = _encode_checkpoint(checkpoint - delta, caller=CALLER)
            samples = []
            for _ in range(runs):
                samples.extend(
                    await asyncio.gather(*(sample(store, request) for _ in range(readers)))
                )
            print(
                f"delta={delta} readers={readers} samples={len(samples)} medians (seconds)",
                {key: round(median(s[key] for s in samples), 5) for key in samples[0]},
                flush=True,
            )


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--readers", type=int, default=1)
    parser.add_argument("--delta", type=int, help="only read the last N changes (0 for empty)")
    args = parser.parse_args()
    if urlsplit(os.environ.get("ADCP_PG_TEST_URL", "")).hostname not in {
        "127.0.0.1",
        "localhost",
        "::1",
    }:
        parser.error("set ADCP_PG_TEST_URL to a local PostgreSQL test database")
    if args.runs < 1 or not 1 <= args.readers <= 8:
        parser.error("use positive runs and 1 to 8 readers")
    async with isolated_reporting_pool() as pool:
        store = PgReportingLedgerStore(pool=pool, clock=lambda: AS_OF)
        await store.create_schema()
        await PgReportingOutbox(pool=pool).create_schema()
        await seed(store)
        await measure(
            store,
            args.runs,
            args.readers,
            (args.delta,) if args.delta is not None else (1, 0, None),
        )


if __name__ == "__main__":
    asyncio.run(main())
