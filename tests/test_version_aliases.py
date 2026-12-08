"""Per-server wire version aliases, the built-in 3.3-rc.3 alias, and the echo rule.

Covers ``serve(version_aliases=...)`` and the built-in ``3.3-rc.3`` alias
(#2009), ``VERSION_UNSUPPORTED`` details and the pre-validation hook contract
(#2008): the ``"*"`` hook and middleware ordering. The echo rule itself is
pinned in ``test_response_version_echo.py`` (#2007).
"""

from __future__ import annotations

import importlib
import json
from typing import Any
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from adcp._version import get_supported_adcp_versions
from adcp.exceptions import ADCPTaskError, ConfigurationError
from adcp.server import (
    GLOBAL_PRE_VALIDATION_HOOK_KEY,
    ADCPHandler,
    ServeConfig,
    ToolContext,
    compose_pre_validation_hooks,
    create_a2a_server,
    create_mcp_server,
)
from adcp.server.a2a_server import ADCPAgentExecutor
from adcp.server.mcp_tools import MCPToolSet, create_mcp_tools, create_tool_caller
from adcp.server.responses import capabilities_response
from adcp.server.version_policy import ServedVersions, resolve_supported_versions
from adcp.validation import ValidationHookConfig, get_validator
from adcp.validation.envelope import detect_wire_version

STRICT = ValidationHookConfig(requests="strict", responses="strict")
RESPONSES_ONLY = ValidationHookConfig(requests="off", responses="strict")
REQUEST = {"buying_mode": "brief", "brief": "sports"}
NO_IDEMPOTENCY = {"supported": False}


class AliasSeller(ADCPHandler[ToolContext]):
    advertised_tools = {
        "get_products",
        "get_adcp_capabilities",
        "get_task_status",
        "list_products",
        "buy_products",
        "control_media_buy",
    }

    def __init__(self) -> None:
        self.versions: list[tuple[str, str | None, str | None]] = []
        self.capabilities = capabilities_response(["media_buy"], idempotency=NO_IDEMPOTENCY)

    def _record(self, tool: str, context: ToolContext | None) -> None:
        assert context is not None
        self.versions.append(
            (tool, context.resolved_adcp_version, context.application_adcp_version)
        )

    async def get_products(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("get_products", context)
        return {"products": [], "cache_scope": "public"}

    async def get_adcp_capabilities(self, params: Any, context: ToolContext | None = None) -> Any:
        return self.capabilities

    async def get_task_status(self, params: Any, context: ToolContext | None = None) -> Any:
        self._record("get_task_status", context)
        return {
            "task_id": "task_1",
            "task_type": "get_products",
            "protocol": "media-buy",
            "status": "completed",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
        }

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


# ---------------------------------------------------------------------------
# Built-in 3.3-rc.3 alias (adcontextprotocol/adcp#9223)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("claim", ["3.3-rc.3", "3.3.0-rc.3"])
def test_builtin_rc3_alias_resolves_to_stable_and_is_advertised(claim: str) -> None:
    assert detect_wire_version({"adcp_version": claim}) == "3.3"
    assert "3.3-rc.3" in get_supported_adcp_versions()
    assert "3.3-rc.3" in capabilities_response(["media_buy"])["adcp"]["supported_versions"]
    aliased = get_validator("get_products", "sync", version="3.3-rc.3")
    stable = get_validator("get_products", "sync", version="3.3")
    assert aliased is not None and stable is not None
    assert aliased.schema == stable.schema


async def test_builtin_rc3_request_is_served_and_validated_as_3_3() -> None:
    seller = AliasSeller()
    caller = create_tool_caller(seller, "get_products", validation=STRICT)
    response = await caller({**REQUEST, "adcp_version": "3.3-rc.3"})
    assert seller.versions == [("get_products", "3.3", "3.3")]
    assert response["adcp_version"] == "3.3-rc.3"


# ---------------------------------------------------------------------------
# serve(version_aliases=...) configuration
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "aliases,match",
    [
        ({"3.3": "3.2"}, "serves natively"),
        ({"2.5": "3.3"}, "another major"),
        ({"3.1-rc.2": "3.1-beta"}, "does not serve natively"),
        ({"3.2-rc.9": "3.2-rc.7"}, "does not serve natively"),
        ({"3.3-rc.2": "3.3-rc.3"}, "does not serve natively"),
        # A key must be a prerelease of its target's own release line.
        ({"3.4": "3.3"}, "prerelease of its target's release line"),
        ({"3.3-beta.1": "3.2"}, "prerelease of its target's release line"),
        ({"3.2-rc.8": "3.3"}, "prerelease of its target's release line"),
        ({"3.3-rc.2": "2.5"}, "prerelease of its target's release line"),
        ({"4.0-rc.1": "3.3"}, "another major"),
        ({"3.3.0-rc.2": "3.3"}, "release precision"),
        ({"3.2-rc.7": "3.3"}, "built-in alias"),
        ({"not-a-version": "3.3"}, "not a valid AdCP version"),
        ({"3.3-rc.2": 3}, "strings"),
        (["3.3-rc.2"], "mapping"),
    ],
)
@pytest.mark.parametrize(
    "factory",
    [
        ServeConfig,
        create_mcp_server,
        create_a2a_server,
        MCPToolSet,
        create_mcp_tools,
        create_tool_caller,
    ],
)
def test_invalid_aliases_fail_at_construction(factory: Any, aliases: Any, match: str) -> None:
    with pytest.raises(ConfigurationError, match=match):
        if factory is ServeConfig:
            factory(version_aliases=aliases)
        elif factory is create_tool_caller:
            factory(AliasSeller(), "get_products", version_aliases=aliases)
        else:
            factory(AliasSeller(), version_aliases=aliases)


