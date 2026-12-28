"""``dispatch_test_controller`` and its MCP and A2A registrations.

The request is the one sent by the AdCP 3.2 conformance storyboard
``universal/comply-controller-mode-gate``: a live principal claiming
``account.sandbox: true``. It requires ``FORBIDDEN``, a schema-valid
response and an unchanged ``context`` echo.
"""

from __future__ import annotations

import ast
import copy
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest

from adcp.decisioning.types import Account
from adcp.server import (
    ADCPHandler,
    TestControllerError,
    TestControllerStore,
    ToolContext,
    create_mcp_server,
    dispatch_test_controller,
    register_test_controller,
)
from adcp.server.a2a_server import ADCPAgentExecutor
from adcp.validation.schema_validator import validate_response

CONTEXT = {"correlation_id": "comply_controller_mode_gate--deny_live_caller"}
MODE_GATE_REQUEST: dict[str, Any] = {
    "scenario": "force_creative_status",
    "params": {"creative_id": "comply-live-mode-probe-000", "status": "approved"},
    "account": {"sandbox": True},
    "context": CONTEXT,
}


class _DispatchControllerSeller(ADCPHandler):
    pass


class _Store(TestControllerStore):
    def __init__(self) -> None:
        self.writes: list[str] = []

    async def force_creative_status(
        self, creative_id: str, status: str, rejection_reason: str | None = None
    ) -> dict[str, Any]:
        if creative_id == "missing":
            raise TestControllerError("NOT_FOUND", "No such creative")
        if creative_id == "boom":
            raise ValueError("store failure")
        self.writes.append(creative_id)
        return {"previous_state": "processing", "current_state": status}


def _live(ref: Any, *, auth_info: Any = None) -> Account:
    return Account(id="acc", mode="live")


def _sandbox(ref: Any, *, auth_info: Any = None) -> Account:
    return Account(id="acc", mode="sandbox")


def _none(ref: Any, *, auth_info: Any = None) -> None:
    return None


def _raises(ref: Any, *, auth_info: Any = None) -> None:
    raise LookupError("unknown account")


Call = Callable[[TestControllerStore, dict[str, Any], Any], Awaitable[dict[str, Any]]]


async def _call_direct(
    store: TestControllerStore, params: dict[str, Any], resolver: Any
) -> dict[str, Any]:
    return await dispatch_test_controller(store, params, account_resolver=resolver)


async def _call_mcp(
    store: TestControllerStore, params: dict[str, Any], resolver: Any
) -> dict[str, Any]:
    mcp = create_mcp_server(
        _DispatchControllerSeller(), name="seller", include_test_controller=True
    )
    register_test_controller(mcp, store, account_resolver=resolver)
    result = await mcp.call_tool("comply_test_controller", params)
    payload = result.structured_content
    assert isinstance(payload, dict)
    return payload


async def _call_a2a(
    store: TestControllerStore, params: dict[str, Any], resolver: Any
) -> dict[str, Any]:
    executor = ADCPAgentExecutor(
        _DispatchControllerSeller(),
        test_controller=store,
        test_controller_account_resolver=resolver,
    )
    result = await executor._tool_callers["comply_test_controller"](params)
    assert isinstance(result, dict)
    return result


every_route = pytest.mark.parametrize(
    "call",
    [
        pytest.param(_call_direct, id="direct"),
        pytest.param(_call_mcp, id="mcp"),
        pytest.param(_call_a2a, id="a2a"),
    ],
)


@pytest.fixture(autouse=True)
def _no_env_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADCP_SANDBOX", raising=False)


def _assert_schema_valid(response: dict[str, Any]) -> None:
    outcome = validate_response("comply_test_controller", response)
    assert outcome.valid, outcome.issues
    # Guard against the validator silently having no schema to apply.
    assert not validate_response(
        "comply_test_controller", {**response, "success": False, "error": "PERMISSION_DENIED"}
    ).valid


