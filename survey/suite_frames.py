"""WHERE A RUNNING SUITE'S WORKERS ARE, sampled with ``py-spy`` and counted by FRAME.

    PYTHONPATH=.:src ./.venv/bin/python -m survey suite_frames --watch 2400 --label full-n12
    PYTHONPATH=.:src ./.venv/bin/python -m survey suite_frames --reduce <artifact dir>

**WHY THIS AND NOT ``py-spy record``.**  ``record`` attaches to ONE pid and writes a
flamegraph for it.  An xdist run is thirteen processes whose pids do not exist until the
run starts, whose work is scheduled per FILE, and whose pole may be a worker that has not
been spawned yet.  So this samples EVERY worker of this checkout's run on an interval and
keeps the raw stacks, which makes two questions answerable off one capture: *which frame
holds the wall clock* (counted over samples) and *which test was on the stack while it
did* (the test function is a frame, so it is in the same sample).

**A SAMPLE COUNT IS A REPEAT COUNT, AND THAT IS THE POINT.**  CLAUDE.md's rule is that a
figure needs a frame and a repeat count.  ``N samples at an I-second interval`` is
``N x I`` worker-seconds in that frame, which is the only honest way to price a frame
without instrumenting the code under it -- and it is attributable, because every sample
carries its worker and its test.

``py-spy`` needs ``ptrace``, and ``/proc/sys/kernel/yama/ptrace_scope`` is 1 on this box,
so a non-parent must ask for privilege: the dump is run under ``sudo -n``.  A box where
that is refused gets an empty capture and SAYS SO, rather than reporting a histogram over
no samples.

**IT NEVER STOPS THE RUN AND NEVER WRITES INTO IT.**  A dump is a read of another
process's stack; a failure to get one is recorded as a missed sample.  So this can be
started beside a run already in flight, which is how it is meant to be used.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

OUT = REPO / "test-results" / "suite-frames"

#: An xdist worker, by its argv: execnet gives every worker of every lane the same one.
#:
#: **SO THE ARGV CANNOT SAY WHOSE RUN IT IS, AND NEITHER CAN THE INTERPRETER PATH.**
#: Measured 2026-11-23, and it voided a capture: ``/srv/ws/wt-prof/.venv`` is a SYMLINK to
#: ``/srv/ws/adcp-client-python/.venv`` (the shared hardlink venv every worktree points
#: at), so a filter of ``str(venv.resolve()) in args`` matched all twelve workers of a
#: NEIGHBOURING lane's suite and none of this one's -- 658 samples of somebody else's
#: tests, which read as a plausible histogram.  The capture is kept at
#: ``test-results/suite-frames/VOID-wrong-lane-venv-symlink`` rather than deleted, because
#: a wrong measurement with its cause named is worth more than a gap.
#:
#: **THE PROCESS TREE IS WHAT ANSWERS IT.**  A worker is a CHILD of the ``pytest``
#: controller this instrument's run started, and a pid's parent is not shared with
#: anything.  So the controller is found first (:func:`_controller`) and the workers are
#: its children.
_WORKER = re.compile(r"-u -c import sys;exec\(eval\(sys\.stdin\.readline\(\)\)\)")

#: A py-spy dump's frame lines: ``    name (file.py:1234)``.
_FRAME = re.compile(r"^\s+(?P<fn>[^\s(]+) \((?P<where>[^)]+)\)$")

#: The thread header, which carries whether the thread holds the GIL and is RUNNING.
_THREAD = re.compile(r"^Thread (?P<tid>\d+) \((?P<state>[^)]*)\)")


def _processes() -> list[tuple[int, int, str]]:
    """``(pid, ppid, args)`` for every process, read once per sampling round."""
    done = subprocess.run(
        ["ps", "-eo", "pid,ppid,args"], capture_output=True, text=True, check=False
    )
    out = []
    for line in done.stdout.splitlines()[1:]:
        parts = line.split(maxsplit=2)
        if len(parts) == 3:
            try:
                out.append((int(parts[0]), int(parts[1]), parts[2]))
            except ValueError:
                pass
    return out


def _controller(marker: str) -> int | None:
    """The pid of the ``pytest`` controller whose argv carries ``marker``.

    ``marker`` is this checkout's own path as it appears in the run's ``--junitxml``
    argument, which is the one thing in an xdist run's argv that names a WORKTREE rather
    than the shared venv.  Where more than one matches -- two runs of the same lane -- the
    youngest wins, because that is the one a caller just started.
    """
    found = [
        pid
        for pid, _ppid, args in _processes()
        if marker in args and " -m pytest" in f" {args}" and "suite_frames" not in args
    ]
    return max(found) if found else None


def _workers(controller: int) -> list[int]:
    """Every execnet child of ``controller``: this run's workers and nobody else's."""
    return [
        pid
        for pid, ppid, args in _processes()
        if ppid == controller and _WORKER.search(args)
    ]


def _dump(pid: int) -> str:
    """One ``py-spy dump``, or ``""`` where the process is gone or ptrace is refused."""
    try:
        done = subprocess.run(
            ["sudo", "-n", "py-spy", "dump", "--pid", str(pid)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ""
    return done.stdout if done.returncode == 0 else ""


def _parse(text: str) -> list[dict[str, object]]:
    """A dump into one record per THREAD: its state and its frames, outermost last."""
    threads: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    for line in text.splitlines():
        header = _THREAD.match(line)
        if header:
            current = {"tid": header["tid"], "state": header["state"], "frames": []}
            threads.append(current)
            continue
        frame = _FRAME.match(line)
        if frame and current is not None:
            frames = current["frames"]
            assert isinstance(frames, list)
            frames.append(f"{frame['fn']} ({frame['where']})")
    return threads


def watch(label: str, seconds: float, interval: float, marker: str) -> int:
    """Sample every worker of ``marker``'s run every ``interval`` seconds, into JSONL.

    The controller is re-found every round rather than once: a sampler may be started
    before the run, and a controller that exits ends the capture instead of leaving it
    sampling whatever inherits the pid.
    """
    where = OUT / label
    where.mkdir(parents=True, exist_ok=True)
    path = where / "samples.jsonl"
    (where / "marker.txt").write_text(marker + "\n", encoding="utf-8")
    began = time.time()
    taken = missed = 0
    with path.open("a", encoding="utf-8", buffering=1) as handle:
        while time.time() - began < seconds:
            round_began = time.time()
            controller = _controller(marker)
            if controller is None:
                time.sleep(min(5.0, interval))
                continue
            for pid in _workers(controller):
                text = _dump(pid)
                if not text:
                    missed += 1
                    continue
                for thread in _parse(text):
                    taken += 1
                    handle.write(
                        json.dumps(
                            {"t": time.time(), "pid": pid, "controller": controller, **thread},
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
            slept = interval - (time.time() - round_began)
            if slept > 0:
                time.sleep(slept)
    print(f"   {taken} thread samples, {missed} missed, into {path}")
    if not taken:
        print("   NO SAMPLES AT ALL -- py-spy was refused, or no worker of this venv ran")
        return 1
    return reduce(where, interval)


def reduce(where: Path, interval: float) -> int:
    """Count frames over the samples: self (leaf) and cumulative (anywhere on a stack)."""
    path = where / "samples.jsonl"
    if not path.is_file():
        print(f"no samples at {path}")
        return 1
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    running = [r for r in rows if "active" in r.get("state", "")]
    leaf: collections.Counter[str] = collections.Counter()
    anywhere: collections.Counter[str] = collections.Counter()
    tests: collections.Counter[str] = collections.Counter()
    pairs: collections.Counter[tuple[str, str]] = collections.Counter()
    for row in running:
        frames = row["frames"]
        if not frames:
            continue
        leaf[frames[0]] += 1
        for frame in set(frames):
            anywhere[frame] += 1
        under = [f for f in frames if f.split(" (")[0].startswith("test_")]
        name = under[0] if under else "(no test frame)"
        tests[name] += 1
        pairs[(name, frames[0])] += 1

    def table(counter: collections.Counter[str], title: str, n: int = 30) -> list[str]:
        lines = [f"\n   {title}  ({len(running)} running samples at {interval:g} s = "
                 f"{len(running) * interval:.0f} worker-seconds)"]
        for frame, count in counter.most_common(n):
            lines.append(f"      {count * interval:8.0f} s  {count:5d} samples  {frame}")
        return lines

    out = []
    out += table(leaf, "SELF -- the frame that was EXECUTING")
    out += table(anywhere, "CUMULATIVE -- the frame was ON the stack")
    out += table(tests, "BY TEST -- which test function was below the frame")
    out.append("\n   TEST x LEAF -- the pair, which is the finding's frame and its owner")
    for (name, frame), count in pairs.most_common(30):
        out.append(f"      {count * interval:8.0f} s  {count:5d}  {name}\n"
                   f"                             {frame}")

    # **A LEAF WITH NO CALLER IS NOT A FINDING.**  ``iterencode`` and ``subschemas`` are
    # stdlib and compiler primitives: they are hot everywhere and name nothing to fix.
    # What is actionable is the nearest REPO-OWNED frame above them, so that is reported
    # per hot leaf rather than left for a reader to re-derive from the raw stacks.
    out.append("\n   CALLERS -- the nearest repository frame above each hot leaf")
    owned = ("codegen/", "survey/", "adcp/", "tests_emit", "test_")
    for frame, _count in leaf.most_common(12):
        above: collections.Counter[str] = collections.Counter()
        for row in running:
            frames = row["frames"]
            if not frames or frames[0] != frame:
                continue
            for higher in frames[1:]:
                if any(mark in higher for mark in owned):
                    above[higher] += 1
                    break
            else:
                above["(no repository frame above it)"] += 1
        out.append(f"      {_count * interval:8.0f} s  {frame}")
        for caller, count in above.most_common(4):
            out.append(f"               {count * interval:8.0f} s  <- {caller}")

    # **THE SAMPLES WITH NO TEST FRAME ARE A POPULATION, NOT A REMAINDER.**  A running
    # worker inside pytest with no ``test_*`` on its stack is in COLLECTION, in a FIXTURE,
    # or at PARAMETRIZE time -- and the suite's own documents say parametrize-time work is
    # a real cost here (``tests_emit/fresh.py``: "``graded()`` runs at PARAMETRIZE time").
    # So it is split by which pytest phase the stack is in.
    out.append("\n   NO TEST FRAME -- which pytest phase those samples are in")
    phases: collections.Counter[str] = collections.Counter()
    for row in running:
        frames = row["frames"]
        if any(f.split(" (")[0].startswith("test_") for f in frames):
            continue
        if any("pytest_collection" in f or "genitems" in f or "collect" in f for f in frames):
            phases["collection (module import, parametrize)"] += 1
        elif any("fixture" in f.lower() for f in frames):
            phases["a fixture"] += 1
        elif any("pytest_runtest" in f for f in frames):
            phases["inside runtest, below no test_ frame"] += 1
        else:
            phases["other"] += 1
    for phase, count in phases.most_common():
        out.append(f"      {count * interval:8.0f} s  {count:5d} samples  {phase}")
    text = "\n".join(out)
    (where / "frames.txt").write_text(text + "\n", encoding="utf-8")
    (where / "frames.json").write_text(
        json.dumps(
            {
                "interval_s": interval,
                "samples_running": len(running),
                "samples_total": len(rows),
                "self": leaf.most_common(200),
                "cumulative": anywhere.most_common(200),
                "by_test": tests.most_common(200),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(text)
    print(f"\n   {where / 'frames.txt'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--watch", type=float, default=None, help="sample for N seconds")
    parser.add_argument("--reduce", type=Path, default=None)
    parser.add_argument("--label", default="run")
    parser.add_argument("--interval", type=float, default=15.0)
    parser.add_argument(
        "--marker",
        default=str(REPO),
        help="a string of the run's argv that names THIS worktree (default: the repo path)",
    )
    args = parser.parse_args(argv)
    if args.reduce:
        return reduce(args.reduce, args.interval)
    if args.watch is None:
        parser.error("one of --watch or --reduce")
    return watch(args.label, args.watch, args.interval, args.marker)


if __name__ == "__main__":
    raise SystemExit(main())