def test_alias_target_must_be_in_the_explicit_selection() -> None:
    with pytest.raises(ConfigurationError, match=r"choose a target from \['3.2'\]"):
        resolve_supported_versions(["3.2"], version_aliases={"3.3-rc.2": "3.3"})


def test_served_set_lists_aliases_after_the_native_selection() -> None:
    default = resolve_supported_versions(None, version_aliases={"3.3-rc.2": "3.3"})
    assert isinstance(default, ServedVersions)
    assert default.explicit is False
    assert default.aliases == {"3.3-rc.2": "3.3"}
    assert default[-1] == "3.3-rc.2" and "3.3" in default
    explicit = resolve_supported_versions(["3.3"], version_aliases={"3.3-rc.2": "3.3"})
    assert explicit == ("3.3", "3.3-rc.2")
    assert isinstance(explicit, ServedVersions) and explicit.explicit
    # A served set passes through unchanged and merges further aliases.
    assert resolve_supported_versions(explicit) is explicit
    merged = resolve_supported_versions(explicit, version_aliases={"3.3-rc.1": "3.3"})
    assert merged == ("3.3", "3.3-rc.2", "3.3-rc.1")
    # Restating a built-in alias selects it natively; nothing else changes.
    assert resolve_supported_versions(None, version_aliases={"3.3-rc.3": "3.3"}) is None
    assert resolve_supported_versions(["3.3"], version_aliases={"3.3-rc.3": "3.3"}) == (
        "3.3",
        "3.3-rc.3",
    )


def test_serve_and_config_fold_aliases_into_the_served_set() -> None:
    serve_module = importlib.import_module("adcp.server.serve")
    aliases = {"3.3-rc.2": "3.3"}
    config = ServeConfig(supported_versions=["3.3"], version_aliases=aliases)
    aliases["3.3-rc.1"] = "3.3"
    assert config.version_aliases == {"3.3-rc.2": "3.3"}
    for kwargs in (
        {"config": config},
        {"supported_versions": ["3.3"], "version_aliases": {"3.3-rc.2": "3.3"}},
    ):
        with patch.object(serve_module, "_serve_mcp") as run:
            serve_module.serve(AliasSeller(), **kwargs)
        served = run.call_args.kwargs["supported_versions"]
        assert served == ("3.3", "3.3-rc.2")
        assert served.aliases == {"3.3-rc.2": "3.3"}


def test_decisioning_serve_forwards_aliases() -> None:
    from adcp.decisioning import serve as decisioning_serve
    from tests.test_decisioning_serve import _BarePlatform

    # ``adcp.server.serve`` is also the name of the re-exported function, so
    # resolve the submodule explicitly; a dotted patch target picks the
    # function on Python 3.10.
    serve_module = importlib.import_module("adcp.server.serve")
    with patch.object(serve_module, "serve") as run:
        decisioning_serve(
            _BarePlatform(), version_aliases={"3.3-rc.2": "3.3"}, validate_at_init=False
        )
    assert run.call_args.kwargs["version_aliases"] == {"3.3-rc.2": "3.3"}


