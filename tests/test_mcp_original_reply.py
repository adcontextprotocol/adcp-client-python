"""Opt-in access to the original MCP reply on ``TaskResult`` (issue #2041).

Each test parses a wire reply into the MCP SDK's own ``CallToolResult`` and
sends it through a real client, so the response validator, version conversion
and typed parser all run. Only the session is faked, except in ``TestOverHttp``.
"""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any, Literal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from mcp.server.lowlevel import Server
from mcp.types import CallToolResult, ListToolsResult, TextContent, Tool
from pydantic import BaseModel, ValidationError

from adcp import ADCPClient, ValidationHookConfig
from adcp.exceptions import IdempotencyConflictError
from adcp.negotiation import WIRE_RESPONSE_METADATA_KEY, VerifiedRefinementResult
from adcp.types import AgentConfig, GetMediaBuysRequest, Protocol, RefineProposalsRequest
from adcp.types.core import McpReply, TaskResult, TaskStatus
from tests.test_mcp_client_seller_defaults_e2e import _serving

LIMIT = 64 * 1024
# Planted where no existing error string, message or data field reads from.
SECRET = "synthetic-secret-value"
GUIDANCE = "Creative cr_1 in package pkg_1: the logo is too small."


def _media_buys_reply(approval_status: str = "needs_edits") -> dict[str, Any]:
    """A reply that is valid apart from, by default, the approval status."""
    return {
        "content": [
            {"type": "text", "text": "Found 1 media buy."},
            {"type": "text", "text": GUIDANCE},
        ],
        "structuredContent": {
            "adcp_version": "3.3",
            "status": "completed",
            "media_buys": [
                {
                    "media_buy_id": "mb_1",
                    "status": "active",
                    "media_buy_status": "active",
                    "currency": "USD",
                    "total_budget": 100,
                    "confirmed_at": "2026-01-01T00:00:00Z",
                    "revision": 1,
                    "packages": [
                        {
                            "package_id": "pkg_1",
                            "creative_approvals": [
                                {
                                    "creative_id": "cr_1",
                                    "approval_status": approval_status,
                                    "rejection_reason": "Logo is too small",
                                }
                            ],
                        }
                    ],
                }
            ],
        },
        "isError": False,
        "_meta": {"example.com/trace": SECRET},
    }


def _error_reply() -> dict[str, Any]:
    return {
        "content": [
            {"type": "text", "text": "Request refused."},
            {"type": "text", "text": GUIDANCE},
        ],
        "structuredContent": {
            "adcp_error": {"code": "CREATIVE_REJECTED", "message": "Creative was rejected."},
            "creative_ids": ["cr_1"],
        },
        "isError": True,
        "_meta": {"example.com/trace": SECRET},
    }


async def _get_media_buys(
    reply: dict[str, Any],
    *,
    responses: Literal["strict", "warn", "off"] = "strict",
    **config: Any,
) -> TaskResult[Any]:
    client = ADCPClient(
        AgentConfig(
            id="seller",
            agent_uri="https://seller.example.com",
            protocol=Protocol.MCP,
            **config,
        ),
        server_version="3.3",
        validation=ValidationHookConfig(requests="off", responses=responses),
    )
    session = MagicMock()
    session.call_tool = AsyncMock(return_value=CallToolResult.model_validate(reply))
    with patch.object(client.adapter, "_get_session", AsyncMock(return_value=session)):
        return await client.get_media_buys(GetMediaBuysRequest())


def _wire_size(reply: dict[str, Any]) -> int:
    return len(json.dumps(reply, ensure_ascii=False, separators=(",", ":")).encode())


