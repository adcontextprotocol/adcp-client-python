from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from asgi_lifespan import LifespanManager

from adcp._version import normalize_to_release_precision, resolve_adcp_version
from adcp.exceptions import ADCPTaskError
from adcp.reporting import ReliableReportingService
from adcp.reporting.feed import InMemoryReportingFeedStore
from adcp.reporting.ledger import InMemoryReportingLedgerStore
from adcp.reporting.ledger.store import encode_cursor
from adcp.reporting.receipts import ReportingReceiptHandler
from adcp.server import ADCPHandler, ToolContext
from adcp.server.responses import capabilities_response
from adcp.server.serve import _build_mcp_and_a2a_app
from adcp.testing.decisioning import build_test_client
from tests.conformance.reporting._production_support import production_harness
from tests.test_lazy_platform_router import _SyncSalesPlatform
from tests.test_reporting_allow_partial import (
    CALLER,
    FIRST_CLOSE,
    _Fetch,
    _partial,
    _producer,
)

ACCOUNT = {"account_id": CALLER.account_id}
WIRE_VERSION = normalize_to_release_precision(resolve_adcp_version(None))
LEGACY_CURSOR = encode_cursor({"snapshot": "legacy", "offset": 1})
LEGACY_CHECKPOINT = encode_cursor({"seq": 1})


class _Seller(ADCPHandler):
    async def get_adcp_capabilities(self, params: Any, context: Any = None) -> Any:
        return capabilities_response(["media_buy"], idempotency={"supported": False})


async def _published(store: Any) -> str:
    configuration = _partial()
    await store.put_configuration(configuration)
    turn = await _producer(store, _Fetch()).run_configuration(configuration, now=FIRST_CLOSE)
    return turn.revisions_committed[0]


@asynccontextmanager
async def _buyer(handler: Any, consumer: str = CALLER.consumer_id):
    app = _build_mcp_and_a2a_app(
        handler,
        name="reporting-refusals",
        port=3001,
        host="127.0.0.1",
        instructions=None,
        test_controller=None,
        context_factory=lambda meta: ToolContext(caller_identity=consumer),
        allowed_hosts=["localhost"],
    )
    async with LifespanManager(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            yield client


@asynccontextmanager
async def _buyer_for(seller: Any):
    mount = (
        _buyer(seller)
        if isinstance(seller, ADCPHandler)
        else build_test_client(seller, transport="both", base_url="http://localhost")
    )
    async with mount as client:
        yield client


async def _mcp(client: httpx.AsyncClient, task: str, request: dict[str, Any]) -> dict[str, Any]:
    headers = {"accept": "application/json, text/event-stream"}
    initial = await client.post(
        "/mcp/",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "buyer", "version": "1"},
            },
        },
    )
    session = initial.headers.get("mcp-session-id")
    if session is not None:
        headers["mcp-session-id"] = session
    response = await client.post(
        "/mcp/",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": task, "arguments": {**request, "adcp_version": WIRE_VERSION}},
        },
    )
    lines = [line[6:] for line in response.text.splitlines() if line.startswith("data: ")]
    payload = json.loads(lines[0]) if lines else response.json()
    return payload["result"]["structuredContent"]


async def _a2a(client: httpx.AsyncClient, task: str, request: dict[str, Any]) -> dict[str, Any]:
    response = await client.post(
        "/",
        headers={"A2A-Version": "0.3"},
        json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "message/send",
            "params": {
                "message": {
                    "messageId": "message-1",
                    "role": "user",
                    "parts": [
                        {
                            "kind": "data",
                            "data": {
                                "skill": task,
                                "parameters": {**request, "adcp_version": WIRE_VERSION},
                            },
                        }
                    ],
                }
            },
        },
    )
    result = response.json()["result"]
    return next(
        part["data"]
        for artifact in result["artifacts"]
        for part in artifact["parts"]
        if "data" in part
    )


TRANSPORTS = pytest.mark.parametrize("call", [_mcp, _a2a], ids=["mcp", "a2a"])


def _status(**position: Any) -> tuple[str, dict[str, Any]]:
    return "get_reporting_status", {"account": ACCOUNT, "view": "periods", **position}


