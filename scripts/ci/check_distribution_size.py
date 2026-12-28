"""Fail a release build before upload if either distribution approaches PyPI's limit."""

from __future__ import annotations

import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_BYTES = 90_000_000
BETA6_BUNDLE = "3.2.0-beta.6"
BETA6_FILE_LIST = Path(__file__).resolve().parents[2] / "schemas" / "beta6-shipped-files.txt"
BETA6_FILE_COUNT = 861
RETIRED_BUNDLES = {
    "2.5",
    "3.2.0-beta.6",
    "3.2.0-rc.3",
    "3.2.0-rc.6",
    "3.2.0-rc.7",
    "3.3.0-rc.3",
}


def check_distribution_size(directory: Path) -> tuple[Path, Path]:
    """Require one wheel and one sdist, each below the release budget."""
    artifacts = []
    for pattern in ("*.whl", "*.tar.gz"):
        found = sorted(directory.glob(pattern))
        if len(found) != 1:
            raise ValueError(f"expected one {pattern} in {directory}, found {len(found)}")
        artifacts.append(found[0])
    for artifact in artifacts:
        size = artifact.stat().st_size
        if size > MAX_BYTES:
            raise ValueError(f"{artifact.name} is {size} bytes; limit is {MAX_BYTES} bytes")
        print(f"{artifact.name}: {size} bytes (limit {MAX_BYTES})")
    return artifacts[0], artifacts[1]


def beta6_files() -> list[str]:
    names = BETA6_FILE_LIST.read_text(encoding="utf-8").split()
    if len(names) != BETA6_FILE_COUNT or len(set(names)) != BETA6_FILE_COUNT:
        raise ValueError(f"{BETA6_FILE_LIST.name} must name {BETA6_FILE_COUNT} distinct files")
    return names


def _expected_beta6_members(wheel: Path, source: Path) -> dict[Path, set[str]]:
    names = beta6_files()
    wheel_root = f"adcp/_schemas/{BETA6_BUNDLE}"
    source_root = f"{source.name.removesuffix('.tar.gz')}/schemas/cache/{BETA6_BUNDLE}"
    return {
        wheel: {f"{wheel_root}/{name}" for name in names},
        source: {f"{source_root}/{name}" for name in names},
    }


def _members(wheel: Path, source: Path) -> dict[Path, list[tuple[str, bool]]]:
    with zipfile.ZipFile(wheel) as archive:
        wheel_members = [(name, not name.endswith("/")) for name in archive.namelist()]
    with tarfile.open(source) as archive:
        source_members = [(member.name, member.isfile()) for member in archive.getmembers()]
    return {wheel: wheel_members, source: source_members}


def check_retired_schema_bundles(wheel: Path, source: Path) -> None:
    """Reject superseded schema directories in either release artifact."""
    expected = _expected_beta6_members(wheel, source)
    for artifact, members in _members(wheel, source).items():
        files = expected[artifact]
        directories = {
            parent.as_posix() for name in files for parent in PurePosixPath(name).parents
        }
        for name, is_file in members:
            if name in (files if is_file else directories):
                continue
            path = Path(name)
            retired = RETIRED_BUNDLES.intersection((*path.parts, path.stem))
            if retired:
                raise ValueError(
                    f"{artifact.name} contains retired schema bundle {sorted(retired)[0]}"
                )


def check_beta6_schema_files(wheel: Path, source: Path) -> None:
    expected = _expected_beta6_members(wheel, source)
    for artifact, members in _members(wheel, source).items():
        missing = expected[artifact] - {name for name, is_file in members if is_file}
        if missing:
            raise ValueError(
                f"{artifact.name} lacks {len(missing)} of {BETA6_FILE_COUNT} "
                f"{BETA6_BUNDLE} schema files, for example {min(missing)}"
            )


if __name__ == "__main__":
    try:
        wheel, source = check_distribution_size(
            Path(sys.argv[1]) if len(sys.argv) == 2 else Path("dist")
        )
        check_retired_schema_bundles(wheel, source)
        check_beta6_schema_files(wheel, source)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
