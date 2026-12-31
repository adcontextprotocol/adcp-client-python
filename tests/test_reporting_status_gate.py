from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import reporting_test_harness as harness
from tests.conformance.reporting import _worker_database

ROOT = Path(__file__).resolve().parent.parent
STATUS_FILES = sorted(
    path.relative_to(ROOT).as_posix()
    for path in (ROOT / "tests/conformance/reporting").glob("test_reporting_status_*.py")
)
SIDE_BY_SIDE = "tests/conformance/reporting/test_reporting_status_migration.py"
ALONE = "tests/conformance/reporting/test_reporting_status_transactions.py"


def targets(arguments: list[str]) -> list[str]:
    return [argument for argument in arguments if argument.startswith("tests/")]


def test_status_gate_runs_every_file_exactly_once_with_every_option() -> None:
    phases = harness.gate_phases(["pytest", *STATUS_FILES, "-v", "-ra"])

    assert sorted(path for arguments, _ in phases for path in targets(arguments)) == STATUS_FILES
    assert all(arguments[:3] == ["pytest", "-v", "-ra"] for arguments, _ in phases)
    assert harness.SIDE_BY_SIDE_TESTS <= set(STATUS_FILES)


def test_harness_and_workers_agree_on_the_database_switch() -> None:
    assert harness.DATABASE_PER_WORKER == _worker_database.DATABASE_PER_WORKER


def test_only_independent_files_run_side_by_side_in_their_own_databases() -> None:
    (shared, shared_env), (alone, alone_env) = harness.gate_phases(["pytest", SIDE_BY_SIDE, ALONE])

    assert targets(shared) == [SIDE_BY_SIDE]
    assert shared[shared.index("--dist") + 1] == "worksteal"
    assert int(shared[shared.index("-n") + 1]) >= 1
    assert shared_env == {harness.DATABASE_PER_WORKER: "1"}
    assert targets(alone) == [ALONE]
    assert "-n" not in alone
    assert alone_env == {}


def test_an_unlisted_status_file_runs_alone() -> None:
    added = "tests/conformance/reporting/test_reporting_status_added_later.py"

    (_, _), (alone, _) = harness.gate_phases(["pytest", SIDE_BY_SIDE, added])

    assert targets(alone) == [added]


@pytest.mark.parametrize(
    "arguments",
    [
        ["pytest", "tests/conformance/reporting/test_reporting_notification_process_matrix.py"],
        ["pytest", SIDE_BY_SIDE, ALONE, "-n", "0"],
        ["python", "-m", "pytest", "tests/"],
    ],
)
def test_other_commands_are_left_as_given(arguments: list[str]) -> None:
    assert harness.gate_phases(arguments) == [(arguments, {})]


@pytest.mark.parametrize(
    "codes,expected",
    [((0, 0), 0), ((1, 0), 1), ((0, 2), 2), ((5, 0), 0), ((0, 5), 0), ((5, 5), 5)],
)
def test_harness_runs_every_phase_and_reports_the_first_failure(
    tmp_path: Path, codes: tuple[int, int], expected: int
) -> None:
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import json,os,sys\n"
        "shared = '-n' in sys.argv\n"
        "record = {'shared': shared, 'argv': sys.argv[1:],\n"
        f"    'per_worker': os.environ.get({harness.DATABASE_PER_WORKER!r})}}\n"
        f"open({str(tmp_path / 'calls.jsonl')!r}, 'a').write(json.dumps(record) + '\\n')\n"
        f"sys.exit({codes[0]} if shared else {codes[1]})\n"
    )
    environment = dict(os.environ, TMPDIR=str(tmp_path))
    environment.pop(harness.DATABASE_PER_WORKER, None)

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/reporting_test_harness.py"),
            sys.executable,
            str(probe),
            SIDE_BY_SIDE,
            ALONE,
        ],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
    )

    assert result.returncode == expected, result.stderr
    calls = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text().splitlines()]
    assert [(call["shared"], call["per_worker"]) for call in calls] == [(True, "1"), (False, None)]
    basetemps = [call["argv"][call["argv"].index("--basetemp") + 1] for call in calls]
    assert len(set(basetemps)) == 2
    footer = json.loads(result.stdout.splitlines()[-1])
    assert footer["exit_status"] == expected
    assert [phase["exit_status"] for phase in footer["phases"]] == list(codes)
