"""``idempotency_store`` protects every keyed tool without per-method decorators.

The first half drives the shared tool dispatcher, which MCP, A2A and in-process
callers all use. The second half sends requests to a decisioning seller through
the real MCP and A2A servers, as two different authenticated agents.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from unittest.mock import MagicMock

import httpx
import pytest
from asgi_lifespan import LifespanManager

from adcp._idempotency import IDEMPOTENT_TASKS
from adcp.decisioning import (
    AdcpError,
    DecisioningCapabilities,
    DecisioningPlatform,
    SingletonAccounts,
)
from adcp.decisioning.handler import PlatformHandler
from adcp.decisioning.task_registry import InMemoryTaskRegistry
from adcp.decisioning.types import Account
from adcp.exceptions import (
    ADCPTaskError,
    IdempotencyConflictError,
    IdempotencyExpiredError,
    IdempotencyScopeError,
)
from adcp.server import ADCPHandler, IdempotencyStore, MemoryBackend, ToolContext
from adcp.server.auth import BearerTokenAuth, Principal, auth_context_factory
from adcp.server.idempotency import IdempotencyInsertLimit
from adcp.server.idempotency.limits import InsertBudget
from adcp.server.mcp_tools import _resolve_params_pydantic_model, create_tool_caller
from adcp.server.tenant_router import (
    InMemorySubdomainTenantRouter,
    SubdomainTenantMiddleware,
    Tenant,
)
from adcp.testing import build_asgi_app, build_test_client
from adcp.types import CreateMediaBuySuccessResponse, Package

# Reporting receipts keep their own durable replay.
PROTECTED_TASKS = sorted(IDEMPOTENT_TASKS - {"sync_reporting_receipts"})
_METHOD_NAMES = {"build_creative": "build_creative_legacy"}


def _store() -> IdempotencyStore:
    return IdempotencyStore(backend=MemoryBackend(), ttl_seconds=86_400)


def _key() -> str:
    return secrets.token_hex(16)


def _caller(handler: ADCPHandler[Any], tool: str) -> Any:
    """A caller that speaks 3.3, where every keyed tool exists."""
    call = create_tool_caller(handler, tool)

    async def call_3_3(params: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        result = await call({"adcp_version": "3.3", **params}, context)
        return {k: v for k, v in result.items() if k != "adcp_version"}

    return call_3_3


class _ServerWideIdempotencyRecorder(ADCPHandler[Any]):
    """Counts calls to whichever tools a test installs. No method is decorated."""

    def __init__(self, result: Any = None) -> None:
        self.idempotency_store = _store()
        self.calls = 0
        self.result = result
        self.account_id: str | None = None

    async def resolve_idempotency_account(
        self, tool_name: str, params: Any, context: ToolContext
    ) -> str | None:
        return self.account_id

    def serve_tool(self, name: str) -> Any:
        async def method(params: Any, context: Any = None) -> Any:
            self.calls += 1
            await asyncio.sleep(0)
            if isinstance(self.result, Exception):
                raise self.result
            return dict(self.result) if self.result is not None else {"call": self.calls}

        setattr(self, _METHOD_NAMES.get(name, name), method)
        return _caller(self, name)


def _agent(name: str = "agent-a", tenant: str | None = None) -> ToolContext:
    return ToolContext(caller_identity=name, tenant_id=tenant)


@pytest.mark.parametrize("tool", PROTECTED_TASKS)
async def test_every_keyed_tool_replays_conflicts_and_requires_a_key(tool: str) -> None:
    handler = _ServerWideIdempotencyRecorder()
    call = handler.serve_tool(tool)
    request = {"idempotency_key": _key(), "ext": {"n": 1}}

    first = await call(request, _agent())
    retry = await call(request, _agent())
    assert handler.calls == 1
    assert "replayed" not in first
    assert retry == {**first, "replayed": True}

    with pytest.raises(IdempotencyConflictError):
        await call({**request, "ext": {"n": 2}}, _agent())

    with pytest.raises(ADCPTaskError) as missing:
        await call({"ext": {"n": 1}}, _agent())
    assert missing.value.errors[0].code == "INVALID_REQUEST"
    assert missing.value.errors[0].field == "idempotency_key"
    assert handler.calls == 1


async def test_without_a_store_nothing_changes() -> None:
    handler = _ServerWideIdempotencyRecorder()
    handler.idempotency_store = None
    call = handler.serve_tool("create_media_buy")
    request = {"idempotency_key": _key()}
    await call(request, _agent())
    await call(request, _agent())
    await call({}, _agent())
    assert handler.calls == 3


async def test_get_products_is_protected_only_when_it_carries_a_key() -> None:
    handler = _ServerWideIdempotencyRecorder({"products": []})
    call = handler.serve_tool("get_products")
    await call({"brief": "x"}, _agent())
    await call({"brief": "x"}, _agent())
    assert handler.calls == 2
    keyed = {"brief": "x", "idempotency_key": _key()}
    await call(keyed, _agent())
    assert (await call(keyed, _agent()))["replayed"] is True
    assert handler.calls == 3


async def test_a_key_is_scoped_to_the_agent_tenant_and_account() -> None:
    handler = _ServerWideIdempotencyRecorder()
    call = handler.serve_tool("create_media_buy")
    request = {"idempotency_key": _key()}
    await call(request, _agent("agent-a", "t1"))
    await call(request, _agent("agent-b", "t1"))
    await call(request, _agent("agent-a", "t2"))
    handler.account_id = "acct_2"
    result = await call(request, _agent("agent-a", "t1"))
    assert handler.calls == 4
    assert "replayed" not in result


async def test_si_send_message_keys_are_scoped_to_the_session() -> None:
    handler = _ServerWideIdempotencyRecorder()
    call = handler.serve_tool("si_send_message")
    key = _key()
    await call({"idempotency_key": key, "session_id": "s1"}, _agent())
    await call({"idempotency_key": key, "session_id": "s2"}, _agent())
    assert handler.calls == 2


async def test_reusing_a_key_on_another_tool_is_a_conflict() -> None:
    handler = _ServerWideIdempotencyRecorder()
    create = handler.serve_tool("create_media_buy")
    update = handler.serve_tool("update_media_buy")
    request = {"idempotency_key": _key()}
    await create(request, _agent())
    with pytest.raises(IdempotencyConflictError):
        await update(request, _agent())


async def test_an_unidentified_caller_is_refused() -> None:
    handler = _ServerWideIdempotencyRecorder()
    call = handler.serve_tool("create_media_buy")
    with pytest.raises(IdempotencyScopeError):
        await call({"idempotency_key": _key()}, ToolContext())
    assert handler.calls == 0


async def test_concurrent_retries_run_the_tool_once() -> None:
    handler = _ServerWideIdempotencyRecorder()
    call = handler.serve_tool("create_media_buy")
    request = {"idempotency_key": _key()}
    results = await asyncio.gather(*(call(request, _agent()) for _ in range(10)))
    assert handler.calls == 1
    assert sum("replayed" not in r for r in results) == 1


ERROR = {"code": "BUDGET_TOO_LOW", "message": "too low"}


@pytest.mark.parametrize(
    "failure",
    [
        RuntimeError("upstream down"),
        {"errors": [ERROR]},
        {"status": "failed", "errors": [ERROR]},
        {"adcp_error": ERROR},
        {"success": False, "errors": [ERROR], "conflicting_standards_id": "cs_1"},
        {"action": "failed", "errors": [ERROR]},
        {"status": "input-required", "message": "which brand?"},
        {"status": "working", "percentage": 10},
    ],
    ids=str,
)
async def test_a_failure_releases_the_key(failure: Any) -> None:
    handler = _ServerWideIdempotencyRecorder(failure)
    call = handler.serve_tool("create_media_buy")
    request = {"idempotency_key": _key()}
    try:
        await call(request, _agent())
    except RuntimeError:
        pass
    handler.result = {"media_buy_id": "mb_1"}
    retry = await call(request, _agent())
    assert retry["media_buy_id"] == "mb_1" and "replayed" not in retry
    assert handler.calls == 2


@pytest.mark.parametrize(
    ("tool", "success"),
    [
        ("create_media_buy", {"status": "submitted", "task_id": "t1", "errors": [ERROR]}),
        ("build_creative", {"creative_manifest": {"assets": {}}, "errors": [ERROR]}),
        ("report_usage", {"accepted": 0, "errors": [ERROR]}),
        ("acquire_rights", {"rights_id": "r1", "status": "rejected"}),
        ("update_media_buy", {"media_buy_id": "mb_1", "status": "canceled"}),
    ],
)
async def test_a_result_with_advisory_errors_or_a_final_status_is_replayed(
    tool: str, success: dict[str, Any]
) -> None:
    handler = _ServerWideIdempotencyRecorder(success)
    call = handler.serve_tool(tool)
    request = {"idempotency_key": _key()}
    first = await call(request, _agent())
    assert await call(request, _agent()) == {**first, "replayed": True}
    assert handler.calls == 1


async def test_a_method_that_is_still_wrapped_is_not_cached_twice() -> None:
    legacy = _store()

    class _StillWrappedServerWideSeller(ADCPHandler[Any]):
        idempotency_store = _store()
        calls = 0

        @legacy.wrap
        async def create_media_buy(self, params: Any, context: Any = None) -> Any:
            self.calls += 1
            return {"media_buy_id": "mb_1"}

    handler = _StillWrappedServerWideSeller()
    call = _caller(handler, "create_media_buy")
    request = {"idempotency_key": _key()}
    await call(request, _agent())
    assert (await call(request, _agent()))["replayed"] is True
    assert handler.calls == 1
    assert not legacy.backend._store  # type: ignore[attr-defined]


async def test_the_store_overrides_the_declared_capability() -> None:
    class _MisdeclaredServerWideSeller(ADCPHandler[Any]):
        idempotency_store = _store()

        async def get_adcp_capabilities(self, params: Any, context: Any = None) -> Any:
            return {"adcp": {"major_versions": [3], "idempotency": {"supported": False}}}

    call = _caller(_MisdeclaredServerWideSeller(), "get_adcp_capabilities")
    adcp = (await call({}, _agent()))["adcp"]
    assert adcp["idempotency"] == {"supported": True, "replay_ttl_seconds": 86_400}


async def test_a_2_5_buyer_has_no_key_to_send() -> None:
    handler = _ServerWideIdempotencyRecorder({"dry_run": False, "creatives": []})
    handler.serve_tool("sync_creatives")
    call = create_tool_caller(handler, "sync_creatives")
    await call({"adcp_version": "2.5", "creatives": []}, _agent())
    assert handler.calls == 1


class _Clock:
    now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def _timed_store(clock: _Clock, **options: Any) -> IdempotencyStore:
    return IdempotencyStore(
        backend=MemoryBackend(clock=clock), ttl_seconds=3600, clock=clock, **options
    )


async def test_a_key_past_its_replay_window_is_refused_then_forgotten() -> None:
    clock = _Clock()
    handler = _ServerWideIdempotencyRecorder()
    handler.idempotency_store = _timed_store(clock, expired_key_retention_seconds=600)
    call = handler.serve_tool("create_media_buy")
    request = {"idempotency_key": _key(), "ext": {"n": 1}}
    first = await call(request, _agent())

    clock.now += 3600 + 60  # The spec's allowance for clock skew.
    assert await call(request, _agent()) == {**first, "replayed": True}

    clock.now += 1
    for late in (request, {**request, "ext": {"n": 2}}):
        with pytest.raises(IdempotencyExpiredError) as expired:
            await call(late, _agent())
        # The original write succeeded, so nothing may suggest otherwise.
        assert "mutation_outcome" not in expired.value.errors[0]
    assert handler.calls == 1

    clock.now += 600
    assert "replayed" not in await call(request, _agent())
    assert handler.calls == 2


async def test_new_keys_are_limited_for_each_agent_and_account() -> None:
    clock = _Clock()
    handler = _ServerWideIdempotencyRecorder()
    handler.idempotency_store = _timed_store(
        clock, insert_limit=IdempotencyInsertLimit(per_second=0.5, burst=2)
    )
    call = handler.serve_tool("create_media_buy")
    used = {"idempotency_key": _key()}
    await call(used, _agent())
    await call({"idempotency_key": _key()}, _agent())

    refused = {"idempotency_key": _key()}
    with pytest.raises(AdcpError) as limited:
        await call(refused, _agent())
    assert limited.value.code == "RATE_LIMITED"
    assert limited.value.recovery == "transient"
    assert limited.value.retry_after == 2
    assert limited.value.mutation_outcome == "not_applied"
    assert handler.calls == 2

    # Only new keys count, and other agents and accounts have their own budget.
    assert (await call(used, _agent()))["replayed"] is True
    await call({"idempotency_key": _key()}, _agent("agent-b"))
    handler.account_id = "acct_2"
    await call({"idempotency_key": _key()}, _agent())
    handler.account_id = None

    # The refusal isn't stored: the same key works once the wait is over.
    clock.now += limited.value.retry_after
    assert "replayed" not in await call(refused, _agent())


async def test_a_request_that_stores_nothing_does_not_spend_the_limit() -> None:
    clock = _Clock()
    handler = _ServerWideIdempotencyRecorder({"errors": [ERROR]})
    handler.idempotency_store = _timed_store(
        clock, insert_limit=IdempotencyInsertLimit(per_second=0.5, burst=1)
    )
    call = handler.serve_tool("create_media_buy")
    for _ in range(3):
        await call({"idempotency_key": _key()}, _agent())
    handler.result = RuntimeError("upstream down")
    for _ in range(3):
        with pytest.raises(RuntimeError):
            await call({"idempotency_key": _key()}, _agent())
    handler.result = {"media_buy_id": "mb_1"}
    await call({"idempotency_key": _key()}, _agent())
    with pytest.raises(AdcpError):
        await call({"idempotency_key": _key()}, _agent())


async def test_keyed_reads_do_not_use_up_the_limit_for_writes() -> None:
    clock = _Clock()
    one = IdempotencyInsertLimit(per_second=0.5, burst=1)
    handler = _ServerWideIdempotencyRecorder({"products": []})
    handler.idempotency_store = _timed_store(clock, insert_limit=one, read_insert_limit=one)
    read = handler.serve_tool("get_products")
    await read({"brief": "x", "idempotency_key": _key()}, _agent())
    with pytest.raises(AdcpError) as limited:
        await read({"brief": "x", "idempotency_key": _key()}, _agent())
    assert limited.value.code == "RATE_LIMITED"
    assert limited.value.mutation_outcome is None

    handler.result = {"media_buy_id": "mb_1"}
    await handler.serve_tool("create_media_buy")({"idempotency_key": _key()}, _agent())


def test_the_default_limit_is_the_recommended_ceiling() -> None:
    budget = InsertBudget(IdempotencyInsertLimit())

    def accepted(second: int) -> int:
        return sum(budget.take("agent", 1000.0 + second) is None for _ in range(500))

    # 300 a second over 10 seconds, then 60 a second.
    assert sum(accepted(second) for second in range(10)) == pytest.approx(3000, abs=60)
    assert accepted(10) == 60


def test_idle_agents_are_not_kept_in_memory() -> None:
    budget = InsertBudget(IdempotencyInsertLimit(per_second=1, burst=10))
    for n in range(100):
        budget.take(f"agent-{n}", 1000.0)
    budget.take("agent-new", 1011.0)
    assert list(budget._buckets) == ["agent-new"]


async def test_the_limit_can_be_turned_off_but_not_misconfigured() -> None:
    assert _timed_store(_Clock(), insert_limit=None)._write_budget is None
    for bad in ({"per_second": 0}, {"per_second": float("nan")}, {"burst": 0}):
        with pytest.raises(ValueError):
            IdempotencyInsertLimit(**bad)
    with pytest.raises(ValueError):
        _timed_store(_Clock(), expired_key_retention_seconds=-1)


class _ResolvedError(Exception):
    pass


async def test_a_replay_makes_the_account_checks_the_tool_makes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The lookup happens before the tool runs, so its checks must not drift."""
    # The one tool that validates its payload before resolving the account.
    monkeypatch.setattr("adcp.governance.validate_governance_outcome_request", MagicMock())
    platform = MagicMock()
    platform.capabilities.specialisms = []
    platform._reliable_reporting_service.reporting_tools = IDEMPOTENT_TASKS
    executor = ThreadPoolExecutor(max_workers=1)
    handler = PlatformHandler(platform, executor=executor, registry=InMemoryTaskRegistry())
    seen: list[Any] = []

    async def resolve(ref: Any, ctx: Any, *, tool_name: Any = None, request_params: Any = None):
        seen.append((ref, tool_name, request_params))
        raise _ResolvedError

    handler._resolve_account = resolve  # type: ignore[method-assign]

    compared = set()
    for tool in PROTECTED_TASKS:
        name = _METHOD_NAMES.get(tool, tool)
        if name not in vars(PlatformHandler):
            continue
        method = getattr(handler, name)
        seen.clear()
        params = MagicMock(account={"account_id": "acct_1"})
        with contextlib.suppress(Exception):
            await method(params, _agent())
        if not seen:
            assert tool in {"request_account", "sync_accounts", "sync_principal"}, tool
            continue
        by_tool = seen[0]
        if by_tool[0] is None:
            # These requests have no account field.
            model = _resolve_params_pydantic_model(method)
            assert model is not None and "account" not in model.model_fields, tool
            params.account = None
        with pytest.raises(_ResolvedError):
            await handler.resolve_idempotency_account(tool, params, _agent())
        assert seen[-1] == by_tool, tool
        compared.add(tool)
    assert len(compared) > 25, sorted(compared)


