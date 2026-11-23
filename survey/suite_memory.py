"""WHAT HOLDS A WORKER'S MEMORY AT ITS PEAK, attributed by the ALLOCATOR and not by ``ps``.

    PYTHONPATH=.:src ./.venv/bin/python -m survey suite_memory --run <a test file>
    PYTHONPATH=.:src ./.venv/bin/python -m survey suite_memory --reduce <artifact dir>

**THE QUESTION, measured into existence by the kernel rather than by us.**  Two emit-suite
workers were OOM-killed on 2026-11-23 and the kernel printed their resident size:
``anon-rss:4016964kB`` and ``anon-rss:3776372kB`` -- **3.83 and 3.60 GiB per worker**.
``tests_emit/constructed.py``'s warmed ``whole()`` is priced at ~660 MB by
``test_witness_applied.py``'s own docstring, and ``survey/suite_timing.py`` measured
collection at a uniform **0.52 GiB** per worker.  So roughly **3 GiB per worker is
unaccounted for by anything the suite documents**, and that is what this instrument is
for.

**WHY ``memray`` AND NOT A SAMPLER.**  ``ps`` and ``/proc`` give a TOTAL: they say a worker
holds 3.8 GiB and cannot say what holds it.  The owner's instruction, 2026-11-23: *"memray
is importable and is the right tool for allocation attribution -- profile one worker
running the longest file and report the top allocators by retained size.  Do not sample
with ps; attribute with the allocator."*  ``get_high_watermark_allocation_records`` is
exactly that: the allocations that were LIVE at the high-water mark, with the Python stack
that made each one, so the bytes have an owner and the owner has a line number.

**THE TARGET IS CHOSEN BY THE CENSUS AND NOT BY SIZE.**
``survey/_emit_counting_plugin.py`` found that ``compiled.compiled`` is ``functools.cache``d
per process and NOTHING EVICTS, so a worker retains one ``Emitted`` per distinct
``(bundle, population)`` it ever asks for.  Measured over one run: ``test_emit.py`` asks
for five (1,059 / 988 / 7 / 3 / 1 documents) and
``test_a_patch_set_reaches_the_tree.py`` asks for two NEAR-FULL ones -- the patched bundle
at 1,059 and the published bundle at 1,054.  The second is the better profile subject
because it reaches two whole compiles in TWO TESTS, so the measurement is minutes rather
than the pole file's hours under an allocator's overhead.

**IT PROFILES ONE PROCESS AND SAYS SO.**  ``memray`` traces the interpreter it starts, so
the run is single-process (no ``-n``): what it measures is ONE worker's composition, which
is the question.  The number of workers is `suite_timing`'s to answer, and multiplying the
two is the reader's job -- stated here because a per-worker figure read as a whole-run
figure is a twelvefold error.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "suite-memory"

#: A frame worth naming in the report.  Everything else is rolled up to the nearest one
#: ABOVE it, because ``dict.__setitem__`` holding 2 GiB names nothing a reader can act on.
_OWNED = ("codegen/", "tests_emit/", "survey/", "src/adcp/", "/adcp/")


def _run(label: str, pytest_args: list[str], native: bool, timeout: int) -> Path:
    """Run one pytest process under ``memray`` and return the artifact directory.

    ``--trace-python-allocators`` so that Python-level allocations are attributed to the
    Python frame that made them rather than to the arena that served them.  ``--native`` is
    OPTIONAL and off by default: it attributes C frames too -- which matters here, because
    ``pydantic-core`` and the JSON codecs are where a schema graph actually lives -- but it
    multiplies the capture and the overhead, so it is a second run and not the first.
    """
    where = OUT / label
    where.mkdir(parents=True, exist_ok=True)
    capture = where / "capture.bin"
    capture.unlink(missing_ok=True)
    argv = [
        sys.executable,
        "-m",
        "memray",
        "run",
        "--trace-python-allocators",
        *(("--native",) if native else ()),
        "-o",
        str(capture),
        "-m",
        "pytest",
        *pytest_args,
        "-p",
        "no:cacheprovider",
        "--timeout=0",
        "-q",
    ]
    (where / "invocation.txt").write_text(" ".join(argv) + "\n", encoding="utf-8")
    began = time.time()
    done = subprocess.run(
        argv, cwd=REPO, capture_output=True, text=True, timeout=timeout, check=False
    )
    (where / "pytest.out").write_text(done.stdout + done.stderr, encoding="utf-8")
    print(f"   memray+pytest exited {done.returncode} after {time.time() - began:.0f} s")
    if capture.exists():
        print(f"   {capture}  ({capture.stat().st_size / 1048576:.0f} MiB capture)")
    else:
        print("   NO CAPTURE WRITTEN -- read pytest.out")
    return where


def _owner(stack: list[tuple[str, str, int]]) -> str:
    """The nearest repository frame on ``stack``, innermost first, or the leaf.

    A leaf of ``dict.__setitem__`` or ``json.loads`` is true and useless; the frame a
    reader can change is the first one in this tree.  Where there is none -- an allocation
    made entirely inside a dependency -- the leaf is reported AS the leaf, labelled, rather
    than attributed to whatever repository frame happens to be furthest up.
    """
    for function, filename, lineno in stack:
        if any(mark in filename for mark in _OWNED):
            rel = filename
            for mark in ("/srv/ws/wt-prof/", "/srv/ws/adcp-client-python/"):
                rel = rel.replace(mark, "")
            return f"{function} ({rel}:{lineno})"
    if stack:
        function, filename, lineno = stack[0]
        return f"[dependency] {function} ({Path(filename).name}:{lineno})"
    return "[no python stack]"


def reduce(where: Path, top: int) -> int:
    """Aggregate the high-water-mark records by owning frame and print the reading."""
    import memray

    capture = where / "capture.bin"
    if not capture.is_file():
        print(f"no capture at {capture}")
        return 1
    reader = memray.FileReader(str(capture))
    meta = reader.metadata
    by_owner: collections.Counter[str] = collections.Counter()
    counts: collections.Counter[str] = collections.Counter()
    total = 0
    for record in reader.get_high_watermark_allocation_records(merge_threads=True):
        stack = list(record.stack_trace())
        by_owner[_owner(stack)] += record.size
        counts[_owner(stack)] += record.n_allocations
        total += record.size

    peak = getattr(meta, "peak_memory", 0) or 0
    gib = 1073741824
    print(f"\n   {where}")
    print(f"   peak memory as memray measured it   {peak / gib:.2f} GiB")
    print(f"   live bytes attributed at that peak  {total / gib:.2f} GiB")
    print(f"   distinct owning frames              {len(by_owner)}\n")
    print(f"   TOP {top} OWNERS BY RETAINED SIZE AT THE PEAK")
    for owner, size in by_owner.most_common(top):
        print(f"      {size / gib:7.3f} GiB  {counts[owner]:>12,d} allocs  {owner}")

    rows = [
        {"owner": owner, "retained_bytes": size, "allocations": counts[owner]}
        for owner, size in by_owner.most_common()
    ]
    (where / "owners.json").write_text(
        json.dumps(
            {
                "peak_memory_bytes": peak,
                "attributed_bytes": total,
                "command": list(getattr(meta, "command_line", "").split()),
                "owners": rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    with (where / "owners.tsv").open("w", encoding="utf-8") as handle:
        handle.write("retained_bytes\tretained_gib\tallocations\towner\n")
        for row in rows:
            handle.write(
                f"{row['retained_bytes']}\t{row['retained_bytes'] / 1073741824:.4f}"
                f"\t{row['allocations']}\t{row['owner']}\n"
            )
    print(f"\n   {where / 'owners.tsv'}")
    return 0


#: **THE RETAINED COST OF ONE ``Emitted``, measured as a CHILD PROGRAM.**
#:
#: ``survey/emit_calls.py`` found that ``compiled.compiled`` is ``functools.cache``d with
#: nothing evicting, so a worker retains one ``Emitted`` per distinct
#: ``(bundle, population)`` it ever asks for -- five in the worst worker of one run.
#: Turning "five instead of two" into GiB needs the retained size of ONE, and no profile
#: of a test file gives it: a file that holds two near-full populations peaks at 1.33 GiB,
#: and 1.33 / 2 is the arithmetic of a reader who did not look.
#:
#: So this asks for each population IN TURN in one process and reads ``VmRSS``/``VmHWM``
#: between asks.  Every ask is a hit on the warm disk store, so what it measures is the
#: cost of HOLDING one -- an unpickle and the graph it leaves behind -- and not the cost of
#: compiling it.  A child program rather than an import, so the parent's own interpreter
#: contributes nothing to the figures.
_POPULATIONS = """\
import json, sys

