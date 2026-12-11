"""``status`` on compact responses follows the served release's own schema.

AdCP 3.3 composes ``core/protocol-envelope.json`` into every response root, so
``status`` is REQUIRED on ``list_products`` and ``decline_proposals`` there. The
3.2.x roots do not compose it; the maintained schema may still admit it as an
extension. The SDK reads the envelope answer from the release's schema instead
of a version string (matches adcontextprotocol/adcp-client#3493).
"""

from __future__ import annotations

from typing import Any

import pytest

from adcp.compat.versions import convert_payload
from adcp.server.mcp_tools import _normalize_response_envelope
from adcp.types.domains.core.protocol_envelope import ProtocolEnvelope
from adcp.types.domains.media_buy.decline_proposals_response import DeclineProposalsResponse1
from adcp.types.domains.media_buy.list_products_response import ListProductsResponse1
from adcp.validation import validate_response
from adcp.validation._response_envelope import uses_task_status_envelope
from adcp.validation.schema_loader import _is_protocol_envelope_arm, get_validator

COMPOSED = "3.3"
PRECOMPOSED = "3.2"

LISTED: dict[str, Any] = {
    "outcome": "listed",
    "products": [],
    "feed_version": "v1",
    "cache_scope": "public",
}
DECLINED: dict[str, Any] = {"results": [{"proposal_id": "proposal-1", "outcome": "declined"}]}
COMPACT = [("list_products", LISTED, True), ("decline_proposals", DECLINED, False)]


@pytest.mark.parametrize("tool", ["list_products", "decline_proposals"])
def test_release_schema_decides_whether_status_belongs(tool: str) -> None:
    assert uses_task_status_envelope(tool, COMPOSED) is True
    assert uses_task_status_envelope(tool, "3.3.0-beta.3") is True
    assert uses_task_status_envelope(tool, None) is True  # the SDK pin is 3.3.0
    assert uses_task_status_envelope(tool, PRECOMPOSED) is False
    assert uses_task_status_envelope(tool, "3.2.7") is False
    # A release that predates the composition keeps its own contract even when
    # it is a 3.3 prerelease.
    assert uses_task_status_envelope(tool, "3.3-beta.2") is False


@pytest.mark.parametrize("tool", ["get_products", "create_media_buy", "sync_creatives"])
@pytest.mark.parametrize("version", [COMPOSED, PRECOMPOSED, None])
def test_every_other_tool_keeps_the_status_envelope(tool: str, version: str | None) -> None:
    assert uses_task_status_envelope(tool, version) is True


def test_a_release_with_no_schema_falls_back_to_the_release_that_composed_the_envelope() -> None:
    """No schema to consult: an unparseable version keeps the compact exception, and a
    release at or past the first one that composes the envelope has it."""
    assert uses_task_status_envelope("list_products", "not-a-version") is False
    assert uses_task_status_envelope("list_products", "9.9") is True
    assert uses_task_status_envelope("decline_proposals", "3.2.99") is False