# ---------------------------------------------------------------------------
# Dispatch: routing, validation, echo, VERSION_UNSUPPORTED
# ---------------------------------------------------------------------------


async def test_alias_is_routed_validated_and_echoed_as_its_target() -> None:
    seller = AliasSeller()
    caller = create_tool_caller(
        seller, "get_products", validation=STRICT, version_aliases={"3.3-rc.2": "3.3"}
    )
    response = await caller({**REQUEST, "adcp_version": "3.3-rc.2"})
    assert seller.versions == [("get_products", "3.3", "3.3")]
    assert response["adcp_version"] == "3.3-rc.2"


async def test_alias_of_an_older_release_is_converted_and_validated_there() -> None:
    seller = AliasSeller()
    caller = create_tool_caller(
        seller, "get_products", validation=STRICT, version_aliases={"3.2-rc.8": "3.2"}
    )
    response = await caller({**REQUEST, "adcp_version": "3.2-rc.8"})
    # The buyer is served 3.2; the handler runs on the SDK's 3.3.
    assert seller.versions == [("get_products", "3.2", "3.3")]
    assert response["adcp_version"] == "3.2-rc.8"


async def test_version_unsupported_reports_the_effective_served_list() -> None:
    caller = create_tool_caller(AliasSeller(), "get_products", version_aliases={"3.3-rc.2": "3.3"})
    with pytest.raises(ADCPTaskError) as caught:
        await caller({**REQUEST, "adcp_version": "3.3-rc.1"})
    error = caught.value.errors[0]
    assert error.code == "VERSION_UNSUPPORTED"
    assert error.details["claimed_version"] == "3.3-rc.1"
    assert {"3.3", "3.3-rc.3", "3.3-rc.2"} <= set(error.details["supported_versions"])

    explicit = create_tool_caller(
        AliasSeller(),
        "get_products",
        supported_versions=["3.3"],
        version_aliases={"3.3-rc.2": "3.3"},
    )
    for claim in ("3.2", "3.3-rc.1"):
        with pytest.raises(ADCPTaskError) as caught:
            await explicit({**REQUEST, "adcp_version": claim})
        assert caught.value.errors[0].details == {
            "claimed_version": claim,
            "supported_versions": ["3.3", "3.3-rc.2"],
        }
    # An omitted envelope that falls outside the explicit selection reports
    # the same served list.
    with pytest.raises(ADCPTaskError) as caught:
        await explicit(REQUEST)
    assert caught.value.errors[0].details["supported_versions"] == ["3.3", "3.3-rc.2"]


async def test_alias_echo_uses_the_callers_claim_not_a_hook_rewrite() -> None:
    caller = create_tool_caller(
        AliasSeller(),
        "get_products",
        validation=STRICT,
        pre_validation_hook=lambda tool, args: {**args, "adcp_version": "3.3"},
    )
    response = await caller({**REQUEST, "adcp_version": "3.3-rc.3"})
    assert response["adcp_version"] == "3.3-rc.3"


@pytest.mark.parametrize("tool", ["list_products", "buy_products", "control_media_buy"])
async def test_rc3_alias_is_echoed_where_the_3_3_schema_admits_it(tool: str) -> None:
    """The compact roots closed in 3.2 declare ``adcp_version`` in 3.3."""
    seller = AliasSeller()
    response = await create_tool_caller(seller, tool, validation=RESPONSES_ONLY)(
        {"adcp_version": "3.3-rc.3"}
    )
    assert response["adcp_version"] == "3.3-rc.3"
    assert seller.versions == [(tool, "3.3", "3.3")]


async def test_task_polling_accepts_the_alias() -> None:
    seller = AliasSeller()
    tools = MCPToolSet(seller, validation=STRICT, version_aliases={"3.3-rc.2": "3.3"})
    response = await tools.call_tool(
        "get_task_status", {"task_id": "task_1", "adcp_version": "3.3-rc.2"}
    )
    assert response["status"] == "completed"
    assert response["adcp_version"] == "3.3-rc.2"
    assert seller.versions == [("get_task_status", "3.3", "3.3")]