import fresh
from compiled import compiled

from codegen import bundle


def mem():
    out = {}
    with open("/proc/self/status", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith(("VmRSS:", "VmHWM:")):
                out[line.split(":")[0].lower()] = int(line.split()[1])
    return out


# NAMED populations only, each resolvable from this tree, because a document count is not
# a population: two sets of 1,059 names would read the same and key differently.
asks = [
    ("fresh.population() -- the patched bundle's portable set", fresh.BUNDLE, fresh.population()),
    (
        "the PUBLISHED bundle's portable set",
        fresh.PUBLISHED,
        sorted(bundle.portable(fresh.PUBLISHED)),
    ),
    ("one document", fresh.BUNDLE, fresh.population()[:1]),
]
rows = [{"stage": "before any ask", **mem()}]
held = []
for label, where, population in asks:
    held.append(compiled(where, population))
    rows.append({"stage": label, "documents": len(population), **mem()})
print(json.dumps(rows))
"""


def populations(label: str, timeout: int) -> int:
    """Run :data:`_POPULATIONS` and report the RSS each retained population costs."""
    where = OUT / label
    where.mkdir(parents=True, exist_ok=True)
    roots = (str(REPO), str(REPO / "src"), str(REPO / "tests_emit"))
    done = subprocess.run(
        [sys.executable, "-c", _POPULATIONS],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(roots)},
        check=False,
    )
    (where / "populations.out").write_text(done.stdout + done.stderr, encoding="utf-8")
    try:
        rows = json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(f"   the child produced no reading; see {where / 'populations.out'}")
        return 1
    (where / "populations.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    mib = 1024
    print(f"\n   {where}")
    print("   RSS AFTER EACH RETAINED POPULATION, one process, every ask a warm-store hit")
    previous = None
    for row in rows:
        delta = "" if previous is None else f"  (+{(row['vmrss'] - previous) / mib:7.1f} MiB)"
        print(
            f"      VmRSS {row['vmrss'] / mib:8.1f} MiB   VmHWM {row['vmhwm'] / mib:8.1f} MiB"
            f"{delta}   {row['stage']}"
        )
        previous = row["vmrss"]
    # **A BIG DELTA IS A CACHE MISS, NOT A RETENTION COST, and the two must not be summed.**
    # Measured 2026-11-23: the two near-full populations cost +80.2 and +79.9 MiB each --
    # warm-store hits, so the delta is the unpickled graph and nothing else -- while the
    # one-document ask cost **+1,350.6 MiB**, because that population was absent from the
    # store and the process COMPILED it.  A reader summing the three would conclude a
    # retained Emitted costs half a gigabyte; it costs eighty megabytes, and the 1.35 GiB
    # is the compiler's own working set for one walk.  So anything far above the near-full
    # figure is flagged rather than left for arithmetic.
    deltas = [
        (row["stage"], (row["vmrss"] - rows[i]["vmrss"]) / mib)
        for i, row in enumerate(rows[1:])
    ]
    typical = min((d for _s, d in deltas), default=0.0)
    for stage, delta in deltas:
        if typical > 0 and delta > 4 * typical:
            print(
                f"\n   NOTE: {stage!r} cost {delta:.0f} MiB against a typical"
                f" {typical:.0f} MiB -- that is a cache MISS that compiled in-process,"
                "\n   not the cost of retaining a result.  Do not sum it with the others."
            )
    if len(rows) > 2:
        print(
            f"\n   so RETAINING one near-full population costs about {typical:.0f} MiB,"
            "\n   which is what an LRU can save per evicted entry -- and against a"
            "\n   4.35 GiB worst worker that is a few per cent, not the memory story."
        )
    print(f"\n   {where / 'populations.json'}")
    return 0


def watch(label: str, pattern: str, seconds: float, interval: float) -> int:
    """Sample the CONCURRENT resident demand of every process matching ``pattern``.

    **PEAK-PER-PROCESS IS NOT CONCURRENT DEMAND, and summing high-water marks overstates
    it.**  ``VmHWM`` is a per-process maximum over that process's whole life, so adding the
    marks of 107 sequential subjects answers a question nobody asked.  What decides whether
    a concurrency knob is safe is how much is resident AT ONCE, which only a sampler can
    say.

    Written for `make emit-suite`, which is ``xargs -P EMIT_JOBS`` over one single-process
    pytest per subject and therefore has no xdist worker to read ``VmHWM`` from.  It
    records the live process count, their summed RSS, and the box's ``MemAvailable``
    beside them -- because the figure that matters is not the suite's demand alone but the
    headroom it leaves on a box that has reached global OOM.
    """
    where = OUT / label
    where.mkdir(parents=True, exist_ok=True)
    path = where / "concurrent-rss.tsv"
    began = time.time()
    peak = (0.0, 0, 0.0)
    with path.open("w", encoding="utf-8", buffering=1) as handle:
        handle.write("t_rel\tprocesses\tsum_rss_kb\tmem_available_kb\n")
        while time.time() - began < seconds:
            done = subprocess.run(
                ["ps", "-eo", "rss,args"], capture_output=True, text=True, check=False
            )
            total = 0
            count = 0
            for line in done.stdout.splitlines()[1:]:
                head, _, args = line.strip().partition(" ")
                if pattern in args and "ps -eo" not in args:
                    try:
                        total += int(head)
                    except ValueError:
                        continue
                    count += 1
            available = 0
            try:
                for line in Path("/proc/meminfo").read_text().splitlines():
                    if line.startswith("MemAvailable:"):
                        available = int(line.split()[1])
                        break
            except OSError:
                pass
            handle.write(
                f"{time.time() - began:.0f}\t{count}\t{total}\t{available}\n"
            )
            if total > peak[0]:
                peak = (total, count, available)
            time.sleep(interval)
    print(f"   peak concurrent RSS {peak[0] / 1048576:.2f} GiB over {peak[1]} processes, "
          f"MemAvailable then {peak[2] / 1048576:.2f} GiB")
    print(f"   {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--run", nargs="*", default=None, help="pytest paths/args")
    parser.add_argument("--reduce", type=Path, default=None)
    parser.add_argument("--label", default="run")
    parser.add_argument("--native", action="store_true", help="attribute C frames too")
    parser.add_argument("--top", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=5400)
    parser.add_argument("--watch", type=float, default=None, help="sample concurrent RSS for N s")
    parser.add_argument("--pattern", default="-m pytest tests_emit", help="argv substring to sum")
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument(
        "--populations",
        action="store_true",
        help="measure the RSS one retained compile costs, population by population",
    )
    args = parser.parse_args(argv)
    if args.populations:
        return populations(args.label, args.timeout)
    if args.watch is not None:
        return watch(args.label, args.pattern, args.watch, args.interval)
    if args.reduce:
        return reduce(args.reduce, args.top)
    if args.run is None:
        parser.error("one of --run or --reduce")
    os.environ.setdefault("PYTHONPATH", f"{REPO}:{REPO / 'src'}:{REPO / 'tests_emit'}")
    return reduce(_run(args.label, list(args.run), args.native, args.timeout), args.top)


if __name__ == "__main__":
    raise SystemExit(main())