# --- a decisioning seller over the real servers ---------------------------------


class _RevocableAccounts(SingletonAccounts):
    revoked = False

    def resolve(self, ref: Any, auth_info: Any = None) -> Account[Any]:
        if self.revoked:
            raise AdcpError("ACCOUNT_NOT_FOUND", message="no access", recovery="terminal")
        return Account(id="acct_1", name="Shared", status="active", metadata={})


class _Seller(DecisioningPlatform):
    capabilities = DecisioningCapabilities(
        specialisms=["sales-non-guaranteed"], channels=["display"], pricing_models=["cpm"]
    )

    def __init__(self, *, handoff: bool = False) -> None:
        self.accounts = _RevocableAccounts(account_id="acct_1")
        self.created = 0
        self.handoff = handoff

    def _buy(self) -> CreateMediaBuySuccessResponse:
        self.created += 1
        return CreateMediaBuySuccessResponse(
            media_buy_id=f"mb_{self.created}",
            confirmed_at="2026-05-01T00:00:00Z",
            revision=1,
            status="active",
            packages=[Package(package_id="pkg_1", product_id="prod_1")],
        )

    async def create_media_buy(self, req: Any, ctx: Any) -> Any:
        if not self.handoff:
            return self._buy()

        async def later(task: Any) -> CreateMediaBuySuccessResponse:
            return self._buy()

        return ctx.handoff_to_task(later)

    def get_products(self, req: Any, ctx: Any) -> Any:
        raise NotImplementedError

    update_media_buy = sync_creatives = get_media_buy_delivery = get_media_buys = get_products


