"""The release gate requires a companion on PyPI that installs *and works* with the release."""

from __future__ import annotations

import subprocess
import sys
import types
import zipfile
from pathlib import Path
from typing import Any

import pytest
from packaging.requirements import Requirement
from packaging.version import Version

from scripts import check_companion_releases as gate

_PROJECT = "https://pypi.org/pypi/adcp-reporting-storage/json"
_ADCP = "https://pypi.org/pypi/adcp/json"


def _release(requirement: str | None) -> dict[str, Any]:
    requires = ["psycopg>=3; extra == 'pg'"] + ([requirement] if requirement else [])
    return {"info": {"requires_dist": requires}}


def _fetch(
    releases: dict[str, tuple[str | None, bool]], adcp: dict[str, bool] | None = None
) -> gate.Fetch:
    data: dict[str, Any] = {
        _PROJECT: {
            "releases": {version: [{"yanked": yanked}] for version, (_, yanked) in releases.items()}
        },
        _ADCP: {
            "releases": {version: [{"yanked": yanked}] for version, yanked in (adcp or {}).items()}
        },
    }
    for version, (requirement, _) in releases.items():
        data[f"https://pypi.org/pypi/adcp-reporting-storage/{version}/json"] = _release(requirement)
    return lambda url: data.get(url)


def test_missing_companion_blocks_the_release() -> None:
    assert gate.main(["9.0.0"], fetch=lambda url: None) == 1


def test_compatible_companion_beta_allows_the_release() -> None:
    fetch = _fetch({"0.1.0b4": ("adcp>=9.0.0,<10", False)})
    assert gate.compatible_release("adcp-reporting-storage", Version("9.1.0"), fetch) == "0.1.0b4"
    assert gate.main(["9.1.0"], fetch=fetch) == 0


def test_a_new_adcp_major_needs_a_companion_that_accepts_it() -> None:
    fetch = _fetch({"0.1.0b4": ("adcp>=9.0.0,<10", False)})
    assert gate.main(["10.0.0"], fetch=fetch) == 1


def test_prerelease_adcp_versions_match_a_prerelease_floor() -> None:
    fetch = _fetch({"0.1.0b1": ("adcp>=9.0.0b4,<10", False)})
    assert gate.compatible_release("adcp-reporting-storage", Version("9.0.0b5"), fetch)


@pytest.mark.parametrize(
    "releases",
    [
        {"0.1.0b4": ("adcp>=9.0.0,<10", True)},
        {"0.1.0b4": (None, False)},
        {"0.1.0b4": ("adcp>=9.2.0,<10", False)},
    ],
    ids=["yanked", "no-adcp-requirement", "floor-above"],
)
def test_unusable_companion_releases_do_not_count(
    releases: dict[str, tuple[str | None, bool]],
) -> None:
    assert gate.main(["9.1.0"], fetch=_fetch(releases)) == 1


def test_newest_compatible_release_is_reported() -> None:
    fetch = _fetch(
        {
            "0.1.0b1": ("adcp>=9.0.0b4,<10", False),
            "0.2.0": ("adcp>=10,<11", False),
            "0.1.0b4": ("adcp>=9.0.0,<10", False),
        }
    )
    assert gate.compatible_release("adcp-reporting-storage", Version("9.1.0"), fetch) == "0.1.0b4"


# -- the built distribution must work with the published companion (#1763) ----


