"""Setuptools hooks needed when the SDK is built directly from a VCS checkout."""

from __future__ import annotations

import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py as _build_py
from setuptools.command.sdist import sdist as _sdist

_REPOSITORY_ROOT = Path(__file__).resolve().parent
_PINNED_ADCP_VERSION = (_REPOSITORY_ROOT / "src" / "adcp" / "ADCP_VERSION").read_text().strip()
_CURRENT_SCHEMA_BUNDLE = (
    _PINNED_ADCP_VERSION
    if "-" in _PINNED_ADCP_VERSION
    else ".".join(_PINNED_ADCP_VERSION.split(".")[:2])
)
# 3.2 stays installed beside the 3.3 pin: it is the stable contract the SDK
# negotiates and translates with, and the preview bundle the sync keeps synced.
_BUNDLED_SCHEMA_VERSIONS = tuple(
    dict.fromkeys(("3.0", "3.1", "3.1.15", "3.2", _CURRENT_SCHEMA_BUNDLE))
)
_BETA6_BUNDLE = "3.2.0-beta.6"
_BETA6_FILE_LIST = _REPOSITORY_ROOT / "schemas" / "beta6-shipped-files.txt"


def _beta6_files() -> list[str]:
    return _BETA6_FILE_LIST.read_text(encoding="utf-8").split()


class BuildPy(_build_py):
    """Copy current and historical offline bundles into the wheel build directory.

    Release jobs pre-populate ``src/adcp/_schemas``. PEP 517 VCS installs do
    not run that release preparation step, so copying from the tracked cache
    here keeps direct Git installs functionally equivalent to released wheels.
    """

    def run(self) -> None:
        super().run()
        source_root = _REPOSITORY_ROOT / "schemas" / "cache"
        destination_root = Path(self.build_lib) / "adcp" / "_schemas"
        if destination_root.exists():
            shutil.rmtree(destination_root)
        for version in _BUNDLED_SCHEMA_VERSIONS:
            source = source_root / version
            if not source.is_dir():
                raise RuntimeError(f"required schema bundle is missing: {source}")
            shutil.copytree(
                source,
                destination_root / version,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("*.md", ".hashes.json"),
            )
        for name in _beta6_files():
            target = destination_root / _BETA6_BUNDLE / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_root / _BETA6_BUNDLE / name, target)


class SDist(_sdist):
    def make_release_tree(self, base_dir: str, files: list[str]) -> None:
        beta6 = [f"schemas/cache/{_BETA6_BUNDLE}/{name}" for name in _beta6_files()]
        super().make_release_tree(base_dir, [*files, *beta6])


setup(cmdclass={"build_py": BuildPy, "sdist": SDist})