def test_a_3_2_release_that_composes_the_envelope_flips_the_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The release's schema decides: serve the composed schema as 3.2's and the answer follows."""
    from adcp.validation import schema_loader

    composed = schema_loader.get_schema("list_products", "sync", version=COMPOSED)
    assert composed is not None
    state = schema_loader._ensure_state(PRECOMPOSED)
    assert state is not None
    monkeypatch.setattr(state, "composes_envelope", {})
    assert uses_task_status_envelope("list_products", PRECOMPOSED) is False

    monkeypatch.setattr(state, "composes_envelope", {})
    monkeypatch.setattr(schema_loader, "get_schema", lambda *args, **kwargs: composed)
    assert uses_task_status_envelope("list_products", PRECOMPOSED) is True


@pytest.mark.parametrize(("tool", "body", "accepts_completed_status"), COMPACT)
def test_composed_release_requires_status_and_3_2_follows_its_extension_policy(
    tool: str, body: dict[str, Any], accepts_completed_status: bool
) -> None:
    composed = get_validator(tool, "sync", version=COMPOSED)
    precomposed = get_validator(tool, "sync", version=PRECOMPOSED)
    assert composed is not None and precomposed is not None
    with_status = {**body, "status": "completed"}
    assert composed.is_valid(with_status)
    assert not composed.is_valid(body)
    assert precomposed.is_valid(body)
    assert precomposed.is_valid(with_status) is accepts_completed_status


@pytest.mark.parametrize(("tool", "body", "accepts_completed_status"), COMPACT)
def test_validate_response_supplies_the_status_a_composed_release_requires(
    tool: str, body: dict[str, Any], accepts_completed_status: bool
) -> None:
    assert validate_response(tool, body, version=COMPOSED).valid
    assert validate_response(tool, body, version=PRECOMPOSED).valid
    assert (
        validate_response(tool, {**body, "status": "completed"}, version=PRECOMPOSED).valid
        is accepts_completed_status
    )


@pytest.mark.parametrize(("tool", "body", "_accepts_completed_status"), COMPACT)
def test_server_emits_status_only_where_the_served_release_has_it(
    tool: str, body: dict[str, Any], _accepts_completed_status: bool
) -> None:
    served_3_3 = dict(body)
    _normalize_response_envelope(tool, served_3_3, {}, adcp_version=COMPOSED)
    assert served_3_3["status"] == "completed"

    served_3_2 = dict(body)
    _normalize_response_envelope(tool, served_3_2, {}, adcp_version=PRECOMPOSED)
    assert "status" not in served_3_2


def test_typed_default_status_does_not_reach_a_precomposed_3_2_root() -> None:
    dumped = ListProductsResponse1(**LISTED).model_dump(mode="json", exclude_none=True)
    assert dumped["status"] == "completed"  # the typed model carries the 3.3 default
    _normalize_response_envelope("list_products", dumped, {}, adcp_version=PRECOMPOSED)
    assert "status" not in dumped
    assert validate_response("list_products", dumped, version=PRECOMPOSED).valid


def test_a_submitted_decline_keeps_its_status_under_both_releases() -> None:
    for version in (COMPOSED, PRECOMPOSED):
        submitted = {"status": "submitted", "task_id": "task-1"}
        _normalize_response_envelope("decline_proposals", submitted, {}, adcp_version=version)
        assert submitted == {"status": "submitted", "task_id": "task-1"}


def test_conversion_down_drops_status_that_3_2_does_not_define() -> None:
    for tool, body, _accepts_completed_status in COMPACT:
        converted = convert_payload(
            tool,
            {**body, "status": "completed"},
            direction="sync",
            source_version=COMPOSED,
            target_version=PRECOMPOSED,
        )
        assert "status" not in converted.payload
        assert [loss.pointer for loss in converted.losses] == ["/status"]


def test_conversion_up_supplies_the_status_a_3_3_root_requires() -> None:
    for tool, body, _accepts_completed_status in COMPACT:
        converted = convert_payload(
            tool, body, direction="sync", source_version=PRECOMPOSED, target_version=COMPOSED
        )
        assert converted.payload["status"] == "completed"
        assert validate_response(tool, converted.payload, version=COMPOSED).valid


def test_conversion_down_keeps_a_submitted_status() -> None:
    converted = convert_payload(
        "decline_proposals",
        {"status": "submitted", "task_id": "task-1"},
        direction="submitted",
        source_version=COMPOSED,
        target_version=PRECOMPOSED,
    )
    assert converted.payload["status"] == "submitted"
    assert converted.losses == ()


def test_envelope_arm_is_recognised_inlined_or_by_reference() -> None:
    assert _is_protocol_envelope_arm(
        {"$ref": "https://adcontextprotocol.org/schemas/3.3.0-beta.3/core/protocol-envelope.json"}
    )
    assert _is_protocol_envelope_arm(
        {"required": ["status"], "properties": {"status": {"type": "string"}}}
    )
    assert not _is_protocol_envelope_arm({"$ref": "https://example.test/core/context.json"})
    assert not _is_protocol_envelope_arm({"properties": {"status": {"type": "string"}}})
    assert not _is_protocol_envelope_arm("not a schema")


@pytest.mark.parametrize("model", [ListProductsResponse1, DeclineProposalsResponse1])
def test_generated_responses_inherit_the_protocol_envelope_fields(model: type) -> None:
    assert issubclass(model, ProtocolEnvelope)
    for field in (
        "status",
        "task_id",
        "timestamp",
        "adcp_version",
        "adcp_major_version",
        "replayed",
    ):
        assert field in model.model_fields, field