class _Runner:
    """A fake subprocess: records the commands, scripts the smoke's verdict."""

    def __init__(self, smoke_returncode: int = 0, install_returncode: int = 0) -> None:
        self.commands: list[list[str]] = []
        self.smoke_returncode = smoke_returncode
        self.install_returncode = install_returncode

    def __call__(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        self.commands.append(command)
        if command[-1].endswith("companion_smoke.py"):
            return subprocess.CompletedProcess(
                command,
                self.smoke_returncode,
                stdout="smoke stdout\n",
                stderr="" if self.smoke_returncode == 0 else "storage contract 2 vs 1",
            )
        if "install" in command:
            return subprocess.CompletedProcess(command, self.install_returncode, "", "pip failed")
        return subprocess.CompletedProcess(command, 0, "", "")

    def installed(self) -> list[str]:
        """The requirements of the install step, without the installer's own options."""
        for command in self.commands:
            if "install" not in command:
                continue
            arguments = iter(command[command.index("install") + 1 :])
            requirements = []
            for item in arguments:
                if item == "--python":
                    next(arguments)  # the interpreter path
                elif not item.startswith("-"):
                    requirements.append(item)
            return requirements
        return []

    def smoked(self) -> int:
        return sum(1 for command in self.commands if command[-1].endswith("companion_smoke.py"))


def test_the_range_compatible_companion_is_smoked_with_the_built_adcp(tmp_path: Path) -> None:
    dist = tmp_path / "adcp-10.0.0b6-py3-none-any.whl"
    dist.touch()
    fetch = _fetch({"0.2.0b1": ("adcp>=10.0.0b4,<11", False)})
    runner = _Runner()
    assert gate.main(["10.0.0b6", "--dist", str(dist)], fetch=fetch, run=runner) == 0
    assert runner.installed() == [str(dist), "adcp-reporting-storage[pg]==0.2.0b1"]
    assert runner.smoked() == 1
    assert all("-I" in command for command in runner.commands if command[-1].endswith(".py"))


def test_a_companion_that_installs_but_does_not_work_blocks_the_release(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The #1763 pair: range-compatible, contract-incompatible."""
    dist = tmp_path / "adcp-10.0.0b4-py3-none-any.whl"
    dist.touch()
    fetch = _fetch({"0.2.0b0": ("adcp>=9.0.0,<11", False)})
    assert gate.main(["10.0.0b4", "--dist", str(dist)], fetch=fetch, run=_Runner(1)) == 1
    err = capsys.readouterr().err
    assert "storage contract 2 vs 1" in err
    assert "does not work with the published adcp-reporting-storage 0.2.0b0" in err


def test_a_smoke_environment_that_cannot_install_is_a_failing_gate(tmp_path: Path) -> None:
    dist = tmp_path / "adcp-10.0.0b6-py3-none-any.whl"
    dist.touch()
    fetch = _fetch({"0.2.0b1": ("adcp>=10.0.0b4,<11", False)})
    runner = _Runner(install_returncode=1)
    assert gate.main(["10.0.0b6", "--dist", str(dist)], fetch=fetch, run=runner) == 1
    assert runner.smoked() == 0


def test_without_a_built_distribution_only_the_range_is_checked() -> None:
    runner = _Runner(1)
    fetch = _fetch({"0.2.0b0": ("adcp>=9.0.0,<11", False)})
    assert gate.main(["10.0.0b5"], fetch=fetch, run=runner) == 0
    assert runner.commands == []


def _storage_wheel(path: Path, requirement: str, contract: int | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as wheel:
        wheel.writestr(
            "adcp_reporting_storage-0.2.0b1.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: adcp-reporting-storage\nVersion: 0.2.0b1\n"
            f"Requires-Dist: {requirement}\nRequires-Dist: psycopg>=3; extra == 'pg'\n",
        )
        if contract is not None:
            wheel.writestr(gate.STORAGE_CONTRACT_MODULE, f"STORAGE_CONTRACT = {contract}\n")
    return path


def test_the_built_companion_is_smoked_with_the_oldest_and_newest_accepted_adcp(
    tmp_path: Path,
) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b1-py3-none-any.whl", "adcp<11,>=10.0.0b4"
    )
    assert gate.wheel_adcp_requirement(dist) == Requirement("adcp<11,>=10.0.0b4")
    fetch = _fetch(
        {}, adcp={"10.0.0b3": False, "10.0.0b4": False, "10.0.0b5": False, "9.4.0": False}
    )
    assert gate.accepted_adcp_releases(Requirement("adcp>=10.0.0b4,<11"), fetch) == [
        "10.0.0b4",
        "10.0.0b5",
    ]
    runner = _Runner()
    assert (
        gate.main(
            ["--package", "adcp-reporting-storage", "--dist", str(dist)], fetch=fetch, run=runner
        )
        == 0
    )
    assert runner.smoked() == 2
    installs = [c for c in runner.commands if "install" in c]
    assert [c[-2] for c in installs] == ["adcp==10.0.0b4", "adcp==10.0.0b5"]
    assert all(c[-1] == f"{dist}[pg]" for c in installs)


def test_a_companion_whose_floor_admits_an_adcp_it_fails_with_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b1-py3-none-any.whl", "adcp>=9.0.0,<11"
    )
    fetch = _fetch({}, adcp={"9.3.1": False, "10.0.0b4": False})
    assert (
        gate.main(
            ["--package", "adcp-reporting-storage", "--dist", str(dist)],
            fetch=fetch,
            run=_Runner(1),
        )
        == 1
    )
    assert "Raise the floor" in capsys.readouterr().err


def test_a_companion_with_no_published_adcp_in_range_is_refused(tmp_path: Path) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.3.0-py3-none-any.whl", "adcp>=11,<12"
    )
    fetch = _fetch({}, adcp={"10.0.0b5": False})
    assert (
        gate.main(
            ["--package", "adcp-reporting-storage", "--dist", str(dist)], fetch=fetch, run=_Runner()
        )
        == 1
    )


