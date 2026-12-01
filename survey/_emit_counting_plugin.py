"""EVERY CALL TO THE COMPILER A SUITE RUN MAKES, with its population size and its owner.

Loaded with ``-p survey._emit_counting_plugin``.  The companion reduction is
``survey/emit_calls.py``; underscore-prefixed so ``python -m survey``'s glob does not
list it, because on its own it answers nothing.

**THE QUESTION IT EXISTS FOR, in the owner's words, 2026-11-23:** *"Measure whether the
emit is shared, per-file, or per-test, and how many times it happens in one suite run.
That is the first number I want."*  There are three caches between a test and a compile --
``tests_emit/compiled.py`` (per process and on disk), ``tests_emit/fresh.py`` (the emitted
TREE on disk) and ``codegen/store.py`` (§1's bundle-wide census on disk) -- and a static
read of the call sites cannot say which of them answered.  So the calls are counted as
they happen.

**IT WRAPS FOUR LAYERS AND THE FOURTH WAS MISSING, which made a whole cache unmeasured.**
The first run wrapped ``codegen.emit.emit``, ``compiled.compiled`` and
``codegen.store.held`` -- and ``tests_emit/fresh.py``, the third cache the question names,
was never on the list.  So the census was silent about it and silence reads as "it answered
nothing".  ``fresh._build`` is the honest probe: one call is one full tree compile in a
child process, and a run that never calls it found the tree on disk.

**IT WRAPS AND IT DOES NOT PATCH.**  Three functions get a counting shim installed on
their own module at session start and removed at session end; no file under ``codegen/``
or ``tests_emit/`` is edited, so the measured run is the run the suite performs.  The shim
is a call-count and two clocks -- the cost it adds is a ``perf_counter`` pair per compile,
against a compile measured at 97 s.

**THE WRAP HAPPENS ``trylast`` AT ``pytest_sessionstart``, NOT AT ``pytest_configure``.**
``tests_emit/conftest.py``'s own ``pytest_sessionstart`` IS the act of binding the fresh
tree, and it asserts that nothing imported the generated half before it
(``tests_emit/fresh.py``, ``_bound``).  Wrapping after it means this plugin cannot be the
thing that trips that assertion, whatever it imports.

Each line carries the TEST that was running, because "how many times" and "who asked" are
one reading: a call with no test owner happened in collection or in a fixture of session
scope, and that is a different finding from a call inside a test.
"""

from __future__ import annotations

import functools
import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

_ENV = "ADCP_EMIT_CALLS"

#: The functions wrapped, as ``(module path, attribute)``.  Each is a layer, and the point
#: is to see which layer ABSORBED a call: a ``compiled`` with no ``emit`` under it is a
#: cache hit, a ``compiled`` with one is a miss, and an ``emit`` with no ``compiled`` above
#: it is a call site that bypasses the cache altogether.
_WRAP = (
    ("codegen.emit", "emit"),
    ("compiled", "compiled"),
    ("codegen.store", "held"),
    ("fresh", "_build"),
)

#: **DEPTH IS NOT A MISS COUNT, and reading it as one cost a wrong figure.**  ``depth`` is
#: how many WRAPPED frames were already on the stack, so the three nestings mean three
#: different things and only the second is a cache miss:
#:
#: ===========================  =========================================================
#: ``emit`` at depth 0          a call site that went round ``compiled()`` entirely
#: ``emit`` at depth 1          ``compiled()`` MISSED and compiled
#: ``emit`` at depth 2          a ``store.held`` round INSIDE an outer emit -- §1's
#:                              domain-collision repetition, not a miss at all
#: ===========================  =========================================================
#:
#: Measured over one run: 100 / 4 / 35.  Counting every ``depth >= 1`` emit as a miss gave
#: 39 misses of 293 asks and an 86.7 % hit rate; the true figure is 4 of 293 and **98.6 %**.
#: ``tests_emit/compiled.py`` works far better than the wrong reading said.


