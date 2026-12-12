"""Negotiation from the release a seller served when it omits supported_versions.

``adcp.supported_versions`` is optional in ``get_adcp_capabilities``. GA
TypeScript sellers (``@adcp/sdk`` 17.x with a stable pin and no configured
list) omit it and serve ``adcp_version: "3.3"``. Buyers once held every such
seller to 3.0, and tools without a 3.0 schema failed before anything was
sent (adcontextprotocol/adcp nightly interop run 47618268520).
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest

from adcp import ADCPClient
from adcp.compat.versions import CONVERSION_METADATA_KEY, supported_versions_from_served
from adcp.types import GetPrincipalRequest, GetProductsRequest, RequestAccountRequest
from adcp.types.core import AgentConfig, Protocol, TaskResult, TaskStatus

_KEY = {"brand": {"domain": "acme.example"}, "operator": "agency.example"}


def _client(**kwargs: Any) -> ADCPClient:
    return ADCPClient(
        AgentConfig(id="seller", agent_uri="https://seller.example/mcp/", protocol=Protocol.MCP),
        account_policy="off",
        **kwargs,
    )


def _ts_capabilities(served: str | None) -> dict[str, Any]:
    """The ``get_adcp_capabilities`` body of a default ``@adcp/sdk`` 17.1 seller.

    ``status`` is carried because the document REQUIRES it and the subject here is
    negotiation. Requiredness is a conjunction: nothing in
    ``protocol/get-adcp-capabilities-response.json`` names ``status``, and
    ``core/protocol-envelope.json`` requires it one ``allOf`` up, so a body without it is
    refused however complete it looks on its own.

    Omitting it did not test a tolerant client, it tested the REFUSAL path and nothing else.
    ``client.py:2225`` states the policy: a response that fails validation while still
    looking structurally like v3 is a defect in what the AGENT put on the wire, and the
    client raises ``_CapabilitiesFetchError`` rather than negotiating. So all eight tests reached that
    raise, no second call was ever sent, and each failed as ``<tool> was never sent`` --
    a message about the fixture, reading as a defect in the dispatcher.
    """
    body: dict[str, Any] = {
        "status": "completed",
        "adcp": {"major_versions": [3], "idempotency": {"supported": False}},
        "supported_protocols": ["media_buy"],
    }
    if served is not None:
        body["adcp_version"] = served
    return body


class _FakeSeller:
    """Answers discovery with ``capabilities`` and records every other call."""

    def __init__(self, capabilities: dict[str, Any]) -> None:
        self.capabilities = capabilities
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def respond(self, tool: str, params: dict[str, Any]) -> TaskResult[Any]:
        self.calls.append((tool, params))
        if tool == "get_adcp_capabilities":
            return TaskResult(status=TaskStatus.COMPLETED, success=True, data=self.capabilities)
        # The negotiation, not the seller's answer, is under test.
        return TaskResult(status=TaskStatus.FAILED, success=False, error="not under test")

    def sent(self, tool: str) -> dict[str, Any]:
        matches = [params for name, params in self.calls if name == tool]
        assert matches, f"{tool} was never sent: {[name for name, _ in self.calls]}"
        return matches[-1]


def _attach(client: ADCPClient, seller: _FakeSeller) -> None:
    client.adapter._call_mcp_tool_wire = AsyncMock(side_effect=seller.respond)


async def _call(client: ADCPClient, tool: str) -> TaskResult[Any]:
    if tool == "get_principal":
        return await client.get_principal(GetPrincipalRequest())
    return await client.request_account(
        RequestAccountRequest.model_validate({"idempotency_key": "served-version-001", **_KEY})
    )


@pytest.mark.parametrize("tool", ["get_principal", "request_account"])
async def test_ts_17_seller_without_supported_versions_negotiates_3_3(tool):
    """get_principal has no 3.1 schema and request_account none before 3.3."""
    seller = _FakeSeller(_ts_capabilities("3.3"))
    client = _client(adcp_version="3.3")
    _attach(client, seller)

    result = await _call(client, tool)

    params = seller.sent(tool)
    assert params["adcp_version"] == "3.3"
    assert result.dispatched is not False
    assert result.metadata[CONVERSION_METADATA_KEY]["losses"] == []


async def test_seller_serving_3_2_without_a_list_negotiates_3_2():
    seller = _FakeSeller(_ts_capabilities("3.2"))
    client = _client(adcp_version="3.3")
    _attach(client, seller)

    await client.get_principal(GetPrincipalRequest())

    assert seller.sent("get_principal")["adcp_version"] == "3.2"


async def test_seller_serving_3_2_refuses_a_3_3_only_tool_before_dispatch():
    seller = _FakeSeller(_ts_capabilities("3.2"))
    client = _client(adcp_version="3.3")
    _attach(client, seller)

    result = await _call(client, "request_account")

    assert not result.success
    assert result.dispatched is False
    assert "request_account is unavailable in AdCP 3.2" in result.error
    assert [name for name, _ in seller.calls] == ["get_adcp_capabilities"]


async def test_seller_serving_nothing_with_major_3_stays_on_3_0():
    """A 3.0 seller predates adcp_version; the major-only rule still applies."""
    seller = _FakeSeller(_ts_capabilities(None))
    client = _client(adcp_version="3.3")
    _attach(client, seller)

    products = await client.get_products(
        GetProductsRequest.model_validate({"buying_mode": "brief", "brief": "video"})
    )
    assert products.metadata[CONVERSION_METADATA_KEY]["wire_version"] == "3.0"
    assert seller.sent("get_products")["adcp_major_version"] == 3

    # get_principal has no 3.0 schema: refused before dispatch, as before.
    result = await _call(client, "get_principal")
    assert result.dispatched is False
    assert "get_principal is unavailable" in result.error
    assert "get_principal" not in [name for name, _ in seller.calls]


async def test_advertised_supported_versions_still_win_over_the_served_release():
    capabilities = _ts_capabilities("3.3")
    capabilities["adcp"]["supported_versions"] = ["3.0", "3.2"]
    seller = _FakeSeller(capabilities)
    client = _client(adcp_version="3.3")
    _attach(client, seller)

    await client.get_principal(GetPrincipalRequest())

    assert seller.sent("get_principal")["adcp_version"] == "3.2"


async def test_per_call_ceiling_bounds_a_newer_served_release():
    seller = _FakeSeller(_ts_capabilities("3.3"))
    client = _client(adcp_version="3.3")
    _attach(client, seller)

    await client.get_principal(GetPrincipalRequest(adcp_version="3.2"))

    assert seller.sent("get_principal")["adcp_version"] == "3.2"


async def test_cached_capabilities_keep_their_served_release():
    seller = _FakeSeller(_ts_capabilities("3.2"))
    client = _client(adcp_version="3.3")
    _attach(client, seller)

    await client.get_principal(GetPrincipalRequest())
    await client.get_principal(GetPrincipalRequest())

    tools = [name for name, _ in seller.calls]
    assert tools.count("get_adcp_capabilities") == 1
    assert [p["adcp_version"] for n, p in seller.calls if n == "get_principal"] == ["3.2", "3.2"]

    # A refresh replaces the served release together with the capabilities.
    seller.capabilities = _ts_capabilities("3.3")
    await client.refresh_capabilities()
    await client.get_principal(GetPrincipalRequest())
    assert seller.sent("get_principal")["adcp_version"] == "3.3"


@pytest.mark.parametrize(
    ("served", "maximum", "expected"),
    [
        # Same line, patch precision, or the line's own release candidates.
        ("3.3", "3.3", ["3.3"]),
        ("3.3.0", "3.3", ["3.3"]),
        ("3.3-rc.3", "3.3", ["3.3"]),
        ("3.3-rc.0", "3.3", ["3.3"]),
        # A newer line of the major speaks this call's ceiling.
        ("3.4", "3.3", ["3.3"]),
        ("3.3", "3.1", ["3.1"]),
        # An older shipped line, including a shipped alias, is that line.
        ("3.2", "3.3", ["3.2"]),
        ("3.2.1", "3.3", ["3.2"]),
        ("3.2-rc.7", "3.3", ["3.2-rc.7"]),
        ("3.0", "3.3", ["3.0"]),
        # No evidence: absent, malformed, cross-major, unshipped old preview.
        (None, "3.3", None),
        ("", "3.3", None),
        ("latest", "3.3", None),
        ("4.0", "3.3", None),
        ("2.5", "3.3", None),
        ("3.2-rc.3", "3.3", None),
        # A preview ceiling is established only by an exact advertised entry.
        ("3.3", "3.3-rc.0", None),
        # The built-in alias of the stable release is that release.
        ("3.3", "3.3-rc.3", ["3.3-rc.3"]),
    ],
)
def test_supported_versions_from_served(served, maximum, expected):
    assert supported_versions_from_served(served, maximum=maximum) == expected