# -- a storage contract bump releases both packages from one commit (#1947) ----


def _adcp_wheel(path: Path, version: str, name: str = "adcp") -> Path:
    with zipfile.ZipFile(path, "w") as wheel:
        wheel.writestr(
            f"{name.replace('-', '_')}-{version}.dist-info/METADATA",
            f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n",
        )
    return path


def _storage_gate(dist: Path, *extra: str) -> list[str]:
    return ["--package", "adcp-reporting-storage", "--dist", str(dist), *extra]


def test_an_unpublished_floor_is_smoked_with_the_same_commit_adcp(tmp_path: Path) -> None:
    """Storage 0.2.0b5 floors at adcp 10.0.0b24, which waits on that storage."""
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b5-py3-none-any.whl", "adcp<11,>=10.0.0b24"
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.0.0b24-py3-none-any.whl", "10.0.0b24")
    fetch = _fetch({}, adcp={"10.0.0b4": False, "10.0.0b23": False})
    runner = _Runner()
    assert gate.main(_storage_gate(dist, "--adcp-dist", str(adcp)), fetch=fetch, run=runner) == 0
    assert runner.smoked() == 1
    assert runner.installed() == [str(adcp), f"{dist}[pg]"]


def test_an_unpublished_floor_whose_same_commit_smoke_fails_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b5-py3-none-any.whl", "adcp<11,>=10.0.0b24"
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.0.0b24-py3-none-any.whl", "10.0.0b24")
    fetch = _fetch({}, adcp={"10.0.0b23": False})
    args = _storage_gate(dist, "--adcp-dist", str(adcp))
    assert gate.main(args, fetch=fetch, run=_Runner(1)) == 1
    assert "built from this release commit" in capsys.readouterr().err


def test_an_unpublished_floor_without_a_same_commit_adcp_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b5-py3-none-any.whl", "adcp<11,>=10.0.0b24"
    )
    fetch = _fetch({}, adcp={"10.0.0b23": False})
    runner = _Runner()
    assert gate.main(_storage_gate(dist), fetch=fetch, run=runner) == 1
    assert runner.commands == []
    assert "adcp 10.0.0b24" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("filename", "version", "name"),
    [
        ("adcp-10.0.0b23-py3-none-any.whl", "10.0.0b23", "adcp"),
        ("adcp-11.0.0-py3-none-any.whl", "11.0.0", "adcp"),
        (
            "adcp_reporting_storage-10.0.0b24-py3-none-any.whl",
            "10.0.0b24",
            "adcp-reporting-storage",
        ),
    ],
    ids=["older-commit", "outside-the-range", "not-adcp"],
)
def test_a_same_commit_wheel_the_requirement_does_not_accept_is_refused(
    tmp_path: Path, filename: str, version: str, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b5-py3-none-any.whl", "adcp<11,>=10.0.0b24", 3
    )
    adcp = _adcp_wheel(tmp_path / filename, version, name)
    fetch = _fetch({}, adcp={"10.0.0b23": False})
    runner = _Runner()
    sources = _ReleaseSources({"10.0.0b24": 3})
    args = _storage_gate(dist, "--adcp-dist", str(adcp))
    assert gate.main(args, fetch=fetch, run=runner, release_source=sources) == 1
    assert runner.commands == []
    assert sources.asked == []
    assert "is not published" in capsys.readouterr().err


