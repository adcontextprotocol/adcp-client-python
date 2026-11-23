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

#: How often ``VmRSS`` is attached to an event.  Every event would be one ``/proc`` read
#: per phase and 36,306 phases were recorded in the first full run, so it is sampled; the
#: PEAK does not depend on this number, because ``VmHWM`` is the kernel's own high-water
#: mark and is read at session end whatever the sampling did.
_RSS_EVERY = 250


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

    **AND PEAK RSS, BECAUSE THE SCHEDULER DECIDES HOW MANY COPIES OF A MEMO EXIST.**
    ``tests_emit/constructed.py`` holds a warmed ``witness.Construction`` ``functools.cache``d
    PER PROCESS, priced at ~660 MB by ``test_witness_applied.py``'s own docstring, and eight
    files read it.  Which scheduler runs decides how many workers build their own -- so a
    change of ``--dist`` is a change in peak memory, and on this box that is the binding
    constraint rather than a curiosity: ``journalctl -k`` recorded two 4 GB pytest workers
    OOM-killed on other lanes during the first full run here.  ``VmHWM`` is the kernel's own
    high-water mark, so it needs no sampling to be correct; ``VmRSS`` is sampled beside it
    every :data:`_RSS_EVERY` events so a reader can see WHEN the peak arrived.
    """

    def __init__(self, dest: Path, worker: str) -> None:
        self.worker = worker
        dest.mkdir(parents=True, exist_ok=True)
        self.path = dest / f"{worker}.jsonl"
        self.handle = self.path.open("w", encoding="utf-8", buffering=1)
        self.cpu = time.process_time()
        self.events = 0

    @staticmethod
    def _memory() -> dict[str, int]:
        """``VmRSS`` and ``VmHWM`` in kB, or ``{}`` where ``/proc`` does not answer.

        Read from ``/proc/self/status`` rather than through ``resource.getrusage``, because
        ``ru_maxrss`` is the peak and this needs BOTH the peak and the current value, and
        because a missing ``/proc`` must cost a blank rather than an exception inside a
        hook that every phase runs through.
        """
        out: dict[str, int] = {}
        try:
            with open("/proc/self/status", encoding="utf-8") as handle:
                for line in handle:
                    if line.startswith(("VmRSS:", "VmHWM:")):
                        out[line.split(":")[0].lower()] = int(line.split()[1])
                        if len(out) == 2:
                            break
        except (OSError, ValueError, IndexError):
            pass
        return out

    def write(self, **event: object) -> None:
        now = time.process_time()
        event["worker"] = self.worker
        event["cpu"] = round(now - self.cpu, 6)
        event["cpu_total"] = round(now, 6)
        self.events += 1
        if self.events % _RSS_EVERY == 0:
            event.update(self._memory())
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
    # **A NON-XDIST RUN IS NAMED BY ITS PID, because a sharded harness is MANY of them.**
    # `make emit-suite` runs one single-process pytest per subject file -- about 94 of them
    # under `xargs -P 6` -- and every one has no `workerinput`, so all 94 would have
    # written `controller.jsonl` and clobbered each other.  With the pid in the name the
    # same plugin instruments the xargs harness and an xdist run identically, which is what
    # makes the two comparable at all.
    worker = getattr(config, "workerinput", {}).get("workerid")
    if worker is None:
        # **AND THE xdist CONTROLLER IS NOT A SOLO RUN, which naming it one broke.**  The
        # controller has no ``workerinput`` either, so the first version of this called it
        # ``solo-<pid>`` -- and the reduction's de-duplication keys on the name
        # ``controller``, so it stopped recognising it and counted every phase TWICE (the
        # worker's copy and the controller's received copy).  Measured on the run that
        # caught it: utilisation 117 % of twelve workers, which is impossible and is the
        # only reason it was noticed.  ``numprocesses`` is what tells them apart: the
        # controller has it set and a solo run does not.
        parallel = getattr(config.option, "numprocesses", None)
        worker = "controller" if parallel else f"solo-{os.getpid()}"
    _RECORDER = _Recorder(Path(dest), worker)
    _RECORDER.write(e="configure", t=time.time(), pid=os.getpid())


def pytest_collection_finish(session: pytest.Session) -> None:
    """When this process finished COLLECTING, and how many items it holds.

    Collection is paid per process and is not a test's duration, so a suite whose cost
    is in module import shows up here and nowhere in ``--durations``.
    """
    if _RECORDER is not None:
        _RECORDER.write(
            e="collected", t=time.time(), items=len(session.items), **_RECORDER._memory()
        )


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
        _RECORDER.write(
            e="sessionfinish",
            t=time.time(),
            exitstatus=int(exitstatus),
            **_RECORDER._memory(),
        )
        _RECORDER.close()
