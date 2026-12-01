"""PER-FILE wall clock of a pytest run, the idle workers behind it, and the tail that bounds it.

    PYTHONPATH=.:src ./.venv/bin/python -m survey suite_timing --run tests_emit -n 12
    PYTHONPATH=.:src ./.venv/bin/python -m survey suite_timing --reduce <artifact dir>

**WHY PER-FILE AND NOT PER-TEST.**  ``--dist loadfile`` schedules a FILE onto a worker,
so the file is the scheduling unit and a file's span on its worker is what bounds the
run: a single slow file cannot be split, and once every other file is done it holds the
whole wall clock with twelve workers idle.  ``--durations`` reports per-test duration,
sorted, with no worker and no absolute time, so it cannot say which file ran LAST, how
many workers were idle while it did, or what the run would cost if it were split.  The
owner's instruction, 2026-11-23: *"reading the top of a --durations list and guessing is
not acceptable -- instrument it and write artifacts."*

**THREE NUMBERS, AND THEY ARE DIFFERENT NUMBERS.**

===================  =====================================================================
busy (CPU-seconds)   the sum of a file's phase durations -- what the work COSTS
span (wall)          ``max(stop) - min(start)`` over its phases -- what it OCCUPIES
critical path        the span of the file that finishes LAST, and the idleness behind it
===================  =====================================================================

A file can be cheap in busy and still bound the run by starting late; a file can be
expensive in busy and cost nothing in wall clock by running beside eleven others.  Both
rankings are written, because a fix aimed at the wrong one buys nothing.

**THE SCHEDULE BOUND IS COMPUTED, NOT ESTIMATED.**  ``--reduce`` replays the measured
per-file busy times onto N workers with longest-processing-time-first -- the schedule
``loadfile`` approximates -- and reports the makespan, then does it again with the
longest file SPLIT into its own tests.  The difference is what splitting that file is
worth, in seconds, before anyone writes the split.

Events come from ``survey/_suite_timing_plugin.py``, one JSONL file per worker, kept
under the artifact directory: a reduction re-reads them, so a second question about a
31-minute run costs no second run.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]

#: Where a run's events and tables go.  Under ``test-results/`` and never ``/tmp``:
#: CLAUDE.md's rule, and the reason is that nine figures reached the owner from heredocs
#: that left nothing behind.
OUT = REPO / "test-results" / "suite-timing"


def _events(where: Path) -> list[dict[str, Any]]:
    """Every line of every worker's file, in no particular order."""
    rows: list[dict[str, Any]] = []
    for path in sorted((where / "events").glob("*.jsonl")):
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        # A worker the kernel killed mid-line.  The partial line is the
                        # only thing lost; everything before it is a measurement.
                        pass
    return rows


def _merge(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Union of half-open intervals, so a worker's BUSY time is not double counted."""
    out: list[tuple[float, float]] = []
    for start, stop in sorted(intervals):
        if out and start <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], stop))
        else:
            out.append((start, stop))
    return out


def _lpt(weights: list[float], workers: int) -> float:
    """Makespan of longest-processing-time-first over ``weights`` on ``workers`` workers.

    The schedule ``--dist loadfile`` approximates: each unit goes to the least loaded
    worker, largest unit first.  It is a LOWER BOUND on what the real run can achieve
    with the same units, because the real scheduler does not sort -- so a saving this
    reports is the optimistic end, and that is said rather than implied.
    """
    if workers <= 0:
        return sum(weights)
    load = [0.0] * workers
    for weight in sorted(weights, reverse=True):
        least = min(range(workers), key=lambda i: load[i])
        load[least] += weight
    return max(load)