# -- a later adcp release PR merged before the storage of its contract (#2160) --


class _ReleaseSources:
    """Fake release tags: the storage contract each tagged adcp version declares."""

    def __init__(self, contracts: dict[str, int | None]) -> None:
        self.contracts = {Version(version): value for version, value in contracts.items()}
        self.asked: list[tuple[Version, str]] = []

    def __call__(self, version: Version, path: str) -> str | None:
        self.asked.append((version, path))
        if version not in self.contracts:
            return None  # no release tag
        contract = self.contracts[version]
        if contract is None:
            return '"""predates the declaration"""\n'
        return (
            f"__all__ = ['REPORTING_STORAGE_CONTRACT']\n\nREPORTING_STORAGE_CONTRACT = {contract}\n"
        )


def test_a_later_same_commit_adcp_is_smoked_when_the_floor_declares_the_contract(
    tmp_path: Path,
) -> None:
    """adcp 10.6.1 merged before any storage of contract 6 published: b35 still releases."""
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b35-py3-none-any.whl", "adcp<11,>=10.6.0", 6
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.6.1-py3-none-any.whl", "10.6.1")
    fetch = _fetch({}, adcp={"10.5.1": False})
    runner = _Runner()
    sources = _ReleaseSources({"10.5.1": 5, "10.6.0": 6})
    args = _storage_gate(dist, "--adcp-dist", str(adcp))
    assert gate.main(args, fetch=fetch, run=runner, release_source=sources) == 0
    assert sources.asked == [(Version("10.6.0"), gate.ADCP_CONTRACT_SOURCE)]
    assert runner.smoked() == 1
    assert runner.installed() == [str(adcp), f"{dist}[pg]"]


def test_the_same_commit_floor_never_reads_a_release_tag(tmp_path: Path) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b33-py3-none-any.whl", "adcp<11,>=10.6.0", 6
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.6.0-py3-none-any.whl", "10.6.0")
    sources = _ReleaseSources({})
    args = _storage_gate(dist, "--adcp-dist", str(adcp))
    fetch = _fetch({}, adcp={"10.5.1": False})
    assert gate.main(args, fetch=fetch, run=_Runner(), release_source=sources) == 0
    assert sources.asked == []


