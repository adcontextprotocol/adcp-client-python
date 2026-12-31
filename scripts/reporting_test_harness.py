"""Run a reporting pytest gate in an audited private temporary directory.

Usage: python scripts/reporting_test_harness.py pytest tests/... -v -s -ra
The child inherits the normal process umask. Failed diagnostics remain under the
printed root until the runner/workspace is removed; no live artifact is deleted.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DATABASE_PER_WORKER = "ADCP_PG_DATABASE_PER_WORKER"
MAX_WORKERS = 4
SIDE_BY_SIDE_TESTS = frozenset(
    f"tests/conformance/reporting/test_reporting_status_{name}.py"
    for name in (
        "boundaries",
        "capabilities",
        "delivery",
        "identity",
        "incremental",
        "lifecycle",
        "migration",
        "period_close",
        "process_matrix",
        "projection_contract",
        "projection_reuse",
        "restatement_transactions",
        "revision_unreadable",
        "selector_epoch",
        "selector_pg",
        "service_surface",
        "waiver_rc6",
        "wire_contract",
    )
)


def gate_phases(arguments: list[str]) -> list[tuple[list[str], dict[str, str]]]:
    targets = [argument for argument in arguments if argument.startswith("tests/")]
    shared = [target for target in targets if target.partition("::")[0] in SIDE_BY_SIDE_TESTS]
    if not shared or any(argument.startswith(("-n", "--numprocesses")) for argument in arguments):
        return [(arguments, {})]
    options = [argument for argument in arguments if argument not in targets]
    alone = [target for target in targets if target not in shared]
    workers = str(min(MAX_WORKERS, os.cpu_count() or 1))
    phases = [
        (
            [*options, *shared, "-n", workers, "--dist", "worksteal"],
            {DATABASE_PER_WORKER: "1"},
        )
    ]
    if alone:
        phases.append(([*options, *alone], {}))
    return phases


def combined_status(statuses: list[int]) -> int:
    no_tests_collected = 5
    failed = next((status for status in statuses if status not in (0, no_tests_collected)), None)
    if failed is not None:
        return failed
    return 0 if 0 in statuses else no_tests_collected


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit("supply the pytest executable and gate arguments")
    root = Path(tempfile.mkdtemp(prefix="adcp-reporting-gate-")).resolve()
    root.chmod(0o700)
    parent = root / "suite"
    parent.mkdir(mode=0o700)
    ancestors = []
    for path in (parent, root, *root.parents):
        metadata = path.stat()
        mode = stat.S_IMODE(metadata.st_mode)
        if mode & 0o022 and not mode & stat.S_ISVTX:
            raise SystemExit(f"unsafe reporting harness ancestor: {path}")
        ancestors.append({"path": str(path), "mode": oct(mode), "uid": metadata.st_uid})
    mask = os.umask(0)
    os.umask(mask)
    phases = [
        ([*arguments, "--basetemp", str(parent / f"run{index or ''}")], settings)
        for index, (arguments, settings) in enumerate(gate_phases(sys.argv[1:]))
    ]
    print(
        json.dumps(
            {
                "reporting_harness": str(root),
                "umask": oct(mask),
                "ancestors": ancestors,
                "commands": [command for command, _ in phases],
            }
        ),
        flush=True,
    )
    started = time.monotonic()
    # Imported module-scoped packaging fixtures can build the same distribution
    # repeatedly. Reuse the existing fingerprint-verified cache within this
    # invocation's private root, separate from pytest's module cleanup trees.
    environment = os.environ.copy()
    environment.setdefault("ADCP_REPORTING_DISTRIBUTION", str(root / "distribution"))
    results = []
    for command, settings in phases:
        phase_started = time.monotonic()
        result = subprocess.run(command, check=False, env={**environment, **settings})
        results.append(
            {
                "exit_status": result.returncode,
                "runtime_seconds": round(time.monotonic() - phase_started, 3),
            }
        )
    exit_status = combined_status([result["exit_status"] for result in results])
    print(
        json.dumps(
            {
                "reporting_harness": str(root),
                "exit_status": exit_status,
                "runtime_seconds": round(time.monotonic() - started, 3),
                "phases": results,
            }
        ),
        flush=True,
    )
    return exit_status


if __name__ == "__main__":
    raise SystemExit(main())
