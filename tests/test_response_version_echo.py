"""The response ``adcp_version`` echo never stamps a field the served schema forbids (#2007)."""

from __future__ import annotations

from typing import Any

import pytest

from adcp.server import ADCPHandler, ToolContext
from adcp.server.mcp_tools import create_tool_caller
from adcp.validation import ValidationHookConfig
from adcp.validation.schema_validator import response_admits_property

STRICT = ValidationHookConfig(requests="strict", responses="strict")
RESPONSES_ONLY = ValidationHookConfig(requests="off", responses="strict")
REQUEST = {"buying_mode": "brief", "brief": "sports"}


class CompactSeller(ADCPHandler[ToolContext]):
    advertised_tools = {"get_products", "list_products", "buy_products", "control_media_buy"}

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


@pytest.mark.parametrize("tool", ["list_products", "buy_products", "control_media_buy"])
async def test_rc7_echo_never_stamps_a_closed_3_2_response(tool: str) -> None:
    """Compact 3.2 roots are closed and declare no ``adcp_version``."""
    seller = CompactSeller()
    caller = create_tool_caller(seller, tool, validation=RESPONSES_ONLY)
    response = await caller({"adcp_version": "3.2-rc.7"})
    assert "adcp_version" not in response
    assert seller.versions == [(tool, "3.2")]


async def test_rc7_echo_is_kept_where_the_3_2_schema_admits_it() -> None:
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


async def test_native_claims_get_no_alias_echo() -> None:
    caller = create_tool_caller(CompactSeller(), "get_products", validation=STRICT)
    assert "adcp_version" not in await caller({**REQUEST, "adcp_version": "3.3"})
    # A converted response carries the release it was served as.
    assert (await caller({**REQUEST, "adcp_version": "3.2"}))["adcp_version"] == "3.2"


@pytest.mark.parametrize(
    "tool,payload",
    [
        ("list_products", {"outcome": "listed", "products": [], "feed_version": "f"}),
        ("buy_products", {"status": "failed", "errors": []}),
        ("control_media_buy", {"status": "completed", "media_buy_id": "m", "revision": 1}),
        ("accept_proposal", {"status": "completed"}),
        ("decline_proposals", {"results": []}),
    ],
)
def test_response_admits_property_follows_the_served_schema(
    tool: str, payload: dict[str, Any]
) -> None:
    assert not response_admits_property(tool, payload, "adcp_version", version="3.2")
    assert response_admits_property(tool, payload, "adcp_version", version="3.3")


def test_response_admits_property_defaults() -> None:
    assert response_admits_property("get_products", {"products": []}, "adcp_version", version="3.2")
    # A submitted response is checked against its own variant's schema.
    assert response_admits_property(
        "create_media_buy", {"status": "submitted", "task_id": "t"}, "adcp_version", version="3.2"
    )
    # A tool with no shipped schema admits any property.
    assert response_admits_property("not_an_adcp_tool", {}, "adcp_version", version="3.2")
