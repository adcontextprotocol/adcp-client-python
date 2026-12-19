"""Setuptools hooks needed when the SDK is built directly from a VCS checkout."""

from __future__ import annotations

import importlib.util
import shutil
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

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
_SCHEMA_CACHE = Path("schemas") / "cache"
# Expanded projection trees. Distributions carry them as one pack per version.
_PROJECTION_DIRECTORIES = ("bundled", "mcp")


def _projection_pack_module() -> ModuleType:
    """Load the stdlib-only pack codec without importing the ``adcp`` package."""
    path = _REPOSITORY_ROOT / "src" / "adcp" / "validation" / "_projection_pack.py"
    spec = importlib.util.spec_from_file_location("_adcp_projection_pack", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_projection_pack(source: Path, destination: Path) -> None:
    """Write ``source``'s projections as one pack file in ``destination``.

    A VCS checkout holds the expanded ``bundled/`` and ``mcp/`` trees; an
    sdist holds the pack this function wrote when the sdist was made.
    """
    pack = _projection_pack_module()
    target = destination / pack.PACK_FILENAME
    if (source / "bundled").is_dir():
        target.write_bytes(pack.build_pack(source))
    elif (source / pack.PACK_FILENAME).is_file():
        shutil.copyfile(source / pack.PACK_FILENAME, target)
    else:
        raise RuntimeError(f"schema bundle has no projections: {source}")


def _ignore_projections(version_root: Path) -> Callable[[str, list[str]], set[str]]:
    """``copytree`` filter: drop docs, hashes and the top-level projection trees."""
    docs = shutil.ignore_patterns("*.md", ".hashes.json")

    def ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(docs(directory, names))
        if Path(directory) == version_root:
            ignored.update(name for name in names if name in _PROJECTION_DIRECTORIES)
        return ignored

    return ignore


class BuildPy(_build_py):
    """Copy current and historical offline bundles into the wheel build directory.

    Each version ships its modular schemas as files plus one projection pack
    (see ``adcp.validation._projection_pack``) in place of the expanded
    ``bundled/`` and ``mcp/`` trees. Copying from the tracked cache here keeps
    direct Git installs functionally equivalent to released wheels.
    """

    def run(self) -> None:
        super().run()
        source_root = _REPOSITORY_ROOT / _SCHEMA_CACHE
        destination_root = Path(self.build_lib) / "adcp" / "_schemas"
        if destination_root.exists():
            shutil.rmtree(destination_root)
        for version in _BUNDLED_SCHEMA_VERSIONS:
            source = source_root / version
            if not source.is_dir():
                raise RuntimeError(f"required schema bundle is missing: {source}")
            destination = destination_root / version
            shutil.copytree(
                source,
                destination,
                dirs_exist_ok=True,
                ignore=_ignore_projections(source),
            )
            _write_projection_pack(source, destination)


class Sdist(_sdist):
    """Ship each version's projections as a pack instead of expanded trees.

    ``MANIFEST.in`` prunes ``schemas/cache/<version>/{bundled,mcp}``; the pack
    written here is what ``BuildPy`` copies when building a wheel from the
    sdist.
    """

    def make_release_tree(self, base_dir: str, files: list[str]) -> None:
        super().make_release_tree(base_dir, files)
        for version in _BUNDLED_SCHEMA_VERSIONS:
            source = _REPOSITORY_ROOT / _SCHEMA_CACHE / version
            destination = Path(base_dir) / _SCHEMA_CACHE / version
            destination.mkdir(parents=True, exist_ok=True)
            _write_projection_pack(source, destination)


setup(cmdclass={"build_py": BuildPy, "sdist": Sdist})
