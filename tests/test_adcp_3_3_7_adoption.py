"""The signed AdCP 3.3.7 release is the live default and retains historical bundles.

Release identity values below come from the signed 3.3.7 release and its
``schemas/releases/3.3.7.json`` pin. 3.3.7 is a maintenance release of the 3.3
line: it is spoken as ``3.3`` and cached under the stable bundle key ``3.3``.
3.3.0 keeps its packaged compliance tree (see ``test_adcp_3_3_0_historical``).
The superseded 3.3 prereleases stay unadvertised, apart from the ``3.3-rc.3``
peer bridge.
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

VERSION = "3.3.7"
WIRE_VERSION = "3.3"
# A stable release caches under MAJOR.MINOR (resolve_bundle_key).
BUNDLE_KEY = "3.3"
_TODO = "TODO: fill from the signed 3.3.7 release"
# v3.3.7 source commit: the Fulcio certificate and schemas/releases/3.3.7.json
# source_commit (the v3.3.7 tag, d84c3354, is its Version Packages descendant).
SOURCE = "950ae7c43acf5a7b9481dff99b53f1a784c346c4"
# SHA-256 of https://adcontextprotocol.org/protocol/3.3.7.tgz.
BUNDLE = "33ae73c3fa3d8b4ca6534cd5809edbd33c77006ebdae31106fe750fd2cef40f1"
# SHA-256 of test-vectors/reporting-summary/complete-summary.json.
SUMMARY_SHA = "b72eabbc00b70c1993d53140a2427ac3208e224107c66659f5f25545fb2314e0"
# Counts from _compliance/3.3.7 after the pinned sync.
MANIFEST_FILE_COUNT: int | None = 4736
PROVENANCE_FILE_COUNT: int | None = 250
PROVENANCE_SCHEMA_COUNT: int | None = 1770
SUMMARY_CASE_COUNT: int | None = 22
ROOT = files("adcp").joinpath("_compliance", VERSION)


def _pinned(value):
    """Fail loudly while a release identity value is still a placeholder."""
    if value is None or (isinstance(value, str) and value.startswith("TODO")):
        pytest.fail(f"3.3.7 release identity placeholder not filled in: {value!r}")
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
    assert resolve_adcp_version("3.3.0") == resolve_adcp_version("3.3.7") == WIRE_VERSION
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
        "https://github.com/adcontextprotocol/adcp/.github/workflows/release.yml@refs/heads/3.3.x"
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
    from adcp.types.domains.enums.reporting_dimension import ReportingDimension

    assert ReportingDimension.postal_area.value == "postal_area"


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


def _schema_root_validator(relative):
    validator = schema_loader.get_named_validator(relative, version=VERSION)
    assert validator is not None
    return validator


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "submitted", "task_id": "task-1"},
        {"status": "working", "percentage": 40},
        {"status": "input-required", "reason": "BUDGET_REQUIRED", "partial_results": []},
        {"status": "canceled", "reason": "buyer canceled"},
    ],
    ids=lambda payload: payload["status"],
)
def test_get_products_accepts_in_flight_responses(payload):
    # adcontextprotocol/adcp#9353 (3.3.3): only completed and failed bodies are constrained.
    validator = _schema_root_validator("media-buy/get-products-response.json")
    assert validator.is_valid(payload), list(validator.iter_errors(payload))
    assert not validator.is_valid({"status": "completed"})


@pytest.mark.parametrize(
    "payload",
    [{"status": "submitted", "task_id": "task-1"}, {"status": "working", "percentage": 40}],
    ids=lambda payload: payload["status"],
)
def test_get_signals_accepts_in_flight_responses(payload):
    validator = _schema_root_validator("signals/get-signals-response.json")
    assert validator.is_valid(payload), list(validator.iter_errors(payload))
    assert not validator.is_valid({"status": "completed"})


def test_display_tag_asset_source_allows_only_buyer_uploaded():
    # 3.3.5 declares the parameter with one legal value; omitting it still works.
    from pydantic import ValidationError

    from adcp.types.domains.formats.canonical.display_tag import CanonicalFormatDisplayTag

    omitted = CanonicalFormatDisplayTag()
    assert omitted.asset_source == "buyer_uploaded"
    assert "asset_source" not in omitted.model_dump(mode="json")
    assert CanonicalFormatDisplayTag(asset_source="buyer_uploaded").model_dump(mode="json")
    with pytest.raises(ValidationError):
        CanonicalFormatDisplayTag(asset_source="seller_pre_rendered_from_brief")


REVISION_COVERAGE = json.loads(
    ROOT.joinpath("test-vectors/reporting-reconciliation/revision-coverage.json").read_bytes()
)


def _partition(vector):
    """The frozen denominators classified as one ``status_vectors`` entry says."""
    frozen = REVISION_COVERAGE["obligation_coverage"]
    coverage = {
        key: ([] if key.endswith("_ids") and key not in ("media_buy_ids", "package_ids") else value)
        for key, value in frozen.items()
    }
    coverage.update(limitations=[], status=vector["expected_status"])
    coverage.update(vector["partition"])
    return coverage


@pytest.mark.parametrize(
    "vector", REVISION_COVERAGE["status_vectors"], ids=lambda vector: vector["id"]
)
def test_signed_revision_coverage_status_vectors(vector):
    from adcp.reporting.ledger import ReportingCoverageRecord

    wire = _partition(vector)
    assert _schema_root_validator("core/reporting-coverage.json").is_valid(wire)
    # Construction refuses a status that contradicts the partition.
    assert ReportingCoverageRecord.from_wire(wire).status == vector["expected_status"]
    for other in {"full", "partial", "none", "unknown"} - {vector["expected_status"]}:
        with pytest.raises(ValueError):
            ReportingCoverageRecord.from_wire({**wire, "status": other})


@pytest.mark.parametrize(
    "vector", REVISION_COVERAGE["consumer_vectors"], ids=lambda vector: vector["id"]
)
def test_signed_revision_coverage_consumer_vectors(vector):
    from types import SimpleNamespace

    from adcp.reporting import (
        ReportingContentReading,
        ReportingPinnedDefinition,
        classify_content_mismatch,
    )
    from adcp.types.domains.core.reporting_coverage import ReportingCoverage

    status = next(
        item
        for item in REVISION_COVERAGE["status_vectors"]
        if item["id"] == vector["status_vector"]
    )
    obligation = SimpleNamespace(
        media_buy_ids=REVISION_COVERAGE["obligation_coverage"]["media_buy_ids"],
        coverage=ReportingCoverage.model_validate(REVISION_COVERAGE["obligation_coverage"]),
        period=SimpleNamespace(),
    )
    revision = SimpleNamespace(coverage=ReportingCoverage.model_validate(_partition(status)))
    rows = vector["reporting_rows"]
    mismatch = classify_content_mismatch(
        obligation=obligation,
        revision=revision,
        reading=ReportingContentReading(
            reporting_revision_id="rpr_1",
            media_buy_ids=tuple({row["media_buy_id"] for row in rows}),
            package_ids=tuple({row["package_id"] for row in rows}),
            metric_names=tuple({"impressions", "spend"} if rows else ()),
        ),
        definition=ReportingPinnedDefinition(metric_names=("impressions", "spend")),
    )
    assert mismatch == vector["expected"].get("mismatch_code")
