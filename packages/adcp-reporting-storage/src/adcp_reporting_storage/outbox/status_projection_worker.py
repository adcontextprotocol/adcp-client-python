"""Run reporting status projection without contending for the host interpreter's GIL."""

from __future__ import annotations

import asyncio
import contextvars
import logging
import os
import threading
from collections.abc import Callable
from concurrent.futures import Future, ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass
from multiprocessing import get_context, parent_process
from threading import Lock
from typing import TypeVar, cast

from adcp.reporting.ledger.status_projection import _projection_timing, _ProjectionTiming

_logger = logging.getLogger(__name__)
_ResultT = TypeVar("_ResultT")
_PROJECTION_TIMEOUT_SECONDS = 60.0
_PROCESS_REAP_TIMEOUT_SECONDS = 0.1
_ASYNC_PROCESS_REAP_TIMEOUT_SECONDS = 1.0
_EXECUTION_LANE_POLL_SECONDS = 0.01


@dataclass(frozen=True)
class _ProjectionResult:
    value: object
    scopes: int
    cpu_ns: int


class _ExecutionLane:
    def __init__(self) -> None:
        self._lock = Lock()
        self._next_ticket = 0
        self._serving_ticket = 0
        self._abandoned_tickets: set[int] = set()

    async def acquire(self) -> int:
        with self._lock:
            ticket = self._next_ticket
            self._next_ticket += 1
        try:
            while True:
                with self._lock:
                    if ticket == self._serving_ticket:
                        return ticket
                await asyncio.sleep(_EXECUTION_LANE_POLL_SECONDS)
        except BaseException:
            self._abandon(ticket)
            raise

    def release(self, ticket: int) -> None:
        with self._lock:
            if ticket != self._serving_ticket:
                raise RuntimeError("status projection execution lane released out of order")
            self._advance()

    def _abandon(self, ticket: int) -> None:
        with self._lock:
            if ticket < self._serving_ticket:
                return
            self._abandoned_tickets.add(ticket)
            if ticket == self._serving_ticket:
                self._advance()

    def _advance(self) -> None:
        self._serving_ticket += 1
        while self._serving_ticket in self._abandoned_tickets:
            self._abandoned_tickets.remove(self._serving_ticket)
            self._serving_ticket += 1


_executor: ProcessPoolExecutor | None = None
_executor_lock = Lock()
_fallback_executor: ThreadPoolExecutor | None = None
_fallback_executor_lock = Lock()
_execution_lane = _ExecutionLane()


def _watch_projection_host() -> None:
    host = parent_process()
    if host is None:
        raise RuntimeError("projection worker has no parent process")

    def exit_with_host() -> None:
        host.join()
        os._exit(0)

    threading.Thread(target=exit_with_host, daemon=True).start()


def _start_executor() -> ProcessPoolExecutor:
    return ProcessPoolExecutor(
        max_workers=1, mp_context=get_context("spawn"), initializer=_watch_projection_host
    )


def _executor_for_call() -> ProcessPoolExecutor:
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = _start_executor()
        return _executor


def _detach_executor(expected: ProcessPoolExecutor | None = None) -> ProcessPoolExecutor | None:
    global _executor
    with _executor_lock:
        if expected is not None and _executor is not expected:
            return None
        executor, _executor = _executor, None
        return executor


def _fallback_executor_for_call() -> ThreadPoolExecutor:
    global _fallback_executor
    with _fallback_executor_lock:
        if _fallback_executor is None:
            _fallback_executor = ThreadPoolExecutor(
                max_workers=1,
                thread_name_prefix="adcp-reporting-status-projection",
            )
        return _fallback_executor


def _detach_fallback_executor() -> ThreadPoolExecutor | None:
    global _fallback_executor
    with _fallback_executor_lock:
        executor, _fallback_executor = _fallback_executor, None
        return executor


def _run_projection(
    operation: Callable[..., object], arguments: tuple[object, ...]
) -> _ProjectionResult:
    timing = _ProjectionTiming()
    token = _projection_timing.set(timing)
    try:
        value = operation(*arguments)
    finally:
        _projection_timing.reset(token)
    return _ProjectionResult(value, timing.scopes, timing.cpu_ns)


def _record_timing(result: _ProjectionResult) -> None:
    timing = _projection_timing.get()
    if timing is not None:
        timing.scopes += result.scopes
        timing.cpu_ns += result.cpu_ns


