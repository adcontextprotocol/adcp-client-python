#!/usr/bin/env python3
"""Refuse to publish a distribution its companion can't actually work with.

9.0.0 moved the PostgreSQL reporting stores into ``adcp-reporting-storage``
before that package was on PyPI, so the documented
``pip install "adcp-reporting-storage[pg]"`` failed and Postgres adopters were
stuck on the last beta. Then adcp 10.0.0b4 changed the ledger column lists the
storage package reads against its DDL, and the published storage release
(``adcp>=9.0.0,<11``) still *installed* beside it and failed every reporting
turn (adcp-client-python#1763). Range compatibility is not enough.

Before an ``adcp`` release publishes, every companion distribution must have a
published, non-yanked release whose ``adcp`` requirement accepts the version
being released (``compatible_release``). With ``--dist``, the gate goes
further and proves the pair works: it installs the built distribution and the
published companion into a private environment and runs
``scripts/companion_smoke.py`` there, which compares the storage contract both
sides declare and, when ``ADCP_PG_TEST_URL`` is set, creates the ledger schema
and round-trips records on PostgreSQL. ``--package adcp-reporting-storage``
gates the companion in the other direction: the built storage distribution is
smoked with both the oldest and the newest published ``adcp`` its own
requirement accepts.

A storage-contract bump changes both sides at once, so neither can publish
first: the new ``adcp`` has no published storage of its contract, and the new
storage's floor (the first ``adcp`` of that contract) is not on PyPI yet
(adcp-client-python#1947). For that case the storage gate takes
``--adcp-dist``, the ``adcp`` wheel built from the same release commit: while
the floor is newer than every ``adcp`` on PyPI, that wheel must be the floor,
or a later ``adcp`` the requirement accepts whose floor's own release tag
declares the storage contract this storage implements, and the pair must pass
the smoke. The later wheel keeps the order of the two release PRs from
deadlocking the line: once a later ``adcp`` release PR merges before a storage
release of the new contract publishes, no storage release commit carries the
floor's version again, and that later ``adcp`` cannot publish until a storage
of its contract does. Once any published ``adcp`` satisfies the floor, the
published releases are smoked as before and the wheel is unused.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from email.parser import HeaderParser
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

#: Distributions maintained in this repository that adopters install with adcp.
COMPANIONS = ("adcp-reporting-storage",)
#: The extra that installs the PostgreSQL driver the smoke needs.
STORAGE_EXTRA = "pg"
SMOKE = Path(__file__).with_name("companion_smoke.py")
#: Where adcp declares the storage contract it reads the ledger with.
ADCP_CONTRACT_SOURCE = "src/adcp/reporting/ledger/storage_contract.py"
#: Where a built storage wheel declares the storage contract it implements.
STORAGE_CONTRACT_MODULE = "adcp_reporting_storage/contract.py"

Fetch = Callable[[str], Any]
Run = Callable[[list[str]], subprocess.CompletedProcess[str]]
#: ``(adcp version, repository path)`` -> that file at the version's release tag, or ``None``.
ReleaseSource = Callable[[Version, str], "str | None"]


def _pypi(url: str) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    environment = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    return subprocess.run(  # noqa: S603
        command, capture_output=True, text=True, timeout=900, env=environment, check=False
    )


def _git_release_source(version: Version, path: str) -> str | None:
    """``path`` at the ``adcp`` release tag of ``version`` in this checkout.

    adcp tags are ``vX.Y.Z`` (``v10.0.0-beta.24`` for a beta), so tags are
    matched by the version they parse to, not by spelling. The publish job
    checks out with every tag.
    """
    listed = _run(["git", "tag", "--list", "v[0-9]*"])
    if listed.returncode != 0:
        return None
    for tag in listed.stdout.split():
        try:
            tagged = Version(tag)
        except InvalidVersion:
            continue
        if tagged == version:
            shown = _run(["git", "show", f"{tag}:{path}"])
            return shown.stdout if shown.returncode == 0 else None
    return None


def declared_int(source: str | None, name: str) -> int | None:
    """The integer a module assigns to ``name`` at top level, read without importing it."""
    if source is None:
        return None
    try:
        module = ast.parse(source)
    except SyntaxError:
        return None
    found = None
    for node in module.body:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        named = any(isinstance(target, ast.Name) and target.id == name for target in targets)
        if named:  # the last top-level assignment wins, as on import
            literal = isinstance(value, ast.Constant) and type(value.value) is int
            found = value.value if literal else None
    return found


def _adcp_requirement(requires_dist: list[str] | None) -> Requirement | None:
    for line in requires_dist or ():
        requirement = Requirement(line)
        if canonicalize_name(requirement.name) == "adcp" and requirement.marker is None:
            return requirement
    return None


def _published_versions(project: Any) -> list[Version]:
    """Non-yanked releases of a PyPI project, newest first."""
    candidates = []
    for raw, files in (project or {}).get("releases", {}).items():
        try:
            version = Version(raw)
        except InvalidVersion:
            continue
        if files and not all(file.get("yanked") for file in files):
            candidates.append(version)
    return sorted(candidates, reverse=True)


def compatible_release(companion: str, adcp_version: Version, fetch: Fetch = _pypi) -> str | None:
    """Return the newest published ``companion`` release that installs with ``adcp_version``."""
    project = fetch(f"https://pypi.org/pypi/{companion}/json")
    if not project:
        return None
    for version in _published_versions(project):
        release = fetch(f"https://pypi.org/pypi/{companion}/{version}/json")
        requirement = _adcp_requirement((release or {}).get("info", {}).get("requires_dist"))
        if requirement is not None and requirement.specifier.contains(
            adcp_version, prereleases=True
        ):
            return str(version)
    return None


def unreleased_floor(requirement: Requirement, fetch: Fetch = _pypi) -> Version | None:
    """The requirement's ``>=`` floor when it is newer than every ``adcp`` on PyPI.

    That is a floor waiting on the ``adcp`` release of the same commit. A yanked
    release still counts as on PyPI: it cannot be published again.
    """
    floors = [Version(spec.version) for spec in requirement.specifier if spec.operator == ">="]
    if not floors:
        return None
    on_pypi = []
    for raw in (fetch("https://pypi.org/pypi/adcp/json") or {}).get("releases") or {}:
        try:
            on_pypi.append(Version(raw))
        except InvalidVersion:
            continue
    floor = max(floors)
    return floor if all(version < floor for version in on_pypi) else None


def accepted_adcp_releases(requirement: Requirement, fetch: Fetch = _pypi) -> list[str]:
    """Published, non-yanked ``adcp`` releases the requirement accepts, oldest first."""
    project = fetch("https://pypi.org/pypi/adcp/json")
    accepted = [
        version
        for version in _published_versions(project)
        if requirement.specifier.contains(version, prereleases=True)
    ]
    return [str(version) for version in sorted(accepted)]


def _wheel_metadata(distribution: Path) -> Any:
    with zipfile.ZipFile(distribution) as wheel:
        metadata = next(name for name in wheel.namelist() if name.endswith(".dist-info/METADATA"))
        return HeaderParser().parsestr(wheel.read(metadata).decode("utf-8"))


def wheel_adcp_requirement(distribution: Path) -> Requirement:
    """The ``adcp`` requirement a built companion wheel declares."""
    requirement = _adcp_requirement(_wheel_metadata(distribution).get_all("Requires-Dist"))
    if requirement is None:
        raise SystemExit(f"{distribution.name} declares no adcp requirement")
    return requirement


def wheel_adcp_version(distribution: Path) -> Version | None:
    """The version of a built ``adcp`` wheel, or ``None`` for another distribution's."""
    headers = _wheel_metadata(distribution)
    if canonicalize_name(headers.get("Name", "")) != "adcp":
        return None
    return Version(headers["Version"])


