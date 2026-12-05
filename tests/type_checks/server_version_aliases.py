"""Typed version aliases and the global pre-validation hook on the server APIs."""

from collections.abc import Mapping
from typing import Any

from adcp.decisioning import DecisioningPlatform
from adcp.decisioning import serve as serve_platform
from adcp.server import (
    GLOBAL_PRE_VALIDATION_HOOK_KEY,
    ADCPHandler,
    PreValidationHooks,
    ServeConfig,
    ToolContext,
    create_a2a_server,
    create_mcp_server,
    serve,
)
from adcp.server.a2a_server import ADCPAgentExecutor
from adcp.server.mcp_tools import MCPToolSet, create_mcp_tools, create_tool_caller
from adcp.server.version_policy import ServedVersions, resolve_supported_versions
from adcp.testing import build_asgi_app, build_test_client


def bridge(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    return args


def compose(handler: ADCPHandler[ToolContext], platform: DecisioningPlatform) -> None:
    aliases: Mapping[str, str] = {"3.3-rc.2": "3.3"}
    hooks: PreValidationHooks = {GLOBAL_PRE_VALIDATION_HOOK_KEY: bridge}
    config = ServeConfig(version_aliases=aliases, pre_validation_hooks=hooks)
    create_mcp_server(handler, version_aliases=aliases)
    create_a2a_server(handler, version_aliases=aliases)
    create_tool_caller(handler, "get_products", version_aliases=aliases)
    create_mcp_tools(handler, version_aliases=aliases)
    MCPToolSet(handler, version_aliases=aliases, pre_validation_hooks=hooks)
    ADCPAgentExecutor(handler, version_aliases=aliases)
    serve(handler, config=config)
    serve(handler, supported_versions=["3.3"], version_aliases=aliases)
    serve_platform(platform, version_aliases=aliases)
    build_asgi_app(platform, version_aliases=aliases)
    served = resolve_supported_versions(None, version_aliases=aliases)
    if isinstance(served, ServedVersions):
        target: str = served.aliases["3.3-rc.2"]
        explicit: bool = served.explicit
        del target, explicit


async def connect(platform: DecisioningPlatform) -> None:
    async with build_test_client(platform, version_aliases={"3.3-rc.2": "3.3"}) as client:
        await client.get("/.well-known/agent-card.json")