@every_route
@pytest.mark.parametrize(
    "resolver",
    [
        pytest.param(_live, id="live"),
        pytest.param(_none, id="none"),
        pytest.param(_raises, id="raises"),
        pytest.param(None, id="no-resolver"),
    ],
)
async def test_mode_gate_refusal_is_conformant(call: Call, resolver: Any) -> None:
    store = _Store()

    response = await call(store, copy.deepcopy(MODE_GATE_REQUEST), resolver)

    assert response["success"] is False
    assert response["error"] == "FORBIDDEN"
    assert response["context"] == CONTEXT
    assert store.writes == []
    _assert_schema_valid(response)


@every_route
async def test_sandbox_account_runs_the_scenario(call: Call) -> None:
    store = _Store()

    response = await call(store, copy.deepcopy(MODE_GATE_REQUEST), _sandbox)

    assert response["success"] is True
    assert response["current_state"] == "approved"
    assert response["context"] == CONTEXT
    assert store.writes == ["comply-live-mode-probe-000"]
    _assert_schema_valid(response)


@every_route
@pytest.mark.parametrize(
    ("overrides", "error"),
    [
        ({"params": {"creative_id": "missing", "status": "approved"}}, "NOT_FOUND"),
        ({"params": {"creative_id": "boom", "status": "approved"}}, "INTERNAL_ERROR"),
        ({"params": {"creative_id": "c1"}}, "INVALID_PARAMS"),
        (
            {"scenario": "force_media_buy_purge", "params": {"media_buy_id": "mb1"}},
            "UNKNOWN_SCENARIO",
        ),
    ],
)
async def test_errors_after_the_gate_echo_context(
    call: Call, overrides: dict[str, Any], error: str
) -> None:
    response = await call(_Store(), {**copy.deepcopy(MODE_GATE_REQUEST), **overrides}, _sandbox)

    assert response["error"] == error
    assert response["context"] == CONTEXT
    _assert_schema_valid(response)


@every_route
async def test_list_scenarios_echoes_context_for_live_accounts(call: Call) -> None:
    request = {"scenario": "list_scenarios", "account": {"sandbox": True}, "context": CONTEXT}

    response = await call(_Store(), request, _live)

    assert response["success"] is True
    assert response["scenarios"] == ["force_creative_status"]
    assert response["context"] == CONTEXT
    _assert_schema_valid(response)


async def test_non_object_context_is_rejected_without_being_echoed() -> None:
    response = await dispatch_test_controller(
        _Store(), {**MODE_GATE_REQUEST, "context": "oops"}, account_resolver=_sandbox
    )

    assert response["error"] == "INVALID_PARAMS"
    assert "context" not in response
    _assert_schema_valid(response)


async def test_context_reaches_store_and_async_resolver() -> None:
    from adcp.decisioning import AuthInfo

    auth = AuthInfo(kind="bearer", key_id="kid-1", principal="buyer", scopes=[])
    tool_context = ToolContext(metadata={"adcp.auth_info": auth})
    seen: dict[str, Any] = {}

    class _ContextStore(TestControllerStore):
        async def force_creative_status(
            self, creative_id: str, status: str, *, context: ToolContext | None = None
        ) -> dict[str, Any]:
            seen["context"] = context
            return {"previous_state": "processing", "current_state": status}

    async def resolve(ref: Any, *, auth_info: Any = None) -> Account:
        seen["ref"], seen["auth_info"] = ref, auth_info
        return Account(id="acc", mode="mock")

    response = await dispatch_test_controller(
        _ContextStore(), MODE_GATE_REQUEST, context=tool_context, account_resolver=resolve
    )

    assert response["success"] is True
    assert seen == {"context": tool_context, "ref": {"sandbox": True}, "auth_info": auth}


def test_controller_errors_use_codes_from_the_controller_enum() -> None:
    """The controller has its own error enum; task codes like PERMISSION_DENIED aren't in it."""
    root = Path(__file__).parents[1]
    raised = {
        (str(path.relative_to(root)), node.args[0].value)
        for folder in ("src/adcp/server", "src/adcp/testing", "examples")
        for path in (root / folder).rglob("*.py")
        if "TestControllerError(" in (source := path.read_text(encoding="utf-8"))
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and getattr(node.func, "id", None) == "TestControllerError"
        and node.args
        and isinstance(node.args[0], ast.Constant)
    }

    assert raised
    assert {
        (path, code)
        for path, code in raised
        if not validate_response("comply_test_controller", {"success": False, "error": code}).valid
    } == set()
