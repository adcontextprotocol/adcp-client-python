"""The RECORDER half of ``survey/suite_timing.py``: one JSONL line per phase, per worker.

Loaded with ``-p survey._suite_timing_plugin`` so that xdist's workers load it too -- a
worker is handed the controller's own argv, which is the only mechanism that reaches
every process without a ``conftest`` edit.  Underscore-prefixed so ``python -m survey``'s
glob does not list it as an instrument: it answers nothing on its own.

**WHY A PLUGIN AND NOT ``--durations``.**  ``--durations`` reports per-TEST CPU-ish
duration, sorted, with no worker and no wall clock.  ``--dist loadfile`` schedules a
FILE onto a worker, so the unit that bounds a run's wall clock is a file's span on its
worker -- which is ``max(stop) - min(start)`` over that file's phases and is not the sum
of its durations, because a file's tests can be interleaved with nothing (they are not,
under loadfile, but that has to be READ rather than assumed).  And the tail the operator
saw -- "99% for a long stretch" -- is a statement about how many workers were IDLE while
one file finished, which no per-test list can answer.

Every timestamp is ``time.time()``, not ``time.monotonic()``: the lines are reduced
ACROSS processes, and a monotonic clock has a different origin in each one.  pytest's own
``TestReport.start``/``.stop`` come from the same clock (``_pytest.timing.time``), so a
phase's interval and this module's session markers are directly comparable.

**NOTHING IS AGGREGATED HERE.**  The reduction lives in ``survey/suite_timing.py`` and
reads these files back, so a run's events survive the run and a second question about the
same run costs no second run -- which at 31 minutes a run is the whole point.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

#: Where the lines go, named by the instrument that starts the run.  Absent means the
#: plugin was loaded by hand; it then writes nothing and costs one ``getenv`` per phase.
_ENV = "ADCP_TIMING_EVENTS"


class _Recorder:
    """One open file per process, LINE buffered, holding this process's CPU clock too.

    Line buffered and not block buffered because a 31-minute run has to be readable
    WHILE it runs: a block-buffered worker's file sits empty for minutes and a reader
    cannot tell it from a worker that has not started, which is a failure mode this
    project has already paid for once (``ws send`` not submitting a prompt).

    :attr:`cpu` is the process's own CPU clock at the last event.  **It is here because
    this box is shared**: lanes run full suites beside each other, load average reached
    65 on 24 cores while this instrument was being written, and a wall-clock ranking
    taken under that load describes the box as much as the suite.  A phase's CPU delta
    does not.  ``process_time()`` excludes child processes and excludes sleep, so a
    phase that waits on the fresh-tree lock reads ~0 CPU against a large wall span --
    which is itself the finding, stated rather than averaged away.
    """

    def __init__(self, dest: Path, worker: str) -> None:
        self.worker = worker
        dest.mkdir(parents=True, exist_ok=True)
        self.path = dest / f"{worker}.jsonl"
        self.handle = self.path.open("w", encoding="utf-8", buffering=1)
        self.cpu = time.process_time()

    def write(self, **event: object) -> None:
        now = time.process_time()
        event["worker"] = self.worker
        event["cpu"] = round(now - self.cpu, 6)
        event["cpu_total"] = round(now, 6)
        self.cpu = now
        self.handle.write(json.dumps(event, separators=(",", ":")) + "\n")

    def close(self) -> None:
        try:
            self.handle.flush()
            self.handle.close()
        except OSError:
            pass


_RECORDER: _Recorder | None = None


def pytest_configure(config: pytest.Config) -> None:
    """Open this process's file, naming the process by its xdist worker id.

    ``workerinput`` is set by xdist in a worker and absent in the controller, which is
    how a line says which of the thirteen processes wrote it.  The controller runs no
    tests under xdist, so its file holds the session markers alone -- and those are what
    give the run's true wall clock, including the collection the workers each pay.
    """
    global _RECORDER
    dest = os.environ.get(_ENV)
    if not dest:
        return
    worker = getattr(config, "workerinput", {}).get("workerid", "controller")
    _RECORDER = _Recorder(Path(dest), worker)
    _RECORDER.write(e="configure", t=time.time(), pid=os.getpid())


def pytest_collection_finish(session: pytest.Session) -> None:
    """When this process finished COLLECTING, and how many items it holds.

    Collection is paid per process and is not a test's duration, so a suite whose cost
    is in module import shows up here and nowhere in ``--durations``.
    """
    if _RECORDER is not None:
        _RECORDER.write(e="collected", t=time.time(), items=len(session.items))


@pytest.hookimpl(trylast=True)
def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """One line per PHASE -- setup, call, teardown -- with its absolute interval.

    The phase split is not decoration: a per-file fixture that compiles the bundle lands
    in the ``setup`` of the file's FIRST test and in no ``call``, so a reduction that
    read ``call`` alone would attribute the cost to nothing.
    """
    if _RECORDER is None:
        return
    _RECORDER.write(
        e="phase",
        nodeid=report.nodeid,
        when=report.when,
        start=report.start,
        stop=report.stop,
        duration=report.duration,
        outcome=report.outcome,
    )


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if _RECORDER is not None:
        _RECORDER.write(e="sessionfinish", t=time.time(), exitstatus=int(exitstatus))
        _RECORDER.close()
