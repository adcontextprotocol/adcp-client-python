"""HOW MANY TIMES ONE SUITE RUN COMPILES THE BUNDLE, which layer answered, and who asked.

    PYTHONPATH=.:src ./.venv/bin/python -m survey emit_calls --run tests_emit -n 12
    PYTHONPATH=.:src ./.venv/bin/python -m survey emit_calls --reduce <artifact dir>

**THE QUESTION, in the owner's words, 2026-11-23:** *"Several clauses in this suite run a
FULL EMIT of the bundle … so a per-test or per-file emit repeated across 123 files would
dominate everything.  Measure whether the emit is shared, per-file, or per-test, and how
many times it happens in one suite run.  That is the first number I want."*

A static read of the call sites cannot answer it.  There are three caches between a test
and a compile -- ``tests_emit/compiled.py`` (per process, then on disk),
``tests_emit/fresh.py`` (the emitted TREE on disk) and ``codegen/store.py`` (§1's
bundle-wide census on disk) -- and which one answered decides whether a call cost 97
seconds or a directory stat.  So ``survey/_emit_counting_plugin.py`` counts the calls as
they happen and this module reads the lines back.

**THE THREE READINGS IT WRITES, and they are different questions:**

* **by LAYER** -- how many asks each layer took and how many got through it.  An
  ``emit.emit`` at depth 0 is a call site that went round the cache entirely; at depth 1
  under a ``compiled`` it is that cache MISSING.
* **by POPULATION SIZE** -- a one-document emit and a 1,054-document emit are both one
  call and are not the same cost.  The histogram is over the documents asked for.
* **by TEST** -- the nodeid that was running, so a cost has an owner and a repeat count.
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
from typing import Any

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "test-results" / "emit-calls"


def _rows(where: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted((where / "calls").glob("*.jsonl")):
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    return rows


def _run(label: str, pytest_args: list[str], jobs: int, timeout: str) -> Path:
    where = OUT / label
    (where / "calls").mkdir(parents=True, exist_ok=True)
    argv = [
        sys.executable,
        "-m",
        "pytest",
        *pytest_args,
        "-n",
        str(jobs),
        "--dist",
        "loadfile",
        "-p",
        "survey._emit_counting_plugin",
        f"--timeout={timeout}",
        "--timeout-method=thread",
        f"--junitxml={where / 'junit.xml'}",
        f"--json-report-file={where / 'report.json'}",
        "-q",
    ]
    (where / "invocation.txt").write_text(" ".join(argv) + "\n", encoding="utf-8")
    began = time.time()
    done = subprocess.run(
        argv,
        cwd=REPO,
        env={**os.environ, "ADCP_EMIT_CALLS": str(where / "calls")},
        capture_output=True,
        text=True,
    )
    (where / "pytest.out").write_text(done.stdout + done.stderr, encoding="utf-8")
    print(f"   pytest exited {done.returncode} after {time.time() - began:.0f} s")
    return where


def reduce(where: Path) -> int:
    rows = _rows(where)
    calls = [r for r in rows if r.get("depth", -1) >= 0]
    if not calls:
        print(f"no calls recorded under {where / 'calls'}")
        return 1

    print(f"\n   {where}")
    print(f"   {len(calls)} compiler calls over {len({r['worker'] for r in calls})} processes\n")

    print("   BY LAYER -- asks, and how much wall each layer's asks cost")
    by_layer: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for row in calls:
        by_layer[row["call"]].append(row)
    for layer, got in sorted(by_layer.items(), key=lambda kv: -sum(r["wall"] for r in kv[1])):
        outer = [r for r in got if r["depth"] == 0]
        print(
            f"      {layer:24s} {len(got):5d} calls  {sum(r['wall'] for r in got):9.1f} s wall"
            f"  {sum(r['cpu'] for r in got):9.1f} s cpu"
            f"   ({len(outer)} at depth 0)"
        )

    emits = by_layer.get("codegen.emit.emit", [])
    bypassing = [r for r in emits if r["depth"] == 0]
    # **DEPTH 1 IS A MISS; DEPTH 2 IS §1's CENSUS RECURSION AND IS NOT.**  An ``emit`` two
    # wrapped frames deep ran under ``store.held`` under an outer ``emit`` -- the
    # domain-collision repetition -- and counting it as a cache miss turned 4 misses into
    # 39 and a 98.6 % hit rate into 86.7 %.
    misses = [r for r in emits if r["depth"] == 1]
    nested = [r for r in emits if r["depth"] >= 2]
    asks = by_layer.get("compiled.compiled", [])
    big = [r for r in emits if (r["documents"] or 0) >= 500]
    print(f"\n   FULL-POPULATION EMITS (>= 500 documents): {len(big)}")
    print(
        f"      {sum(1 for r in big if r['depth'] == 0)} of them at depth 0, i.e. round"
        f" tests_emit/compiled.py entirely, over"
        f" {len({r['nodeid'] for r in big if r['depth'] == 0})} tests"
    )
    print(f"      they cost {sum(r['wall'] for r in big):.0f} s wall,"
          f" {sum(r['cpu'] for r in big):.0f} s cpu")
    print(f"\n   tests_emit/compiled.py: {len(asks)} asks, {len(misses)} missed"
          f"  -> {100 * (len(asks) - len(misses)) / max(1, len(asks)):.1f} % hit,"
          f" {sum(r['wall'] for r in asks) / max(1, len(asks)):.2f} s per ask")
    print(f"   emits that went round it entirely: {len(bypassing)} at depth 0")
    print(f"   emits that are §1 census rounds inside an outer emit: {len(nested)} at depth >= 2")
    wrapped = {r["nodeid"] for r in rows if r.get("call") == "(wrapped)"}
    if "fresh._build" not in wrapped:
        print(
            "   tests_emit/fresh.py: NOT INSTRUMENTED IN THIS CAPTURE -- this run predates"
            "\n      the fresh._build wrap, so it says nothing about the tree layer."
            " Silence is not zero."
        )
    else:
        builds = by_layer.get("fresh._build", [])
        print(
            f"   tests_emit/fresh.py: {len(builds)} tree build(s) -- "
            + ("the materialised tree was found on disk" if not builds else "a cold key")
        )

    print("\n   EMITS BY POPULATION SIZE")
    buckets: collections.Counter[str] = collections.Counter()
    cost: collections.Counter[str] = collections.Counter()
    for row in emits:
        n = row["documents"]
        band = (
            "unknown"
            if n is None
            else "1"
            if n == 1
            else "2-9"
            if n < 10
            else "10-99"
            if n < 100
            else "100-499"
            if n < 500
            else "500+"
        )
        buckets[band] += 1
        cost[band] += row["wall"]
    for band in ("1", "2-9", "10-99", "100-499", "500+", "unknown"):
        if buckets[band]:
            print(f"      {band:>8s} documents  {buckets[band]:5d} emits  {cost[band]:9.1f} s wall")

    print("\n   THE 25 MOST EXPENSIVE SINGLE CALLS")
    for row in sorted(calls, key=lambda r: -r["wall"])[:25]:
        print(
            f"      {row['wall']:8.1f} s  {row['cpu']:8.1f} cpu  {str(row['documents']):>6s} docs"
            f"  depth {row['depth']}  {row['call']}\n           {row['nodeid']}"
        )

    print("\n   BY TEST -- total compiler wall, with the call count")
    per_test: collections.Counter[str] = collections.Counter()
    counts: collections.Counter[str] = collections.Counter()
    for row in calls:
        per_test[row["nodeid"]] += row["wall"]
        counts[row["nodeid"]] += 1
    for nodeid, wall in per_test.most_common(25):
        print(f"      {wall:8.1f} s  {counts[nodeid]:4d} calls  {nodeid}")

    print("\n   BY FILE -- the same, summed to the scheduling unit")
    per_file: collections.Counter[str] = collections.Counter()
    file_calls: collections.Counter[str] = collections.Counter()
    for row in calls:
        path = row["nodeid"].split("::", 1)[0]
        per_file[path] += row["wall"]
        file_calls[path] += 1
    for path, wall in per_file.most_common(25):
        print(f"      {wall:8.1f} s  {file_calls[path]:4d} calls  {path}")

    with (where / "by-call.tsv").open("w", encoding="utf-8") as handle:
        handle.write("call\tdepth\tdocuments\twall_s\tcpu_s\tworker\tnodeid\n")
        for row in sorted(calls, key=lambda r: -r["wall"]):
            handle.write(
                f"{row['call']}\t{row['depth']}\t{row['documents']}\t{row['wall']:.3f}"
                f"\t{row['cpu']:.3f}\t{row['worker']}\t{row['nodeid']}\n"
            )
    (where / "summary.json").write_text(
        json.dumps(
            {
                "calls": len(calls),
                "processes": len({r["worker"] for r in calls}),
                "by_layer": {
                    layer: {
                        "calls": len(got),
                        "wall_s": round(sum(r["wall"] for r in got), 2),
                        "cpu_s": round(sum(r["cpu"] for r in got), 2),
                        "at_depth_0": sum(1 for r in got if r["depth"] == 0),
                    }
                    for layer, got in by_layer.items()
                },
                "full_population_emits": sum(1 for r in emits if (r["documents"] or 0) >= 500),
                "emits_bypassing_the_cache": len(bypassing),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n   {where / 'by-call.tsv'}")
    return 0


def replay_lru(where: Path, sizes: list[int]) -> int:
    """Replay the measured ask sequence against an LRU of each size, and COUNT the misses.

    **A REPLAY AND NOT A MODEL.**  Every ``compiled.compiled`` ask is recorded with its
    worker, its timestamp and its key, so the sequence each process actually performed is
    on disk.  Simulating an LRU over that sequence is arithmetic, not a prediction, and it
    needs no run -- which is the whole reason the calls were kept rather than summarised.

    **AND AN IN-PROCESS MISS IS NOT A RECOMPILE, which is the correction this mode
    exists to make.**  ``tests_emit/compiled.py`` has TWO layers: ``functools.cache`` in
    the process and a pickle on disk under the same key.  Evicting from the first leaves
    the second, so a miss costs a 76 MB ``pickle.loads`` and not a 97 s compile -- the
    measured figure is **0.58 s per ask** over 293 asks of one run, which includes the
    hits.  An LRU is therefore far cheaper than "a recompile per eviction" implies, and
    saying otherwise would have argued against the right repair.

    The disk entry can only be absent if the prune dropped it (12 hours untouched), which
    a run that just asked for it cannot have done.
    """
    rows = _rows(where)
    asks = [r for r in rows if r.get("call") == "compiled.compiled" and r.get("depth", -1) >= 0]
    if not asks:
        print(f"no compiled() asks recorded under {where / 'calls'}")
        return 1
    per_worker: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for row in sorted(asks, key=lambda r: r["t"]):
        per_worker[row["worker"]].append(row)
    per_ask = sum(r["wall"] for r in asks) / len(asks)

    print(f"\n   {where}")
    print(f"   {len(asks)} compiled() asks over {len(per_worker)} processes")
    print(f"   measured cost of an ask, hits included: {per_ask:.2f} s\n")
    print("   LRU SIZE   extra misses   est. extra wall   peak distinct keys held")
    out = {}
    for size in sizes:
        extra = 0
        worst_held = 0
        for _worker, sequence in per_worker.items():
            held: list[tuple[Any, Any]] = []
            seen: set[tuple[Any, Any]] = set()
            for row in sequence:
                key = (row["first"], row["documents"])
                if key in held:
                    held.remove(key)
                    held.append(key)
                    continue
                # Unbounded today: a key asked once is retained for the process's life, so
                # a repeat ask is free.  Under an LRU it is a miss only if it was EVICTED.
                if key in seen:
                    extra += 1
                seen.add(key)
                held.append(key)
                if size and len(held) > size:
                    held.pop(0)
                worst_held = max(worst_held, len(held))
        out[size] = extra
        label = "unbounded" if not size else str(size)
        print(
            f"   {label:>9s}   {extra:12d}   {extra * per_ask:13.1f} s   {worst_held:11d}"
        )
    (where / "lru-replay.json").write_text(
        json.dumps({"per_ask_s": per_ask, "asks": len(asks), "extra_misses": out}, indent=2),
        encoding="utf-8",
    )
    print(f"\n   {where / 'lru-replay.json'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--run", nargs="*", default=None)
    parser.add_argument("--reduce", type=Path, default=None)
    parser.add_argument("--label", default="run")
    parser.add_argument("-n", "--jobs", type=int, default=12)
    parser.add_argument("--timeout", default="600")
    parser.add_argument(
        "--lru",
        nargs="*",
        type=int,
        default=None,
        help="replay the recorded ask sequence against an LRU of each size (0 = unbounded)",
    )
    args = parser.parse_args(argv)
    if args.lru is not None and args.reduce:
        return replay_lru(args.reduce, args.lru or [0, 1, 2, 3])
    if args.reduce:
        return reduce(args.reduce)
    if args.run is None:
        parser.error("one of --run or --reduce")
    return reduce(_run(args.label, list(args.run), args.jobs, args.timeout))


if __name__ == "__main__":
    raise SystemExit(main())
