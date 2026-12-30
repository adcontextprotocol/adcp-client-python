"""AdCP 3.2.7 stays an immutable, verifiable historical release after 3.2.14 adoption.

3.2.14 is the live default (see ``test_adcp_3_2_14_adoption``). The shared ``3.2`` schema
cache now holds the signed 3.2.14 bytes, so only the release-scoped, never-overwritten
assets are checked here: the audited pin, the packaged compliance provenance and its files.
"""

from __future__ import annotations

import hashlib
import json
from importlib.resources import files
from pathlib import Path

VERSION = "3.2.7"
SOURCE = "8d1d3244b2ef33e1aeb6cfc0d332dbd79125955e"
BUNDLE = "01c913f1d4771f153c5a0de39450797efbef4145b6c535dd177f10b8df43f47d"
IDENTITY = (
    "https://github.com/adcontextprotocol/adcp/.github/workflows/release.yml@refs/heads/3.2.x"
)
MANIFEST_FILE_COUNT = 4239
PROVENANCE_FILE_COUNT = 225
ROOT = files("adcp").joinpath("_compliance", VERSION)
PIN = Path(__file__).resolve().parents[1] / "schemas" / "releases" / f"{VERSION}.json"


def test_audited_pin_is_unchanged() -> None:
    pin = json.loads(PIN.read_text(encoding="utf-8"))
    assert pin["version"] == VERSION
    assert pin["source_commit"] == SOURCE
    assert pin["certificate_identity"] == IDENTITY
    assert pin["bundle_url"] == f"https://adcontextprotocol.org/protocol/{VERSION}.tgz"
    assert pin["artifacts"][f"{VERSION}.tgz"]["sha256"] == BUNDLE


def test_packaged_compliance_provenance_and_bytes_are_unchanged() -> None:
    provenance = json.loads(ROOT.joinpath("provenance.json").read_bytes())
    assert provenance["release"] == json.loads(PIN.read_bytes())
    assert provenance["release"]["artifacts"][f"{VERSION}.tgz"]["sha256"] == BUNDLE
    assert provenance["release"]["certificate_identity"] == IDENTITY
    manifest = json.loads(ROOT.joinpath("bundle-manifest.json").read_bytes())
    assert manifest["adcp_version"] == manifest["published_version"] == VERSION
    assert manifest["file_count"] == MANIFEST_FILE_COUNT
    assert len(provenance["files"]) == PROVENANCE_FILE_COUNT
    for relative, expected in provenance["files"].items():
        body = ROOT.joinpath(relative).read_bytes()
        assert len(body) == expected["bytes"], relative
        assert hashlib.sha256(body).hexdigest() == expected["sha256"], relative