def wheel_storage_contract(distribution: Path) -> int | None:
    """The storage contract a built storage wheel declares, or ``None`` without a declaration."""
    with zipfile.ZipFile(distribution) as wheel:
        try:
            source = wheel.read(STORAGE_CONTRACT_MODULE).decode("utf-8")
        except KeyError:
            return None
    return declared_int(source, "STORAGE_CONTRACT")


def smoke(requirements: list[str], *, label: str, run: Run = _run) -> bool:
    """Install ``requirements`` into a private environment and run the companion smoke."""
    with tempfile.TemporaryDirectory(prefix="adcp-companion-") as root:
        environment = Path(root) / "env"
        if shutil.which("uv"):
            create = ["uv", "venv", "--quiet", "--python", sys.executable, str(environment)]
            python = environment / "bin" / "python"
            install = ["uv", "pip", "install", "--quiet", "--python", str(python)]
        else:
            create = [sys.executable, "-m", "venv", str(environment)]
            python = environment / "bin" / "python"
            install = [str(python), "-m", "pip", "install", "--quiet"]
        for step, command in (("create", create), ("install", [*install, *requirements])):
            completed = run(command)
            if completed.returncode != 0:
                print(f"{label}: could not {step} the smoke environment", file=sys.stderr)
                print(completed.stderr[-4000:], file=sys.stderr)
                return False
        script = Path(root) / SMOKE.name
        shutil.copy2(SMOKE, script)
        completed = run([str(python), "-I", str(script)])
        sys.stdout.write(completed.stdout)
        if completed.returncode != 0:
            print(f"{label}: {completed.stderr.strip()}", file=sys.stderr)
            return False
        return True


