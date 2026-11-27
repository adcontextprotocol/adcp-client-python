#!/usr/bin/env python3
"""Print the three suites as a table, from the kept runs. No arguments needed.

    scripts/suites.py              the latest run of each suite
    scripts/suites.py --history    every kept run, oldest first, with the delta
    scripts/suites.py --files      the latest SDK run's failures grouped by file

**EVERY NUMBER CARRIES ITS DENOMINATOR AND ITS SCOPE, and that is the whole reason this
exists.** A run of one file reporting "1 failed" was quoted as the SDK suite's figure for
several turns; the suite was 44 of 19,328 and the file was 1 of 22. Both numbers were
true and one of them answered a question nobody asked. So no cell here prints a count
without the population it is out of, and the SCOPE column says whether the run was the
whole suite or a subset -- a subset row can never be read as a suite row.

Reads ``test-results/runs/`` and nothing else. The filenames carry the commit and the
clock, pytest's own JSON carries the outcomes, and there is no second tally.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "test-results" / "runs"

PYTEST = re.compile(
    r"(?:(?P<failed>\d+) failed)?[, ]*(?:(?P<passed>\d+) passed)?"
    r"[, ]*(?:(?P<skipped>\d+) skipped)?.*? in [\d.]+s"
)
EMISSION = re.compile(
    r"emission suite over (?P<subj>\d+) of (?P<tot>\d+) subjects: (?P<coll>\d+) collected.*?"
    r"(?P<failed>\d+) failed, (?P<passed>\d+) passed"
)
HARNESS = re.compile(
    r"verdicts over (?P<pairs>\d+) graded pairs: (?P<passed>\d+) pass, (?P<failed>\d+) not pass"
)

#: What a full run of each suite covers.  A run smaller than this is a SUBSET and is
#: labelled as one -- which is the column that was missing when a 22-test file was
#: reported as the suite.
FULL = {"sdk": "tests/", "emission": "108 subjects", "harness": "every graded pair"}


def read(path: Path) -> dict | None:
    """One run, as (failed, passed, total, scope), or ``None`` where it does not parse."""
    stamp = path.stem
    bits = stamp.split("-")
    when, sha, suite = bits[0] + "-" + bits[1], bits[2], bits[-1]
    dirty = "dirty" in stamp

    if suite == "harness":
        m = HARNESS.search(path.read_text(errors="replace"))
        if not m:
            return None
        return dict(when=when, sha=sha, suite=suite, dirty=dirty,
                    failed=int(m["failed"]), passed=int(m["passed"]),
                    total=int(m["pairs"]), scope="every graded pair", subset=False)

    text = path.read_text(errors="replace")
    if suite == "emission":
        m = EMISSION.search(text)
        if not m:
            return None
        return dict(when=when, sha=sha, suite=suite, dirty=dirty,
                    failed=int(m["failed"]), passed=int(m["passed"]),
                    total=int(m["failed"]) + int(m["passed"]),
                    scope=f'{m["subj"]} of {m["tot"]} subjects',
                    subset=m["subj"] != m["tot"])

    # a pytest run: prefer the JSON report, which states `collected` rather than implying it
    js = path.with_suffix(".json")
    if js.is_file():
        try:
            s = json.loads(js.read_text())["summary"]
            total = s.get("collected", 0)
            # **THE SCOPE IS THE FILES THE RUN COLLECTED, not the files that failed.**
            # Counting filenames in the text output answered "92 files" for a run of the
            # whole suite, because FAILED lines name files too -- the same shape of error
            # as reporting one file's count as the suite's.
            files = {t["nodeid"].split("::")[0]
                     for t in json.loads(js.read_text()).get("tests", [])}
            scope = ("tests/" if len(files) > 50
                     else next(iter(files)) if len(files) == 1
                     else f"{len(files)} files")
            return dict(when=when, sha=sha, suite=suite, dirty=dirty,
                        failed=s.get("failed", 0), passed=s.get("passed", 0),
                        total=total, scope=scope, subset=len(files) <= 50)
        except Exception:
            pass
    last = None
    for line in text.splitlines():
        if " passed" in line or " failed" in line:
            m = PYTEST.search(line)
            if m and (m["passed"] or m["failed"]):
                last = m
    if last is None:
        return None
    f, p = int(last["failed"] or 0), int(last["passed"] or 0)
    sk = int(last["skipped"] or 0)
    total = f + p + sk
    return dict(when=when, sha=sha, suite=suite, dirty=dirty, failed=f, passed=p,
                total=total, scope=_scope(text, total), subset=total < 10000)


def _scope(text: str, total: int) -> str:
    """What the run covered, where there is no JSON report to ask.

    **IT REFUSES TO INFER, and that is deliberate.** The first version counted
    ``tests/*.py`` strings in the captured output and answered "92 files" for a run of the
    whole suite, because every ``FAILED`` line names a file -- a count of the files that
    FAILED presented as the files that RAN. That is the same error as reporting one file's
    result as the suite's, in a tool written to make that error impossible.

    A run kept without its JSON report did not record its scope, so the row says so. Runs
    taken through ``scripts/suite.sh`` always have one.
    """
    return f"{total} tests, scope not recorded"


def rows() -> list[dict]:
    if not RUNS.is_dir():
        return []
    out = []
    for p in sorted(RUNS.iterdir()):
        if p.suffix in (".txt", ".tsv") and p.stem.count("-") >= 3:
            r = read(p)
            if r:
                out.append(r)
    return out


def table(rs: list[dict], deltas: bool = False) -> None:
    if not rs:
        print("no kept runs in test-results/runs/ -- run scripts/suite.sh <suite>")
        return
    head = f"{'when':<12} {'commit':<10} {'suite':<9} {'failed':>14}  {'passed':>7}  scope"
    print(head)
    print("-" * len(head))
    prev: dict[str, int] = {}
    for r in rs:
        of = f"{r['failed']} of {r['total']}"
        d = ""
        if deltas and r["suite"] in prev:
            n = r["failed"] - prev[r["suite"]]
            d = f" {n:+d}" if n else "  ="
        prev[r["suite"]] = r["failed"]
        flag = "!" if r["dirty"] else " "
        mark = "  (subset)" if r.get("subset") else ""
        print(f"{r['when']:<12} {r['sha']:<10}{flag}{r['suite']:<9} {of:>14}{d:<4} "
              f"{r['passed']:>7}  {r['scope']}{mark}")
    if any(r["dirty"] for r in rs):
        print("\n! = the working tree was dirty when the run was taken")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ or "")
    ap.add_argument("--history", action="store_true", help="every kept run, with deltas")
    ap.add_argument("--files", action="store_true",
                    help="the latest sdk run's failures grouped by file")
    args = ap.parse_args(argv)
    rs = rows()

    if args.files:
        sdk = [p for p in sorted(RUNS.glob("*-sdk.txt"))]
        if not sdk:
            print("no sdk run kept")
            return 0
        text = sdk[-1].read_text(errors="replace")
        by: dict[str, int] = {}
        for line in text.splitlines():
            if line.startswith("FAILED "):
                f = line[7:].split("::")[0]
                by[f] = by.get(f, 0) + 1
        print(f"{sdk[-1].name}\n")
        for f, n in sorted(by.items(), key=lambda kv: -kv[1]):
            print(f"  {n:>3}  {f}")
        print(f"\n  {sum(by.values()):>3}  total")
        return 0

    if args.history:
        table(rs, deltas=True)
        return 0

    # **THE LATEST RUN IS THE ONE WITH THE NEWEST TIMESTAMP, not the last filename.**
    # A backfilled run stamped at COPY time sorted after a run taken earlier at a newer
    # commit, so the table showed the stale row as current -- the same class of error the
    # naming exists to prevent, committed while building it.
    latest: dict[str, dict] = {}
    for r in sorted(rs, key=lambda r: r["when"]):
        latest[r["suite"]] = r
    table([latest[k] for k in ("harness", "emission", "sdk") if k in latest])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
