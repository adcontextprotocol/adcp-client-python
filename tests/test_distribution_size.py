"""Release artifact size checks fail before a PyPI upload is attempted."""

from __future__ import annotations

import io
import tarfile
import zipfile
from pathlib import Path

import pytest

from scripts.ci import check_distribution_size as distribution
from scripts.ci.check_distribution_size import (
    MAX_BYTES,
    check_distribution_size,
    check_retired_schema_bundles,
)

BETA6 = "3.2.0-beta.6"


def test_distribution_size_requires_both_artifacts(tmp_path: Path) -> None:
    (tmp_path / "adcp-1-py3-none-any.whl").write_bytes(b"wheel")
    with pytest.raises(ValueError, match=r"expected one \*\.tar\.gz"):
        check_distribution_size(tmp_path)


@pytest.mark.parametrize("suffix", ["py3-none-any.whl", "tar.gz"])
def test_distribution_size_rejects_oversized_artifact(tmp_path: Path, suffix: str) -> None:
    wheel = tmp_path / "adcp-1-py3-none-any.whl"
    source = tmp_path / "adcp-1.tar.gz"
    wheel.write_bytes(b"wheel")
    source.write_bytes(b"source")
    target = wheel if suffix.endswith(".whl") else source
    with target.open("r+b") as stream:
        stream.truncate(MAX_BYTES + 1)
    with pytest.raises(ValueError, match="limit is 90000000 bytes"):
        check_distribution_size(tmp_path)


def test_distribution_size_accepts_both_artifacts(tmp_path: Path) -> None:
    wheel = tmp_path / "adcp-1-py3-none-any.whl"
    source = tmp_path / "adcp-1.tar.gz"
    wheel.write_bytes(b"wheel")
    source.write_bytes(b"source")
    assert check_distribution_size(tmp_path) == (wheel, source)


@pytest.mark.parametrize("artifact", ["wheel", "sdist"])
@pytest.mark.parametrize(
    "version", ["2.5", "3.2.0-beta.6", "3.2.0-rc.3", "3.2.0-rc.6", "3.2.0-rc.7", "3.3.0-rc.3"]
)
def test_distribution_rejects_retired_schema_members(
    tmp_path: Path, artifact: str, version: str
) -> None:
    wheel = tmp_path / "adcp-1-py3-none-any.whl"
    source = tmp_path / "adcp-1.tar.gz"
    member = f"{version}/bundled/media-buy/package-request.json"
    wheel_name = f"adcp/_schemas/{member}" if artifact == "wheel" else "adcp/x.py"
    source_name = f"adcp-1/schemas/cache/{member}" if artifact == "sdist" else "adcp-1/x.py"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(wheel_name, "{}")
    with tarfile.open(source, "w:gz") as archive:
        body = b"{}"
        member = tarfile.TarInfo(source_name)
        member.size = len(body)
        archive.addfile(member, io.BytesIO(body))
    with pytest.raises(ValueError, match="retired schema bundle"):
        check_retired_schema_bundles(wheel, source)


def test_distribution_rejects_retired_release_metadata(tmp_path: Path) -> None:
    wheel = tmp_path / "adcp-1-py3-none-any.whl"
    source = tmp_path / "adcp-1.tar.gz"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("adcp/x.py", "")
    with tarfile.open(source, "w:gz") as archive:
        body = b"{}"
        member = tarfile.TarInfo("adcp-1/schemas/releases/3.2.0-rc.6.json")
        member.size = len(body)
        archive.addfile(member, io.BytesIO(body))
    with pytest.raises(ValueError, match="retired schema bundle 3.2.0-rc.6"):
        check_retired_schema_bundles(wheel, source)


