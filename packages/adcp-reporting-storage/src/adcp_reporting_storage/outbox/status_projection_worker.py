"""Run reporting status projection without contending for the host interpreter's GIL."""

from __future__ import annotations

import asyncio
import atexit
import logging
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass
from multiprocessing import get_context
from threading import Lock
from typing import TypeVar, cast

from adcp.reporting.ledger.status_projection import _projection_timing, _ProjectionTiming

_logger = logging.getLogger(__name__)
_ResultT = TypeVar("_ResultT")


@dataclass(frozen=True)
class _ProjectionResult:
    value: object
    scopes: int
    cpu_ns: int


_executor: ProcessPoolExecutor | None = None
_executor_lock = Lock()


def _start_executor() -> ProcessPoolExecutor:
    return ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn"))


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


def _retire_executor(executor: ProcessPoolExecutor) -> None:
    detached = _detach_executor(executor)
    if detached is not None:
        detached.shutdown(wait=False, cancel_futures=True)


async def _run_in_thread(
    operation: Callable[..., _ResultT], arguments: tuple[object, ...]
) -> _ResultT:
    return await asyncio.to_thread(operation, *arguments)


async def run_status_projection(operation: Callable[..., _ResultT], *arguments: object) -> _ResultT:
    """Run one projection in the reusable child, with a thread fallback."""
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
            return await _run_in_thread(operation, arguments)
        try:
            future = loop.run_in_executor(executor, _run_projection, operation, arguments)
        except (BrokenProcessPool, OSError, RuntimeError) as error:
            failure = error
            _retire_executor(executor)
        else:
            try:
                result = await future
            except BrokenProcessPool as error:
                failure = error
                _retire_executor(executor)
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
    return await _run_in_thread(operation, arguments)


def shutdown_status_projection_worker() -> None:
    """Wait for the reusable projection worker to stop, if it was started."""
    executor = _detach_executor()
    if executor is not None:
        executor.shutdown(wait=True, cancel_futures=True)


atexit.register(shutdown_status_projection_worker)