@pytest.mark.parametrize(
    ("tags", "contract", "expected"),
    [
        ({"10.6.0": 5}, 6, "declares storage contract 5"),
        ({}, 6, "no adcp 10.6.0 release tag with a storage contract declaration"),
        ({"10.6.0": None}, 6, "no adcp 10.6.0 release tag with a storage contract declaration"),
        ({"10.6.0": 6}, None, "declares no storage contract"),
    ],
    ids=["floor-of-an-older-contract", "untagged-floor", "undeclared-floor", "undeclared-storage"],
)
def test_a_later_same_commit_adcp_needs_a_floor_of_the_storage_contract(
    tmp_path: Path,
    tags: dict[str, int | None],
    contract: int | None,
    expected: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A floor below the contract's first adcp is refused, though the later wheel would pass."""
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b35-py3-none-any.whl",
        "adcp<11,>=10.6.0",
        contract,
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.6.1-py3-none-any.whl", "10.6.1")
    runner = _Runner()
    args = _storage_gate(dist, "--adcp-dist", str(adcp))
    fetch = _fetch({}, adcp={"10.5.1": False})
    assert gate.main(args, fetch=fetch, run=runner, release_source=_ReleaseSources(tags)) == 1
    assert runner.commands == []
    err = capsys.readouterr().err
    assert "is not published" in err
    assert expected in err


def test_a_later_same_commit_adcp_that_fails_the_smoke_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A later adcp of a newer contract than the floor's is caught by the smoke."""
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b35-py3-none-any.whl", "adcp<11,>=10.6.0", 6
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.7.0-py3-none-any.whl", "10.7.0")
    args = _storage_gate(dist, "--adcp-dist", str(adcp))
    fetch = _fetch({}, adcp={"10.5.1": False})
    sources = _ReleaseSources({"10.6.0": 6})
    assert gate.main(args, fetch=fetch, run=_Runner(1), release_source=sources) == 1
    assert "does not work with adcp 10.7.0" in capsys.readouterr().err


def test_release_sources_are_read_at_the_tag_of_the_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tags are matched by version, so ``v10.0.0-beta.24`` is the tag of 10.0.0b24."""
    commands: list[list[str]] = []

    def run(command: list[str]) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        if command[:2] == ["git", "tag"]:
            tags = "v9.4.0\nv10.0.0-beta.24\nvnext\nv10.6.0\n"
            return subprocess.CompletedProcess(command, 0, tags, "")
        if command[-1].startswith("v10.0.0-beta.24:"):
            return subprocess.CompletedProcess(command, 0, "REPORTING_STORAGE_CONTRACT = 3\n", "")
        return subprocess.CompletedProcess(command, 128, "", "fatal: path not in tag")

    monkeypatch.setattr(gate, "_run", run)
    path = gate.ADCP_CONTRACT_SOURCE
    assert gate._git_release_source(Version("10.0.0b24"), path) == (
        "REPORTING_STORAGE_CONTRACT = 3\n"
    )
    assert commands[-1] == ["git", "show", f"v10.0.0-beta.24:{path}"]
    assert gate._git_release_source(Version("10.6.0"), path) is None  # path absent at the tag
    assert gate._git_release_source(Version("10.6.1"), path) is None  # no such tag


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("STORAGE_CONTRACT = 6\n", 6),
        ("from typing import Final\nSTORAGE_CONTRACT: Final = 7\n", 7),
        ("STORAGE_CONTRACT = 5\nSTORAGE_CONTRACT = 6\n", 6),
        ("STORAGE_CONTRACT = 6\nSTORAGE_CONTRACT = compute()\n", None),
        ("OTHER = 1\n", None),
        ("STORAGE_CONTRACT = '6'\n", None),
        ("STORAGE_CONTRACT = True\n", None),
        ("STORAGE_CONTRACT = (\n", None),
        (None, None),
    ],
    ids=[
        "assign",
        "annotated",
        "last-wins",
        "last-not-literal",
        "absent",
        "not-an-int",
        "bool",
        "syntax-error",
        "no-source",
    ],
)
def test_declared_contracts_are_read_without_importing(
    source: str | None, expected: int | None
) -> None:
    assert gate.declared_int(source, "STORAGE_CONTRACT") == expected


def test_both_packages_declare_contracts_the_gate_can_read() -> None:
    """The static reads above must see what the packages export at runtime."""
    from adcp.reporting.ledger.storage_contract import REPORTING_STORAGE_CONTRACT

    root = Path(__file__).resolve().parents[1]
    adcp_source = (root / gate.ADCP_CONTRACT_SOURCE).read_text(encoding="utf-8")
    assert gate.declared_int(adcp_source, "REPORTING_STORAGE_CONTRACT") == (
        REPORTING_STORAGE_CONTRACT
    )
    storage_source = root / "packages/adcp-reporting-storage/src" / gate.STORAGE_CONTRACT_MODULE
    storage = gate.declared_int(storage_source.read_text(encoding="utf-8"), "STORAGE_CONTRACT")
    assert storage == REPORTING_STORAGE_CONTRACT


def test_a_yanked_floor_is_not_released_again(tmp_path: Path) -> None:
    """A yanked floor is on PyPI already: the same commit cannot publish it."""
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b5-py3-none-any.whl", "adcp<11,>=10.0.0b24"
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.0.0b24-py3-none-any.whl", "10.0.0b24")
    fetch = _fetch({}, adcp={"10.0.0b23": False, "10.0.0b24": True})
    runner = _Runner()
    assert gate.main(_storage_gate(dist, "--adcp-dist", str(adcp)), fetch=fetch, run=runner) == 1
    assert runner.commands == []


def test_a_floor_below_a_published_adcp_takes_the_published_check(tmp_path: Path) -> None:
    """Only a floor newer than every adcp on PyPI waits on the same-commit wheel."""
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b5-py3-none-any.whl", "adcp<11,>=10.0.0b24"
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.0.0b26-py3-none-any.whl", "10.0.0b26")
    fetch = _fetch({}, adcp={"10.0.0b23": False, "10.0.0b25": False})
    runner = _Runner()
    assert gate.main(_storage_gate(dist, "--adcp-dist", str(adcp)), fetch=fetch, run=runner) == 0
    installs = [c for c in runner.commands if "install" in c]
    assert [c[-2] for c in installs] == ["adcp==10.0.0b25"]


def test_a_published_floor_ignores_the_same_commit_wheel(tmp_path: Path) -> None:
    """Once the floor is on PyPI the gate is the oldest/newest published check, as before."""
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b6-py3-none-any.whl", "adcp<11,>=10.0.0b24"
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.0.0b26-py3-none-any.whl", "10.0.0b26")
    fetch = _fetch({}, adcp={"10.0.0b23": False, "10.0.0b24": False, "10.0.0b25": False})
    runner = _Runner()
    assert gate.main(_storage_gate(dist, "--adcp-dist", str(adcp)), fetch=fetch, run=runner) == 0
    installs = [c for c in runner.commands if "install" in c]
    assert [c[-2] for c in installs] == ["adcp==10.0.0b24", "adcp==10.0.0b25"]


def test_a_published_floor_that_fails_is_still_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dist = _storage_wheel(
        tmp_path / "adcp_reporting_storage-0.2.0b5-py3-none-any.whl", "adcp<11,>=10.0.0b4"
    )
    adcp = _adcp_wheel(tmp_path / "adcp-10.0.0b24-py3-none-any.whl", "10.0.0b24")
    fetch = _fetch({}, adcp={"10.0.0b4": False, "10.0.0b23": False})
    args = _storage_gate(dist, "--adcp-dist", str(adcp))
    assert gate.main(args, fetch=fetch, run=_Runner(1)) == 1
    assert "Raise the floor" in capsys.readouterr().err


def test_the_same_commit_wheel_is_only_for_a_companion(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        gate.main(["10.0.0b24", "--adcp-dist", str(tmp_path / "adcp.whl")])


def test_the_companion_package_requires_a_built_distribution() -> None:
    with pytest.raises(SystemExit):
        gate.main(["--package", "adcp-reporting-storage"])
    with pytest.raises(SystemExit):
        gate.main(["--package", "adcp"])


@pytest.fixture
def smoke() -> Any:
    import importlib.util

    spec = importlib.util.spec_from_file_location("companion_smoke", gate.SMOKE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _declaring(name: str, value: int) -> Any:
    return types.SimpleNamespace(**{name: value})


def test_the_smoke_script_reads_declared_contracts(
    smoke: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(
        sys.modules,
        "adcp.reporting.ledger.storage_contract",
        _declaring("REPORTING_STORAGE_CONTRACT", 2),
    )
    monkeypatch.setitem(
        sys.modules, "adcp_reporting_storage.contract", _declaring("STORAGE_CONTRACT", 2)
    )
    assert smoke.adcp_contract() == smoke.storage_contract() == 2
    smoke.check_contract()
    monkeypatch.setitem(
        sys.modules, "adcp_reporting_storage.contract", _declaring("STORAGE_CONTRACT", 3)
    )
    with pytest.raises(SystemExit, match="contract 2 but the storage implements contract 3"):
        smoke.check_contract()


def test_the_smoke_script_classifies_releases_without_a_declaration(
    smoke: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """adcp 10.0.0b4/b5 by their column lists; storage 0.1.0b4/0.2.0b0 as contract 1."""
    from adcp.reporting.ledger import _record_rows

    monkeypatch.setitem(sys.modules, "adcp.reporting.ledger.storage_contract", None)
    monkeypatch.setitem(sys.modules, "adcp_reporting_storage.contract", None)
    assert smoke.storage_contract() == 1
    without = _record_rows._OBLIGATION_COLUMNS.replace(", offering_id", "")
    monkeypatch.setattr(_record_rows, "_OBLIGATION_COLUMNS", without)
    assert smoke.adcp_contract() == 1  # 9.x and 10.0.0b0-b3
    smoke.check_contract()
    monkeypatch.setattr(_record_rows, "_OBLIGATION_COLUMNS", without + ", offering_id")
    assert smoke.adcp_contract() == 2  # 10.0.0b4 and b5
    with pytest.raises(
        SystemExit, match="storage contract 2 but the storage implements contract 1"
    ):
        smoke.check_contract()  # the #1763 pair
