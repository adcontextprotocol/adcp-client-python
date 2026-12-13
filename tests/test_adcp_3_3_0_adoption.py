"""The signed AdCP 3.3.0 release is the live default and retains historical bundles.

Release identity values below come from the signed 3.3.0 release and its
``schemas/releases/3.3.0.json`` pin. 3.3.0 is the AdCP 3.3 GA release: like 3.2.1
before it, it is spoken as ``3.3`` and cached under the stable bundle key ``3.3``.
The superseded ``3.3-beta.0`` through ``3.3-beta.6``, ``3.3-rc.0`` and ``3.3-rc.3``
are no longer advertised or accepted as pins; their caches stay in the source tree
as history but leave the wheel. ``3.3-rc.3`` gets no alias: 3.3.0 bounds fields that
rc.3 left unbounded, so an rc.3 payload is not always a valid 3.3.0 payload.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from importlib.resources import files

import pytest
from jsonschema.validators import validator_for
from pydantic import TypeAdapter

from adcp._version import get_supported_adcp_versions, resolve_adcp_version
from adcp.exceptions import ConfigurationError
from adcp.reporting.feed import InMemoryReportingFeedStore
from adcp.reporting.receipts import ReportingReceiptHandler
from adcp.server.mcp_tools import MCPToolSet
from adcp.types import OptimizationGoal
from adcp.validation import schema_loader

VERSION = "3.3.0"
WIRE_VERSION = "3.3"
# A stable release caches under MAJOR.MINOR (resolve_bundle_key).
BUNDLE_KEY = "3.3"
_TODO = "TODO: fill from the signed 3.3.0 release"
# v3.3.0 source commit: the Fulcio certificate and schemas/releases/3.3.0.json
# source_commit (the v3.3.0 tag, 77d5bcd5, is its Version Packages descendant).
SOURCE = "90c34432d990439b3232f4a40c604ccea1b0c900"
# SHA-256 of https://adcontextprotocol.org/protocol/3.3.0.tgz.
BUNDLE = "4592b26a4467ea7609aee29f4fd6427b6072db49f57accc87db13c386296aa89"
# SHA-256 of test-vectors/reporting-summary/complete-summary.json.
SUMMARY_SHA = "b72eabbc00b70c1993d53140a2427ac3208e224107c66659f5f25545fb2314e0"
# Counts from _compliance/3.3.0 after the pinned sync.
MANIFEST_FILE_COUNT: int | None = 4735
PROVENANCE_FILE_COUNT: int | None = 249
PROVENANCE_SCHEMA_COUNT: int | None = 1770
SUMMARY_CASE_COUNT: int | None = 22
ROOT = files("adcp").joinpath("_compliance", VERSION)


def _pinned(value):
    """Fail loudly while a release identity value is still a placeholder."""
    if value is None or (isinstance(value, str) and value.startswith("TODO")):
        pytest.fail(f"3.3.0 release identity placeholder not filled in: {value!r}")
    return value


def test_current_pin_and_historical_roots():
    assert files("adcp").joinpath("ADCP_VERSION").read_text().strip() == VERSION
    assert resolve_adcp_version(None) == resolve_adcp_version(VERSION) == WIRE_VERSION
    assert resolve_adcp_version(WIRE_VERSION) == WIRE_VERSION
    # The 3.3 line is advertised as the stable "3.3" now that the pin is GA.
    assert set(get_supported_adcp_versions()) == {
        "3.0",
        "3.1",
        "3.2",
        WIRE_VERSION,
        "3.2-rc.7",
        # Built-in bridge for 3.3 release-candidate peers (adcp#9223); removed in 11.0.
        "3.3-rc.3",
    }
    assert resolve_adcp_version("3.3.0") == WIRE_VERSION
    assert schema_loader._resolve_schema_root(BUNDLE_KEY) is not None
    # The signed 3.2.4 bytes stay installed as the 3.2 contract for negotiation
    # and translation with 3.2 peers.
    assert resolve_adcp_version("3.2.4") == resolve_adcp_version("3.2") == "3.2"
    assert schema_loader._resolve_schema_root("3.2") is not None
    # The superseded 3.3 prereleases keep their own contract and are no longer pins.
    for previous in (
        "3.3-beta.0",
        "3.3.0-beta.0",
        "3.3-beta.1",
        "3.3.0-beta.1",
        "3.3-beta.2",
        "3.3.0-beta.2",
        "3.3-beta.3",
        "3.3.0-beta.3",
        "3.3-beta.4",
        "3.3.0-beta.4",
        "3.3-beta.5",
        "3.3.0-beta.5",
        "3.3-beta.6",
        "3.3.0-beta.6",
        "3.3-rc.0",
        "3.3.0-rc.0",
    ):
        with pytest.raises(ConfigurationError):
            resolve_adcp_version(previous)
    # rc.3 is served as the stable 3.3 contract; its archival root stays exact.
    assert resolve_adcp_version("3.3-rc.3") == resolve_adcp_version("3.3.0-rc.3") == WIRE_VERSION
    for previous in (
        "3.3-beta.0",
        "3.3-beta.1",
        "3.3-beta.2",
        "3.3-beta.3",
        "3.3-beta.4",
        "3.3-beta.5",
        "3.3-beta.6",
        "3.3-rc.0",
    ):
        assert previous not in get_supported_adcp_versions()
    assert schema_loader._resolve_schema_root("3.3.0-beta.1") is not None
    assert schema_loader._resolve_schema_root("3.3.0-beta.2") is not None
    assert schema_loader._resolve_schema_root("3.3.0-beta.3") is not None
    assert schema_loader._resolve_schema_root("3.3.0-beta.4") is not None
    assert schema_loader._resolve_schema_root("3.3.0-beta.5") is not None
    assert schema_loader._resolve_schema_root("3.3.0-beta.6") is not None
    assert schema_loader._resolve_schema_root("3.3.0-rc.0") is not None
    assert schema_loader._resolve_schema_root("3.3.0-rc.3") is not None
    for previous in ("3.2.0-rc.3", "3.2.0-rc.6", "3.2.0-rc.7"):
        assert schema_loader._resolve_schema_root(previous) is not None
        if previous == "3.2.0-rc.7":
            assert resolve_adcp_version(previous) == "3.2"
        else:
            with pytest.raises(ConfigurationError):
                resolve_adcp_version(previous)


def test_signed_release_and_package_bytes():
    provenance = json.loads(ROOT.joinpath("provenance.json").read_bytes())
    assert provenance["release"]["source_commit"] == _pinned(SOURCE)
    assert provenance["release"]["artifacts"][VERSION + ".tgz"]["sha256"] == _pinned(BUNDLE)
    assert provenance["release"]["certificate_identity"] == (
        "https://github.com/adcontextprotocol/adcp/.github/workflows/release.yml@refs/heads/main"
    )
    manifest = json.loads(ROOT.joinpath("bundle-manifest.json").read_bytes())
    assert manifest["adcp_version"] == manifest["published_version"] == VERSION
    assert manifest["file_count"] == _pinned(MANIFEST_FILE_COUNT)
    assert len(provenance["files"]) == _pinned(PROVENANCE_FILE_COUNT)
    assert len(provenance["schemas"]) == _pinned(PROVENANCE_SCHEMA_COUNT)
    for relative, expected in provenance["files"].items():
        body = ROOT.joinpath(relative).read_bytes()
        assert len(body) == expected["bytes"], relative
        assert hashlib.sha256(body).hexdigest() == expected["sha256"], relative
    # A stable release caches under its MAJOR.MINOR bundle key.
    schema_root = schema_loader._resolve_schema_root(BUNDLE_KEY)
    assert schema_root is not None
    for relative, expected in provenance["schemas"].items():
        body = (schema_root.root / relative).read_bytes()
        assert len(body) == expected["cache_bytes"], relative
        assert hashlib.sha256(body).hexdigest() == expected["cache_sha256"], relative


@pytest.mark.parametrize(
    "relative",
    [
        "media-buy/get-reporting-status-response.json",
        "bundled/media-buy/get-reporting-status-response.json",
        "mcp/2026-07-28/profiles/production/media-buy/get-reporting-status-response.json",
    ],
)
def test_signed_reporting_summary_vectors_on_live_schema(relative):
    summary_bytes = ROOT.joinpath(
        "test-vectors/reporting-summary/complete-summary.json"
    ).read_bytes()
    assert hashlib.sha256(summary_bytes).hexdigest() == _pinned(SUMMARY_SHA)
    summary = json.loads(summary_bytes)
    assert len(summary["cases"]) == _pinned(SUMMARY_CASE_COUNT)
    validator = schema_loader.get_named_validator(relative, version=VERSION)
    assert validator is not None
    for case in summary["cases"]:
        payload = deepcopy(summary["response"])
        for operation in case["patch"]:
            parts = [
                part.replace("~1", "/").replace("~0", "~")
                for part in operation["path"].split("/")[1:]
            ]
            parent = payload
            for part in parts[:-1]:
                parent = parent[part]
            if operation["op"] == "remove":
                del parent[parts[-1]]
            else:
                assert operation["op"] in {"add", "replace"}
                parent[parts[-1]] = deepcopy(operation["value"])
        assert validator.is_valid(payload) is case["valid"], (relative, case["name"])


def test_viewable_rate_requires_a_standard_and_bounded_rate():
    validator = schema_loader.get_named_validator("core/optimization-goal.json", version=VERSION)
    assert validator is not None
    goal = {
        "kind": "metric",
        "metric": "viewable_rate",
        "standard": "mrc",
        "target": {"kind": "threshold_rate", "value": 0.7},
    }
    validator.validate(goal)
    assert (
        TypeAdapter(OptimizationGoal)
        .validate_python(goal)
        .model_dump(mode="json", exclude_none=True)
        == goal
    )
    for changed in (
        {**goal, "standard": None},
        {key: value for key, value in goal.items() if key != "standard"},
        {**goal, "target": {"kind": "threshold_rate", "value": 1.1}},
        {**goal, "metric": "clicks"},
    ):
        assert not validator.is_valid(changed)


def test_default_reporting_mount_uses_current_status_schema():
    async def resolve_account(reference, context, consumer):
        return reference["account_id"]

    handler = ReportingReceiptHandler(InMemoryReportingFeedStore(), resolve_account=resolve_account)
    assert handler.get_adcp_version() == WIRE_VERSION
    tools = MCPToolSet(handler, advertise_output_schemas=True)
    output = next(
        tool["outputSchema"]
        for tool in tools.tool_definitions
        if tool["name"] == "get_reporting_status"
    )
    signed = json.loads(
        ROOT.joinpath("test-vectors/reporting-summary/complete-summary.json").read_bytes()
    )
    mounted = validator_for(output)(output)
    assert mounted.is_valid(signed["response"])
    old_periods = deepcopy(signed["response"])
    old_periods_case = next(
        case
        for case in signed["cases"]
        if case["name"] == "complete periods view retains its existing field restriction"
    )
    for operation in old_periods_case["patch"]:
        parts = operation["path"].split("/")[1:]
        parent = old_periods
        for part in parts[:-1]:
            parent = parent[part]
        if operation["op"] == "remove":
            del parent[parts[-1]]
        else:
            parent[parts[-1]] = operation["value"]
    assert not mounted.is_valid(old_periods)


def test_metric_id_stays_off_performance_standards():
    from adcp.types.domains.core.canonical_performance_standard import (
        CanonicalPerformanceStandard,
    )
    from adcp.types.domains.core.performance_standard import PerformanceStandard
    from adcp.types.domains.core.product_offer_filters import RequiredPerformanceStandard

    for model in (PerformanceStandard, CanonicalPerformanceStandard, RequiredPerformanceStandard):
        assert "metric_id" not in model.model_fields, model.__name__


def test_reporting_dimension_has_postal_area():
    # ``ReportingDimension`` is the document's known vocabulary and carries the members, and
    # ``ReportingDimensionOpen`` is the union a field annotates with -- `oneOf(enum, pattern
    # not enum)` since `patches/extensible-enums-oneof`. The owner's rule of 2026-12-13 puts
    # the plain word on the enum so a comparison reads `ReportingDimension.POSTAL_AREA`;
    # before it, the members sat on `ReportingDimensionStandard`.
    from adcp.types import ReportingDimension

    assert ReportingDimension.POSTAL_AREA.value == "postal_area"


def test_proposal_terms_changed_is_correctable():
    from adcp.server import adcp_error
    from adcp.types import ErrorCode

    assert ErrorCode.PROPOSAL_TERMS_CHANGED.value == "PROPOSAL_TERMS_CHANGED"
    [error] = adcp_error("PROPOSAL_TERMS_CHANGED")["errors"]
    assert error["code"] == "PROPOSAL_TERMS_CHANGED"
    assert error["recovery"] == "correctable"


def test_postal_area_arms_keep_their_names():
    from adcp.types.domains.core import postal_area

    assert postal_area.PostalArea1 is not None
    assert postal_area.PostalArea2 is not None


def test_a_peer_on_the_3_3_release_candidate_negotiates_its_rc3_alias():
    """An rc.3 seller is spoken to as 3.3 under its own advertised alias (adcp#9223)."""
    from adcp.compat.versions import negotiate_version

    assert negotiate_version(["3.3-rc.3", "3.2"], maximum=WIRE_VERSION) == "3.3-rc.3"
    assert negotiate_version(["3.3-rc.0", "3.2"], maximum=WIRE_VERSION) == "3.2"
    assert negotiate_version(["3.3", "3.3-rc.3", "3.2"], maximum=WIRE_VERSION) == WIRE_VERSION


def test_ga_bounds_new_and_experimental_fields():
    """adcontextprotocol/adcp#8512 bounds fields new in 3.3 or experimental.

    No SDK carve-out: the generated models enforce the signed bounds, including
    the TMP ``targeting_kvs`` key and value (255 characters).
    """
    from pydantic import ValidationError

    from adcp.types.domains.governance.get_plan_audit_logs_request import (
        GetPlanAuditLogsRequest,
    )
    from adcp.types.domains.trusted_match.context_match_response import TargetingKv

    assert TargetingKv(key="k" * 255, value="v" * 255).value == "v" * 255
    for oversized in ({"key": "k" * 256, "value": "v"}, {"key": "k", "value": "v" * 256}):
        with pytest.raises(ValidationError):
            TargetingKv(**oversized)
    request = GetPlanAuditLogsRequest(plan_ids=["plan-1"])
    assert request.plan_ids == ["plan-1"] and isinstance(request.plan_ids[0], str)
    with pytest.raises(ValidationError):
        GetPlanAuditLogsRequest(plan_ids=[f"plan-{index}" for index in range(101)])
    validator = schema_loader.get_named_validator(
        "trusted-match/context-match-response.json", version=VERSION
    )
    assert validator is not None
    targeting = validator.schema["definitions"]["targeting_kvs"]["items"]["properties"]
    assert targeting["key"]["maxLength"] == targeting["value"]["maxLength"] == 255