def _refusal(response: dict[str, Any]) -> tuple[str, str, str | None]:
    error = response["adcp_error"]
    assert "details" not in error
    assert "AttributeError" not in json.dumps(response)
    return error["code"], error["recovery"], error.get("field")


@TRANSPORTS
@pytest.mark.parametrize(
    "platform",
    [lambda: _SyncSalesPlatform("reporting"), _Seller],
    ids=["decisioning", "handler"],
)
async def test_an_installed_seller_asks_the_buyer_to_restart_a_legacy_position(platform, call):
    store = InMemoryReportingLedgerStore(clock=lambda: FIRST_CLOSE)
    revision_id = await _published(store)
    service = ReliableReportingService(
        store=store,
        account_context=lambda configuration: None,
        caller_resolver=lambda request, context: CALLER,
        clock=lambda: FIRST_CLOSE,
    )
    await service.start()
    try:
        async with _buyer_for(service.install(platform())) as client:
            paged = await call(client, *_status(pagination={"cursor": LEGACY_CURSOR}))
            changed = await call(client, *_status(changes_after=LEGACY_CHECKPOINT))
            rows = await call(
                client,
                "get_media_buy_delivery",
                {
                    "account": ACCOUNT,
                    "reporting_revision_id": revision_id,
                    "pagination": {"cursor": encode_cursor({"revision": revision_id, "offset": 1})},
                },
            )
    finally:
        await service.close()

    assert _refusal(paged) == ("INVALID_CHECKPOINT", "correctable", "pagination.cursor")
    assert _refusal(changed) == ("INVALID_CHECKPOINT", "correctable", "changes_after")
    assert _refusal(rows) == ("INVALID_CHECKPOINT", "correctable", None)


@TRANSPORTS
async def test_a_receipt_mount_does_not_report_a_legacy_position_as_lost_storage(call):
    store = InMemoryReportingFeedStore(clock=lambda: FIRST_CLOSE)
    revision_id = await _published(store)

    async def resolve_account(reference: Any, context: Any, consumer: str) -> str:
        return reference["account_id"]

    handler = ReportingReceiptHandler(store, resolve_account=resolve_account)
    handler.get_adcp_capabilities = _Seller().get_adcp_capabilities

    async with _buyer(handler) as client:
        response = await call(
            client,
            "get_reporting_status",
            {
                "account": ACCOUNT,
                "view": "revision",
                "reporting_revision_id": revision_id,
                "pagination": {"cursor": LEGACY_CURSOR},
            },
        )

    assert _refusal(response) == ("INVALID_CHECKPOINT", "correctable", "pagination.cursor")


@TRANSPORTS
async def test_a_production_seller_asks_the_buyer_to_restart_a_legacy_row_cursor(call, tmp_path):
    async with production_harness("memory", tmp_path / "destination.sqlite", reconciled=True) as h:
        revision_id = h.item.revision.reporting_revision_id
        legacy = "rpr2." + encode_cursor({"v": 2, "h": "legacy", "p": 1})
        async with _buyer(h.production.handler, h.item.binding.consumer_id) as client:
            response = await call(
                client,
                "get_media_buy_delivery",
                {
                    "account": {"account_id": h.item.config.account_id},
                    "reporting_revision_id": revision_id,
                    "pagination": {"cursor": legacy},
                },
            )

    assert _refusal(response) == ("INVALID_CHECKPOINT", "correctable", None)


@TRANSPORTS
@pytest.mark.parametrize(
    "entry,recovery",
    [
        ({"code": "REPORTING_ACCOUNT_SUSPENDED", "recovery": "transient"}, "transient"),
        ({"code": "INVALID_CHECKPOINT"}, "correctable"),
    ],
    ids=["stated-recovery", "policy-recovery"],
)
async def test_a_refusal_raised_as_a_mapping_keeps_its_code_on_a_decisioning_seller(
    entry, recovery, call
):
    def refuse(request: Any, context: Any) -> Any:
        raise ADCPTaskError("get_reporting_status", [{**entry, "message": "Not for this buyer."}])

    service = ReliableReportingService.memory(
        account_context=lambda configuration: None, caller_resolver=refuse
    )
    await service.start()
    try:
        async with _buyer_for(service.install(_SyncSalesPlatform("reporting"))) as client:
            response = await call(client, *_status())
    finally:
        await service.close()

    assert _refusal(response) == (entry["code"], recovery, None)
