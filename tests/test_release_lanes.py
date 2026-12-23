from __future__ import annotations

import os
import shutil

import pytest

from adcp.validation import schema_loader
from tests import _release_lanes
from tests.conformance.reporting._hardening_installed import Results

pytest_plugins = ["pytester"]


@pytest.fixture
def installed_without(monkeypatch, tmp_path):
    def install(release: str, relative: str) -> None:
        shipped = schema_loader._resolve_schema_root(release)
        assert shipped is not None
        bundle = tmp_path / "bundle"
        shutil.copytree(shipped.root, bundle, copy_function=os.symlink)
        (bundle / relative).unlink()
        monkeypatch.setattr(_release_lanes, "INSTALLED_PACKAGE", True)
        monkeypatch.setattr(
            schema_loader,
            "_resolve_schema_root",
            lambda key=None: schema_loader._SchemaRoot(bundle),
        )

    return install


@pytest.mark.parametrize(
    "release, relative",
    [
        ("3.2", "index.json"),
        ("3.3", "index.json"),
        ("3.2.0-beta.6", "index.json"),
        ("3.2.0-beta.6", "media-buy/package-request.json"),
    ],
)
def test_a_release_the_wheel_ships_fails_without_one_of_its_files(
    installed_without, release, relative
):
    installed_without(release, relative)

    with pytest.raises(AssertionError, match=f"{release}/{relative} is missing"):
        _release_lanes.frozen_input_available(release, relative)


def test_a_listed_historical_release_may_be_absent(installed_without):
    installed_without("3.2", "index.json")

    assert not _release_lanes.frozen_input_available("3.2.0-rc.3")


SKIPPING_MODULES = {
    "source_only": """
        import pytest

        def test_probe():
            pytest.skip("source tree only: not shipped")
    """,
    "missing_driver": """
        import pytest

        def test_probe():
            pytest.skip("ADCP_PG_TEST_URL not set, requires real PostgreSQL")
    """,
    "module_import": """
        import pytest

        pytest.importorskip("adcp_absent_module")
    """,
    "unexplained": """
        import pytest

        def test_probe():
            pytest.skip("not today")
    """,
}


@pytest.mark.parametrize(
    "skip, driver_absent, accepted",
    [
        ("source_only", False, True),
        ("missing_driver", True, True),
        ("source_only", True, False),
        ("missing_driver", False, False),
        ("module_import", False, False),
        ("module_import", True, False),
        ("unexplained", False, False),
        ("unexplained", True, False),
    ],
)
def test_installed_lanes_accept_only_the_skips_their_install_explains(
    pytester, skip, driver_absent, accepted
):
    pytester.makepyfile(test_probe=SKIPPING_MODULES[skip])
    recorder = Results()

    pytester.inline_run("-p", "no:cacheprovider", plugins=[recorder])
    violations = recorder.skip_violations(
        driver_absent=driver_absent, driver_modules=("test_probe.py",)
    )

    assert recorder.skipped == 1
    assert (violations == []) is accepted, violations