def gate_adcp(
    adcp_version: Version, distribution: Path | None, fetch: Fetch = _pypi, run: Run = _run
) -> int:
    """An adcp release needs a published companion that installs with it and works with it."""
    missing = []
    failed = []
    for companion in COMPANIONS:
        found = compatible_release(companion, adcp_version, fetch)
        if found is None:
            missing.append(companion)
            continue
        print(f"{companion} {found} installs with adcp {adcp_version}")
        if distribution is not None and not smoke(
            [str(distribution), f"{companion}[{STORAGE_EXTRA}]=={found}"],
            label=f"adcp {adcp_version} + {companion} {found}",
            run=run,
        ):
            failed.append(f"{companion} {found}")
    if missing:
        print(
            f"No published release of {', '.join(missing)} accepts adcp {adcp_version}. "
            "Publish a compatible companion release first.",
            file=sys.stderr,
        )
        return 1
    if failed:
        print(
            f"adcp {adcp_version} does not work with the published {', '.join(failed)}. "
            "Publish a companion release that matches this adcp's storage contract first.",
            file=sys.stderr,
        )
        return 1
    return 0


def gate_companion(
    distribution: Path,
    fetch: Fetch = _pypi,
    run: Run = _run,
    adcp_distribution: Path | None = None,
    release_source: ReleaseSource = _git_release_source,
) -> int:
    """A companion release must work with the oldest and newest adcp its range accepts.

    When its floor is newer than every ``adcp`` on PyPI (a storage contract
    bump, whose two releases wait on each other), no published ``adcp`` can
    vouch for it, so the pair is proven with ``adcp_distribution`` instead: the
    ``adcp`` wheel built from the same release commit, which must be the floor
    or a later ``adcp`` whose floor release declares this storage's contract.
    """
    requirement = wheel_adcp_requirement(distribution)
    floor = unreleased_floor(requirement, fetch)
    if floor is not None:
        return _gate_unreleased_floor(
            distribution, requirement, floor, adcp_distribution, run, release_source
        )
    accepted = accepted_adcp_releases(requirement, fetch)
    if not accepted:
        print(
            f"No published adcp release satisfies {requirement}; publish adcp first.",
            file=sys.stderr,
        )
        return 1
    failed = []
    for adcp_version in sorted({accepted[0], accepted[-1]}, key=Version):
        print(f"{distribution.name} ({requirement}) accepts the published adcp {adcp_version}")
        if not smoke(
            [f"adcp=={adcp_version}", f"{distribution}[{STORAGE_EXTRA}]"],
            label=f"{distribution.name} + adcp {adcp_version}",
            run=run,
        ):
            failed.append(adcp_version)
    if failed:
        print(
            f"{distribution.name} does not work with the published adcp {', '.join(failed)} its "
            "requirement accepts. Raise the floor to the first adcp of its storage contract.",
            file=sys.stderr,
        )
        return 1
    return 0