class TestOffByDefault:
    @pytest.mark.parametrize("debug", [False, True])
    async def test_no_reply_without_opt_in(self, debug: bool) -> None:
        result = await _get_media_buys(_media_buys_reply(), debug=debug)

        assert result.success is False
        assert result.mcp_reply is None

    async def test_result_dump_has_no_new_key(self) -> None:
        result = await _get_media_buys(_media_buys_reply())

        assert "mcp_reply" not in result.model_dump()
        assert "mcp_reply" not in repr(result)

    async def test_opting_in_changes_nothing_else(self) -> None:
        for reply in (_media_buys_reply(), _media_buys_reply("approved"), _error_reply()):
            without = await _get_media_buys(reply)
            with_reply = await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)
            assert with_reply.model_dump() == without.model_dump()

    @pytest.mark.parametrize("value", [0, -1, True, "1024", 1.5])
    def test_limit_must_be_a_positive_integer(self, value: Any) -> None:
        with pytest.raises(ValidationError, match="mcp_reply_max_bytes"):
            AgentConfig(
                id="seller",
                agent_uri="https://seller.example.com",
                protocol=Protocol.MCP,
                mcp_reply_max_bytes=value,
            )


class TestReplyIsReturned:
    async def test_strict_validation_failure(self) -> None:
        reply = _media_buys_reply()
        result = await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)

        assert result.success is False
        assert "Schema validation failed" in (result.error or "")
        assert "approval_status" in (result.error or "")
        assert result.debug_info is None
        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply
        assert result.mcp_reply.omitted is None

    async def test_typed_parse_failure_after_lenient_validation(self) -> None:
        """In warn mode the adapter succeeds and the typed parser is what fails."""
        reply = _media_buys_reply()
        result = await _get_media_buys(reply, responses="warn", mcp_reply_max_bytes=LIMIT)

        assert result.success is False
        assert "Failed to parse response" in (result.error or "")
        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply

    async def test_no_structured_data(self) -> None:
        reply = {
            "content": [
                {"type": "text", "text": "Cannot list media buys right now."},
                {"type": "text", "text": GUIDANCE},
            ],
            "_meta": {"example.com/trace": SECRET},
        }
        result = await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)

        assert result.success is False
        assert "returned no structured AdCP data" in (result.error or "")
        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply

    async def test_seller_error_keeps_message_and_every_content_item(self) -> None:
        reply = _error_reply()
        result = await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)

        assert result.success is False
        assert result.error == "Creative was rejected."
        assert result.adcp_error is not None
        assert result.adcp_error["code"] == "CREATIVE_REJECTED"
        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply

    async def test_success(self) -> None:
        reply = _media_buys_reply("approved")
        result = await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)

        assert result.success is True
        assert result.data is not None
        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply

    async def test_typed_idempotency_error_is_still_raised_without_the_reply(self) -> None:
        reply = _error_reply()
        reply["structuredContent"]["adcp_error"]["code"] = "IDEMPOTENCY_CONFLICT"

        with pytest.raises(IdempotencyConflictError) as raised:
            await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)

        assert SECRET not in str(raised.value)
        assert SECRET not in repr(raised.value)


@contextmanager
def _seller_over_http(
    structured: dict[str, Any], output_schema: dict[str, Any] | None
) -> Iterator[str]:
    """A real MCP server that answers ``get_media_buys`` with ``structured``."""

    async def list_tools(_context: Any, _params: Any) -> ListToolsResult:
        tool = Tool(
            name="get_media_buys", input_schema={"type": "object"}, output_schema=output_schema
        )
        return ListToolsResult(tools=[tool])

    async def call_tool(_context: Any, _params: Any) -> CallToolResult:
        return CallToolResult(
            content=[TextContent(type="text", text="ok"), TextContent(type="text", text=GUIDANCE)],
            structured_content=structured,
        )

    server = Server("seller", on_list_tools=list_tools, on_call_tool=call_tool)
    with _serving(server) as url:
        yield url


