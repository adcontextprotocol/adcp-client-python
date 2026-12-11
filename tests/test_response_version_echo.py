"""The response ``adcp_version`` echo never stamps a field the served schema forbids (#2007)."""

from __future__ import annotations

from typing import Any

import pytest

from adcp.exceptions import ADCPTaskError
from adcp.server import ADCPHandler, ToolContext
from adcp.server.mcp_tools import create_tool_caller
from adcp.server.translate import build_mcp_error_result
from adcp.types import Error
from adcp.validation import ValidationHookConfig, validate_response
from adcp.validation.schema_validator import response_admits_property

STRICT = ValidationHookConfig(requests="strict", responses="strict")
RESPONSES_ONLY = ValidationHookConfig(requests="off", responses="strict")
REQUEST = {"buying_mode": "brief", "brief": "sports"}


class CompactSeller(ADCPHandler[ToolContext]):
    advertised_tools = {
        "get_products",
        "list_products",
        "buy_products",
        "control_media_buy",
        "get_reporting_status",
        "sync_reporting_receipts",
    }

    def __init__(self) -> None:
        self.versions: list[tuple[str, str | None]] = []

    def _record(self, tool: str, context: ToolContext | None) -> None:
        assert context is not None
        self.versions.append((tool, context.resolved_adcp_version))

    async def get_products(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("get_products", context)
        return {"products": [], "cache_scope": "public"}

    async def list_products(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("list_products", context)
        return {
            "outcome": "listed",
            "products": [],
            "feed_version": "feed-1",
            "cache_scope": "public",
        }

    async def buy_products(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("buy_products", context)
        return {
            "status": "failed",
            "errors": [{"code": "PRODUCT_UNAVAILABLE", "message": "sold out"}],
        }

    async def control_media_buy(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("control_media_buy", context)
        return {"status": "completed", "media_buy_id": "mb-1", "revision": 1}

    async def get_reporting_status(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("get_reporting_status", context)
        return {"status": "completed", "view": "summary", "accounts": []}

    async def sync_reporting_receipts(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("sync_reporting_receipts", context)
        return {"status": "completed"}


@pytest.mark.parametrize("tool", ["list_products", "buy_products", "control_media_buy"])
async def test_rc7_echo_stamps_a_corrected_3_2_response(tool: str) -> None:
    seller = CompactSeller()
    caller = create_tool_caller(seller, tool, validation=RESPONSES_ONLY)
    response = await caller({"adcp_version": "3.2-rc.7"})
    assert response["adcp_version"] == "3.2-rc.7"
    assert seller.versions == [(tool, "3.2")]


async def test_rc7_alias_is_kept_where_the_3_2_schema_admits_it() -> None:
    seller = CompactSeller()
    caller = create_tool_caller(seller, "get_products", validation=STRICT)
    response = await caller({**REQUEST, "adcp_version": "3.2-rc.7"})
    assert response["adcp_version"] == "3.2-rc.7"


async def test_alias_echo_uses_the_callers_claim_not_a_hook_rewrite() -> None:
    caller = create_tool_caller(
        CompactSeller(),
        "get_products",
        validation=STRICT,
        pre_validation_hook=lambda tool, args: {**args, "adcp_version": "3.2"},
    )
    response = await caller({**REQUEST, "adcp_version": "3.2-rc.7"})
    assert response["adcp_version"] == "3.2-rc.7"


async def test_native_claims_echo_the_served_release() -> None:
    caller = create_tool_caller(CompactSeller(), "get_products", validation=STRICT)
    assert (await caller({**REQUEST, "adcp_version": "3.3"}))["adcp_version"] == "3.3"
    assert (await caller({**REQUEST, "adcp_version": "3.2"}))["adcp_version"] == "3.2"


async def test_reporting_response_echoes_the_served_release() -> None:
    caller = create_tool_caller(CompactSeller(), "get_reporting_status")

    response = await caller({"adcp_version": "3.3"})

    assert response["adcp_version"] == "3.3"


def test_adcp_error_envelope_echoes_the_served_release() -> None:
    result = build_mcp_error_result(
        ADCPTaskError(
            operation="get_reporting_status",
            errors=[Error(code="SERVICE_UNAVAILABLE", message="reporting is unavailable")],
        ),
        method_name="get_reporting_status",
        context=ToolContext(resolved_adcp_version="3.2"),
    )

    assert result.structured_content is not None
    assert result.structured_content["adcp_version"] == "3.2"


def test_adcp_error_echo_is_independent_of_closed_success_schema() -> None:
    result = build_mcp_error_result(
        ADCPTaskError(
            operation="list_products",
            errors=[Error(code="SERVICE_UNAVAILABLE", message="catalog is unavailable")],
        ),
        method_name="list_products",
        context=ToolContext(resolved_adcp_version="3.2"),
    )

    assert result.structured_content is not None
    assert result.structured_content["adcp_version"] == "3.2"


async def test_default_mcp_context_preserves_version_on_reporting_parse_error() -> None:
    from mcp.server import MCPServer

    from adcp.server.serve import _register_tool

    caller = create_tool_caller(CompactSeller(), "sync_reporting_receipts")
    mcp = MCPServer("test-versioned-reporting-error")
    _register_tool(
        mcp,
        "sync_reporting_receipts",
        "test reporting receipt ingress",
        {"type": "object"},
        caller,
    )

    result = await mcp.call_tool("sync_reporting_receipts", {"adcp_version": "3.2"})

    assert result.structured_content is not None
    assert result.structured_content["adcp_version"] == "3.2"


async def test_reporting_parse_error_echoes_the_requested_served_release() -> None:
    context = ToolContext()
    caller = create_tool_caller(CompactSeller(), "sync_reporting_receipts")

    with pytest.raises(ADCPTaskError) as caught:
        await caller({"adcp_version": "3.2"}, context)

    result = build_mcp_error_result(
        caught.value,
        method_name="sync_reporting_receipts",
        context=context,
    )
    assert result.structured_content is not None
    assert result.structured_content["adcp_version"] == "3.2"


@pytest.mark.parametrize(
    "tool,payload",
    [
        ("list_products", {"outcome": "listed", "products": [], "feed_version": "f"}),
        ("request_proposals", {"proposals": []}),
        ("refine_proposals", {"proposals": []}),
        ("decline_proposals", {"results": []}),
        ("buy_products", {"status": "failed", "errors": []}),
        ("control_media_buy", {"status": "completed", "media_buy_id": "m", "revision": 1}),
    ],
)
def test_corrected_3_2_response_root_admits_version_echo(
    tool: str, payload: dict[str, Any]
) -> None:
    assert response_admits_property(tool, payload, "adcp_version", version="3.2")
    assert response_admits_property(tool, payload, "adcp_version", version="3.3")


@pytest.mark.parametrize(
    "tool,payload",
    [
        (
            "list_products",
            {
                "outcome": "listed",
                "products": [],
                "feed_version": "feed-1",
                "cache_scope": "public",
            },
        ),
        ("request_proposals", {"outcome": "rejected", "reason": "No matching inventory"}),
        (
            "refine_proposals",
            {
                "results": [
                    {
                        "source_proposal_id": "proposal-1",
                        "outcome": "unable",
                        "reason_code": "source_unavailable",
                        "reason": "The source proposal is unavailable",
                    }
                ],
                "products": [],
            },
        ),
        (
            "decline_proposals",
            {"results": [{"proposal_id": "proposal-1", "outcome": "declined"}]},
        ),
        (
            "buy_products",
            {
                "status": "failed",
                "errors": [{"code": "PRODUCT_UNAVAILABLE", "message": "sold out"}],
            },
        ),
        (
            "control_media_buy",
            {"status": "completed", "media_buy_id": "mb-1", "revision": 1},
        ),
    ],
)
def test_corrected_3_2_response_root_accepts_an_extra_field(
    tool: str, payload: dict[str, Any]
) -> None:
    response = {**payload, "future_field": "accepted"}

    assert validate_response(tool, response, version="3.2").valid


def test_response_admits_property_defaults() -> None:
    assert response_admits_property("get_products", {"products": []}, "adcp_version", version="3.2")
    # A submitted response is checked against its own variant's schema.
    assert response_admits_property(
        "create_media_buy", {"status": "submitted", "task_id": "t"}, "adcp_version", version="3.2"
    )
    # A tool with no shipped schema admits any property.
    assert response_admits_property("not_an_adcp_tool", {}, "adcp_version", version="3.2")
