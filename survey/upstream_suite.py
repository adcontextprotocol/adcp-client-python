"""Upstream's own test suite, run against OUR surface and against THEIRS -- two runs.

**THIS IS THE INSTRUMENT ``adcp-client-python-d09d`` NEEDS AND DID NOT HAVE.**  That row's
figure is *"9,972 PASSED of upstream's 18,756"* -- a pass count from upstream's suite on
each side -- and the instrument recorded against it, ``survey/published_structures.py``,
answers a different question entirely (our 4,360 published words in 1,087 modules) and
produces no pass count at all.  ``adcp-client-python-d5yd`` calls that a WRONG INSTRUMENT
NAMED rather than an unmeasurable row, and this file is the answer to it.

**THE TWO SIDES ARE TWO RUNS OF ONE SUITE, and the only thing that differs is which
``adcp`` is on the path.**  That is what makes the pair comparable: identical test tree,
identical invocation, identical ``addopts`` from upstream's own ``pyproject.toml``.
``survey/structural_signature.py``'s recipe makes it possible at all --

    git archive 4ed0bce87 | tar -x -C $SCRATCH

-- because upstream 9.6.1 is in this repository, so "blocked on a wheel nobody had" was
never true.  **THE WHOLE COMMIT AND NOT ONLY ``src/adcp tests``**, which a first run
measured rather than assumed: with the narrow extraction their suite reported 81 collection
errors, of which 18 were ``No module named 'scripts'``, 11 a ``FileNotFoundError`` on a
fixture path outside ``tests/`` and 5 their ``examples``/``seller_agent`` -- artefacts of
the extraction and not facts about either surface.  A figure taken over those would have
been a figure about what was unpacked.

**AND ``PYTHONPATH`` IS WHAT DECIDES, WHICH IS CHECKED RATHER THAN ASSUMED.**  Upstream's
``[tool.pytest.ini_options]`` at that commit sets ``testpaths``, ``asyncio_mode``, markers
and ``addopts`` and **no** ``pythonpath`` -- pytest's own ``pythonpath`` ini would insert at
the FRONT of ``sys.path`` and beat the environment, which would silently make both runs the
same side.  This runner asserts the side it got by importing ``adcp`` in the child and
printing the file it resolved to, so a run that graded the wrong tree says so in its own
output instead of producing a plausible number.

Usage::

    git archive 4ed0bce87 | tar -x -C test-results/up
    ./.venv/bin/python survey/upstream_suite.py --upstream test-results/up \\
        --report test-results/upstream-suite.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def side(root: pathlib.Path, src: pathlib.Path, label: str, out: pathlib.Path) -> dict:
    """One run of upstream's suite with ``src`` as the ``adcp`` on the path.

    ``cwd`` is upstream's extracted root so their own ``pyproject.toml`` is the config --
    the ``addopts`` and ``asyncio_mode`` the baseline was measured under -- and the two
    report flags are added to BOTH sides, so what differs between the runs stays the one
    thing that is meant to.
    """
    which = subprocess.run(
        [sys.executable, "-c", "import adcp;print(adcp.__file__)"],
        capture_output=True, text=True, cwd=root,
        env={"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin"},
    )
    resolved = which.stdout.strip() or which.stderr.strip()[-200:]
    report = out / f"{label}.json"
    done = subprocess.run(
        [
            sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider",
            #: **COLLECTION ERRORS DO NOT ABORT THE SESSION, which is the difference between
            #: a figure and no figure.**  Without this, 81 of upstream's files fail to import
            #: against either surface and pytest exits having run NOTHING -- "collected
            #: 18,722, total 0".  The row's own recorded run reports 255 errored BESIDE 9,972
            #: passed, so tolerating them is what its invocation did too.  Applied to BOTH
            #: sides, so the one thing that differs between the runs stays the path.
            "--continue-on-collection-errors",
            "--json-report", f"--json-report-file={report}", "--timeout=300",
            "--timeout-method=thread", "-o", "cache_dir=/dev/null",
        ],
        capture_output=True, text=True, cwd=root,
        env={"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin", "HOME": str(out)},
    )
    tally: dict[str, int] = {}
    if report.exists():
        held = json.loads(report.read_text())
        tally = dict(held.get("summary", {}))
    return {
        "label": label,
        "adcp_resolved_to": resolved,
        "graded_the_intended_tree": str(src) in resolved,
        "summary": tally,
        "tail": done.stdout.strip().splitlines()[-1:] or done.stderr.strip().splitlines()[-3:],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="upstream_suite", description=__doc__)
    ap.add_argument("--upstream", type=pathlib.Path, required=True,
                    help="upstream's extracted root: src/adcp, tests and pyproject.toml")
    ap.add_argument("--ours", type=pathlib.Path, default=ROOT / "src",
                    help="our src/ directory; defaults to the checkout this script lives in")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "test-results" / "upstream-suite",
                    help="where the per-side json reports go")
    ap.add_argument("--report", type=pathlib.Path, help="where to write the pair as JSON")
    ap.add_argument("--only", choices=("ours", "upstream"), help="run one side only")
    ns = ap.parse_args(argv)
    #: **EVERY PATH IS MADE ABSOLUTE BEFORE IT IS HANDED TO A CHILD, and the first run of
    #: this file is why.**  The child runs with ``cwd`` set to upstream's extracted root, so
    #: a RELATIVE ``--upstream`` became a ``PYTHONPATH`` entry that did not exist from there
    #: -- and the entry simply did not resolve, so the editable ``.pth`` answered and the
    #: "upstream" run graded ``/srv/ws/adcp-client-python``, the shared checkout.  The guard
    #: below caught it; this is the repair.
    ns.upstream = ns.upstream.resolve()
    ns.ours = ns.ours.resolve()
    ns.out = ns.out.resolve()
    for needed in ("tests", "src/adcp", "pyproject.toml"):
        if not (ns.upstream / needed).exists():
            raise SystemExit(
                f"the upstream side holds no {needed}: {ns.upstream}\n"
                "  git archive 4ed0bce87 | tar -x -C <scratch>   (the WHOLE commit)"
            )
    ns.out.mkdir(parents=True, exist_ok=True)

    runs = []
    for label, src in (("ours", ns.ours), ("upstream", ns.upstream / "src")):
        if ns.only and ns.only != label:
            continue
        print(f"== {label}: PYTHONPATH={src}", flush=True)
        got = side(ns.upstream, src, label, ns.out)
        print(f"   adcp resolved to {got['adcp_resolved_to']}")
        if not got["graded_the_intended_tree"]:
            print("   !! THIS RUN DID NOT GRADE THE INTENDED TREE -- the figure below is not "
                  "about the side it names")
        print(f"   {got['summary']}")
        runs.append(got)

    if len(runs) == 2:
        a, b = runs[0]["summary"], runs[1]["summary"]
        print()
        print(f"{'':10} {'collected':>10} {'passed':>8} {'failed':>8} {'error':>7} {'skipped':>8}")
        for got in runs:
            s = got["summary"]
            print(f"{got['label']:10} {s.get('total', 0):10} {s.get('passed', 0):8} "
                  f"{s.get('failed', 0):8} {s.get('error', 0):7} {s.get('skipped', 0):8}")
        if b.get("passed"):
            print(f"\nours passes {a.get('passed', 0)} of upstream's {b.get('passed', 0)} "
                  f"({100 * a.get('passed', 0) / b['passed']:.0f}%), over "
                  f"{a.get('total', 0)} of {b.get('total', 0)} collected")
    if ns.report:
        ns.report.parent.mkdir(parents=True, exist_ok=True)
        ns.report.write_text(json.dumps({"upstream": str(ns.upstream), "runs": runs}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
