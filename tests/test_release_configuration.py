"""Release automation owns the SDK version and the SDK 9 stable channel."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml
from packaging.requirements import Requirement
from packaging.version import Version

from scripts.normalize_pyproject_prerelease import pep440_prerelease

ROOT = Path(__file__).parent.parent


def test_worktree_version_matches_normalized_release_manifest() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text()
    project_section = re.search(
        r'^\[project\]\s*$.*?^version\s*=\s*"([^"]+)"',
        pyproject,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert project_section is not None
    manifest = json.loads((ROOT / ".release-please-manifest.json").read_text())
    expected = {pep440_prerelease(manifest["."])}
    # On the next draft-spec line, pyproject.toml carries next's own release
    # version once next has released; until then it still carries main's.
    next_manifest = ROOT / ".release-please-manifest.next.json"
    if next_manifest.exists():
        expected.add(pep440_prerelease(json.loads(next_manifest.read_text())["."]))
    assert project_section.group(1) in expected


def test_release_please_is_on_the_stable_channel() -> None:
    """SDK 9 left the beta channel at the reviewed GA exit.

    The GA commit's ``Release-As: 9.0.0`` footer selects the stable release.
    With the prerelease keys removed, later fixes bump stable versions and
    GitHub releases are no longer marked as prereleases.
    """
    config = json.loads((ROOT / "release-please-config.json").read_text())
    package = config["packages"]["."]
    for key in ("versioning", "prerelease-type", "prerelease"):
        assert key not in package, key


STORAGE = ROOT / "packages/adcp-reporting-storage"


def test_storage_distribution_version_matches_its_manifest_entry() -> None:
    """adcp-reporting-storage is its own Release Please component on the beta channel."""
    pyproject = (STORAGE / "pyproject.toml").read_text()
    project_section = re.search(
        r'^\[project\]\s*$.*?^version\s*=\s*"([^"]+)"',
        pyproject,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert project_section is not None
    manifest = json.loads((ROOT / ".release-please-manifest.json").read_text())
    expected = {pep440_prerelease(manifest["packages/adcp-reporting-storage"])}
    # On next, the storage package releases its own 0.2.0-beta.N line from
    # next's manifest, like the root package does in the test above.
    next_manifest = ROOT / ".release-please-manifest.next.json"
    if next_manifest.exists():
        next_versions = json.loads(next_manifest.read_text())
        if "packages/adcp-reporting-storage" in next_versions:
            expected.add(pep440_prerelease(next_versions["packages/adcp-reporting-storage"]))
    assert project_section.group(1) in expected
    config = json.loads((ROOT / "release-please-config.json").read_text())
    package = config["packages"]["packages/adcp-reporting-storage"]
    assert package["component"] == package["package-name"] == "adcp-reporting-storage"
    assert package["versioning"] == "prerelease"
    assert package["prerelease-type"] == "beta"
    assert package["prerelease"] is True
    # Its tags carry the component name; the root keeps bare vX.Y.Z tags.
    assert package["include-component-in-tag"] is True
    assert config["packages"]["."]["include-component-in-tag"] is False
    # Two components, two release PRs: the normalizer and the publish queue
    # are written for that.
    assert config["separate-pull-requests"] is True
    # Release Please hands the root path every commit unless told otherwise;
    # without this a storage-only fix or breaking change would release adcp.
    assert config["packages"]["."]["exclude-paths"] == ["packages/adcp-reporting-storage"]


def test_release_please_releases_sdk_10_from_next_on_the_stable_channel() -> None:
    """next left the rc channel for SDK 10.0.0 GA.

    Betas ran from ``10.0.0-beta.0`` to ``-beta.27`` and release candidates
    from ``10.0.0-rc.1`` to ``-rc.9``. The GA commit's ``Release-As: 10.0.0``
    footer selects the stable release; with the prerelease keys removed, later
    fixes bump stable 10.x versions and GitHub releases are no longer marked as
    prereleases. 10.0.0 ships from next ahead of the ratification merge (see
    RELEASING.md). adcp-reporting-storage stays on its beta line. next's
    workflow uses its own config and manifest so that merging main into next
    never changes them.
    """
    config_path = ROOT / "release-please-config.next.json"
    if not config_path.exists():
        return  # main does not carry next's release configuration.
    config = json.loads(config_path.read_text())
    package = config["packages"]["."]
    for key in ("versioning", "prerelease-type", "prerelease"):
        assert key not in package, key
    assert package["changelog-path"] != "CHANGELOG.md"
    workflow = (ROOT / ".github/workflows/release-please-next.yml").read_text()
    assert "target-branch: next" in workflow
    assert "config-file: release-please-config.next.json" in workflow
    assert "manifest-file: .release-please-manifest.next.json" in workflow
    assert "--target-branch next" in workflow
    assert "release-publish.yml --ref next -f package=adcp -f" in workflow
    # next releases SDK 10's adcp and its adcp-reporting-storage companion as
    # two components, like main: storage-only commits stay out of adcp's
    # changelog and each component has its own release PR and publish run.
    assert set(config["packages"]) == {".", "packages/adcp-reporting-storage"}
    assert package["exclude-paths"] == ["packages/adcp-reporting-storage"]
    storage = config["packages"]["packages/adcp-reporting-storage"]
    assert storage["component"] == storage["package-name"] == "adcp-reporting-storage"
    assert storage["versioning"] == "prerelease"
    assert storage["prerelease-type"] == "beta"
    assert storage["prerelease"] is True
    assert storage["include-component-in-tag"] is True
    assert storage["changelog-path"] != "CHANGELOG.md"
    assert config["separate-pull-requests"] is True
    assert "release-publish.yml --ref next -f package=adcp-reporting-storage" in workflow
    manifest = json.loads((ROOT / ".release-please-manifest.next.json").read_text())
    assert set(manifest) == {".", "packages/adcp-reporting-storage"}
    # next's publish gate also accepts the storage component's tags.
    publisher = yaml.load(
        (ROOT / ".github/workflows/release-publish.yml").read_text(), Loader=yaml.BaseLoader
    )
    gate = publisher["jobs"]["build"]["steps"][1]["run"]
    assert 'adcp-reporting-storage) [[ "$RELEASE_TAG" =~ ^adcp-reporting-storage-v[0-9] ]]' in gate


def test_a_stable_sdk_channel_pins_a_stable_adcp_release() -> None:
    """A stable SDK release never ships a prerelease AdCP pin.

    The branch's root package releases stable versions when its Release Please
    config carries no ``prerelease`` key. Its packaged spec must then be a GA
    AdCP release (``3.3.0``, not ``3.3.0-rc.3``), or ``pip install adcp`` would
    hand adopters a release candidate of the protocol under a stable SDK.
    """
    next_config = ROOT / "release-please-config.next.json"
    config_path = next_config if next_config.exists() else ROOT / "release-please-config.json"
    package = json.loads(config_path.read_text())["packages"]["."]
    if package.get("prerelease"):
        return
    pin = (ROOT / "src/adcp/ADCP_VERSION").read_text().strip()
    assert re.fullmatch(r"\d+\.\d+\.\d+", pin), f"stable SDK channel with AdCP pin {pin}"


def test_release_publish_gates_both_packages_on_a_working_companion() -> None:
    """The companion gate (#1605, #1763) runs for every publish of either package.

    It runs after the build, so the wheel just built is installed beside the
    published companion and smoked, with a PostgreSQL service available: a
    pair whose version ranges admit each other but whose storage contracts
    differ never reaches PyPI.
    """
    publisher = yaml.load(
        (ROOT / ".github/workflows/release-publish.yml").read_text(), Loader=yaml.BaseLoader
    )
    steps = publisher["jobs"]["build"]["steps"]
    companion_steps = [
        index
        for index, step in enumerate(steps)
        if "check_companion_releases.py" in step.get("run", "")
    ]
    assert len(companion_steps) == 1
    companion = steps[companion_steps[0]]
    assert "if" not in companion, "both packages are gated"
    assert "--dist dist/adcp-*.whl" in companion["run"]
    assert '--package "$PACKAGE" --dist dist/adcp_reporting_storage-*.whl' in companion["run"]
    # A storage contract bump: the storage is smoked with the adcp wheel of the
    # same release commit while its floor is unpublished (#1947). That wheel is
    # built outside dist/, so the storage publish never uploads adcp.
    assert '--adcp-dist "$RUNNER_TEMP"/adcp-dist/adcp-*.whl' in companion["run"]
    build = next(step["run"] for step in steps if "python -m build" in step.get("run", ""))
    assert 'python -m build --wheel --outdir "$RUNNER_TEMP/adcp-dist" .' in build
    assert companion["env"]["ADCP_PG_TEST_URL"].startswith("postgresql://")
    build_steps = [
        index for index, step in enumerate(steps) if "python -m build" in step.get("run", "")
    ]
    assert build_steps and build_steps[0] < companion_steps[0], "gate the built wheel"
    assert publisher["jobs"]["build"]["services"]["postgres"]["image"].startswith("postgres:")


def test_storage_distribution_pins_one_adcp_major() -> None:
    """The storage distribution's adcp range is one major, floored at its contract.

    The floor is the minimum adcp release of the storage contract the package
    implements (``adcp_reporting_storage.contract``): on next that is
    10.5.2 for adjustment breakdowns (contract 6). A floor
    below the contract lets an adcp of another contract install beside the
    storage and fail every reporting turn, as 10.0.0b4 did beside 0.2.0b0
    (#1763). The ceiling stays the next major (see RELEASING.md).
    """
    pyproject = (STORAGE / "pyproject.toml").read_text()
    if (ROOT / "release-please-config.next.json").exists():
        match = re.search(r'"(adcp>=10[^"]+)"', pyproject)
        assert match is not None
        requirement = Requirement(match.group(1))
        assert Version("10.2.1") not in requirement.specifier
        assert Version("10.3.0") not in requirement.specifier
        assert Version("10.4.1") not in requirement.specifier
        assert Version("10.4.4") not in requirement.specifier
        assert Version("10.5.1") not in requirement.specifier
        assert Version("10.5.2") in requirement.specifier
        assert Version("11.0.0") not in requirement.specifier
        assert max(
            Version(spec.version) for spec in requirement.specifier if spec.operator == ">="
        ) == Version("10.5.2")
    else:
        assert re.search(r'"adcp>=9\.0\.0(?:b\d+)?,<10"', pyproject), "adcp range must be one major"