@pytest.mark.parametrize("leg", ["mcp", "a2a"])
async def test_test_controller_accepts_the_alias(leg: str) -> None:
    from adcp.server.test_controller import TestControllerStore, register_test_controller

    store = TestControllerStore()
    aliases = {"3.3-rc.2": "3.3"}
    if leg == "mcp":
        mcp = create_mcp_server(AliasSeller(), supported_versions=["3.3"], version_aliases=aliases)
        register_test_controller(mcp, store)
        caller = mcp._tool_manager._tools["comply_test_controller"].fn
    else:
        executor = ADCPAgentExecutor(
            AliasSeller(),
            test_controller=store,
            supported_versions=["3.3"],
            version_aliases=aliases,
        )
        caller = executor._tool_callers["comply_test_controller"]

    async def call(params: dict[str, Any]) -> Any:
        return await caller(**params) if leg == "mcp" else await caller(params)

    with pytest.raises(ADCPTaskError) as caught:
        await call({"scenario": "list_scenarios", "adcp_version": "3.2"})
    assert caught.value.errors[0].details["supported_versions"] == ["3.3", "3.3-rc.2"]
    response = await call(
        {"scenario": "list_scenarios", "adcp_version": "3.3-rc.2", "account": {"sandbox": True}}
    )
    assert response["success"] is True
    assert response["adcp_version"] == "3.3"


# ---------------------------------------------------------------------------
# Capabilities advertisement
# ---------------------------------------------------------------------------


async def test_capabilities_advertise_aliases_on_the_default_set() -> None:
    def drop_alias(response: dict[str, Any]) -> None:
        versions = response["adcp"]["supported_versions"]
        response["adcp"]["supported_versions"] = [v for v in versions if v != "3.3-rc.2"]

    seller = AliasSeller()
    original = list(seller.capabilities["adcp"]["supported_versions"])
    caller = create_tool_caller(
        seller,
        "get_adcp_capabilities",
        validation=STRICT,
        version_aliases={"3.3-rc.2": "3.3", "3.2-rc.8": "3.2"},
        # The SDK re-applies its projection after the seller's enhancer.
        response_enhancer=drop_alias,
    )
    response = await caller({"adcp_version": "3.3"})
    # The enhancer dropped 3.3-rc.2 after the first projection; the second
    # projection appends it again.
    assert response["adcp"]["supported_versions"] == [*original, "3.2-rc.8", "3.3-rc.2"]
    assert seller.capabilities["adcp"]["supported_versions"] == original

    # An alias is advertised only while the handler advertises its target.
    seller.capabilities = capabilities_response(
        ["media_buy"], supported_versions=["3.3"], idempotency=NO_IDEMPOTENCY
    )
    response = await caller({"adcp_version": "3.3"})
    assert response["adcp"]["supported_versions"] == ["3.3", "3.3-rc.2"]


async def test_capabilities_advertise_aliases_in_an_explicit_selection() -> None:
    tools = MCPToolSet(
        AliasSeller(),
        validation=STRICT,
        supported_versions=["3.2", "3.3"],
        version_aliases={"3.3-rc.2": "3.3"},
    )
    response = await tools.call_tool("get_adcp_capabilities", {"adcp_version": "3.3-rc.2"})
    assert response["adcp"]["supported_versions"] == ["3.2", "3.3", "3.3-rc.2"]
    assert response["adcp"]["major_versions"] == [3]
    assert response["adcp_version"] == "3.3-rc.2"


# ---------------------------------------------------------------------------
# Public transports, MCP and A2A
# ---------------------------------------------------------------------------