def _create(key: str | None, budget: int = 5000) -> dict[str, Any]:
    request = {
        "adcp_version": "3.3",
        "account": {"account_id": "acct_1"},
        "brand": {"domain": "brand.example"},
        "start_time": "2027-10-01T00:00:00Z",
        "end_time": "2027-10-31T00:00:00Z",
        "packages": [{"product_id": "prod_1", "pricing_option_id": "cpm_1", "budget": budget}],
    }
    return request if key is None else {**request, "idempotency_key": key}


def _principal(token: str) -> Principal | None:
    """``agent-a``, or ``agent-a@tenant`` for an agent in a tenant."""
    agent, _, tenant = token.partition("@")
    if not agent.startswith("agent-"):
        return None
    return Principal(caller_identity=agent, tenant_id=tenant or None)


def _client(
    seller: _Seller, transport: str, store: IdempotencyStore | None = None, **options: Any
) -> Any:
    return build_test_client(
        seller,
        transport="a2a" if transport == "a2a" else "mcp",
        stateless_http=transport != "mcp-stateful",
        idempotency=store or _store(),
        auth=BearerTokenAuth(validate_token=_principal),
        **options,
    )


async def _send(
    client: Any,
    transport: str,
    arguments: dict[str, Any],
    *,
    agent: str = "agent-a",
    tool: str = "create_media_buy",
    host: str | None = None,
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {agent}", **({"Host": host} if host else {})}
    if transport == "a2a":
        part = {"data": {"skill": tool, "parameters": arguments}}
        message = {"messageId": secrets.token_hex(8), "role": "ROLE_USER", "parts": [part]}
        response = await client.post(
            "/",
            headers={**headers, "A2A-Version": "1.0"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "SendMessage",
                "params": {"message": message},
            },
        )
        task = response.json()["result"]["task"]
        return next(p["data"] for p in task["artifacts"][0]["parts"] if "data" in p)
    headers["Accept"] = "application/json, text/event-stream"
    if transport == "mcp-stateful":
        hello = {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        }
        opened = await client.post(
            "/mcp/",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": hello},
        )
        headers["Mcp-Session-Id"] = opened.headers["mcp-session-id"]
        await client.post(
            "/mcp/",
            headers=headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
    response = await client.post(
        "/mcp/",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        },
    )
    text = response.text
    assert response.status_code == 200, text
    if text.startswith(("event:", "data:")):
        text = next(line[5:] for line in text.splitlines() if line.startswith("data:"))
    result = json.loads(text)["result"]
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def _code(body: dict[str, Any]) -> str:
    return (body.get("adcp_error") or body["errors"][0])["code"]


@pytest.mark.parametrize("transport", ["mcp", "a2a"])
async def test_undecorated_platform_method_over_the_wire(transport: str) -> None:
    seller = _Seller()
    async with _client(seller, transport) as client:
        key = _key()
        first = await _send(client, transport, _create(key))
        retry = await _send(client, transport, _create(key))
        assert first["media_buy_id"] == retry["media_buy_id"] == "mb_1"
        assert retry["replayed"] is True and not first.get("replayed")

        assert _code(await _send(client, transport, _create(key, 6000))) == "IDEMPOTENCY_CONFLICT"
        assert _code(await _send(client, transport, _create(None))) in {
            "INVALID_REQUEST",
            "VALIDATION_ERROR",
        }
        assert seller.created == 1

        # Another agent on the same account owns its own keys.
        other = await _send(client, transport, _create(key), agent="agent-b")
        assert other["media_buy_id"] == "mb_2" and not other.get("replayed")

        caps = await _send(client, transport, {"adcp_version": "3.3"}, tool="get_adcp_capabilities")
        assert caps["adcp"]["idempotency"]["supported"] is True


@pytest.mark.parametrize("transport", ["mcp", "mcp-stateful", "a2a"])
@pytest.mark.parametrize("factory", [None, auth_context_factory], ids=["no-factory", "factory"])
async def test_a_key_and_its_limit_belong_to_one_tenant(transport: str, factory: Any) -> None:
    """Agent names need only be unique within a tenant, with or without a factory."""
    store = _timed_store(_Clock(), insert_limit=IdempotencyInsertLimit(per_second=0.5, burst=1))
    seller = _Seller()
    async with _client(seller, transport, store, context_factory=factory) as client:
        key = _key()
        callers = ["agent-a@acme", "agent-a@globex", "agent-a", "agent-b@acme"]
        ids = {c: (await _send(client, transport, _create(key), agent=c)) for c in callers}
        assert len({body["media_buy_id"] for body in ids.values()}) == len(callers)

        for caller, first in ids.items():
            retry = await _send(client, transport, _create(key), agent=caller)
            assert retry["media_buy_id"] == first["media_buy_id"] and retry["replayed"] is True
        over = await _send(client, transport, _create(_key()), agent="agent-a@acme")
        assert _code(over) == "RATE_LIMITED"
        assert seller.created == 4


@pytest.mark.parametrize("transport", ["mcp", "mcp-stateful", "a2a"])
@pytest.mark.parametrize("factory", [None, auth_context_factory], ids=["no-factory", "factory"])
async def test_a_key_belongs_to_the_tenant_chosen_by_host(transport: str, factory: Any) -> None:
    router = InMemorySubdomainTenantRouter(
        {f"{name}.example": Tenant(id=name, display_name=name) for name in ("acme", "globex")}
    )
    seller = _Seller()
    app = build_asgi_app(
        seller,
        transport="a2a" if transport == "a2a" else "mcp",
        stateless_http=transport != "mcp-stateful",
        idempotency=_store(),
        auth=BearerTokenAuth(validate_token=_principal),
        context_factory=factory,
        asgi_middleware=[(SubdomainTenantMiddleware, {"router": router})],
        allowed_hosts=["acme.example", "globex.example"],
        validate_at_init=False,
    )
    async with (
        LifespanManager(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://acme.example"
        ) as client,
    ):
        key = _key()
        acme = await _send(client, transport, _create(key), host="acme.example")
        globex = await _send(client, transport, _create(key), host="globex.example")
        assert [acme.get("media_buy_id"), globex.get("media_buy_id")] == ["mb_1", "mb_2"]
        retry = await _send(client, transport, _create(key), host="acme.example")
        assert retry["media_buy_id"] == "mb_1" and retry["replayed"] is True


@pytest.mark.parametrize("transport", ["mcp", "a2a"])
async def test_no_replay_once_account_access_is_revoked(transport: str) -> None:
    seller = _Seller()
    async with _client(seller, transport) as client:
        key = _key()
        await _send(client, transport, _create(key))
        seller.accounts.revoked = True
        refused = await _send(client, transport, _create(key))
        assert _code(refused) == "ACCOUNT_NOT_FOUND"
        assert "mb_1" not in json.dumps(refused)


@pytest.mark.parametrize("transport", ["mcp", "a2a"])
async def test_a_retried_async_create_returns_the_same_task(transport: str) -> None:
    seller = _Seller(handoff=True)
    async with _client(seller, transport) as client:
        key = _key()
        first = await _send(client, transport, _create(key))
        retry = await _send(client, transport, _create(key))
        assert first["status"] == "submitted"
        assert retry["task_id"] == first["task_id"]
        await asyncio.sleep(0.05)
        assert seller.created == 1


@pytest.mark.parametrize("transport", ["mcp", "a2a"])
async def test_expired_and_limited_keys_over_the_wire(transport: str) -> None:
    clock = _Clock()
    store = _timed_store(clock, insert_limit=IdempotencyInsertLimit(per_second=0.5, burst=1))
    seller = _Seller()
    async with _client(seller, transport, store) as client:
        used, refused = _key(), _key()
        await _send(client, transport, _create(used))
        limited = (await _send(client, transport, _create(refused)))["adcp_error"]
        assert limited["code"] == "RATE_LIMITED"
        assert limited["recovery"] == "transient"
        assert limited["retry_after"] == 2

        clock.now += 2
        assert (await _send(client, transport, _create(refused)))["media_buy_id"] == "mb_2"

        clock.now += 3661
        expired = (await _send(client, transport, _create(used)))["adcp_error"]
        assert expired["code"] == "IDEMPOTENCY_EXPIRED"
        assert expired["recovery"] == "correctable"
        assert "mutation_outcome" not in expired
        assert seller.created == 2
