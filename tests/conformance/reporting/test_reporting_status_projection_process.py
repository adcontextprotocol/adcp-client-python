"""Process isolation for PostgreSQL reporting status projection."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import replace
from multiprocessing.process import BaseProcess
from pathlib import Path
from types import SimpleNamespace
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
from .test_reporting_notification_outbox import statement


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
        checkpoint_rows=(),
        fired_at=NOW,
        revision_transition=None,
        enqueue=False,
        baseline=True,
    )


def _checkpoint_row(scope: Any, *, initialized: bool = True) -> tuple[Any, ...]:
    return (
        json.dumps(ledger_asdict(scope)),
        "fingerprint",
        1,
        '{"health":"waiting"}',
        None,
        1,
        False,
        True,
        None,
        None,
        2,
        2,
        initialized,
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
async def test_projection_worker_reuses_host_checkpoint_fences(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    status = object.__new__(PgStatusNotificationStore)
    status.escalation = None
    boundary = _staging_sized_boundary()
    evidence = statement(boundary.snapshot.obligations[0])
    boundary = replace(boundary, snapshot=replace(boundary.snapshot, statuses=(evidence,)))
    expected = _prepare_status_boundary(boundary, None)

    async def boundary_input(_account_id: str) -> _StatusBoundaryInput:
        return boundary

    async def commit_boundary(value: _PreparedStatusBoundary) -> StatusTurn:
        assert value == expected
        assert value.checkpoints_before is boundary.checkpoint_rows
        assert value.missing == tuple(
            status_pg._placeholder(scope) for scope in projection_scopes(boundary.snapshot)
        )
        assert not value.lifecycle_writes.configurations
        assert not value.lifecycle_writes.obligations
        return StatusTurn(True)

    monkeypatch.setattr(status, "_boundary_input", boundary_input)
    monkeypatch.setattr(status, "_commit_boundary", commit_boundary)
    assert (await status.project_one(account_id="acct_a")).did_work


@pytest.mark.asyncio
async def test_queued_boundary_expires_without_encoding(monkeypatch: pytest.MonkeyPatch) -> None:
    boundary = _staging_sized_boundary()

    def reject_encoding(value: object) -> bytes:
        pytest.fail("queued projection encoded its input before admission")

    monkeypatch.setattr(status_pg, "to_json", reject_encoding)
    monkeypatch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.05)
    lane = status_projection_worker._execution_lane
    ticket = await lane.acquire()
    try:
        with pytest.raises(asyncio.TimeoutError):
            await status_pg._prepare_status_boundary_in_worker(boundary, None)
    finally:
        lane.release(ticket)


def test_checkpoint_fence_accepts_only_expected_placeholder_inserts() -> None:
    config = configuration()
    snapshot = ReportingStatusSnapshot("acct_a", NOW, (config,), (obligation_for(config),))
    first, second = projection_scopes(snapshot)
    stored = _checkpoint_row(first)
    placeholder = _checkpoint_row(second, initialized=False)
    boundary = _StatusBoundaryInput(
        cursor=1,
        through=1,
        snapshot=snapshot,
        persisted=snapshot,
        checkpoint_rows=(stored,),
        fired_at=NOW,
        revision_transition=None,
        baseline=True,
    )

    prepared = _prepare_status_boundary(boundary, None)

    assert prepared.checkpoints_match((stored, placeholder))
    assert not prepared.checkpoints_match((stored,))
    assert not prepared.checkpoints_match((stored, _checkpoint_row(second)))
    leased = (*stored[:8], "claimed", *stored[9:])
    assert not prepared.checkpoints_match((leased, placeholder))


def test_scope_input_preserves_checkpoint_only_initialized_and_placeholder_scopes() -> None:
    current = _staging_sized_boundary().snapshot
    earlier = replace(current, obligations=())
    earlier_scopes = projection_scopes(earlier)
    obligation_scopes = tuple(
        scope for scope in projection_scopes(current) if scope.reporting_obligation_id is not None
    )
    rows = tuple(
        sorted(
            (
                *(_checkpoint_row(scope) for scope in earlier_scopes),
                _checkpoint_row(obligation_scopes[0]),
                _checkpoint_row(obligation_scopes[1], initialized=False),
            ),
            key=lambda row: status_pg.decode_status_scope(json.loads(row[0])).checkpoint_key,
        )
    )

    scopes, checkpoints = status_pg._status_scope_input(earlier, rows)

    assert len(earlier_scopes) == 588
    assert len(scopes) == len(checkpoints) == 590
    assert tuple(scope.checkpoint_key for scope in scopes) == tuple(
        sorted(scope.checkpoint_key for scope in (*earlier_scopes, *obligation_scopes[:2]))
    )
    assert checkpoints == status_pg._checkpoints_from_rows(rows)
    by_key = dict(zip((scope.checkpoint_key for scope in scopes), checkpoints, strict=True))
    assert by_key[obligation_scopes[0].checkpoint_key] is not None
    assert by_key[obligation_scopes[1].checkpoint_key] is None


@pytest.mark.asyncio
async def test_baseline_checkpoint_decode_and_projection_run_off_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = configuration()
    snapshot = ReportingStatusSnapshot(
        "acct_a",
        NOW,
        (config,),
        (obligation_for(config),),
    )
    scope = projection_scopes(snapshot)[0]
    row = _checkpoint_row(scope)

    class Rows:
        def __init__(self, values: list[tuple[Any, ...]]) -> None:
            self.values = values

        async def fetchall(self) -> list[tuple[Any, ...]]:
            return self.values

        async def fetchone(self) -> tuple[Any, ...] | None:
            return self.values[0] if self.values else None

    class Connection:
        async def execute(self, query: str, *_args: Any, **_kwargs: Any) -> Rows:
            if "scope::text" in query:
                return Rows([row])
            if "SELECT scope FROM" in query:
                return Rows([(json.loads(row[0]),)])
            raise AssertionError(query)

    status = object.__new__(PgStatusNotificationStore)
    status.escalation = None
    status.ledger = SimpleNamespace(_clock=lambda: NOW)

    async def lock_scopes(_connection: Any, _snapshot: ReportingStatusSnapshot) -> None:
        return None

    async def write_checkpoint(_connection: Any, _checkpoint: Any) -> None:
        return None

    monkeypatch.setattr(status, "_lock_scopes_on", lock_scopes)
    monkeypatch.setattr(status, "_write_on", write_checkpoint)

    loop_thread = threading.get_ident()
    decode_threads: list[int] = []
    projection_threads: list[int] = []
    decoded_json = status_pg._decoded_json
    project_status_scope = status_pg.project_status_scope

    def record_decode(value: Any) -> Any:
        decode_threads.append(threading.get_ident())
        return decoded_json(value)

    def record_projection(value: Any) -> Any:
        projection_threads.append(threading.get_ident())
        return project_status_scope(value)

    monkeypatch.setattr(status_pg, "_decoded_json", record_decode)
    monkeypatch.setattr(status_pg, "project_status_scope", record_projection)

    await status._apply_on(Connection(), snapshot, through=1, enqueue=False)

    assert decode_threads
    assert projection_threads
    assert all(thread_id != loop_thread for thread_id in decode_threads)
    assert all(thread_id != loop_thread for thread_id in projection_threads)


def _project_with_scope_probes(operation: Callable[..., Any], *args: Any) -> Any:
    original = projection_scopes
    expanded = False

    def build_scopes(snapshot: ReportingStatusSnapshot) -> tuple[Any, ...]:
        nonlocal expanded
        scopes = original(snapshot)
        assert len(scopes) == 1_176
        expanded = True
        deadline = time.perf_counter() + 0.35
        while time.perf_counter() < deadline:
            pass
        return scopes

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

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(status_pg, "projection_scopes", build_scopes)
        patch.setattr(json, "loads", decode)
        result = operation(*args)
    assert expanded and delayed
    return os.getpid(), result


@pytest.mark.asyncio
async def test_staging_sized_scope_input_keeps_event_loop_lag_below_250ms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    boundary = _staging_sized_boundary()
    snapshot = boundary.snapshot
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

    async def run_with_probes(operation: Callable[..., Any], *args: Any) -> Any:
        pid, result = await status_projection_worker.run_status_projection(
            _project_with_scope_probes, operation, *args
        )
        assert pid != os.getpid()
        return result

    def reject_host_expansion(*args: Any) -> Any:
        pytest.fail("scope expansion ran in the host process")

    monkeypatch.setattr(status_pg, "run_status_projection", run_with_probes)
    monkeypatch.setattr(status_pg, "_status_scope_input", reject_host_expansion)
    status = object.__new__(PgStatusNotificationStore)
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
        rows = await status._checkpoint_input_on(Connection(), snapshot)
        prepared = await status_pg._prepare_status_boundary_in_worker(
            replace(boundary, checkpoint_rows=rows), None
        )
    finally:
        stopped.set()
        await heartbeat_task

    assert len(prepared.events) == len(prepared.checkpoints_before) == 1_176
    assert prepared.checkpoints_before is rows
    assert not prepared.missing
    assert max(lag_seconds) < 0.25


@pytest.mark.parametrize("reverse_rows", [False, True])
def test_scope_input_reuses_projected_scopes_for_matching_checkpoints(
    monkeypatch: pytest.MonkeyPatch,
    reverse_rows: bool,
) -> None:
    config = configuration()
    snapshot = ReportingStatusSnapshot("acct_a", NOW, (config,), (obligation_for(config),))
    expected = projection_scopes(snapshot)
    rows = tuple(_checkpoint_row(scope) for scope in expected)
    stored = status_pg._checkpoints_from_rows(rows)
    if reverse_rows:
        rows = rows[::-1]
    monkeypatch.setattr(status_pg, "projection_scopes", lambda snapshot: expected)

    scopes, checkpoints = status_pg._status_scope_input(snapshot, rows)

    assert checkpoints == stored
    for projected, scope, checkpoint in zip(expected, scopes, checkpoints, strict=True):
        assert scope is projected
        assert checkpoint is not None and checkpoint.scope is projected


def test_scope_input_preserves_distinct_scopes_with_the_same_checkpoint_key() -> None:
    snapshot = ReportingStatusSnapshot("acct_a", NOW, (configuration(),))
    (projected,) = projection_scopes(snapshot)
    stored = replace(projected, feed_purpose="billing")
    assert projected.checkpoint_key == stored.checkpoint_key

    scopes, checkpoints = status_pg._status_scope_input(snapshot, (_checkpoint_row(stored),))

    assert set(scopes) == {projected, stored}
    assert all(checkpoint is not None and checkpoint.scope == stored for checkpoint in checkpoints)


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
async def test_projection_timeout_includes_waiting_for_execution_lane(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    await status_projection_worker.run_status_projection(_worker_pid)
    marker = tmp_path / "first-projection-started"
    first = asyncio.create_task(
        status_projection_worker.run_status_projection(
            _mark_and_sleep_in_worker,
            str(marker),
            0.2,
        )
    )

    async def wait_until_first_started() -> None:
        while not marker.exists():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(wait_until_first_started(), timeout=1.0)
    started_at = time.monotonic()
    with monkeypatch.context() as patch:
        patch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.05)
        with pytest.raises(asyncio.TimeoutError):
            await status_projection_worker.run_status_projection(_worker_pid)
    elapsed = time.monotonic() - started_at

    assert elapsed < 0.15
    assert await first != os.getpid()


@pytest.mark.asyncio
async def test_projection_timeout_includes_thread_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def cannot_spawn() -> object:
        raise OSError("spawn unavailable")

    monkeypatch.setattr(status_projection_worker, "_start_executor", cannot_spawn)
    monkeypatch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.05)
    started_at = time.monotonic()

    with pytest.raises(asyncio.TimeoutError):
        await status_projection_worker.run_status_projection(_sleep_in_worker, 0.2)

    assert time.monotonic() - started_at < 0.15
    monkeypatch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.5)
    assert await status_projection_worker.run_status_projection(_worker_pid) == os.getpid()


@pytest.mark.asyncio
async def test_timed_out_thread_fallback_retains_projection_capacity_until_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def cannot_spawn() -> object:
        raise OSError("spawn unavailable")

    activity_lock = threading.Lock()
    finished = threading.Event()
    started = 0
    active = 0
    peak_active = 0

    def slow_projection() -> int:
        nonlocal started, active, peak_active
        with activity_lock:
            started += 1
            active += 1
            peak_active = max(peak_active, active)
        try:
            time.sleep(0.3)
            return os.getpid()
        finally:
            with activity_lock:
                active -= 1
                if active == 0:
                    finished.set()

    monkeypatch.setattr(status_projection_worker, "_start_executor", cannot_spawn)
    monkeypatch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.05)

    elapsed: list[float] = []
    for _ in range(3):
        started_at = time.monotonic()
        with pytest.raises(asyncio.TimeoutError):
            await status_projection_worker.run_status_projection(slow_projection)
        elapsed.append(time.monotonic() - started_at)

    assert all(duration < 0.15 for duration in elapsed)
    assert await asyncio.to_thread(finished.wait, 1.0)
    assert started == 1
    assert peak_active == 1

    monkeypatch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.5)
    assert await status_projection_worker.run_status_projection(_worker_pid) == os.getpid()


def test_thread_fallback_retains_projection_capacity_when_caller_loop_closes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def cannot_spawn() -> object:
        raise OSError("spawn unavailable")

    first_started = threading.Event()
    release_first = threading.Event()
    first_finished = threading.Event()
    second_started = threading.Event()

    def blocked_projection() -> int:
        first_started.set()
        try:
            assert release_first.wait(2.0)
            return os.getpid()
        finally:
            first_finished.set()

    def record_second_start() -> int:
        second_started.set()
        return os.getpid()

    def run_in_new_loop(operation: Callable[[], int]) -> int:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(
                status_projection_worker.run_status_projection(operation)
            )
        finally:
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            loop.close()

    monkeypatch.setattr(status_projection_worker, "_start_executor", cannot_spawn)
    monkeypatch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.05)

    with pytest.raises(asyncio.TimeoutError):
        run_in_new_loop(blocked_projection)
    assert first_started.wait(0.5)

    try:
        with pytest.raises(asyncio.TimeoutError):
            run_in_new_loop(record_second_start)
        assert not second_started.is_set()
    finally:
        release_first.set()
        assert first_finished.wait(0.5)

    monkeypatch.setattr(status_projection_worker, "_PROJECTION_TIMEOUT_SECONDS", 0.5)
    assert run_in_new_loop(_worker_pid) == os.getpid()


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
    _assert_projection_host_exits(script)


def test_projection_worker_exits_when_host_dies_without_shutdown() -> None:
    script = """
import os
from adcp_reporting_storage.outbox import status_projection_worker

executor = status_projection_worker._executor_for_call()
worker_pid = executor.submit(os.getpid).result()
assert worker_pid != os.getpid()
os._exit(0)
"""
    _assert_projection_host_exits(script)


def _assert_projection_host_exits(script: str) -> None:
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