def _call(client: TestClient, leg: str, tool: str, params: dict[str, Any]) -> Any:
    if leg == "mcp":
        body: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": params},
        }
    else:
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "message/send",
            "params": {
                "message": {
                    "messageId": "m1",
                    "role": "user",
                    "parts": [{"kind": "data", "data": {"skill": tool, "parameters": params}}],
                }
            },
        }
    response = client.post(
        "/mcp" if leg == "mcp" else "/",
        json=body,
        headers={"accept": "application/json, text/event-stream"},
    )
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("leg", ["mcp", "a2a"])
def test_public_transports_serve_the_alias_on_every_tool(leg: str) -> None:
    seller = AliasSeller()
    kwargs: dict[str, Any] = {"version_aliases": {"3.3-rc.2": "3.3"}, "validation": STRICT}
    if leg == "mcp":
        app = create_mcp_server(seller, stateless_http=True, **kwargs).streamable_http_app()
    else:
        app = create_a2a_server(seller, **kwargs)
    with TestClient(app, base_url="http://localhost:3001") as client:
        products = json.dumps(
            _call(client, leg, "get_products", {**REQUEST, "adcp_version": "3.3-rc.2"})
        )
        assert '"products": []' in products
        assert '"adcp_version": "3.3-rc.2"' in products
        polled = json.dumps(
            _call(client, leg, "get_task_status", {"task_id": "task_1", "adcp_version": "3.3-rc.2"})
        )
        assert '"task_id": "task_1"' in polled
        assert '"adcp_version": "3.3-rc.2"' in polled
        capabilities = json.dumps(
            _call(client, leg, "get_adcp_capabilities", {"adcp_version": "3.3-rc.2"})
        )
        assert '"3.3-rc.3", "3.3-rc.2"]' in capabilities
        refused = json.dumps(
            _call(client, leg, "get_products", {**REQUEST, "adcp_version": "3.3-rc.1"})
        )
        assert "VERSION_UNSUPPORTED" in refused
        assert "3.3-rc.2" in refused
    assert seller.versions == [("get_products", "3.3", "3.3"), ("get_task_status", "3.3", "3.3")]


async def test_testing_client_serves_aliases_for_decisioning_platforms() -> None:
    from adcp.testing import build_test_client
    from tests.test_decisioning_serve import _BarePlatform

    async with build_test_client(
        _BarePlatform(),
        transport="mcp",
        stateless_http=True,
        supported_versions=["3.3"],
        version_aliases={"3.3-rc.2": "3.3"},
        validation=None,
        validate_at_init=False,
    ) as client:
        response = await client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "get_adcp_capabilities",
                    "arguments": {"adcp_version": "3.3-rc.2"},
                },
            },
            headers={"accept": "application/json, text/event-stream"},
        )
        assert response.status_code == 200
        assert '"supported_versions":["3.3","3.3-rc.2"]' in response.text.replace(" ", "")


# ---------------------------------------------------------------------------
# #2008: global hook and middleware ordering
# ---------------------------------------------------------------------------


