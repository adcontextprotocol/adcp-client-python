from pathlib import Path

import pytest

import adcp
from adcp.validation import schema_loader
from adcp.validation.version import resolve_bundle_key

_SOURCE_PACKAGE = Path(__file__).resolve().parents[1] / "src" / "adcp"

HISTORICAL_RELEASES = frozenset({"3.2.0-beta.6", "3.2.0-rc.3", "3.2.0-rc.6"})

INSTALLED_PACKAGE = not Path(adcp.__file__).resolve().is_relative_to(_SOURCE_PACKAGE)

source_only = pytest.mark.skipif(
    INSTALLED_PACKAGE, reason="source tree only: the wheel does not ship this release bundle"
)


def frozen_input_available(version: str, relative: str = "index.json") -> bool:
    release = resolve_bundle_key(version)
    root = schema_loader._resolve_schema_root(release)
    if root is not None and (root.root / relative).is_file():
        return True
    if INSTALLED_PACKAGE and release in HISTORICAL_RELEASES:
        return False
    raise AssertionError(f"required schema input {release}/{relative} is missing")


def needs_frozen_input(version: str, relative: str = "index.json") -> pytest.MarkDecorator:
    return pytest.mark.skipif(
        not frozen_input_available(version, relative),
        reason=f"source tree only: this installation has no {version}/{relative}",
    )
