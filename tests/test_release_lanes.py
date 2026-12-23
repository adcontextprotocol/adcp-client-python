from __future__ import annotations

import pytest

from adcp.validation import schema_loader
from tests import _release_lanes
from tests.conformance.reporting._hardening_installed import Results

pytest_plugins = ["pytester"]


@pytest.fixture
def installed_without_index(monkeypatch, tmp_path):
    def install(release: str) -> None:
        shipped = schema_loader._resolve_schema_root(release)
        assert shipped is not None
        for entry in shipped.root.iterdir():
            if entry.name != "index.json":
                (tmp_path / entry.name).symlink_to(entry)
        monkeypatch.setattr(_release_lanes, "INSTALLED_PACKAGE", True)
        monkeypatch.setattr(
            schema_loader,
            "_resolve_schema_root",
            lambda key=None: schema_loader._SchemaRoot(tmp_path),
        )

    return install


@pytest.mark.parametrize("release", ["3.2", "3.3"])
def test_a_stable_release_without_its_index_fails(installed_without_index, release):
    installed_without_index(release)

    with pytest.raises(AssertionError, match=f"{release}/index.json is missing"):
        _release_lanes.frozen_input_available(release)


def test_a_listed_historical_release_may_be_absent(installed_without_index):
    installed_without_index("3.2")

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