def _quiet() -> list[str]:
    """Every other ``pytest tests_emit`` on this box, as ``pid elapsed`` lines.

    **A TIMING RUN TAKEN THROUGH ANOTHER LANE'S RUN IS A CONTENTION FIGURE.**  The owner,
    2026-11-23, after three concurrent twelve-way runs: *"Three runs at -n 12 is 36 pytest
    workers competing for a box with far fewer cores, so every wall-clock number your
    plugin recorded in that window is a contention figure and not a cost figure."*  So the
    check is part of the instrument rather than part of the operator's memory, and it is
    reported rather than enforced: a caller who means to measure through a neighbour can,
    and the artifact will say so.
    """
    done = subprocess.run(
        ["ps", "-eo", "pid,etimes,args"], capture_output=True, text=True, check=False
    )
    out = []
    for line in done.stdout.splitlines():
        fields = line.split(maxsplit=2)
        if len(fields) < 3:
            continue
        args = fields[2]
        # **IT MUST BE A pytest PROCESS AND NOT A LINE THAT MENTIONS ONE.**  The first
        # spelling was ``"pytest" in line and "tests_emit" in line``, and on 2026-11-23 it
        # reported a neighbour that was a long-lived ``/bin/bash -c source
        # <shell-snapshot>`` from another lane whose command line merely CONTAINED the
        # words.  A quiet-box check that cries wolf is worse than none: the next operator
        # learns to ignore it, and then it is silent on the run that matters.
        if not args.startswith(("/bin/bash", "bash", "sh ", "/bin/sh")) and (
            " -m pytest" in f" {args}" or "/pytest" in args.split(maxsplit=1)[0]
        ):
            if "survey" not in args:
                out.append(" ".join(fields[:2]))
    return out


def _run(
    label: str,
    pytest_args: list[str],
    jobs: int,
    timeout: str,
    count_emits: bool,
    dist: str,
) -> Path:
    """Run pytest under the recorder and return the artifact directory.

    **``--dist`` IS A NAMED PARAMETER AND NOT A PASSTHROUGH, because a passthrough
    silently does the opposite of what it says.**  ``pytest_args`` is spliced in BEFORE
    this function's own flags and pytest's argparse takes the LAST occurrence, so
    ``--pytest-arg --dist --pytest-arg loadgroup`` was overridden by the ``--dist``
    below it -- and a matched pair invoked that way would have been two identical
    ``loadfile`` runs reported as a comparison.  Caught on 2026-11-23 before the second
    half started, by reading the argv this function BUILDS rather than the one the caller
    wrote.

    ``-p survey._suite_timing_plugin`` rather than a ``conftest`` entry, because a
    worker is handed the controller's argv and that is what reaches all thirteen
    processes.  ``--junitxml``/``--json-report-file`` are redirected INTO the artifact
    directory so this run's outcomes sit beside its timings and neither overwrites
    ``test-results/report.json``, which another reader may be holding.
    """
    where = OUT / label
    (where / "events").mkdir(parents=True, exist_ok=True)
    neighbours = _quiet()
    (where / "neighbours.txt").write_text(
        ("\n".join(neighbours) or "none: no other pytest tests_emit run on this box") + "\n",
        encoding="utf-8",
    )
    if neighbours:
        print(f"   WARNING: {len(neighbours)} other tests_emit run(s) up; wall will be contended")
        for line in neighbours:
            print(f"      {line}")
    argv = [
        sys.executable,
        "-m",
        "pytest",
        *pytest_args,
        "-n",
        str(jobs),
        "--dist",
        dist,
        "-p",
        "survey._suite_timing_plugin",
        *(("-p", "survey._emit_counting_plugin") if count_emits else ()),
        f"--timeout={timeout}",
        "--timeout-method=thread",
        f"--junitxml={where / 'junit.xml'}",
        f"--json-report-file={where / 'report.json'}",
        "-q",
    ]
    (where / "invocation.txt").write_text(" ".join(argv) + "\n", encoding="utf-8")
    began = time.time()
    # **THE BOX'S LOAD IS PART OF THE MEASUREMENT.**  Lanes of one epic run full suites
    # beside each other here; load average was 65 on 24 cores while this was written.  A
    # wall figure taken under that load describes the box as much as the suite, so the
    # load is sampled beside the run and written as an artifact -- a reader can then say
    # which half of a regression is contention instead of guessing.
    stop = threading.Event()

    def sample() -> None:
        with (where / "loadavg.tsv").open("w", encoding="utf-8", buffering=1) as handle:
            handle.write("t_rel\tload1\tload5\tmem_available_kb\n")
            while not stop.wait(15.0):
                one, five, _ = os.getloadavg()
                available = ""
                try:
                    for line in Path("/proc/meminfo").read_text().splitlines():
                        if line.startswith("MemAvailable:"):
                            available = line.split()[1]
                except OSError:
                    pass
                handle.write(f"{time.time() - began:.0f}\t{one:.2f}\t{five:.2f}\t{available}\n")

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    done = subprocess.run(
        argv,
        cwd=REPO,
        env={
            **os.environ,
            "ADCP_TIMING_EVENTS": str(where / "events"),
            **({"ADCP_EMIT_CALLS": str(where / "calls")} if count_emits else {}),
        },
        capture_output=True,
        text=True,
    )
    stop.set()
    sampler.join(timeout=20)
    (where / "pytest.out").write_text(done.stdout + done.stderr, encoding="utf-8")
    (where / "wall.json").write_text(
        json.dumps({"began": began, "ended": time.time(), "exit": done.returncode}, indent=2),
        encoding="utf-8",
    )
    print(f"   pytest exited {done.returncode} after {time.time() - began:.0f} s")
    print(f"   {where / 'pytest.out'}")
    return where