def write_artifacts(
    directory: Path, wheel_names: list[str], source_names: list[str]
) -> tuple[Path, Path]:
    wheel = directory / "adcp-1-py3-none-any.whl"
    source = directory / "adcp-1.tar.gz"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name in wheel_names:
            archive.writestr(name, "{}")
    with tarfile.open(source, "w:gz") as archive:
        parents = {parent for name in source_names for parent in Path(name).parents}
        for parent in sorted(parents - {Path(".")}):
            entry = tarfile.TarInfo(parent.as_posix())
            entry.type = tarfile.DIRTYPE
            archive.addfile(entry)
        for name in source_names:
            entry = tarfile.TarInfo(name)
            entry.size = 2
            archive.addfile(entry, io.BytesIO(b"{}"))
    return wheel, source


def beta6_members(names: list[str]) -> dict[str, list[str]]:
    return {
        "wheel": [f"adcp/_schemas/{BETA6}/{name}" for name in names],
        "sdist": [f"adcp-1/schemas/cache/{BETA6}/{name}" for name in names],
    }


def check_beta6(wheel: Path, source: Path) -> None:
    check_retired_schema_bundles(wheel, source)
    distribution.check_beta6_schema_files(wheel, source)


def test_distribution_ships_exactly_the_listed_beta6_files(tmp_path: Path) -> None:
    names = distribution.beta6_files()
    assert len(names) == len(set(names)) == 861
    members = beta6_members(names)
    check_beta6(*write_artifacts(tmp_path, members["wheel"], members["sdist"]))


@pytest.mark.parametrize("artifact", ["wheel", "sdist"])
def test_distribution_rejects_a_missing_beta6_file(tmp_path: Path, artifact: str) -> None:
    members = beta6_members(distribution.beta6_files())
    members[artifact].pop()
    wheel, source = write_artifacts(tmp_path, members["wheel"], members["sdist"])
    with pytest.raises(ValueError, match="lacks 1 of 861"):
        check_beta6(wheel, source)


@pytest.mark.parametrize("artifact", ["wheel", "sdist"])
@pytest.mark.parametrize(
    "member",
    [
        "bundled/media-buy/package-request.json",
        "mcp/2026-07-28/manifest.json",
        "index.json.orig",
    ],
)
def test_distribution_rejects_an_unlisted_beta6_file(
    tmp_path: Path, artifact: str, member: str
) -> None:
    members = beta6_members(distribution.beta6_files())
    members[artifact] += beta6_members([member])[artifact]
    wheel, source = write_artifacts(tmp_path, members["wheel"], members["sdist"])
    with pytest.raises(ValueError, match="retired schema bundle 3.2.0-beta.6"):
        check_beta6(wheel, source)


@pytest.mark.parametrize(
    "artifact,name",
    [
        ("wheel", "adcp/other/3.2.0-beta.6/index.json"),
        ("wheel", "adcp/_schemas/3.2.0-beta.6/"),
        ("sdist", "adcp-1/src/adcp/_schemas/3.2.0-beta.6/index.json"),
        ("sdist", "other/schemas/cache/3.2.0-beta.6/index.json"),
    ],
)
def test_distribution_rejects_listed_beta6_files_elsewhere(
    tmp_path: Path, artifact: str, name: str
) -> None:
    members = beta6_members(distribution.beta6_files())
    members[artifact].append(name)
    wheel, source = write_artifacts(tmp_path, members["wheel"], members["sdist"])
    with pytest.raises(ValueError, match="retired schema bundle 3.2.0-beta.6"):
        check_beta6(wheel, source)


@pytest.mark.parametrize("change", ["short", "long", "duplicated"])
def test_beta6_file_list_must_name_861_distinct_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    names = distribution.beta6_files()
    changed = {
        "short": names[:-1],
        "long": [*names, "bundled/media-buy/package-request.json"],
        "duplicated": [*names[:-1], names[0]],
    }[change]
    listing = tmp_path / "shipped.txt"
    listing.write_text("\n".join(changed), encoding="utf-8")
    monkeypatch.setattr(distribution, "BETA6_FILE_LIST", listing)
    with pytest.raises(ValueError, match="861 distinct"):
        distribution.beta6_files()
