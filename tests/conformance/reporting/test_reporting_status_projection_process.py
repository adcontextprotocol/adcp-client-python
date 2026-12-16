"""Process isolation for PostgreSQL reporting status projection."""

from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from adcp_reporting_storage.outbox import status_projection_worker
from adcp_reporting_storage.outbox.status_pg import (
    PgStatusNotificationStore,
    _PreparedStatusBoundary,
    _StatusBoundaryInput,
)

from adcp.reporting.ledger.status_projection import ReportingStatusSnapshot, projection_scopes
from adcp.reporting.outbox import StatusTurn

from ._generation_support import NOW, configuration, obligation_for


def _worker_pid() -> int:
    return os.getpid()


def _exit_first_worker(marker: str) -> int:
    path = Path(marker)
    if not path.exists():
        path.write_text("started")
        os._exit(17)
    return os.getpid()


@pytest.fixture(autouse=True)
def close_projection_worker() -> Iterator[None]:
    yield
    status_projection_worker.shutdown_status_projection_worker()


def _staging_sized_boundary() -> _StatusBoundaryInput:
    configurations = []
    obligations = []
    for index in range(588):
        config = replace(
            configuration(),
            delivery_config_id=f"daily-{index:04d}",
            report_definition_id=f"hourly-{index:04d}",
            media_buy_ids=(f"mb-{index:04d}",),
        )
        configurations.append(config)
        obligations.append(
            replace(obligation_for(config), reporting_obligation_id=f"rpo-{index:04d}")
        )
    snapshot = ReportingStatusSnapshot(
        "acct_a",
        NOW,
        tuple(configurations),
        tuple(obligations),
    )
    scopes = projection_scopes(snapshot)
    assert len(scopes) == 1_176
    return _StatusBoundaryInput(
        cursor=1,
        through=1,
        snapshot=snapshot,
        persisted=ReportingStatusSnapshot("acct_a", NOW),
        scopes=scopes,
        checkpoints=(None,) * len(scopes),
        fired_at=NOW,
        revision_transition=None,
        enqueue=False,
        baseline=True,
    )


@pytest.mark.asyncio
async def test_staging_sized_projection_keeps_event_loop_lag_below_250ms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    status = object.__new__(PgStatusNotificationStore)
    status.escalation = None
    boundary = _staging_sized_boundary()
    committed_scope_counts: list[int] = []

    async def boundary_input(_account_id: str) -> _StatusBoundaryInput:
        return boundary

    async def commit_boundary(value: _PreparedStatusBoundary) -> StatusTurn:
        committed_scope_counts.append(len(value.events))
        return StatusTurn(True)

    monkeypatch.setattr(status, "_boundary_input", boundary_input)
    monkeypatch.setattr(status, "_commit_boundary", commit_boundary)

    interval = 0.01
    lag_seconds: list[float] = []
    stopped = asyncio.Event()

    async def heartbeat() -> None:
        loop = asyncio.get_running_loop()
        target = loop.time() + interval
        while not stopped.is_set():
            await asyncio.sleep(max(0.0, target - loop.time()))
            now = loop.time()
            lag_seconds.append(max(0.0, now - target))
            target += interval

    original_switch_interval = sys.getswitchinterval()
    sys.setswitchinterval(0.5)
    heartbeat_task = asyncio.create_task(heartbeat())
    try:
        await asyncio.sleep(0)
        assert (await status.project_one(account_id="acct_a")).did_work
    finally:
        stopped.set()
        await heartbeat_task
        sys.setswitchinterval(original_switch_interval)

    assert committed_scope_counts == [1_176]
    assert max(lag_seconds) < 0.25


@pytest.mark.asyncio
async def test_projection_worker_restarts_after_child_exit(tmp_path: Path) -> None:
    worker_pid = await status_projection_worker.run_status_projection(
        _exit_first_worker,
        str(tmp_path / "first-worker-started"),
    )

    assert worker_pid != os.getpid()


@pytest.mark.asyncio
async def test_projection_worker_falls_back_to_thread_when_spawn_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def cannot_spawn() -> object:
        raise OSError("spawn unavailable")

    monkeypatch.setattr(status_projection_worker, "_start_executor", cannot_spawn)

    assert await status_projection_worker.run_status_projection(_worker_pid) == os.getpid()


@pytest.mark.asyncio
async def test_projection_worker_shutdown_closes_process() -> None:
    first_pid = await status_projection_worker.run_status_projection(_worker_pid)

    status_projection_worker.shutdown_status_projection_worker()
    second_pid = await status_projection_worker.run_status_projection(_worker_pid)

    assert first_pid != os.getpid()
    assert second_pid != os.getpid()
    assert second_pid != first_pid
