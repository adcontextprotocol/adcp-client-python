"""The maintained 3.2 validation cache comes from signed AdCP 3.2.12 bytes."""

from __future__ import annotations

import json
from pathlib import Path

from adcp.validation import schema_loader

VERSION = "3.2.12"
WIRE_VERSION = "3.2"
SOURCE = "b3743fbb45931d78548614a9b5210016203f7f76"
BUNDLE = "dc648e53eec394f2fe3c18c634c49d53d7f27d740571ffc0ec443756aa2edc9a"
IDENTITY = (
    "https://github.com/adcontextprotocol/adcp/.github/workflows/release.yml@refs/heads/3.2.x"
)
ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "schemas" / "releases" / f"{VERSION}.json"


def test_audited_pin_names_the_signed_maintenance_release() -> None:
    pin = json.loads(PIN.read_text(encoding="utf-8"))

    assert pin["version"] == VERSION
    assert pin["source_commit"] == SOURCE
    assert pin["certificate_identity"] == IDENTITY
    assert pin["bundle_url"] == f"https://adcontextprotocol.org/protocol/{VERSION}.tgz"
    assert pin["artifacts"][f"{VERSION}.tgz"]["sha256"] == BUNDLE


def test_3_2_cache_manifest_names_the_maintenance_release() -> None:
    schema_root = schema_loader._resolve_schema_root(WIRE_VERSION)
    assert schema_root is not None
    manifest = json.loads((schema_root.root / "manifest.json").read_text(encoding="utf-8"))

    assert manifest["adcp_version"] == VERSION