class _Counter:
    def __init__(self, dest: Path, worker: str) -> None:
        dest.mkdir(parents=True, exist_ok=True)
        self.handle = (dest / f"{worker}.jsonl").open("w", encoding="utf-8", buffering=1)
        self.worker = worker
        self.nodeid = "(outside a test)"
        self.depth = 0

    def write(self, **row: object) -> None:
        row["worker"] = self.worker
        self.handle.write(json.dumps(row, separators=(",", ":"), default=str) + "\n")

    def close(self) -> None:
        try:
            self.handle.flush()
            self.handle.close()
        except OSError:
            pass


_COUNTER: _Counter | None = None
_RESTORE: list[tuple[Any, str, Callable[..., Any]]] = []


def _population_size(args: tuple[Any, ...], kwargs: dict[str, Any]) -> int | None:
    """How many documents the call was asked for, where that is readable.

    ``None`` rather than a guess where it is not: every one of the three signatures takes
    the set as its second positional argument today, and a figure invented for a signature
    that changes is worse than a blank.
    """
    for value in (*args[1:2], *kwargs.values()):
        try:
            return len(value)
        except TypeError:
            continue
    return None


def _shim(label: str, func: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if _COUNTER is None:
            return func(*args, **kwargs)
        # ``depth`` is what makes a cache hit distinguishable from a miss: an ``emit``
        # recorded at depth 1 ran UNDER a ``compiled``, so that ``compiled`` missed.
        _COUNTER.depth += 1
        began, cpu = time.perf_counter(), time.process_time()
        try:
            return func(*args, **kwargs)
        finally:
            _COUNTER.depth -= 1
            _COUNTER.write(
                call=label,
                nodeid=_COUNTER.nodeid,
                depth=_COUNTER.depth,
                wall=round(time.perf_counter() - began, 4),
                cpu=round(time.process_time() - cpu, 4),
                documents=_population_size(args, kwargs),
                first=str(args[0]) if args else None,
                t=time.time(),
            )

    return wrapper


@pytest.hookimpl(trylast=True)
def pytest_sessionstart(session: pytest.Session) -> None:
    global _COUNTER
    dest = os.environ.get(_ENV)
    if not dest:
        return
    worker = getattr(session.config, "workerinput", {}).get("workerid", "controller")
    _COUNTER = _Counter(Path(dest), worker)
    for module_name, attribute in _WRAP:
        try:
            module = __import__(module_name, fromlist=["_"])
        except ImportError:
            # A module this interpreter cannot see is NOT a failure of the run: the
            # absence is recorded so a reader does not read a missing layer as a layer
            # that was never called.
            _COUNTER.write(call="(unwrappable)", nodeid=f"{module_name}.{attribute}", depth=-1)
            continue
        original = getattr(module, attribute)
        _RESTORE.append((module, attribute, original))
        setattr(module, attribute, _shim(f"{module_name}.{attribute}", original))
        # **A POSITIVE RECORD OF WHAT WAS WRAPPED, because silence is not zero.**  A layer
        # absent from :data:`_WRAP` produces no lines, and a reducer reading no lines as
        # "that cache answered nothing" states the opposite of the truth -- which happened:
        # ``fresh`` was not on the list and the reduction reported "0 tree builds, the tree
        # was found on disk" off a capture that could not have seen a build either way.
        # So every wrap writes a row, and a reducer can tell an uninstrumented layer from
        # an instrumented one that was never called.
        _COUNTER.write(call="(wrapped)", nodeid=f"{module_name}.{attribute}", depth=-2)


def pytest_runtest_setup(item: pytest.Item) -> None:
    if _COUNTER is not None:
        _COUNTER.nodeid = item.nodeid


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    for module, attribute, original in _RESTORE:
        setattr(module, attribute, original)
    _RESTORE.clear()
    if _COUNTER is not None:
        _COUNTER.close()
