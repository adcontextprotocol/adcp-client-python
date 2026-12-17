"""Process isolation for PostgreSQL reporting status projection."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import replace
from multiprocessing.process import BaseProcess
from pathlib import Path
from typing import Any, cast

import pytest
from adcp_reporting_storage.outbox import status_pg, status_projection_worker
from adcp_reporting_storage.outbox.status_pg import (
    PgStatusNotificationStore,
    _prepare_status_boundary,
    _PreparedStatusBoundary,
    _StatusBoundaryInput,
)

from adcp.reporting.ledger.models import ledger_asdict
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


def _sleep_in_worker(seconds: float) -> int:
    time.sleep(seconds)
    return os.getpid()


def _mark_and_sleep_in_worker(marker: str, seconds: float) -> int:
    Path(marker).write_text(str(os.getpid()))
    return _sleep_in_worker(seconds)


def _record_and_sleep_in_worker(directory: str, seconds: float) -> int:
    pid = os.getpid()
    Path(directory, str(pid)).write_text("started")
    return _sleep_in_worker(seconds)


def _record_order_in_worker(path: str, label: str, seconds: float) -> int:
    with Path(path).open("a") as order:
        order.write(f"{label}\n")
    return _sleep_in_worker(seconds)


def _worker_process() -> BaseProcess:
    executor = status_projection_worker._executor
    assert executor is not None
    processes = tuple((executor._processes or {}).values())
    assert len(processes) == 1
    return processes[0]


def _assert_process_reaped(process: BaseProcess) -> None:
    assert process._popen is not None
    assert process._popen.returncode is not None
    assert process.exitcode is not None


async def _wait_for_process_reaped(process: BaseProcess) -> None:
    popen = process._popen
    assert popen is not None

    async def wait_until_reaped() -> None:
        while popen.returncode is None:
            await asyncio.sleep(0.01)

    await asyncio.wait_for(wait_until_reaped(), timeout=1.0)
    _assert_process_reaped(process)


class _DelayedReapProcess:
    def __init__(self, delay: float) -> None:
        self.pid = 12345
        self.exitcode: int | None = None
        self._delay = delay
        self._killed = False

    def kill(self) -> None:
        self._killed = True

    def join(self, timeout: float | None = None) -> None:
        assert self._killed
        time.sleep(self._delay if timeout is None else min(timeout, self._delay))
        if timeout is None or timeout >= self._delay:
            self.exitcode = -signal.SIGKILL


def _executor_with_process(
    monkeypatch: pytest.MonkeyPatch,
    process: _DelayedReapProcess,
) -> ProcessPoolExecutor:
    executor = object.__new__(ProcessPoolExecutor)
    cast(Any, executor)._processes = {process.pid: process}
    monkeypatch.setattr(
        executor,
        "shutdown",
        lambda *, wait, cancel_futures: None,
    )
    return executor


@pytest.mark.asyncio
async def test_retire_executor_reaps_delayed_process_off_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = _DelayedReapProcess(delay=0.2)
    executor = _executor_with_process(monkeypatch, process)
    monkeypatch.setattr(status_projection_worker, "_executor", executor)
    interval = 0.01
    heartbeat_lag: list[float] = []
    stopped = asyncio.Event()

    async def heartbeat() -> None:
        loop = asyncio.get_running_loop()
        target = loop.time() + interval
        while not stopped.is_set():
            await asyncio.sleep(max(0.0, target - loop.time()))
            now = loop.time()
            heartbeat_lag.append(max(0.0, now - target))
            target = now + interval

    heartbeat_task = asyncio.create_task(heartbeat())
    await asyncio.sleep(0)
    started_at = time.monotonic()

    retired = await status_projection_worker._retire_executor(executor)

    elapsed = time.monotonic() - started_at
    stopped.set()
    await heartbeat_task
    assert retired
    assert elapsed >= 0.2
    assert process.exitcode == -signal.SIGKILL
    assert heartbeat_lag
    assert max(heartbeat_lag) < 0.05


@pytest.mark.asyncio
async def test_retire_executor_process_reap_wait_is_bounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = _DelayedReapProcess(delay=1.0)
    executor = _executor_with_process(monkeypatch, process)
    monkeypatch.setattr(status_projection_worker, "_executor", executor)
    monkeypatch.setattr(status_projection_worker, "_ASYNC_PROCESS_REAP_TIMEOUT_SECONDS", 0.05)
    started_at = time.monotonic()

    retired = await status_projection_worker._retire_executor(executor)

    elapsed = time.monotonic() - started_at
    assert retired
    assert 0.05 <= elapsed < 0.2
    assert process.exitcode is None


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


def test_staging_sized_boundary_preparation_finishes_within_five_seconds(record_property) -> None:
    started = time.perf_counter()

    prepared = _prepare_status_boundary(_staging_sized_boundary(), None)

    elapsed = time.perf_counter() - started
    record_property("status_projection_prepare_seconds", elapsed)
    assert len(prepared.events) == 1_176
    assert elapsed < 5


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
async def test_staging_sized_scope_input_keeps_event_loop_lag_below_250ms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = _staging_sized_boundary().snapshot
    raw_rows = tuple(
        (
            json.dumps(ledger_asdict(scope)),
            "fingerprint",
            1,
            "{}",
            None,
            1,
            False,
            True,
            None,
            None,
            2,
            2,
            True,
        )
        for scope in projection_scopes(snapshot)
    )

    class CheckpointRows:
        def __init__(self, query: str) -> None:
            self.query = query

        async def fetchall(self) -> list[Any]:
            if "::text" in self.query:
                return list(raw_rows)
            return [
                (json.loads(row[0]), *row[1:3], json.loads(row[3]), *row[4:]) for row in raw_rows
            ]

    class Connection:
        async def execute(self, query: str, *args: Any, **kwargs: Any) -> CheckpointRows:
            return CheckpointRows(query)

    original = projection_scopes

    def build_scopes(snapshot: ReportingStatusSnapshot) -> tuple[Any, ...]:
        scopes = original(snapshot)
        deadline = time.perf_counter() + 0.35
        while time.perf_counter() < deadline:
            pass
        return scopes

    monkeypatch.setattr(status_pg, "projection_scopes", build_scopes)
    status = object.__new__(PgStatusNotificationStore)
    original_loads = json.loads
    delayed = False

    def decode(value: str) -> Any:
        nonlocal delayed
        if not delayed:
            delayed = True
            deadline = time.perf_counter() + 0.35
            while time.perf_counter() < deadline:
                pass
        return original_loads(value)

    monkeypatch.setattr(json, "loads", decode)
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

    heartbeat_task = asyncio.create_task(heartbeat())
    try:
        await asyncio.sleep(0)
        scopes, checkpoints = await status._checkpoint_input_on(Connection(), snapshot)
    finally:
        stopped.set()
        await heartbeat_task

    assert len(scopes) == len(checkpoints) == 1_176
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


@pytest.mark.asyncio
async def test_projection_timeout_retires_child(monkeypatch: pytest.MonkeyPatch) -> None:
    first_pid = await status_projection_worker.run_status_projection(_worker_pid)
    first_process = _worker_process()
    started_at = time.monotonic()
    with monkeypatch.context() as patch:
        patch.setattr(
            status_projection_worker,
            "_PROJECTION_TIMEOUT_SECONDS",
            0.05,
        )
        with pytest.raises(asyncio.TimeoutError):
            await status_projection_worker.run_status_projection(_sleep_in_worker, 1.0)
    elapsed = time.monotonic() - started_at
    assert elapsed < 0.5
    _assert_process_reaped(first_process)
    second_pid = await asyncio.wait_for(
        status_projection_worker.run_status_projection(_worker_pid),
        timeout=10.0,
    )

    assert first_pid != os.getpid()
    assert second_pid != os.getpid()
    assert second_pid != first_pid


@pytest.mark.asyncio
async def test_projection_timeout_starts_after_waiting_for_execution_lane(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await status_projection_worker.run_status_projection(_worker_pid)
    with monkeypatch.context() as patch:
        patch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.35)
        first_pid, second_pid = await asyncio.wait_for(
            asyncio.gather(
                status_projection_worker.run_status_projection(_sleep_in_worker, 0.25),
                status_projection_worker.run_status_projection(_sleep_in_worker, 0.25),
            ),
            timeout=2.0,
        )

    assert first_pid == second_pid


@pytest.mark.asyncio
async def test_projection_execution_lane_serves_callers_in_arrival_order(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    await status_projection_worker.run_status_projection(_worker_pid)
    order = tmp_path / "projection-order"
    with monkeypatch.context() as patch:
        patch.setattr(status_projection_worker, "_EXECUTION_LANE_POLL_SECONDS", 0.5)
        first = asyncio.create_task(
            status_projection_worker.run_status_projection(
                _record_order_in_worker,
                str(order),
                "first",
                0.1,
            )
        )

        async def wait_until_first_started() -> None:
            while not order.exists():
                await asyncio.sleep(0.01)

        await asyncio.wait_for(wait_until_first_started(), timeout=1.0)
        second = asyncio.create_task(
            status_projection_worker.run_status_projection(
                _record_order_in_worker,
                str(order),
                "second",
                0.0,
            )
        )
        await asyncio.sleep(0)
        await first
        third = asyncio.create_task(
            status_projection_worker.run_status_projection(
                _record_order_in_worker,
                str(order),
                "third",
                0.0,
            )
        )
        await asyncio.wait_for(asyncio.gather(second, third), timeout=2.0)

    assert order.read_text().splitlines() == ["first", "second", "third"]


@pytest.mark.asyncio
async def test_projection_execution_lane_advances_past_cancelled_caller(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    await status_projection_worker.run_status_projection(_worker_pid)
    order = tmp_path / "projection-order"
    with monkeypatch.context() as patch:
        patch.setattr(status_projection_worker, "_EXECUTION_LANE_POLL_SECONDS", 0.5)
        first = asyncio.create_task(
            status_projection_worker.run_status_projection(
                _record_order_in_worker,
                str(order),
                "first",
                0.1,
            )
        )

        async def wait_until_first_started() -> None:
            while not order.exists():
                await asyncio.sleep(0.01)

        await asyncio.wait_for(wait_until_first_started(), timeout=1.0)
        cancelled = asyncio.create_task(
            status_projection_worker.run_status_projection(
                _record_order_in_worker,
                str(order),
                "cancelled",
                0.0,
            )
        )
        await asyncio.sleep(0)
        third = asyncio.create_task(
            status_projection_worker.run_status_projection(
                _record_order_in_worker,
                str(order),
                "third",
                0.0,
            )
        )
        await asyncio.sleep(0)
        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled
        await asyncio.wait_for(asyncio.gather(first, third), timeout=2.0)

    assert order.read_text().splitlines() == ["first", "third"]


@pytest.mark.asyncio
async def test_projection_cancellation_retires_running_child(tmp_path: Path) -> None:
    first_pid = await status_projection_worker.run_status_projection(_worker_pid)
    first_process = _worker_process()
    marker = tmp_path / "projection-started"
    projection = asyncio.create_task(
        status_projection_worker.run_status_projection(
            _mark_and_sleep_in_worker,
            str(marker),
            2.0,
        )
    )

    async def wait_until_started() -> None:
        while not marker.exists():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(wait_until_started(), timeout=1.0)
    projection.cancel()
    with pytest.raises(asyncio.CancelledError):
        await projection

    _assert_process_reaped(first_process)
    second_pid = await asyncio.wait_for(
        status_projection_worker.run_status_projection(_worker_pid),
        timeout=10.0,
    )
    assert second_pid != first_pid


@pytest.mark.asyncio
async def test_projection_worker_shutdown_does_not_wait_for_running_projection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_pid = await status_projection_worker.run_status_projection(_worker_pid)
    first_process = _worker_process()
    starts = tmp_path / "projection-starts"
    starts.mkdir()
    projection = asyncio.create_task(
        status_projection_worker.run_status_projection(
            _record_and_sleep_in_worker,
            str(starts),
            1.0,
        )
    )

    async def wait_until_started() -> None:
        while not tuple(starts.iterdir()):
            await asyncio.sleep(0.01)

    await asyncio.wait_for(wait_until_started(), timeout=1.0)

    stop_executor = status_projection_worker._stop_executor

    def stop_without_wait(executor: ProcessPoolExecutor) -> None:
        stop_executor(executor, reap_timeout_seconds=0.0)

    monkeypatch.setattr(
        status_projection_worker,
        "_stop_executor",
        stop_without_wait,
    )
    started_at = asyncio.get_running_loop().time()
    status_projection_worker.shutdown_status_projection_worker()
    elapsed = asyncio.get_running_loop().time() - started_at
    await _wait_for_process_reaped(first_process)
    with pytest.raises(BrokenProcessPool):
        await asyncio.wait_for(projection, timeout=2.0)

    assert elapsed < 0.5
    assert [path.name for path in starts.iterdir()] == [str(first_pid)]
    assert status_projection_worker._executor is None


def test_projection_worker_stops_before_concurrent_futures_exit_hook() -> None:
    script = """
import time
from adcp_reporting_storage.outbox import status_projection_worker

executor = status_projection_worker._executor_for_call()
executor.submit(time.sleep, 30.0)
time.sleep(0.5)
"""
    process = subprocess.Popen(
        [sys.executable, "-c", script],
        start_new_session=True,
        stderr=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=10.0)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise

    assert process.returncode == 0, (stdout, stderr)