async def test_global_hook_runs_for_every_tool_before_the_tools_own() -> None:
    calls: list[tuple[str, str]] = []

    def global_hook(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        calls.append(("*", tool))
        return args

    def products_hook(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        calls.append(("get_products", tool))
        return args

    hooks = {GLOBAL_PRE_VALIDATION_HOOK_KEY: global_hook, "get_products": products_hook}
    assert GLOBAL_PRE_VALIDATION_HOOK_KEY == "*"
    toolset = MCPToolSet(AliasSeller(), pre_validation_hooks=hooks)
    executor = ADCPAgentExecutor(AliasSeller(), pre_validation_hooks=hooks, validation=None)
    for call in (
        toolset.call_tool,
        lambda tool, params: executor._tool_callers[tool](params, ToolContext()),
    ):
        calls.clear()
        await call("get_products", {**REQUEST, "adcp_version": "3.3"})
        await call("get_adcp_capabilities", {"adcp_version": "3.3"})
        assert calls == [
            ("*", "get_products"),
            ("get_products", "get_products"),
            ("*", "get_adcp_capabilities"),
        ]


def test_compose_appends_global_hooks() -> None:
    def first(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        return args

    def second(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        return args

    assert compose_pre_validation_hooks({"*": first}, {"*": [second]}) == {"*": (first, second)}


async def test_global_hook_can_bridge_versions_on_every_tool() -> None:
    def bridge(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        if args.get("adcp_version") == "3.3-rc.1":
            args["adcp_version"] = "3.3"
        return args

    tools = MCPToolSet(AliasSeller(), validation=STRICT, pre_validation_hooks={"*": bridge})
    response = await tools.call_tool(
        "get_task_status", {"task_id": "task_1", "adcp_version": "3.3-rc.1"}
    )
    assert response["status"] == "completed"
    assert response["adcp_version"] == "3.3"


async def test_reporting_error_retains_the_accepted_wire_alias() -> None:
    from adcp.server.translate import build_mcp_error_result

    class _ReportingAliasSeller(ADCPHandler[ToolContext]):
        advertised_tools = {"sync_reporting_receipts"}

    context = ToolContext()
    caller = create_tool_caller(_ReportingAliasSeller(), "sync_reporting_receipts")

    with pytest.raises(ADCPTaskError) as caught:
        await caller({"adcp_version": "3.2-rc.7"}, context)

    result = build_mcp_error_result(
        caught.value,
        method_name="sync_reporting_receipts",
        context=context,
    )
    assert result.structured_content is not None
    assert result.structured_content["adcp_version"] == "3.2-rc.7"


@pytest.mark.parametrize("leg", ["mcp", "a2a"])
def test_middleware_receives_the_raw_request_and_hooks_receive_a_copy(leg: str) -> None:
    """Pins the documented SkillMiddleware / pre-validation hook ordering."""
    seen: list[tuple[str, dict[str, Any]]] = []

    async def audit(
        skill: str, params: dict[str, Any], context: ToolContext, call_next: Any
    ) -> Any:
        seen.append(("before", dict(params)))
        result = await call_next()
        seen.append(("after", dict(params)))
        return result

    hook_args: list[dict[str, Any]] = []

    def rewrite(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        hook_args.append(dict(args))
        args["adcp_version"] = "3.3"
        args["brief"] = "rewritten"
        return args

    seller = AliasSeller()
    kwargs: dict[str, Any] = {
        "middleware": [audit],
        "pre_validation_hooks": {"*": rewrite},
        "validation": STRICT,
    }
    if leg == "mcp":
        app = create_mcp_server(seller, stateless_http=True, **kwargs).streamable_http_app()
    else:
        app = create_a2a_server(seller, **kwargs)
    request = {**REQUEST, "adcp_version": "3.3-rc.3"}
    with TestClient(app, base_url="http://localhost:3001") as client:
        response = json.dumps(_call(client, leg, "get_products", request))
    assert '"adcp_version": "3.3-rc.3"' in response
    assert hook_args == [request]
    assert [phase for phase, _ in seen] == ["before", "after"]
    for _, params in seen:
        assert params["adcp_version"] == "3.3-rc.3"
        assert params["brief"] == "sports"


def test_testing_helper_checks_the_handler_pin_like_serve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp.server import version_policy
    from adcp.testing import build_asgi_app
    from tests.test_decisioning_serve import _BarePlatform

    calls: list[dict[str, Any]] = []
    resolve = version_policy.resolve_supported_versions

    def spy(*args: Any, **kwargs: Any) -> Any:
        if kwargs.get("version_aliases"):
            calls.append(kwargs)
        return resolve(*args, **kwargs)

    monkeypatch.setattr(version_policy, "resolve_supported_versions", spy)
    build_asgi_app(
        _BarePlatform(),
        supported_versions=["3.3"],
        version_aliases={"3.3-rc.2": "3.3"},
        validation=None,
        validate_at_init=False,
    )
    assert calls and calls[0]["adcp_version"] == "3.3"
    # The pin is checked against the served set, as in serve().
    with pytest.raises(ConfigurationError, match="outside supported_versions"):
        resolve(["3.2"], adcp_version="3.3", version_aliases={"3.2-rc.8": "3.2"})


async def test_comply_test_controller_never_runs_global_hooks() -> None:
    from adcp.server._hooks import pre_validation_hooks_for_tool
    from adcp.server.test_controller import TestControllerStore

    calls: list[str] = []

    def global_hook(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        calls.append(tool)
        return args

    def own_hook(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        return args

    hooks = {GLOBAL_PRE_VALIDATION_HOOK_KEY: global_hook}
    assert pre_validation_hooks_for_tool(hooks, "comply_test_controller") == ()
    assert pre_validation_hooks_for_tool(
        {**hooks, "comply_test_controller": own_hook}, "comply_test_controller"
    ) == (own_hook,)
    executor = ADCPAgentExecutor(
        AliasSeller(), test_controller=TestControllerStore(), pre_validation_hooks=hooks
    )
    response = await executor._tool_callers["comply_test_controller"](
        {"scenario": "list_scenarios", "adcp_version": "3.3", "account": {"sandbox": True}},
        ToolContext(),
    )
    assert response["success"] is True
    assert calls == []