class TestOverHttp:
    """The MCP library checks a tool's own output schema before the SDK sees the reply."""

    @pytest.mark.parametrize(
        "output_schema,expected_error",
        [
            pytest.param(None, "Schema validation failed", id="sdk-rejects"),
            pytest.param(
                {"type": "object", "required": ["not_in_the_reply"]},
                "Invalid structured content returned by tool",
                id="mcp-library-rejects",
            ),
        ],
    )
    async def test_rejected_reply_is_returned(
        self, output_schema: dict[str, Any] | None, expected_error: str
    ) -> None:
        structured = _media_buys_reply()["structuredContent"]
        with _seller_over_http(structured, output_schema) as url:
            for limit in (None, LIMIT):
                async with ADCPClient(
                    AgentConfig(
                        id="seller",
                        agent_uri=url,
                        protocol=Protocol.MCP,
                        mcp_reply_max_bytes=limit,
                    ),
                    server_version="3.3",
                    validation=ValidationHookConfig(requests="off", responses="strict"),
                ) as client:
                    result = await client.get_media_buys(GetMediaBuysRequest())

                assert result.success is False
                assert expected_error in (result.error or "")
                if limit is None:
                    assert result.mcp_reply is None
                    continue
                assert result.mcp_reply is not None
                assert result.mcp_reply.reply is not None
                assert result.mcp_reply.reply["structuredContent"] == structured
                assert [item["text"] for item in result.mcp_reply.reply["content"]] == [
                    "ok",
                    GUIDANCE,
                ]


class TestLimit:
    async def test_reply_at_the_limit_is_kept(self) -> None:
        reply = _media_buys_reply()
        reply["content"][1]["text"] = "Le logo est trop petit : é"
        size = _wire_size(reply)
        result = await _get_media_buys(reply, mcp_reply_max_bytes=size)

        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply
        assert result.mcp_reply.size_bytes == size

    @pytest.mark.parametrize("reply", [_media_buys_reply(), _error_reply()])
    async def test_reply_over_the_limit_is_omitted_and_marked(self, reply: dict[str, Any]) -> None:
        size = _wire_size(reply)
        without = await _get_media_buys(reply)
        result = await _get_media_buys(reply, mcp_reply_max_bytes=size - 1)

        assert result.mcp_reply == McpReply(reply=None, size_bytes=size, omitted="size_limit")
        assert result.error
        assert result.error == without.error
        assert result.adcp_error == without.adcp_error

    async def test_reply_of_an_unknown_shape_does_not_change_the_outcome(self) -> None:
        """Injected sessions may return objects that only look like a ``CallToolResult``."""
        client = ADCPClient(
            AgentConfig(
                id="seller",
                agent_uri="https://seller.example.com",
                protocol=Protocol.MCP,
                mcp_reply_max_bytes=LIMIT,
            ),
            server_version="3.3",
        )
        reply = SimpleNamespace(
            isError=False,
            content=[],
            structuredContent=_media_buys_reply("approved")["structuredContent"],
        )
        session = MagicMock()
        session.call_tool = AsyncMock(return_value=reply)
        with patch.object(client.adapter, "_get_session", AsyncMock(return_value=session)):
            result = await client.get_media_buys(GetMediaBuysRequest())

        assert result.success is True
        assert result.mcp_reply == McpReply(omitted="not_serializable")

    async def test_lone_surrogate_does_not_change_the_outcome(self) -> None:
        """JSON can escape half of a surrogate pair, which strict UTF-8 cannot encode."""
        reply = _error_reply()
        reply["structuredContent"]["note"] = "\ud800"
        result = await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)

        assert result.error == "Creative was rejected."
        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply

    async def test_non_finite_numbers_are_kept(self) -> None:
        reply = _error_reply()
        reply["structuredContent"]["score"] = float("inf")
        result = await _get_media_buys(reply, mcp_reply_max_bytes=LIMIT)

        assert result.mcp_reply is not None
        assert result.mcp_reply.reply == reply


