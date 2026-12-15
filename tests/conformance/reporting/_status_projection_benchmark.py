"""Time one complete fanout over captured evidence, excluding database I/O.

Run with python -m tests.conformance.reporting._status_projection_benchmark
on each checkout. Each sample starts with a fresh snapshot index. The workload
approximates 50 generations per account, with five-minute snapshot restatements.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from statistics import median
from time import perf_counter, process_time
from unittest.mock import patch

import psycopg

from adcp.reporting.ledger import ReportingScheduleSpec, derive_period
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionInput,
    project_status_scope,
    projection_scopes,
)

from ._generation_support import START, configuration, obligation_for, revision_for


def account_snapshot() -> ReportingStatusSnapshot:
    schedule = ReportingScheduleSpec("PT5M", "PT5M", period_anchor=START)
    end = START + timedelta(minutes=200)
    configs = tuple(
        replace(
            configuration(),
            schedule=schedule,
            delivery_config_id=f"config_{i}",
            deactivated_at=end if i < 42 else None,
        )
        for i in range(50)
    )
    obligations = []
    revisions = []
    for config in configs:
        template = obligation_for(config)
        for ordinal in range(40):
            period = derive_period(
                schedule, account_timezone=config.account_timezone, ordinal=ordinal
            )
            key = f"{config.delivery_config_id}_{ordinal}"
            obligation = replace(
                template,
                reporting_obligation_id=f"rpo_{key}",
                period=period,
                scope_resolved_at=period.end,
                created_at=period.end,
                automated_recovery_deadline_at=period.expected_at
                + config.automated_recovery_window,
            )
            obligations.append(obligation)
            previous = None
            for number in range(10):
                revision, _ = revision_for(obligation, suffix=f"{key}_{number}")
                at = period.end + timedelta(seconds=number)
                revisions.append(
                    replace(
                        revision,
                        observed_at=at,
                        created_at=at,
                        supersedes_reporting_revision_id=previous,
                    )
                )
                previous = revision.reporting_revision_id
    return ReportingStatusSnapshot(
        configs[0].account_id,
        end + timedelta(minutes=1),
        configs,
        tuple(obligations),
        tuple(revisions),
    )


def main() -> None:
    captured = account_snapshot()
    scopes = projection_scopes(captured)
    print(
        f"{len(captured.obligations)} obligations, {len(captured.revisions)} revisions, "
        f"{len(scopes)} scopes"
    )
    elapsed, cpu = [], []
    for _ in range(5):
        snapshot = replace(captured)
        with (
            patch.object(psycopg.Cursor, "execute") as sync,
            patch.object(psycopg.AsyncCursor, "execute") as async_execute,
        ):
            start, cpu_start = perf_counter(), process_time()
            for scope in scopes:
                project_status_scope(StatusProjectionInput(snapshot, scope))
            cpu.append(process_time() - cpu_start)
            elapsed.append(perf_counter() - start)
            queries = sync.call_count + async_execute.call_count
            print(f"wall={elapsed[-1]:.3f}s cpu={cpu[-1]:.3f}s queries={queries}")
    print(f"median wall={median(elapsed):.3f}s cpu={median(cpu):.3f}s")


if __name__ == "__main__":
    main()