def _stop_executor(
    executor: ProcessPoolExecutor,
    reap_timeout_seconds: float = _PROCESS_REAP_TIMEOUT_SECONDS,
) -> None:
    # ProcessPoolExecutor has no public force-stop API before Python 3.14.
    processes = tuple((executor._processes or {}).values())
    executor.shutdown(wait=False, cancel_futures=True)
    for process in processes:
        try:
            process.kill()
        except OSError:
            pass
    for process in processes:
        process.join(timeout=reap_timeout_seconds)
        if process.exitcode is None:
            _logger.warning(
                "reporting_status_projection_process_reap_timed_out",
                extra={
                    "pid": process.pid,
                    "timeout_seconds": reap_timeout_seconds,
                },
            )


async def _stop_executor_off_loop(executor: ProcessPoolExecutor) -> None:
    cleanup = asyncio.create_task(
        asyncio.to_thread(
            _stop_executor,
            executor,
            _ASYNC_PROCESS_REAP_TIMEOUT_SECONDS,
        )
    )
    cancellation: asyncio.CancelledError | None = None
    while not cleanup.done():
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError as error:
            cancellation = error
    cleanup.result()
    if cancellation is not None:
        raise cancellation


async def _retire_executor(executor: ProcessPoolExecutor) -> bool:
    detached = _detach_executor(executor)
    if detached is None:
        return False
    await _stop_executor_off_loop(detached)
    return True


def _start_thread_work(
    operation: Callable[..., _ResultT], arguments: tuple[object, ...]
) -> Future[_ResultT]:
    context = contextvars.copy_context()
    return _fallback_executor_for_call().submit(context.run, operation, *arguments)


async def _run_status_projection(
    operation: Callable[..., _ResultT], arguments: tuple[object, ...]
) -> _ResultT:
    execution_ticket = await _execution_lane.acquire()
    release_ticket = True

    async def run_in_thread() -> _ResultT:
        nonlocal release_ticket
        work = _start_thread_work(operation, arguments)
        release_ticket = False
        work.add_done_callback(lambda _: _execution_lane.release(execution_ticket))
        return await asyncio.wrap_future(work)

    try:
        loop = asyncio.get_running_loop()
        failure: BaseException | None = None
        for attempt in range(2):
            try:
                executor = _executor_for_call()
            except Exception:
                _logger.warning(
                    "reporting_status_projection_process_unavailable",
                    exc_info=True,
                )
                return await run_in_thread()
            try:
                future = loop.run_in_executor(executor, _run_projection, operation, arguments)
            except (BrokenProcessPool, OSError, RuntimeError) as error:
                if not await _retire_executor(executor):
                    raise
                failure = error
            else:
                try:
                    result = await future
                except asyncio.CancelledError:
                    await _retire_executor(executor)
                    raise
                except BrokenProcessPool as error:
                    if not await _retire_executor(executor):
                        raise
                    failure = error
                else:
                    _record_timing(result)
                    return cast(_ResultT, result.value)
            if attempt == 0:
                _logger.warning(
                    "reporting_status_projection_process_restarting",
                    exc_info=(type(failure), failure, failure.__traceback__),
                )

        assert failure is not None
        _logger.warning(
            "reporting_status_projection_process_unavailable",
            exc_info=(type(failure), failure, failure.__traceback__),
        )
        return await run_in_thread()
    finally:
        if release_ticket:
            _execution_lane.release(execution_ticket)


async def run_status_projection(operation: Callable[..., _ResultT], *arguments: object) -> _ResultT:
    """Run one projection in the reusable child within one end-to-end deadline."""
    try:
        return await asyncio.wait_for(
            _run_status_projection(operation, arguments),
            timeout=_PROJECTION_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        _logger.warning(
            "reporting_status_projection_process_timed_out",
            extra={"timeout_seconds": _PROJECTION_TIMEOUT_SECONDS},
            exc_info=True,
        )
        raise


def shutdown_status_projection_worker() -> None:
    """Stop the reusable projection worker, if it was started."""
    executor = _detach_executor()
    if executor is not None:
        _stop_executor(executor)
    fallback_executor = _detach_fallback_executor()
    if fallback_executor is not None:
        fallback_executor.shutdown(wait=False, cancel_futures=True)


# Concurrent futures waits for process-pool manager threads before normal atexit callbacks.
# Threading exit callbacks run first and in reverse registration order, so this stops the
# projection child before ProcessPoolExecutor's callback waits for it.
getattr(threading, "_register_atexit")(shutdown_status_projection_worker)