def reduce(where: Path, jobs: int, groups: list[str] | None = None) -> int:
    """Write the three tables and print the reading.  Reads events; runs nothing."""
    rows = _events(where)
    phases = [r for r in rows if r.get("e") == "phase"]
    if not phases:
        print(f"no phase events under {where / 'events'} -- was the plugin loaded?")
        return 1

    # **THE CONTROLLER RECEIVES EVERY WORKER'S REPORT, SO ITS PHASES ARE DUPLICATES.**
    # ``pytest_runtest_logreport`` fires in the worker that ran the test AND again in the
    # controller when the report arrives over execnet -- so a reduction that kept both
    # doubled every figure.  Measured on the smoke run: 21 tests over a 253 s span read
    # as 505 s of busy, which is impossible on one worker and was the whole of this bug.
    # The worker's copy is the measurement (its ``cpu`` is the CPU that actually ran);
    # the controller's is dropped wherever a worker wrote any phase at all.
    # **IDENTIFY THE CONTROLLER BY THE WORKERS' OWN PREFIX, not by its name.**  Matching
    # the literal ``"controller"`` broke the moment the plugin learned to name a
    # non-xdist process ``solo-<pid>`` -- the xdist controller has no ``workerinput``
    # either, so it was renamed too, the filter stopped recognising it, and every phase
    # was counted TWICE.  The giveaway was utilisation of 117 % of twelve workers.  A
    # ``gw``-prefixed name is xdist's own and cannot be anything else, so where any
    # exists the processes that are NOT one are controllers whatever they are called.
    if any(str(r["worker"]).startswith("gw") for r in phases):
        phases = [r for r in phases if str(r["worker"]).startswith("gw")]

    # ---- per worker -------------------------------------------------------------
    per_worker: dict[str, list[tuple[float, float]]] = collections.defaultdict(list)
    for row in phases:
        per_worker[row["worker"]].append((row["start"], row["stop"]))
    first = min(r["start"] for r in phases)
    last = max(r["stop"] for r in phases)
    # The CONTROLLER's own markers bound the run more honestly than the first test does:
    # collection and the fresh-tree binding happen before any phase exists.
    configures = [r["t"] for r in rows if r.get("e") == "configure"]
    finishes = [r["t"] for r in rows if r.get("e") == "sessionfinish"]
    session_first = min(configures) if configures else first
    session_last = max(finishes) if finishes else last
    collected = {r["worker"]: r for r in rows if r.get("e") == "collected"}

    # ---- per file ---------------------------------------------------------------
    files: dict[str, dict[str, Any]] = {}
    for row in phases:
        path = row["nodeid"].split("::", 1)[0]
        entry = files.setdefault(
            path,
            {
                "busy": 0.0,
                "start": row["start"],
                "stop": row["stop"],
                "tests": set(),
                "workers": set(),
                "setup": 0.0,
                "call": 0.0,
                "teardown": 0.0,
                "cpu": 0.0,
                "outcomes": collections.Counter(),
            },
        )
        entry["busy"] += row["duration"]
        entry["cpu"] += row.get("cpu", 0.0)
        entry["start"] = min(entry["start"], row["start"])
        entry["stop"] = max(entry["stop"], row["stop"])
        entry["tests"].add(row["nodeid"])
        entry["workers"].add(row["worker"])
        entry[row["when"]] += row["duration"]
        if row["when"] == "call":
            entry["outcomes"][row["outcome"]] += 1

    with (where / "per-file.tsv").open("w", encoding="utf-8") as handle:
        handle.write(
            "file\tspan_s\tbusy_s\tcpu_s\tsetup_s\tcall_s\tteardown_s\ttests\tworkers"
            "\tstart_rel\tstop_rel\n"
        )
        for path, entry in sorted(files.items(), key=lambda kv: -(kv[1]["stop"] - kv[1]["start"])):
            handle.write(
                f"{path}\t{entry['stop'] - entry['start']:.2f}\t{entry['busy']:.2f}"
                f"\t{entry['cpu']:.2f}"
                f"\t{entry['setup']:.2f}\t{entry['call']:.2f}\t{entry['teardown']:.2f}"
                f"\t{len(entry['tests'])}\t{','.join(sorted(entry['workers']))}"
                f"\t{entry['start'] - session_first:.2f}\t{entry['stop'] - session_first:.2f}\n"
            )

    with (where / "per-test.tsv").open("w", encoding="utf-8") as handle:
        handle.write("nodeid\twhen\tduration_s\tcpu_s\toutcome\tworker\tstart_rel\n")
        for row in sorted(phases, key=lambda r: -r["duration"]):
            handle.write(
                f"{row['nodeid']}\t{row['when']}\t{row['duration']:.3f}"
                f"\t{row.get('cpu', 0.0):.3f}\t{row['outcome']}"
                f"\t{row['worker']}\t{row['start'] - session_first:.2f}\n"
            )

    # **PEAK RSS PER WORKER, which is what decides whether a scheduler change is runnable.**
    # ``VmHWM`` is the kernel's high-water mark, so the figure is exact whatever the
    # sampling did, and it is per PROCESS -- which is the unit a memo cached with
    # ``functools.cache`` is multiplied by when the distribution changes.
    peak: dict[str, int] = {}
    for row in rows:
        if "vmhwm" in row:
            peak[row["worker"]] = max(peak.get(row["worker"], 0), int(row["vmhwm"]))

    with (where / "per-worker.tsv").open("w", encoding="utf-8") as handle:
        handle.write(
            "worker\tbusy_s\tcpu_s\tspan_s\tidle_s\tfiles\ttests\tcollect_rel\tpeak_rss_kb\n"
        )
        for worker, intervals in sorted(per_worker.items()):
            busy = sum(stop - start for start, stop in _merge(intervals))
            got = collected.get(worker, {})
            cpu = sum(r.get("cpu", 0.0) for r in phases if r["worker"] == worker)
            handle.write(
                f"{worker}\t{busy:.2f}\t{cpu:.2f}\t{session_last - session_first:.2f}"
                f"\t{session_last - session_first - busy:.2f}"
                f"\t{sum(1 for e in files.values() if worker in e['workers'])}"
                f"\t{len(intervals)}"
                f"\t{got.get('t', session_first) - session_first:.2f}"
                f"\t{peak.get(worker, 0)}\n"
            )

    # ---- the tail: how many workers were busy, as the run ends ------------------
    merged = {w: _merge(iv) for w, iv in per_worker.items()}

    def busy_at(when: float) -> int:
        return sum(
            1 for intervals in merged.values() if any(s <= when < e for s, e in intervals)
        )

    # Sample the last 20 minutes at 10-second resolution: enough to see a plateau of one.
    sampled = []
    step = 10.0
    when = max(session_first, session_last - 1200)
    while when < session_last:
        sampled.append((when - session_first, busy_at(when)))
        when += step
    with (where / "occupancy.tsv").open("w", encoding="utf-8") as handle:
        handle.write("t_rel\tworkers_busy\n")
        for t_rel, count in sampled:
            handle.write(f"{t_rel:.0f}\t{count}\n")

    # ---- the schedule bound -----------------------------------------------------
    busy_by_file = {p: e["busy"] for p, e in files.items()}
    worst = max(busy_by_file, key=lambda p: busy_by_file[p])
    as_is = _lpt(list(busy_by_file.values()), jobs)
    units = [v for p, v in busy_by_file.items() if p != worst]
    split = [r["duration"] for r in phases if r["nodeid"].split("::", 1)[0] == worst]
    if_split = _lpt(units + split, jobs)

    # **THE ``loadgroup`` PREDICTION, over the SAME measured units.**  ``--dist loadgroup``
    # keeps the tests of one ``xdist_group`` on one worker and distributes everything else
    # per TEST, as ``--dist load`` does.  So the schedule it would produce is an LPT over a
    # different partition of the very same durations -- one unit per named group, one unit
    # per ungrouped test -- and that is computable from this run without running it.
    #
    # The group files are NAMED BY THE CALLER and not detected here: a mark lives in a
    # source file and this module reads events, so guessing them would be the ad-hoc scan
    # CLAUDE.md forbids.  ``grep -n 'xdist_group(' tests_emit/*.py`` is the reading.
    grouped: dict[str, float] = collections.defaultdict(float)
    loose: list[float] = []
    for row in phases:
        path = row["nodeid"].split("::", 1)[0]
        if path in set(groups or ()):
            grouped[path] += row["duration"]
        else:
            loose.append(row["duration"])
    per_test = collections.defaultdict(float)
    for row in phases:
        if row["nodeid"].split("::", 1)[0] not in set(groups or ()):
            per_test[row["nodeid"]] += row["duration"]
    if_loadgroup = _lpt(list(grouped.values()) + list(per_test.values()), jobs)

    report = {
        "events_dir": str(where / "events"),
        "workers": len(per_worker),
        "jobs_requested": jobs,
        "files": len(files),
        "phases": len(phases),
        "tests": len({r["nodeid"] for r in phases}),
        "wall_session_s": session_last - session_first,
        "wall_first_to_last_phase_s": last - first,
        "busy_total_s": sum(r["duration"] for r in phases),
        "cpu_total_s": sum(r.get("cpu", 0.0) for r in phases),
        "wait_total_s": sum(e["busy"] - e["cpu"] for e in files.values()),
        "peak_rss_kb_max": max(peak.values()) if peak else None,
        "peak_rss_kb_sum": sum(peak.values()) if peak else None,
        "busy_longest_file_s": busy_by_file[worst],
        "longest_file": worst,
        "lpt_makespan_s": as_is,
        "lpt_makespan_if_longest_split_s": if_split,
        "lpt_makespan_if_loadgroup_s": if_loadgroup,
        "loadgroup_whole_units": sorted(groups or ()),
        "utilisation": sum(r["duration"] for r in phases)
        / max(1e-9, (session_last - session_first) * len(per_worker)),
    }
    (where / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"\n   {where}")
    print(
        f"   {report['tests']} tests in {report['files']} files on {report['workers']} processes"
    )
    print(f"   wall {report['wall_session_s']:.0f} s   busy {report['busy_total_s']:.0f} CPU-s")
    print(f"   utilisation {report['utilisation'] * 100:.0f}% of {jobs} workers")
    if peak:
        print(
            f"   peak RSS: {max(peak.values()) / 1048576:.2f} GiB worst worker, "
            f"{sum(peak.values()) / 1048576:.2f} GiB summed over {len(peak)} processes"
        )
    else:
        print("   peak RSS: not recorded (this run predates the VmHWM line)")
    print()

    print("   BY WALL SPAN -- what occupies the schedule")
    for path, entry in sorted(files.items(), key=lambda kv: -(kv[1]["stop"] - kv[1]["start"]))[:15]:
        print(
            f"      {entry['stop'] - entry['start']:8.1f} s span"
            f"  {entry['busy']:8.1f} s busy  {len(entry['tests']):5d} tests"
            f"  ends at {entry['stop'] - session_first:7.0f} s  {path}"
        )

    print("\n   BY BUSY -- what the work costs in wall seconds of a worker")
    for path, entry in sorted(files.items(), key=lambda kv: -kv[1]["busy"])[:15]:
        print(
            f"      {entry['busy']:8.1f} s busy  setup {entry['setup']:7.1f}"
            f"  call {entry['call']:7.1f}  {len(entry['tests']):5d} tests  {path}"
        )

    # **THE WAITING HALF, AND WHY IT IS A SEPARATE RANKING.**  ``busy`` is wall on a worker
    # and ``cpu`` is that process's own ``process_time``, so ``busy - cpu`` is everything
    # the worker was NOT computing: a subprocess it is waiting on, a lock, a read, and --
    # on a loaded box -- time the scheduler gave to somebody else.  Those two are conflated
    # and the ratio is what separates them: a file at 2x is the box, a file at 100x is not,
    # because descheduling can only inflate wall by the contention factor.  So the column
    # printed is the RATIO beside the difference, and a reader can tell which they have.
    print("\n   BY WAIT -- busy minus cpu: what the worker was NOT computing")
    waits = sorted(files.items(), key=lambda kv: -(kv[1]["busy"] - kv[1]["cpu"]))
    for path, entry in waits[:15]:
        wait = entry["busy"] - entry["cpu"]
        ratio = entry["busy"] / entry["cpu"] if entry["cpu"] > 1e-6 else float("inf")
        print(
            f"      {wait:8.1f} s wait  {entry['busy']:8.1f} busy / {entry['cpu']:7.1f} cpu"
            f"  = {ratio:6.1f}x  {len(entry['tests']):5d} tests  {path}"
        )
    total_wait = sum(e["busy"] - e["cpu"] for e in files.values())
    print(
        f"      {total_wait:8.1f} s of waiting in total, "
        f"{total_wait / max(1e-9, sum(e['busy'] for e in files.values())) * 100:.0f} % of all busy"
    )

    print("\n   BY CPU -- the same ranking with the box's contention removed")
    for path, entry in sorted(files.items(), key=lambda kv: -kv[1]["cpu"])[:15]:
        print(
            f"      {entry['cpu']:8.1f} s cpu  {entry['busy']:8.1f} s busy"
            f"  {len(entry['tests']):5d} tests  {path}"
        )

    print("\n   THE TAIL -- workers busy, last 20 minutes, 10 s resolution")
    runs: list[tuple[float, float, int]] = []
    for t_rel, count in sampled:
        if runs and runs[-1][2] == count:
            runs[-1] = (runs[-1][0], t_rel, count)
        else:
            runs.append((t_rel, t_rel, count))
    for start, stop, count in runs:
        if stop - start >= 20 or count <= 2:
            print(f"      {start:7.0f} .. {stop:7.0f} s   {count} busy")

    print("\n   LPT makespan over the SAME measured durations, under three partitions")
    print(f"      per FILE   (--dist loadfile, what ran)        {as_is:8.0f} s")
    print(f"      {Path(worst).name} split off          {if_split:8.0f} s")
    if groups:
        print(f"      per TEST but {len(set(groups))} xdist_group file(s) whole"
              f"        {if_loadgroup:8.0f} s   (--dist loadgroup)")
        for path in sorted(set(groups)):
            print(f"         whole: {path}  {grouped.get(path, 0.0):.0f} s")
    print(f"   measured wall                                {report['wall_session_s']:8.0f} s")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--run", nargs="*", default=None, help="pytest paths to run")
    parser.add_argument("--reduce", type=Path, default=None, help="an artifact dir to re-read")
    parser.add_argument("--label", default=None, help="artifact directory name")
    parser.add_argument("-n", "--jobs", type=int, default=12)
    parser.add_argument("--timeout", default="600")
    parser.add_argument(
        "--dist",
        default="loadfile",
        choices=("loadfile", "load", "loadgroup", "loadscope", "no"),
        help="xdist distribution mode; named here because a passthrough would be overridden",
    )
    parser.add_argument(
        "--group",
        action="append",
        default=[],
        dest="groups",
        help="a file whose tests carry an xdist_group mark, so loadgroup keeps it whole",
    )
    parser.add_argument("--pytest-arg", action="append", default=[], help="passed through")
    parser.add_argument(
        "--count-emits",
        action="store_true",
        help="also load survey._emit_counting_plugin, so one run answers both questions",
    )
    args = parser.parse_args(argv)

    if args.reduce:
        return reduce(args.reduce, args.jobs, args.groups)
    if args.run is None:
        parser.error("one of --run or --reduce")
    label = args.label or "run"
    where = _run(
        label,
        list(args.run) + list(args.pytest_arg),
        args.jobs,
        args.timeout,
        args.count_emits,
        args.dist,
    )
    out = reduce(where, args.jobs, args.groups)
    if args.count_emits:
        from survey import emit_calls

        emit_calls.reduce(where)
    return out


if __name__ == "__main__":
    raise SystemExit(main())
