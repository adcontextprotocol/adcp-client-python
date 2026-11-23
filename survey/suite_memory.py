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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--run", nargs="*", default=None, help="pytest paths/args")
    parser.add_argument("--reduce", type=Path, default=None)
    parser.add_argument("--label", default="run")
    parser.add_argument("--native", action="store_true", help="attribute C frames too")
    parser.add_argument("--top", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=5400)
    args = parser.parse_args(argv)
    if args.reduce:
        return reduce(args.reduce, args.top)
    if args.run is None:
        parser.error("one of --run or --reduce")
    os.environ.setdefault("PYTHONPATH", f"{REPO}:{REPO / 'src'}:{REPO / 'tests_emit'}")
    return reduce(_run(args.label, list(args.run), args.native, args.timeout), args.top)


if __name__ == "__main__":
    raise SystemExit(main())
