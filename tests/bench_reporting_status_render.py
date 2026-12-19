from __future__ import annotations

import cProfile
import io
import json
import pstats
import statistics
import time
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any

from adcp.reporting.ledger import ReportingStatusHandler
from adcp.reporting.ledger.models import ConsumerStatusRecord
from adcp.reporting.ledger.status_projection import ReportingStatusSnapshot
from adcp.reporting.ledger.status_snapshot import ReportingStatusWalk
from adcp.reporting.outbox.status import settled_replay
from tests.test_reporting_ledger import ACCOUNT, CALLER, _configuration, _obligation, _revision


def account_snapshot() -> ReportingStatusSnapshot:
    configurations = tuple(
        _configuration(
            delivery_config_id=f"config_{index:02d}",
            media_buy_ids=tuple(f"mb_{index:02d}_{buy:02d}" for buy in range(3)),
        )
        for index in range(10)
    )
    obligations = tuple(
        _obligation(
            configurations[index % 10],
            ordinal=index // 10 + 1,
            reporting_obligation_id=f"obligation_{index:04d}",
        )
        for index in range(1_890)
    )
    revisions = tuple(
        _revision(obligation, reporting_revision_id=f"revision_{index:04d}")[0]
        for index, obligation in enumerate(obligations[:1_500])
    )
    current_statuses = tuple(
        ConsumerStatusRecord(
            reporting_status_id=f"status_{index:04d}",
            account_id=ACCOUNT,
            consumer_id="buyer_1",
            delivery_config_id=obligation.delivery_config_id,
            delivery_config_version=obligation.delivery_config_version,
            report_definition_id=obligation.report_definition_id,
            period_start=obligation.period.start,
            period_end=obligation.period.end,
            period_source_timezone=obligation.period.source_timezone,
            consumer_status="received" if index < len(revisions) else "revision_missing",
            status_as_of=obligation.period.expected_at,
            recorded_at=obligation.period.expected_at,
            reporting_obligation_id=obligation.reporting_obligation_id,
            reporting_revision_id=(
                revisions[index].reporting_revision_id if index < len(revisions) else None
            ),
            observed_revision_content_sha256=(
                revisions[index].revision_content_sha256 if index < len(revisions) else None
            ),
        )
        for index, obligation in enumerate(obligations)
    )
    statuses = current_statuses + tuple(
        replace(
            current_statuses[index % len(current_statuses)],
            reporting_status_id=f"superseded_{index:04d}",
            superseded=True,
        )
        for index in range(4_758)
    )
    changes = tuple(
        (sequence, kind, record_id, "buyer_1")
        for sequence, (kind, record_id) in enumerate(
            (
                *(("obligation", item.reporting_obligation_id) for item in obligations),
                *(("revision", item.reporting_revision_id) for item in revisions),
                *(("consumer_status", item.reporting_status_id) for item in statuses),
            ),
            start=1,
        )
    )
    return settled_replay(
        ReportingStatusSnapshot(
            ACCOUNT,
            datetime(2026, 9, 30, 12, tzinfo=timezone.utc),
            configurations,
            obligations,
            revisions,
            statuses,
            consumer_ids=("buyer_1",),
            changes=changes,
        )
    )


def measure() -> None:
    snapshot = account_snapshot()
    handler = ReportingStatusHandler(None, consumer_status_enabled=True, page_node_budget=None)
    request = {
        "view": "periods",
        "period": {"start": "2026-08-15T00:00:00Z"},
        "pagination": {"max_results": 100},
    }

    def render() -> tuple[dict[str, Any], ReportingStatusWalk | None]:
        return handler._render_snapshot_result(
            request, caller=CALLER, snapshot=snapshot, materialize_walk=True
        )

    response, walk = render()
    timings = []
    for _ in range(25):
        started = time.perf_counter()
        response, walk = render()
        timings.append(time.perf_counter() - started)
    profiler = cProfile.Profile()
    profiler.enable()
    response, walk = render()
    profiler.disable()
    output = io.StringIO()
    pstats.Stats(profiler, stream=output).strip_dirs().sort_stats("cumulative").print_stats(25)
    pstats.Stats(profiler, stream=output).strip_dirs().sort_stats("cumulative").print_stats(
        "status_projection.py"
    )
    pstats.Stats(profiler, stream=output).strip_dirs().print_callers("_retained_history_issues")
    pstats.Stats(profiler, stream=output).strip_dirs().sort_stats("cumulative").print_stats(
        "iso_duration_to_timedelta|project_obligation_health"
    )
    print(
        json.dumps(
            {
                "records": response["pagination"]["total_count"],
                "first_page": len(response["periods"]),
                "walk_id": walk.walk_id if walk is not None else None,
                "median_seconds": statistics.median(timings),
                "p90_seconds": sorted(timings)[22],
                "minimum_seconds": min(timings),
                "maximum_seconds": max(timings),
            },
            sort_keys=True,
        )
    )
    print(output.getvalue())


if __name__ == "__main__":
    measure()