def _gate_unreleased_floor(
    distribution: Path,
    requirement: Requirement,
    floor: Version,
    adcp_distribution: Path | None,
    run: Run,
    release_source: ReleaseSource,
) -> int:
    """Smoke the companion with the adcp built from the same release commit.

    That wheel is the floor itself when the storage release PR merges before
    any later adcp release PR. When a later adcp release merged first (adcp
    10.6.1 before any storage of contract 6 published), every later storage
    release commit carries that later version, and requiring the floor would
    leave neither package able to publish. A later wheel the requirement
    accepts is smoked instead, once the floor's release tag shows the floor
    declares the contract this storage implements: the floor stays proven to be
    of this storage's contract, and the later adcp, the one adopters will
    install, is proven to work with it.
    """
    unpublished = (
        f"adcp {floor}, the floor of {distribution.name} ({requirement}), is not published"
    )
    if adcp_distribution is None:
        print(
            f"{unpublished}. Publish adcp first, or pass --adcp-dist with the adcp wheel built "
            "from this release commit.",
            file=sys.stderr,
        )
        return 1
    built = wheel_adcp_version(adcp_distribution)
    if (
        built is None
        or built < floor
        or not requirement.specifier.contains(built, prereleases=True)
    ):
        if built is None:
            found = f"{adcp_distribution.name}, which is not an adcp wheel"
        else:
            found = f"adcp {built}, which its requirement does not accept"
        print(
            f"{unpublished}, and the adcp wheel built from this release commit is {found}. "
            "Release the storage package from a commit whose adcp version is its floor or "
            "later, or move the floor to the first adcp of its storage contract.",
            file=sys.stderr,
        )
        return 1
    if built == floor:
        print(
            f"{distribution.name} ({requirement}) floors at the unpublished adcp {floor}; "
            f"smoking it with {adcp_distribution.name}, built from this release commit"
        )
    else:
        implemented = wheel_storage_contract(distribution)
        declared = declared_int(
            release_source(floor, ADCP_CONTRACT_SOURCE), "REPORTING_STORAGE_CONTRACT"
        )
        if implemented is None or declared != implemented:
            floor_declares = (
                f"the adcp {floor} release tag declares storage contract {declared}"
                if declared is not None
                else f"no adcp {floor} release tag with a storage contract declaration was found"
            )
            storage_implements = (
                f"implements contract {implemented}"
                if implemented is not None
                else "declares no storage contract"
            )
            print(
                f"{unpublished}, the adcp wheel built from this release commit is adcp {built}, "
                f"and {floor_declares}, but {distribution.name} {storage_implements}. Move the "
                "floor to the first adcp release of its storage contract.",
                file=sys.stderr,
            )
            return 1
        print(
            f"{distribution.name} ({requirement}) floors at the unpublished adcp {floor}, whose "
            f"release tag declares storage contract {declared}, as this storage does; smoking "
            f"it with {adcp_distribution.name} (adcp {built}), built from this release commit"
        )
    if not smoke(
        [str(adcp_distribution), f"{distribution}[{STORAGE_EXTRA}]"],
        label=f"{distribution.name} + adcp {built} (this release commit)",
        run=run,
    ):
        print(
            f"{distribution.name} does not work with adcp {built}, built from this release "
            "commit. Their storage contracts must match.",
            file=sys.stderr,
        )
        return 1
    return 0


def main(
    argv: list[str] | None = None,
    fetch: Fetch = _pypi,
    run: Run = _run,
    release_source: ReleaseSource = _git_release_source,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "adcp_version", nargs="?", help="the adcp version about to be published (package adcp)"
    )
    parser.add_argument(
        "--package",
        choices=("adcp", *COMPANIONS),
        default="adcp",
        help="the distribution about to be published",
    )
    parser.add_argument(
        "--dist",
        type=Path,
        help="the built wheel of that distribution; when given, the pair is installed and smoked",
    )
    parser.add_argument(
        "--adcp-dist",
        type=Path,
        help=(
            "for a companion package: the adcp wheel built from the same release commit, "
            "smoked in place of its floor adcp when that release is not published yet"
        ),
    )
    args = parser.parse_args(argv)
    if args.package == "adcp":
        if not args.adcp_version:
            parser.error("the adcp version is required for --package adcp")
        if args.adcp_dist is not None:
            parser.error("--adcp-dist is only for a companion package")
        return gate_adcp(Version(args.adcp_version), args.dist, fetch, run)
    if args.dist is None:
        parser.error(f"--dist is required for --package {args.package}")
    return gate_companion(args.dist, fetch, run, args.adcp_dist, release_source)


if __name__ == "__main__":
    raise SystemExit(main())