class TestNoLeak:
    @pytest.mark.parametrize("reply", [_media_buys_reply(), _error_reply()])
    @pytest.mark.parametrize("responses", ["strict", "warn"])
    async def test_not_in_repr_dump_or_logs(
        self,
        reply: dict[str, Any],
        responses: Literal["strict", "warn"],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        caplog.set_level(logging.DEBUG)
        result = await _get_media_buys(
            reply, responses=responses, debug=True, mcp_reply_max_bytes=LIMIT
        )

        assert result.mcp_reply is not None
        assert SECRET in json.dumps(result.mcp_reply.reply)
        for rendered in (
            repr(result),
            str(result),
            repr(result.mcp_reply),
            str(result.mcp_reply),
            result.model_dump_json(),
            repr(result.model_dump()),
            caplog.text,
        ):
            assert SECRET not in rendered


class _Loose(BaseModel):
    model_config = {"extra": "allow"}


class _Impossible(BaseModel):
    field_no_reply_has: int


class TestClientRebuilds:
    """Every client step that builds a new ``TaskResult`` carries the reply over."""

    reply = McpReply(reply={"content": []}, size_bytes=14)

    def _client(self) -> ADCPClient:
        return ADCPClient(
            AgentConfig(id="seller", agent_uri="https://seller.example.com", protocol=Protocol.MCP)
        )

    def _raw(self, data: dict[str, Any]) -> TaskResult[Any]:
        return TaskResult[Any](
            status=TaskStatus.COMPLETED, success=True, data=data, mcp_reply=self.reply
        )

    @pytest.mark.parametrize("canonical_type", [_Loose, _Impossible])
    def test_format_read_projection(self, canonical_type: type[BaseModel]) -> None:
        result = self._client()._canonicalize_format_read_result(
            self._raw({"creatives": []}),
            legacy_type=_Loose,
            canonical_type=canonical_type,
            collection="creatives",
            require_format=False,
        )
        assert result.success is (canonical_type is _Loose)
        assert result.mcp_reply == self.reply

    @pytest.mark.parametrize("canonical_type", [_Loose, _Impossible])
    def test_lifecycle_projection(self, canonical_type: type[BaseModel]) -> None:
        result = self._client()._canonicalize_lifecycle_result(
            self._raw({"packages": []}), legacy_type=_Loose, canonical_type=canonical_type
        )
        assert result.success is (canonical_type is _Loose)
        assert result.mcp_reply == self.reply

    @pytest.mark.parametrize("projected", [True, False])
    def test_product_projection(self, projected: bool, monkeypatch: pytest.MonkeyPatch) -> None:
        """A legacy product reply is parsed twice, then projected."""
        client = self._client()
        legacy = self._raw({}).model_copy(update={"data": _Loose.model_validate({"products": []})})
        unparsed = TaskResult[Any](status=TaskStatus.FAILED, success=False)
        monkeypatch.setattr(
            client.adapter, "_parse_response", MagicMock(side_effect=[unparsed, legacy])
        )
        target = _Loose if projected else _Impossible
        monkeypatch.setattr("adcp.client.GetProductsResponse", target)

        result = client._canonicalize_get_products_result(self._raw({"products": []}))

        assert result.success is projected
        assert result.mcp_reply == self.reply

    async def test_polled_refinement(self, monkeypatch: pytest.MonkeyPatch) -> None:
        client = self._client()
        initial = VerifiedRefinementResult(
            TaskResult[Any](
                status=TaskStatus.SUBMITTED,
                metadata={WIRE_RESPONSE_METADATA_KEY: {"task_id": "task_1"}},
            )
        )
        polled = self._raw({}).model_copy(
            update={"data": _Loose.model_validate({"status": "failed", "error": None})}
        )
        monkeypatch.setattr(client, "get_task_status", AsyncMock(return_value=polled))

        result = await client.wait_for_refinement_verified(
            RefineProposalsRequest.model_construct(), initial
        )

        assert result.task_result.success is False
        assert result.task_result.mcp_reply == self.reply

    def test_copies_keep_the_reply(self) -> None:
        raw = self._raw({})
        assert raw.model_copy(update={"metadata": {}}).mcp_reply == self.reply
        assert copy.deepcopy(raw).mcp_reply == self.reply
