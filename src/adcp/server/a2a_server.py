"""A2A server support for ADCP handlers.

Bridges ADCPHandler to the a2a-sdk server framework so the same handler
can be served over both MCP and A2A transports.

    from adcp.server import ADCPHandler, serve
    serve(MyHandler(), name="my-agent", transport="a2a")

.. note::
    Function signatures here use ``ADCPHandler[Any]`` rather than a
    propagated ``TContext`` TypeVar. This module dispatches by tool
    name and never reads typed fields off the context, so ``Any`` is
    both correct and keeps the call sites tidy — downstream code that
    needs typed context (their own handler subclass) keeps the TypeVar
    all the way to dispatch via :class:`ADCPHandler`. See the matching
    note in :mod:`adcp.server.mcp_tools`.
"""

from __future__ import annotations

import json
import logging
import os
import warnings
from contextvars import ContextVar
from functools import lru_cache
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

from a2a import types as pb
from a2a.server.agent_execution.agent_executor import AgentExecutor
from a2a.server.agent_execution.context import RequestContext
from a2a.server.context import ServerCallContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler, validate_request_params
from a2a.server.request_handlers.request_handler import validate
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Value
from starlette.applications import Starlette
from starlette.requests import Request

from adcp._a2a_numbers import A2AStructNumberMiddleware, restore_struct_integers
from adcp.exceptions import ADCPError
from adcp.server._hooks import PreValidationHooks, pre_validation_hooks_for_tool
from adcp.server.base import ADCPHandler, ToolContext
from adcp.server.helpers import (
    ResponseEnhancer,
    _apply_response_enhancer,
    stamp_served_adcp_version,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from a2a.server.agent_execution.active_task import ActiveTask
    from a2a.server.events.event_queue import Event
    from a2a.server.request_handlers import RequestHandler
    from a2a.server.tasks.push_notification_config_store import (
        PushNotificationConfigStore,
    )
    from a2a.server.tasks.push_notification_sender import PushNotificationSender
    from a2a.server.tasks.task_store import TaskStore
    from starlette.routing import Mount, Route

    from adcp.server.auth import BearerTokenAuth
    from adcp.server.http_policy import HostValidator
    from adcp.server.serve import ContextFactory, SkillMiddleware

from collections.abc import AsyncGenerator, Awaitable, Callable  # noqa: E402

from adcp.validation.client_hooks import (  # noqa: E402
    SERVER_DEFAULT_VALIDATION,
    ValidationHookConfig,
)

MessageParser = Callable[[RequestContext], tuple[str | None, dict[str, Any]]]
"""Callable that extracts ``(skill_name, params)`` from an incoming
A2A :class:`RequestContext`.

The default parser handles a DataPart (``data`` oneof) carrying
``{"skill": ..., "input": ...}`` (the AdCP A2A profile) or the legacy
``{"skill": ..., "parameters": ...}``, plus a TextPart JSON fallback; see
:func:`_invocation_arguments` for which member is read.
Override this hook to accept alternative wire shapes — JSON-RPC 2.0
message bodies, vendor-specific DataPart schemas, or text-only skill
encodings. Return ``(None, {})`` to signal "no parseable skill"; the
executor will emit an error Task for the client.

Pair with :meth:`ADCPAgentExecutor._default_parse_request` when you
want to accept a custom shape *in addition to* the built-in shapes —
call the default as a fallback after your own parser returns
``(None, {})``.
"""

PublicUrlResolver = Callable[[Any], str | Awaitable[str]]
"""Per-request public URL resolver for the A2A agent card.

Called once per GET ``/.well-known/agent-card.json`` (and the 0.3
alias ``/.well-known/agent.json``) to derive the base URL embedded in
``supportedInterfaces`` entries.  Receives the Starlette
:class:`~starlette.requests.Request` and must return an absolute URL
string.  Both sync and async callables are accepted.

Typical use — multi-tenant subdomain routing::

    from starlette.requests import Request

    def agent_card_url(request: Request) -> str:
        host = request.headers.get("host", "localhost")
        return f"https://{host}/"

    serve(handler, transport="a2a", public_url=agent_card_url)

Async resolvers work the same way::

    from starlette.requests import Request

    async def agent_card_url(request: Request) -> str:
        host = request.headers.get("host", "localhost")
        return f"https://{host}/"

**Trust boundary:** the callable owns all header-trust decisions.
Do not read ``X-Forwarded-Host`` unless your proxy layer is confirmed
to strip that header on ingress — on a directly internet-facing
deployment, those headers are attacker-controlled.  The ``host``
header is set by the TLS-terminating proxy and is safe to use.

Returned URLs must be ``https://`` for non-loopback hosts.  Returning
``http://`` for a non-loopback hostname causes the per-request handler
to return HTTP 500 without echoing the bad URL to the client.
"""


from adcp.server.mcp_tools import (
    _resolve_handler_adcp_version,
    create_tool_caller,
    get_tools_for_handler,
)
from adcp.server.test_controller import TestControllerStore, _handle_test_controller

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _load_decisioning_adcp_error_types() -> tuple[type[BaseException], ...]:
    """Load the decisioning error type after application imports settle."""
    from adcp.decisioning.types import AdcpError as DecisioningAdcpError

    return (DecisioningAdcpError,)


def _get_decisioning_adcp_error_types() -> tuple[type[BaseException], ...]:
    """Return structured decisioning errors without caching import failures."""
    try:
        return _load_decisioning_adcp_error_types()
    except ImportError:
        logger.warning(
            "Unable to import the decisioning AdcpError type; "
            "decisioning errors cannot be projected on A2A yet",
            exc_info=True,
        )
        return ()


_A2A_REQUEST_CONTEXT: ContextVar[Any | None] = ContextVar("adcp_a2a_request_context", default=None)
_A2A_PARSED_REQUEST_SCOPE_KEY = "adcp.a2a_parsed_request"
#: The AdCP operation the signature gate resolved from the raw body
#: (security.mdx "Operation resolution over A2A", rule 3). The executor
#: refuses to dispatch anything else.
_A2A_RESOLVED_OPERATION_SCOPE_KEY = "adcp.a2a_resolved_operation"

# ---------------------------------------------------------------------------
# Operation resolution over A2A (AdCP 3.3 security.mdx, hardening at MUST)
# ---------------------------------------------------------------------------

A2A_MESSAGE_METHODS = frozenset(
    {"message/send", "message/stream", "SendMessage", "SendStreamingMessage"}
)
"""JSON-RPC methods that carry an AdCP invocation (A2A 0.3 and 1.0 names).

Matched by exact, case-sensitive equality: ``sendmessage`` is not one of them.
"""

# HTTP+JSON binding paths that carry a message (``POST …/message:send``).
_A2A_HTTP_JSON_MESSAGE_SUFFIXES = ("/message:send", "/message:stream")

# Member names the resolver reads at each level. An object carrying a case
# variant of one of these (``Skill``, ``Parts``) is rejected, because some
# decoders match member names case-insensitively and would read the variant.
_ENVELOPE_MEMBERS = frozenset({"jsonrpc", "id", "method", "params"})
_PARAMS_MEMBERS = frozenset({"message", "configuration", "metadata", "tenant"})
_MESSAGE_MEMBERS = frozenset(
    {
        "kind",
        "messageId",
        "role",
        "parts",
        "metadata",
        "extensions",
        "referenceTaskIds",
        "taskId",
        "contextId",
    }
)
_PART_MEMBERS = frozenset(
    {"kind", "text", "data", "raw", "url", "file", "filename", "mediaType", "metadata"}
)
_DATA_MEMBERS = frozenset({"skill", "input", "parameters"})
#: AdCP A2A profile (``a2a-profile-extension.mdx``). A request activates it by
#: naming this URI in the ``A2A-Extensions`` service parameter.
_ADCP_A2A_PROFILE_URI = "https://adcontextprotocol.org/extensions/adcp/v3"
# A2A 1.0 Part content is a oneof of ``text``/``data``/``raw``/``url``; A2A 0.3
# Parts carry ``text``/``data``/``file``. ``raw``/``url``/``file`` are FileParts.
_PART_CONTENT_MEMBERS = ("text", "data", "raw", "url", "file")
_FILE_PART_MEMBERS = frozenset({"raw", "url", "file"})


class A2AOperationResolutionError(ValueError):
    """An A2A request does not resolve to exactly one AdCP operation.

    The signature gate answers this with ``request_body_malformed``. ``reason``
    is a coarse, fixed string; no body bytes or member names are carried, so a
    rejected request cannot push attacker-chosen bytes into logs.
    """

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _reject_case_variants(obj: dict[str, Any], recognized: frozenset[str]) -> None:
    folded = {name.casefold(): name for name in recognized}
    for key in obj:
        if key not in recognized and key.casefold() in folded:
            raise A2AOperationResolutionError("case_variant_member")


def _resolve_message_skill(container: Any) -> str:
    """Resolve the invocation ``skill`` from ``{"message": {...}, ...}``."""
    if not isinstance(container, dict):
        raise A2AOperationResolutionError("params_not_object")
    _reject_case_variants(container, _PARAMS_MEMBERS)
    message = container.get("message")
    if not isinstance(message, dict):
        raise A2AOperationResolutionError("message_not_object")
    _reject_case_variants(message, _MESSAGE_MEMBERS)
    parts = message.get("parts")
    if not isinstance(parts, list):
        raise A2AOperationResolutionError("parts_not_array")

    invocation: Any = None
    data_parts = 0
    for part in parts:
        if not isinstance(part, dict):
            raise A2AOperationResolutionError("part_not_object")
        _reject_case_variants(part, _PART_MEMBERS)
        content = [name for name in _PART_CONTENT_MEMBERS if name in part]
        if len(content) != 1:
            raise A2AOperationResolutionError("part_content_count")
        member = content[0]
        if member in _FILE_PART_MEMBERS:
            raise A2AOperationResolutionError("file_part")
        if "kind" in part and part["kind"] != member:
            raise A2AOperationResolutionError("part_kind_mismatch")
        if member == "data":
            data_parts += 1
            invocation = part["data"]
    if data_parts != 1:
        raise A2AOperationResolutionError("data_part_count")
    if not isinstance(invocation, dict):
        raise A2AOperationResolutionError("data_not_object")
    _reject_case_variants(invocation, _DATA_MEMBERS)
    skill = invocation.get("skill")
    if not isinstance(skill, str) or not skill:
        raise A2AOperationResolutionError("skill_missing")
    return skill


def is_a2a_http_json_message_path(path: str) -> bool:
    """True for the A2A HTTP+JSON message paths (``…/message:send`` / ``:stream``)."""
    return path.endswith(_A2A_HTTP_JSON_MESSAGE_SUFFIXES)


def resolve_a2a_operation(
    payload: Any, *, http_json: bool = False
) -> tuple[str | None, str | None]:
    """Resolve the AdCP operation of a strictly parsed A2A request body.

    Implements security.mdx "Operation resolution over A2A" including the
    clauses that are MUST from AdCP 3.3. ``payload`` must come from a parser
    that rejects duplicate object keys after string decoding
    (:func:`adcp.signing._strict_json.parse_strict_json`); this function
    checks shape only.

    Returns ``(method, operation)``. ``method`` is the JSON-RPC method
    (``None`` on the HTTP+JSON binding). ``operation`` is the ``skill`` of the
    Message's sole DataPart for a message-carrying method or path, and
    ``None`` for any other method (``tasks/cancel``, ``GetTask``, a variant
    spelling such as ``sendmessage``), which matches only
    ``protocol_methods_*``.

    Raises :class:`A2AOperationResolutionError` when the request does not
    resolve to exactly one operation: a batch or any other non-object body, a
    missing or non-string ``method``, a case variant of a recognized member,
    a Part with zero or several content members, a FilePart, a ``kind`` that
    disagrees with the Part's content, zero or several DataParts, non-object
    ``data``, or a missing, non-string, or empty ``skill``.
    """
    if isinstance(payload, list):
        # This verifier does not accept JSON-RPC batches, so it rejects them.
        raise A2AOperationResolutionError("batch")
    if not isinstance(payload, dict):
        raise A2AOperationResolutionError("body_not_object")
    if http_json:
        return None, _resolve_message_skill(payload)
    _reject_case_variants(payload, _ENVELOPE_MEMBERS)
    method = payload.get("method")
    if not isinstance(method, str):
        raise A2AOperationResolutionError("method_missing")
    if method not in A2A_MESSAGE_METHODS:
        return method, None
    return method, _resolve_message_skill(payload.get("params"))


# ---------------------------------------------------------------------------
# Task-continuation binding
# ---------------------------------------------------------------------------

#: ``Task.metadata`` member recording the operation a task was created for and
#: a digest of the principal that created it. A ``message.taskId`` request is
#: refused before handler entry unless both match.
_TASK_BINDING_METADATA_KEY = "adcp_task_binding"


def _principal_key(call_context: ServerCallContext | None) -> str | None:
    """Stable, non-reversible key for the authenticated caller, or ``None``.

    An unauthenticated caller has no principal to bind, so a task it creates
    cannot be continued at all.
    """
    import hashlib

    user = getattr(call_context, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    name = getattr(user, "user_name", "") or ""
    if not name:
        return None
    tenant = getattr(call_context, "tenant", "") or ""
    digest = hashlib.sha256(f"{tenant}\x00{name}".encode()).hexdigest()
    return f"sha256:{digest}"


def _task_binding_metadata(
    operation: str | None, call_context: ServerCallContext | None
) -> dict[str, Any]:
    binding: dict[str, Any] = {}
    if operation:
        binding["operation"] = operation
    principal = _principal_key(call_context)
    if principal is not None:
        binding["principal"] = principal
    return {_TASK_BINDING_METADATA_KEY: binding}


def _task_binding(task: pb.Task) -> tuple[str | None, str | None]:
    """``(operation, principal)`` recorded on ``task``; ``None`` where absent."""
    if not task.HasField("metadata"):
        return None, None
    metadata: Any = MessageToDict(task.metadata)
    binding = metadata.get(_TASK_BINDING_METADATA_KEY) if isinstance(metadata, dict) else None
    if not isinstance(binding, dict):
        return None, None
    operation = binding.get("operation")
    principal = binding.get("principal")
    return (
        operation if isinstance(operation, str) and operation else None,
        principal if isinstance(principal, str) and principal else None,
    )


def _continuation_rejected() -> Exception:
    from a2a.utils.errors import InvalidParamsError

    # Raised before the active task is touched, so the original task's
    # persisted state and result are left exactly as they were.
    message = "Task continuation does not match the task's operation or principal"
    return InvalidParamsError(
        message=message,
        data={
            "adcp_error": {
                "code": "INVALID_REQUEST",
                "message": message,
                "recovery": "correctable",
            }
        },
    )


class _OwnerCheckedRequestHandler(DefaultRequestHandler):
    """Check persisted ownership before the SDK's globally indexed active tasks."""

    async def _owned_active_task(self, task_id: str, context: ServerCallContext) -> ActiveTask:
        from a2a.utils.errors import TaskNotFoundError

        if await self.task_store.get(task_id, context) is None:
            raise TaskNotFoundError
        active: ActiveTask = await self._active_task_registry.get_or_create(
            task_id, call_context=context, create_task_if_missing=False
        )
        # Check the exact object used below, after its last registry lookup.
        # Cleanup can replace a global ID between awaits, and cancel replaces
        # the active task's save context. Neither may transfer foreign work.
        if not self._task_owner_matches(active, context):
            raise TaskNotFoundError
        return active

    @staticmethod
    def _task_owner_matches(active: ActiveTask, context: ServerCallContext) -> bool:
        owner = active._task_manager._call_context
        return owner.user.user_name == context.user.user_name and owner.tenant == context.tenant

    async def _setup_active_task(
        self, params: pb.SendMessageRequest, call_context: ServerCallContext
    ) -> tuple[ActiveTask, RequestContext]:
        from a2a.utils.errors import TaskNotFoundError

        if params.message.task_id:
            await self._check_continuation_binding(params, call_context)
        active, request = await super()._setup_active_task(params, call_context)
        # An existing same-ID row in the caller's partition cannot retarget
        # the foreign active task, including its persistence/owner context.
        if not self._task_owner_matches(active, call_context):
            raise TaskNotFoundError
        return active, request

    async def _check_continuation_binding(
        self, params: pb.SendMessageRequest, call_context: ServerCallContext
    ) -> None:
        """Task-continuation binding (AdCP 3.3 security.mdx, hardening at MUST).

        A ``message.taskId`` request is refused before handler entry unless
        its resolved operation equals the operation the task was created for
        and the caller is the principal that created it. A task with no
        recorded principal (created outside this executor, or by an
        unauthenticated caller) cannot be continued. A principal mismatch is
        answered as task-not-found; an operation mismatch as
        ``INVALID_REQUEST``.
        """
        from a2a.utils.errors import TaskNotFoundError

        task = await self.task_store.get(params.message.task_id, call_context)
        if task is None:
            raise TaskNotFoundError
        bound_operation, bound_principal = _task_binding(task)
        executor = self.agent_executor
        operation = (
            executor._continuation_operation(params, call_context)
            if isinstance(executor, ADCPAgentExecutor)
            else None
        )
        if bound_principal is None or _principal_key(call_context) != bound_principal:
            # Answered exactly like a missing or foreign task, so a caller
            # cannot probe for tasks it does not own.
            logger.info("a2a task continuation rejected", extra={"reason": "principal_mismatch"})
            raise TaskNotFoundError
        if bound_operation is None or operation != bound_operation:
            logger.info("a2a task continuation rejected", extra={"reason": "operation_mismatch"})
            raise _continuation_rejected()

    @validate_request_params
    async def on_cancel_task(
        self, params: pb.CancelTaskRequest, context: ServerCallContext
    ) -> pb.Task | None:
        from a2a.utils.errors import InvalidParamsError, TaskNotCancelableError

        try:
            active = await self._owned_active_task(params.id, context)
            result = await active.cancel(context)
        except InvalidParamsError as exc:
            raise TaskNotCancelableError from exc
        return result

    @validate_request_params
    @validate(
        lambda self: self._agent_card.capabilities.streaming,
        "Streaming is not supported by the agent",
    )
    async def on_subscribe_to_task(
        self, params: pb.SubscribeToTaskRequest, context: ServerCallContext
    ) -> AsyncGenerator[Event, None]:
        active = await self._owned_active_task(params.id, context)
        async for event in active.subscribe(include_initial_task=True):
            yield event


class _A2ARequestContextMiddleware:
    """Make the originating HTTP request available during A2A dispatch."""

    def __init__(self, app: Any, *, receipt_ingress: bool = False) -> None:
        self.app = app
        self.receipt_ingress = receipt_ingress

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        downstream_receive = receive
        if self.receipt_ingress:
            from collections import deque

            from adcp.reporting.receipts.transport import (
                MAX_RECEIPT_BODY_BYTES,
                RAW_RECEIPT_BODY_SCOPE_KEY,
                a2a_receipt_has_invalid_unicode,
                receipt_body_receive,
            )

            captured_receive = receipt_body_receive(scope, receive)
            prefix = bytearray()
            trailing = None
            more_body = False
            # Read ahead only to the bounded receipt capture limit, then replay
            # the same bytes. Coalesce small chunks so one-byte/empty chunks
            # cannot grow an unbounded queue of ASGI message dictionaries.
            while True:
                message = await captured_receive()
                chunk = message.get("body", b"")
                if (
                    message.get("type") != "http.request"
                    or len(prefix) + len(chunk) > MAX_RECEIPT_BODY_BYTES
                ):
                    trailing, more_body = message, True
                    break
                prefix.extend(chunk)
                more_body = message.get("more_body", False)
                if not more_body:
                    break
            buffered: deque[Any] = deque()
            if prefix or trailing is None:
                buffered.append(
                    {"type": "http.request", "body": bytes(prefix), "more_body": more_body}
                )
            if trailing is not None:
                buffered.append(trailing)

            async def replay_receive() -> Any:
                return buffered.popleft() if buffered else await captured_receive()

            downstream_receive = replay_receive
            if a2a_receipt_has_invalid_unicode(scope.get(RAW_RECEIPT_BODY_SCOPE_KEY)):
                from starlette.responses import JSONResponse

                await JSONResponse(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "Invalid receipt JSON encoding"},
                    },
                    status_code=400,
                )(scope, downstream_receive, send)
                return
        token = _A2A_REQUEST_CONTEXT.set(Request(scope, receive=downstream_receive))
        try:
            await self.app(scope, downstream_receive, send)
        finally:
            _A2A_REQUEST_CONTEXT.reset(token)


def _gate_resolved_operation() -> str | None:
    """The operation the signature gate resolved for this request, if it ran."""
    request = _A2A_REQUEST_CONTEXT.get()
    if request is None:
        return None
    resolved = request.scope.get(_A2A_RESOLVED_OPERATION_SCOPE_KEY)
    return resolved if isinstance(resolved, str) else None


def _part_data_dict(part: pb.Part) -> dict[str, Any] | None:
    """Return the dict payload of a Part if it carries a ``data`` oneof, else None.

    ``Struct`` turns every JSON number into a double; integral values are
    restored to ``int`` so handlers and the ``context`` echo see what MCP
    sees (see :mod:`adcp._a2a_numbers`).
    """
    if part.WhichOneof("content") != "data":
        return None
    value: Any = restore_struct_integers(MessageToDict(part.data))
    if not isinstance(value, dict):
        return None
    return value


def _part_text(part: pb.Part) -> str | None:
    """Return the text payload of a Part if it carries a ``text`` oneof, else None."""
    if part.WhichOneof("content") != "text":
        return None
    return part.text


def _normalize_a2a_parameters(params: Any) -> dict[str, Any]:
    """Normalize protobuf Struct quirks in parsed A2A parameters."""
    if not isinstance(params, dict):
        return {}
    normalized = dict(params)
    major = normalized.get("adcp_major_version")
    # A TextPart JSON body may spell the major version ``3.0``. Restore the
    # integer wire field before the shared AdCP version resolver sees it.
    # (DataPart numbers are restored where they leave the protobuf Struct.)
    if isinstance(major, float) and major.is_integer():
        normalized["adcp_major_version"] = int(major)
    return normalized


def _invocation_arguments(data: dict[str, Any]) -> dict[str, Any]:
    """The task arguments of one invocation object: ``parameters`` or ``input``.

    One member is read, never a merge of both. ``parameters`` wins when the
    key is present, so a caller that does not activate the AdCP A2A profile
    (A2A 0.x clients, earlier SDKs) is dispatched exactly as before; otherwise
    the profile's ``input`` member is read. The executor refuses a
    profile-activated request that carries ``parameters`` at all
    (:func:`_profile_invocation_violation`), so every request it accepts under
    the profile is dispatched from ``input``. The choice depends only on the
    invocation object, so the auth and signing middleware, which parse without
    the request headers, see the same arguments as dispatch.
    """
    member = "parameters" if "parameters" in data else "input"
    return _normalize_a2a_parameters(data.get(member, {}))


def _profile_invocation_violation(context: RequestContext) -> str | None:
    """Why a profile-activated message breaks the invocation shape, else ``None``.

    Under the AdCP A2A profile a Message carries exactly one DataPart whose
    object has an object ``input``. ``parameters`` "is not an alias for
    ``input``", and the agent "MUST reject the invocation rather than choose
    among ambiguous inputs" — so ``parameters``, alone or beside ``input``,
    is refused. A request that does not activate the profile returns ``None``
    and keeps the legacy shapes.

    The profile is activated by the ``A2A-Extensions`` service parameter; the
    Message's own ``extensions`` list naming the URI counts too. Member names
    are read from the protobuf ``Value`` directly, so a number the JSON
    printer refuses cannot fail this check.
    """
    message = context.message
    # ``execute`` is public: a hand-built context (an adopter's executor test)
    # may lack the a2a-sdk attributes, and then has not activated the profile.
    requested = getattr(context, "requested_extensions", None) or ()
    activated = _ADCP_A2A_PROFILE_URI in requested or (
        message is not None and _ADCP_A2A_PROFILE_URI in getattr(message, "extensions", ())
    )
    if not activated:
        return None
    parts = message.parts if message is not None else []
    data = [part.data for part in parts if part.WhichOneof("content") == "data"]
    if len(data) != 1:
        return "data_part_count"
    if data[0].WhichOneof("kind") != "struct_value":
        return "data_not_object"
    fields = data[0].struct_value.fields
    if "parameters" in fields:
        return "parameters_member"
    if "input" not in fields or fields["input"].WhichOneof("kind") != "struct_value":
        return "input_missing"
    return None


def _default_parse_request(context: RequestContext) -> tuple[str | None, dict[str, Any]]:
    """Extract one unambiguous ADCP skill invocation from an A2A message.

    DataPart and TextPart JSON forms use the same precedence-independent scan.
    More than one invocation is ambiguous and fails closed; this prevents a
    message from presenting a discovery operation to auth while hiding a
    mutating operation in another part.
    """
    msg = context.message
    if msg is None or not msg.parts:
        return None, {}

    parsed: list[tuple[str, dict[str, Any]]] = []
    for part in msg.parts:
        data = _part_data_dict(part)
        if data is not None:
            skill = data.get("skill")
            if skill:
                parsed.append((str(skill), _invocation_arguments(data)))
            continue

        text = _part_text(part)
        if text is None:
            continue
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(data, dict) and data.get("skill"):
            parsed.append((str(data["skill"]), _invocation_arguments(data)))

    if len(parsed) != 1:
        return None, {}
    return parsed[0]


def parse_a2a_jsonrpc_skill(
    payload: Any,
    message_parser: MessageParser | None = None,
) -> tuple[str | None, dict[str, Any]]:
    """Parse a JSON-RPC message with the same parser used by dispatch.

    This is the auth middleware's bridge from the raw ASGI body to the
    executor-level :class:`RequestContext`. Both supported A2A wire versions
    are converted through a2a-sdk's own models before the configured parser is
    invoked. The returned tuple is cached in the request scope so dispatch does
    not invoke a stateful parser a second time.
    """
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return None, {}

    method = payload.get("method")
    if not isinstance(method, str):
        return None, {}

    request: pb.SendMessageRequest
    if method in {"message/send", "message/stream"}:
        from a2a.compat.v0_3 import conversions
        from a2a.compat.v0_3 import types as types_v03

        model = (
            types_v03.SendMessageRequest
            if method == "message/send"
            else types_v03.SendStreamingMessageRequest
        )
        compat_request = model.model_validate(payload)
        request = conversions.to_core_send_message_request(
            cast(types_v03.SendMessageRequest, compat_request)
        )
    elif method in {"SendMessage", "SendStreamingMessage"}:
        params = payload.get("params", {})
        if not isinstance(params, dict):
            return None, {}
        request = ParseDict(params, pb.SendMessageRequest())
    else:
        return None, {}

    call_context = ServerCallContext(state={"method": method, "request_id": payload.get("id")})
    context = RequestContext(call_context=call_context, request=request)
    parser = message_parser or _default_parse_request
    return parser(context)


def _make_data_part(data: dict[str, Any]) -> pb.Part:
    """Build a Part carrying a ``data`` oneof from a plain dict."""
    value = Value()
    ParseDict(data, value)
    return pb.Part(data=value)


def _make_text_part(text: str) -> pb.Part:
    """Build a Part carrying a ``text`` oneof."""
    return pb.Part(text=text)


class ADCPAgentExecutor(AgentExecutor):
    """Bridges ADCPHandler methods to the a2a-sdk AgentExecutor interface.

    Incoming A2A messages are parsed to extract the ADCP skill name and
    parameters, dispatched to the matching handler method, and the result
    is published back as A2A Task events.

    Expects an explicit skill invocation DataPart, in the AdCP A2A profile's
    shape or the legacy shape A2AAdapter sends:
        Part(data={"skill": "get_products", "input": {...}})
        Part(data={"skill": "get_products", "parameters": {...}})

    A request that activates the profile (``A2A-Extensions`` names
    ``https://adcontextprotocol.org/extensions/adcp/v3``) must use ``input``;
    one carrying ``parameters`` is refused before handler entry.
    """

    def __init__(
        self,
        handler: ADCPHandler[Any],
        test_controller: TestControllerStore | None = None,
        *,
        context_factory: ContextFactory | None = None,
        middleware: Sequence[SkillMiddleware] | None = None,
        message_parser: MessageParser | None = None,
        advertise_all: bool = False,
        validation: ValidationHookConfig | None = SERVER_DEFAULT_VALIDATION,
        pre_validation_hooks: PreValidationHooks | None = None,
        test_controller_account_resolver: Any | None = None,
        response_enhancer: ResponseEnhancer | None = None,
        supported_versions: Sequence[str] | None = None,
        version_aliases: Mapping[str, str] | None = None,
    ) -> None:
        self._handler = handler
        self._context_factory = context_factory
        self._test_controller_account_resolver = test_controller_account_resolver
        self._response_enhancer = response_enhancer
        # Store as a tuple so the executor can't be mutated from underneath
        # at runtime (a flaky test or a handler reaching self._middleware
        # can't corrupt the dispatch chain). Tuple ordering = runtime
        # ordering; first entry wraps outermost (see ``SkillMiddleware``
        # docstring for the composition semantics).
        self._middleware: tuple[SkillMiddleware, ...] = tuple(middleware or ())
        # Seller-supplied parser for non-default wire shapes (JSON-RPC,
        # bare TextPart with different skill layout, etc.). Falls back
        # to the built-in parser when None.
        self._message_parser: MessageParser | None = message_parser
        self._tool_callers: dict[str, Any] = {}

        # Build tool callers for all tools this handler supports.
        # Skip comply_test_controller unless the seller passed a
        # TestControllerStore; otherwise we would advertise a skill
        # backed only by the handler's not-supported stub.
        resolved_adcp_version = _resolve_handler_adcp_version(handler, None)
        from adcp.server.version_policy import (
            default_adcp_version,
            resolve_application_adcp_version,
            resolve_supported_versions,
        )

        supported_versions = resolve_supported_versions(
            supported_versions,
            handler=handler,
            adcp_version=resolved_adcp_version,
            version_aliases=version_aliases,
        )
        self._supported_versions = supported_versions
        self._default_adcp_version = resolved_adcp_version
        self._application_adcp_version = resolve_application_adcp_version(
            handler, adcp_version=resolved_adcp_version, supported_versions=supported_versions
        )
        # Discovery describes the release the handlers run on: the pin, else
        # the newest of ``supported_versions``, else the packaged release.
        tool_defs = get_tools_for_handler(
            handler,
            advertise_all=advertise_all,
            adcp_version=default_adcp_version(resolved_adcp_version, supported_versions),
        )
        for tool_def in tool_defs:
            name = tool_def["name"]
            if name == "comply_test_controller":
                # Served by the managed controller registered below (without
                # pre-validation hooks), or not at all without a store.
                continue
            hook = pre_validation_hooks_for_tool(pre_validation_hooks, name)
            self._tool_callers[name] = create_tool_caller(
                handler,
                name,
                validation=validation,
                pre_validation_hook=hook,
                default_unnegotiated_adcp_version=resolved_adcp_version,
                response_enhancer=response_enhancer,
                supported_versions=supported_versions,
                adcp_version=resolved_adcp_version,
            )

        if test_controller is not None:
            self._register_test_controller(test_controller)

    @property
    def supported_skills(self) -> list[str]:
        """List of skill names this executor can handle."""
        return list(self._tool_callers.keys())

    def _register_test_controller(self, store: TestControllerStore) -> None:
        """Register comply_test_controller as a callable skill.

        Threads the ToolContext that the A2A executor built for this
        dispatch into the store so header-driven test state (populated
        by ``context_factory`` from ``ServerCallContext.user`` /
        message-metadata headers) composes with the storyboard-driven
        ``comply_test_controller`` skill. See #227.
        """

        from adcp.server.test_controller import check_test_controller_store

        check_test_controller_store(store)
        resolver = self._test_controller_account_resolver
        response_enhancer = self._response_enhancer

        async def _call_test_controller(
            params: dict[str, Any], context: ToolContext | None = None
        ) -> Any:
            from adcp.server.version_policy import enforce_selected_version

            version = enforce_selected_version(
                "comply_test_controller",
                params,
                self._supported_versions,
                # An omitted envelope is served as the application release,
                # as for every other skill.
                default=self._default_adcp_version or self._application_adcp_version,
            )
            if context is not None:
                context.application_adcp_version = self._application_adcp_version
                if version is not None:
                    context.resolved_adcp_version = version
            result = await _handle_test_controller(
                store,
                params,
                context=context,
                account_resolver=resolver,
                validate_schema=True,
            )
            # This skill bypasses ``create_tool_caller`` (the success-path
            # enhancer site), so apply the enhancer here too — otherwise
            # comply responses would silently skip the seller's
            # cross-cutting stamp. Echo context first so the enhancer runs
            # after the credential-stripped envelope is assembled (the
            # later ``_send_result`` ``inject_context`` then no-ops),
            # preserving the credential-echo invariant the other sites
            # uphold.
            if isinstance(result, dict):
                from adcp.server.helpers import inject_context

                inject_context(params, result)
                stamp_served_adcp_version(
                    "comply_test_controller",
                    result,
                    version,
                )
                _apply_response_enhancer(
                    response_enhancer, "comply_test_controller", result, context
                )
            return result

        self._tool_callers["comply_test_controller"] = _call_test_controller

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Execute an ADCP skill from an incoming A2A message."""
        skill_name, params = self._parse_request(context)

        resolved = _gate_resolved_operation()
        if resolved is not None and skill_name != resolved:
            # Rule 3 ("one source, three uses"): the dispatcher must not run
            # an operation other than the one the signature gate matched
            # against its lists. Reject before handler entry.
            from adcp.decisioning.types import AdcpError

            logger.info("a2a dispatch rejected", extra={"reason": "operation_mismatch"})
            await self._send_adcp_error(
                event_queue,
                context,
                AdcpError(
                    "INVALID_REQUEST",
                    message="Message does not resolve to the operation the gate resolved",
                    recovery="correctable",
                ),
                params,
                skill_name=resolved,
            )
            return

        violation = _profile_invocation_violation(context) if self._message_parser is None else None
        if violation is not None:
            # The AdCP A2A profile refuses an ambiguous or legacy-shaped
            # activated invocation before handler entry. Nothing is echoed:
            # echoing ``context`` from either member would choose between them.
            from adcp.decisioning.types import AdcpError

            logger.info("a2a dispatch rejected", extra={"reason": violation})
            await self._send_adcp_error(
                event_queue,
                context,
                AdcpError(
                    "INVALID_REQUEST",
                    message=(
                        "An invocation that activates the AdCP A2A profile must carry "
                        "exactly one DataPart with an `input` object and no `parameters`"
                    ),
                    recovery="correctable",
                ),
                skill_name=skill_name or "",
            )
            return

        if skill_name is None:
            await self._send_error(event_queue, context, "No skill specified in message")
            return

        if skill_name not in self._tool_callers:
            await self._send_error(
                event_queue, context, f"Unknown skill: {skill_name}", params, skill_name=skill_name
            )
            return

        tool_context = self._build_tool_context(skill_name, context)
        # Catch both the client-side :class:`ADCPError` (raised by
        # framework helpers like ``IdempotencyConflictError``) AND the
        # decisioning-layer :class:`AdcpError` (raised by platform methods
        # adopters write against the decisioning graph). They are
        # disjoint hierarchies; both project onto the same structured
        # ``adcp_error`` envelope per transport-errors.mdx §A2A Binding.
        structured_error_types: tuple[type[BaseException], ...] = (
            ADCPError,
            *_get_decisioning_adcp_error_types(),
        )
        try:
            result = await self._dispatch_with_middleware(skill_name, params, tool_context)
            # ``params`` carries the parsed wire request including any
            # ``context`` extension. Both success and error paths thread
            # it through to the result builder so the context-passthrough
            # contract holds across the dispatch outcome.
            await self._send_result(event_queue, context, skill_name, result, params)
        except structured_error_types as exc:
            # Application-layer AdCP error. Emit a failed task with the
            # adcp_error in a DataPart per transport-errors.mdx §A2A
            # Binding, plus a human-readable text part. The JSON-RPC
            # channel is reserved for transport-level errors (auth
            # rejected, rate-limited pre-dispatch).
            logger.info("AdCP application error for skill %s: %s", skill_name, exc)
            await self._send_adcp_error(
                event_queue, context, exc, params, skill_name=skill_name, tool_context=tool_context
            )
        except Exception:
            logger.exception("Error executing skill %s", skill_name)
            await self._send_error(
                event_queue,
                context,
                f"Skill execution failed: {skill_name}",
                params,
                skill_name=skill_name,
            )

    async def _dispatch_with_middleware(
        self,
        skill_name: str,
        params: dict[str, Any],
        tool_context: ToolContext,
    ) -> Any:
        """Run the handler wrapped in the configured middleware chain.

        Delegates to :func:`adcp.server.serve._dispatch_with_middleware`
        so the composition semantics stay identical between transports —
        middleware that works with ``create_a2a_server(middleware=...)``
        works unchanged with ``create_mcp_server(middleware=...)``.

        Middleware exceptions propagate to the executor's normal error
        handling path in ``execute()``; this method does no try/except
        so short-circuiting, transform, and exception-observation all
        work the same way they do for the underlying handler.
        """
        from adcp.server.serve import _dispatch_with_middleware

        async def _call_handler() -> Any:
            return await self._tool_callers[skill_name](params, tool_context)

        return await _dispatch_with_middleware(
            self._middleware,
            skill_name,
            params,
            tool_context,
            _call_handler,
            frozen_reporting_feed=skill_name == "get_reporting_status"
            and getattr(self._handler, "reporting_feed_store", None) is not None,
        )

    def _build_tool_context(self, skill_name: str, request: RequestContext) -> ToolContext:
        """Build the :class:`ToolContext` handed to the skill dispatcher.

        When ``context_factory`` is configured, call it with a
        :class:`RequestMetadata` describing this A2A invocation; overlay the
        transport-derived ``caller_identity`` / ``request_id`` afterwards
        **only when the factory left them unset**, so factories that already
        know the principal (e.g. from a ContextVar the seller's auth layer
        populated) aren't clobbered.

        When no factory is configured, fall back to the A2A-only path that
        derives ``caller_identity`` from ``ServerCallContext.user`` —
        preserving behavior for sellers who haven't adopted
        ``context_factory=`` yet.
        """
        from adcp.server.signed_requests import apply_verified_signer

        http_request = _A2A_REQUEST_CONTEXT.get()
        if self._context_factory is None:
            ctx = apply_verified_signer(_tool_context_from_request(request), http_request)
            assert ctx is not None
            return ctx

        from adcp.server.serve import RequestMetadata

        meta = RequestMetadata(
            tool_name=skill_name,
            transport="a2a",
            request_id=request.task_id,
            request_context=http_request,
        )
        ctx = self._context_factory(meta)
        if not isinstance(ctx, ToolContext):
            raise TypeError(
                f"context_factory for skill {skill_name!r} returned "
                f"{type(ctx).__name__}, not a ToolContext instance"
            )
        # Fill in transport-derived fields the factory didn't set. This
        # preserves the pre-factory A2A security invariant: if the seller
        # didn't explicitly populate caller_identity in their factory,
        # fall through to ServerCallContext.user (verified by the a2a-sdk
        # auth middleware) rather than silently sending None.
        verified = apply_verified_signer(ctx, http_request)
        assert verified is not None
        ctx = verified
        if ctx.caller_identity is None:
            fallback = _tool_context_from_request(request)
            ctx.caller_identity = fallback.caller_identity
        if ctx.request_id is None:
            ctx.request_id = request.task_id
        return ctx

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """ADCP operations are synchronous; cancellation sets state to canceled."""
        event = pb.TaskStatusUpdateEvent(
            task_id=context.task_id or str(uuid4()),
            context_id=context.context_id or str(uuid4()),
            status=pb.TaskStatus(state=pb.TaskState.TASK_STATE_CANCELED),
        )
        await event_queue.enqueue_event(event)

    # ------------------------------------------------------------------
    # Message parsing
    # ------------------------------------------------------------------

    def _continuation_operation(
        self, params: pb.SendMessageRequest, call_context: ServerCallContext
    ) -> str | None:
        """The operation a ``message.taskId`` request would dispatch, or ``None``.

        Parses with the same parser :meth:`execute` uses and caches the result
        on the request scope, so a stateful parser still runs once. When the
        signature gate resolved an operation the two must agree; otherwise the
        continuation is unresolvable (``None``) and is refused.
        """
        context = RequestContext(call_context=call_context, request=params)
        try:
            skill, parsed_params = self._parse_request(context)
        except Exception:
            logger.info("a2a continuation parse rejected", extra={"reason": "invalid_message"})
            return None
        request = _A2A_REQUEST_CONTEXT.get()
        if request is not None and skill is not None:
            request.scope.setdefault(_A2A_PARSED_REQUEST_SCOPE_KEY, (skill, parsed_params))
        resolved = _gate_resolved_operation()
        if resolved is not None and skill != resolved:
            return None
        return skill

    def _parse_request(self, context: RequestContext) -> tuple[str | None, dict[str, Any]]:
        """Extract skill name and parameters from the A2A message.

        Dispatches to the caller-supplied :data:`MessageParser` when the
        executor was constructed with ``message_parser=``; otherwise
        falls through to :meth:`_default_parse_request`, which supports
        the standard shapes (DataPart with explicit skill + TextPart
        JSON fallback).
        """
        request = _A2A_REQUEST_CONTEXT.get()
        parsed = None
        if request is not None:
            cached = request.scope.get(_A2A_PARSED_REQUEST_SCOPE_KEY)
            if cached is not None:
                parsed = cast(tuple[str | None, dict[str, Any]], cached)
        if parsed is None:
            if self._message_parser is not None:
                parsed = self._message_parser(context)
            else:
                try:
                    parsed = self._default_parse_request(context)
                except ValueError:
                    # The protobuf JSON printer refuses non-finite numbers.
                    # Standard raw receipt/feed invocations still reach their
                    # strict preflight and a closed INVALID_REQUEST, without
                    # logging a protobuf serialization exception. Feed recovery
                    # is confined to an explicitly mounted reporting store.
                    if request is not None:
                        from adcp.reporting.receipts.transport import (
                            RAW_RECEIPT_BODY_SCOPE_KEY,
                            a2a_receipt_parameters,
                        )

                        tasks = ["sync_reporting_receipts"]
                        if getattr(self._handler, "reporting_feed_store", None) is not None:
                            tasks.append("get_reporting_status")
                        for task in tasks:
                            raw = a2a_receipt_parameters(
                                request.scope.get(RAW_RECEIPT_BODY_SCOPE_KEY), task=task
                            )
                            if raw is not None:
                                return task, raw
                    raise
        if request is not None and (
            parsed[0] == "sync_reporting_receipts"
            or (
                parsed[0] == "get_reporting_status"
                and getattr(self._handler, "reporting_feed_store", None) is not None
            )
        ):
            from adcp.reporting.receipts.transport import (
                RAW_RECEIPT_BODY_SCOPE_KEY,
                a2a_receipt_parameters,
            )

            # The protobuf representation has already lost numeric lexemes.
            # Only the standard raw invocation can authorize the batch body.
            return parsed[0], (
                a2a_receipt_parameters(
                    request.scope.get(RAW_RECEIPT_BODY_SCOPE_KEY), task=parsed[0]
                )
                or {}
            )
        return parsed

    def _default_parse_request(self, context: RequestContext) -> tuple[str | None, dict[str, Any]]:
        """Built-in parser. Supports two formats:

        1. Explicit skill invocation via a DataPart:
           ``Part(data={"skill": "get_products", "input": {...}})``, or the
           legacy ``"parameters"`` member (see :func:`_invocation_arguments`)
        2. Natural language fallback via TextPart (best-effort parse)

        Exposed as a module-level method so custom parsers can compose
        it — e.g. "try my JSON-RPC parser first, fall through to the
        default for legacy clients".
        """
        return _default_parse_request(context)

    def _parse_text_request(self, text: str) -> tuple[str | None, dict[str, Any]]:
        """Best-effort parse of a text request for skill + params."""
        try:
            data = json.loads(text)
            if isinstance(data, dict) and "skill" in data:
                return str(data["skill"]), _invocation_arguments(data)
        except (json.JSONDecodeError, TypeError):
            pass
        return None, {}

    # ------------------------------------------------------------------
    # Response helpers
    # ------------------------------------------------------------------

    async def _send_result(
        self,
        event_queue: EventQueue,
        context: RequestContext,
        skill_name: str,
        result: Any,
        params: dict[str, Any] | None = None,
    ) -> None:
        """Publish a completed task with the skill result.

        When ``params`` is supplied and carries a wire ``context`` field,
        echo it onto the result DataPart per the AdCP context-passthrough
        contract. This mirrors the MCP success path's
        :func:`adcp.server.helpers.inject_context` call in
        :mod:`adcp.server.mcp_tools` and keeps the error path's echo
        (see :meth:`_send_adcp_error`) symmetric on A2A.
        """
        # Normalize result to a JSON-safe dict
        if hasattr(result, "model_dump"):
            data = result.model_dump(mode="json", exclude_none=True)
        elif not isinstance(result, dict):
            data = {"result": result}
        else:
            data = result

        if params is not None and isinstance(data, dict):
            from adcp.server.helpers import inject_context

            inject_context(params, data)

        task = _make_task(
            context,
            state=pb.TaskState.TASK_STATE_COMPLETED,
            data=data,
            message=f"Completed {skill_name}",
            operation=skill_name,
        )
        await event_queue.enqueue_event(task)

    async def _send_error(
        self,
        event_queue: EventQueue,
        context: RequestContext,
        error_msg: str,
        params: dict[str, Any] | None = None,
        *,
        skill_name: str | None = None,
    ) -> None:
        """Publish a failed task for a failure with no AdCP error envelope.

        Covers an unknown skill and an unexpected exception. When ``params``
        carries a wire ``context``, a DataPart echoes it: AdCP echoes
        ``context`` on every response, errors included, and buyers correlate
        failures by it. The text part keeps the generic message; the
        exception detail stays in the server log.
        """
        data: dict[str, Any] = {}
        if params is not None:
            from adcp.server.helpers import inject_context

            inject_context(params, data)
        task = _make_task(
            context,
            state=pb.TaskState.TASK_STATE_FAILED,
            data=data or None,
            message=error_msg,
            operation=skill_name,
        )
        await event_queue.enqueue_event(task)

    async def _send_adcp_error(
        self,
        event_queue: EventQueue,
        context: RequestContext,
        exc: Any,
        params: dict[str, Any] | None = None,
        *,
        skill_name: str = "",
        tool_context: ToolContext | None = None,
    ) -> None:
        """Publish a failed task carrying an AdCP ``adcp_error`` payload.

        Follows transport-errors.mdx §A2A Binding: failed task with artifact
        containing a ``DataPart`` keyed under ``adcp_error`` plus a terse
        ``TextPart`` for human/LLM consumption.

        The structured envelope carries the full spec shape — ``code``,
        ``message``, ``recovery``, ``field``, ``suggestion``,
        ``retry_after``, ``details`` — populated when the raised
        exception supplies them, omitted when ``None``. Field extraction
        is shared with the MCP path via
        :func:`adcp.server.translate._extract_structured_fields`, so
        both transports project off the same source-of-truth shape.

        When ``params`` is supplied and carries a wire ``context`` field,
        that field is echoed alongside ``adcp_error`` in the DataPart —
        symmetric with the success path's
        :func:`adcp.server.helpers.inject_context` call. Without this
        echo, error responses violate the AdCP context-passthrough
        contract and buyers lose correlation IDs across the
        raise-AdcpError boundary.
        """
        # Lazy import — ``translate.py`` pulls in heavier server deps
        # (mcp.types) which the A2A module doesn't otherwise need.
        from adcp.server.helpers import inject_context
        from adcp.server.translate import (
            _extract_structured_fields,
            _mutation_outcome,
            _payload_errors,
        )

        code, message, recovery, field, suggestion, details, _errors = _extract_structured_fields(
            exc
        )

        adcp_error: dict[str, Any] = {
            "code": code,
            "message": message,
            "recovery": recovery,
        }
        if field is not None:
            adcp_error["field"] = field
        if suggestion is not None:
            adcp_error["suggestion"] = suggestion
        # ``retry_after`` lives on decisioning AdcpError; project when present.
        retry_after = getattr(exc, "retry_after", None)
        if retry_after is not None:
            adcp_error["retry_after"] = retry_after
        mutation_outcome = _mutation_outcome(exc)
        if mutation_outcome is not None:
            adcp_error["mutation_outcome"] = mutation_outcome
        if details:
            adcp_error["details"] = dict(details)

        # A fatal failure populates both layers (L3 error handling): the payload
        # carries the protocol-neutral ``errors[]`` and the envelope ``adcp_error``.
        data: dict[str, Any] = {
            "adcp_error": adcp_error,
            "errors": _payload_errors(exc, adcp_error),
        }
        if params is not None:
            inject_context(params, data)
        stamp_served_adcp_version(
            skill_name,
            data,
            (
                tool_context.response_adcp_version
                or tool_context.resolved_adcp_version
                or tool_context.application_adcp_version
                if tool_context is not None
                else None
            ),
            require_schema_admission=False,
        )

        # Run the seller's response enhancer on the error envelope AFTER
        # the context echo (so a stripped credential can't be
        # re-introduced) — symmetric with the MCP error path
        # (``build_mcp_error_result``) and the success path. A buggy
        # enhancer is caught and logged inside the helper.
        _apply_response_enhancer(self._response_enhancer, skill_name, data, tool_context)

        task = _make_task(
            context,
            state=pb.TaskState.TASK_STATE_FAILED,
            data=data,
            message=message,
            operation=skill_name or None,
        )
        await event_queue.enqueue_event(task)


# ------------------------------------------------------------------
# Request context helpers
# ------------------------------------------------------------------


def _tool_context_from_request(request: RequestContext) -> ToolContext:
    """Derive a :class:`ToolContext` from an A2A :class:`RequestContext`.

    Extracts the authenticated principal from ``request.call_context.user``
    when present. Unauthenticated / anonymous requests get a bare
    ``ToolContext`` — server middleware that requires a principal (e.g. the
    idempotency store's per-principal scoping) falls through to its
    no-principal default rather than collapsing everyone into a shared
    namespace.

    Security invariant: ``ServerCallContext`` is populated by the seller's
    server-side auth middleware from verified transport material (bearer
    token, mTLS cert, OAuth identity). A malicious client cannot flip
    ``is_authenticated`` or set ``user_name`` from the message payload.
    The ``is_authenticated and user_name`` gate below relies on this
    invariant — do not relax it.

    PII note: the ``user_name`` string becomes ``caller_identity``, which
    the idempotency middleware logs prefix-truncated at DEBUG. If your auth
    layer sets ``user_name`` to an email address, treat idempotency debug
    logs as containing PII. Prefer opaque principal IDs.
    """
    ctx = ToolContext(request_id=request.task_id)
    call_context = getattr(request, "call_context", None)
    user = getattr(call_context, "user", None)
    if user is not None:
        is_auth = getattr(user, "is_authenticated", False)
        user_name = getattr(user, "user_name", "") or ""
        if is_auth and user_name:
            ctx.caller_identity = user_name
    return ctx


# ------------------------------------------------------------------
# Task factory
# ------------------------------------------------------------------


def _make_task(
    context: RequestContext,
    *,
    state: int,
    data: dict[str, Any] | None = None,
    message: str | None = None,
    operation: str | None = None,
) -> pb.Task:
    """Build an a2a Task event from context and result data.

    The task's metadata records ``operation`` and a digest of the creating
    principal, which a later ``message.taskId`` continuation must match
    (see :meth:`_OwnerCheckedRequestHandler._check_continuation_binding`).
    """
    parts: list[pb.Part] = []
    if data is not None:
        parts.append(_make_data_part(data))
    if message:
        parts.append(_make_text_part(message))

    artifacts: list[pb.Artifact] = []
    if parts:
        artifacts.append(
            pb.Artifact(
                artifact_id=str(uuid4()),
                parts=parts,
            )
        )

    task = pb.Task(
        id=context.task_id or str(uuid4()),
        context_id=context.context_id or str(uuid4()),
        status=pb.TaskStatus(state=state),  # type: ignore[arg-type]
        artifacts=artifacts,
    )
    binding = _task_binding_metadata(operation, getattr(context, "call_context", None))
    if binding[_TASK_BINDING_METADATA_KEY]:
        ParseDict(binding, task.metadata)
    return task


# ------------------------------------------------------------------
# Public API
# ------------------------------------------------------------------


_BEARER_HTTP_SCHEME_ID = "bearerAuth"
_API_KEY_SCHEME_ID = "adcpAuth"


def _build_security_for_auth(
    auth: BearerTokenAuth | None,
) -> tuple[dict[str, pb.SecurityScheme], list[pb.SecurityRequirement]]:
    """Translate a :class:`BearerTokenAuth` config into A2A agent-card
    security primitives.

    a2a-sdk's client auth interceptor (``a2a.client.auth.interceptor``)
    skips credential attachment when the agent card publishes neither
    ``security_schemes`` nor ``security_requirements`` — buyers built on
    a2a-sdk silently send unauthenticated requests against an
    auth-protected seller and see a 401 they have no obvious way to fix.
    Publishing a scheme that matches the A2A leg's actual carrier closes
    that loop without requiring the seller to hand-roll an agent card.

    Returns ``({}, [])`` when ``auth`` is ``None`` so unauthenticated
    agents continue to publish no security envelope (preserving the
    pre-auth public-discovery shape).

    Maps the resolved A2A header / prefix config to the right OpenAPI-
    flavored scheme. The cut is on ``bearer_prefix_required`` alone, not
    on header name — RFC 7235 reserves ``Authorization`` for
    ``<scheme> <credentials>`` and ``__post_init__`` already rejects the
    misuse combo of ``Authorization`` + ``bearer_prefix_required=False``:

    * Bearer prefix required → :class:`HTTPAuthSecurityScheme` with
      ``scheme="bearer"`` (RFC 6750, scheme id ``"bearerAuth"``). This
      is what a2a-sdk's interceptor knows how to attach credentials for
      out of the box.
    * No bearer prefix (raw-token custom header) →
      :class:`APIKeySecurityScheme` (``in: header``, scheme id
      ``"adcpAuth"``). Buyers reading the card see the right shape and
      know to attach a raw token to the named header.

    The single :class:`SecurityRequirement` references the scheme by id
    with no scope list — bearer / api-key flows have no scope semantics
    in OpenAPI 3.x. ``bearer_format`` is intentionally omitted: tokens
    are validator-defined and the field is purely descriptive (a2a-sdk's
    interceptor doesn't read it).
    """
    if auth is None:
        return {}, []

    header_name = auth.resolved_a2a_header_name()
    bearer_prefix = auth.resolved_a2a_bearer_prefix_required()

    if bearer_prefix:
        scheme_id = _BEARER_HTTP_SCHEME_ID
        scheme = pb.SecurityScheme(
            http_auth_security_scheme=pb.HTTPAuthSecurityScheme(scheme="bearer"),
        )
    else:
        scheme_id = _API_KEY_SCHEME_ID
        scheme = pb.SecurityScheme(
            api_key_security_scheme=pb.APIKeySecurityScheme(
                location="header",
                name=header_name,
            ),
        )

    requirement = pb.SecurityRequirement(
        schemes={scheme_id: pb.StringList(list=[])},
    )
    return {scheme_id: scheme}, [requirement]


def _build_agent_card(
    handler: ADCPHandler[Any],
    *,
    name: str,
    port: int,
    description: str | None = None,
    version: str = "1.0.0",
    extra_skills: list[pb.AgentSkill] | None = None,
    advertise_all: bool = False,
    push_notifications_supported: bool = False,
    auth: BearerTokenAuth | None = None,
    public_url: str | None = None,
) -> pb.AgentCard:
    """Build an A2A AgentCard from an ADCPHandler's tool definitions.

    ``comply_test_controller`` is excluded from the card skills list unless
    the caller supplied it via ``extra_skills`` (which is how
    :func:`create_a2a_server` opts in when a ``TestControllerStore`` is
    wired). Extra skills are deduped by id so advertising the test
    controller never produces two entries.

    Honors the same ``advertise_all`` semantic as
    :func:`~adcp.server.get_tools_for_handler` so the published agent
    card reflects what the executor will actually dispatch.

    The card advertises both the 0.3 and 1.0 protocol bindings via
    ``supported_interfaces`` so ``enable_v0_3_compat`` clients and native
    1.0 clients see the transport they expect on
    ``/.well-known/agent-card.json``.
    """
    # Names and descriptions only. An A2A skill carries neither schema, and
    # this runs per request on the pre-auth ``/.well-known/agent-card.json``
    # route — building the full Pydantic schema graph there is ~400x the work
    # for a result immediately discarded.
    tool_defs = get_tools_for_handler(handler, advertise_all=advertise_all, _include_schemas=False)
    extra_ids = {s.id for s in extra_skills} if extra_skills else set()

    skills = [
        pb.AgentSkill(
            id=td["name"],
            name=td["name"],
            description=td.get("description", td["name"]),
            tags=["adcp"],
        )
        for td in tool_defs
        if td["name"] != "comply_test_controller" and td["name"] not in extra_ids
    ]

    if extra_skills:
        skills.extend(extra_skills)

    url = (public_url.rstrip("/") + "/") if public_url else f"http://localhost:{port}/"

    security_schemes, security_requirements = _build_security_for_auth(auth)

    return pb.AgentCard(
        name=name,
        description=description or f"ADCP agent: {name}",
        version=version,
        security_schemes=security_schemes,
        security_requirements=security_requirements,
        # Ordering is load-bearing: a2a-sdk's v0.3 compat converter
        # (``a2a.compat.v0_3.conversions.to_compat_agent_card``) sets
        # ``primary_interface = compat_interfaces[0]``, so the entry it
        # picks for the top-level 0.3 ``url`` / ``preferredTransport`` /
        # ``protocolVersion`` back-fill is whichever 0.3 interface it
        # sees first. Keep 0.3 at index 0. 1.0 clients don't iterate
        # positionally — they filter by ``protocol_version`` — so
        # listing 1.0 second has no negotiation cost.
        supported_interfaces=[
            pb.AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version="0.3"),
            pb.AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version="1.0"),
        ],
        skills=skills,
        # Advertise ``push_notifications`` only when the server actually
        # has a store wired. The a2a-sdk request handler gates every
        # push-notif op on this capability flag, and advertising it
        # without a store just means clients hit
        # ``UnsupportedOperationError`` after a successful capability
        # probe — a worse UX than "capability says no, don't try".
        capabilities=pb.AgentCapabilities(
            streaming=False,
            push_notifications=push_notifications_supported,
        ),
        default_input_modes=["application/json"],
        default_output_modes=["application/json"],
    )


def _validate_card_url(url: str) -> str:
    """Validate the URL returned by a :data:`PublicUrlResolver`.

    Raises ``ValueError`` when the value is not a valid absolute URL or
    uses ``http://`` for a non-loopback host.  The per-request card
    handler catches this and returns HTTP 500 without echoing the bad
    value to the client.
    """
    from urllib.parse import urlparse

    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(
            f"public_url resolver returned {url!r} — must be an absolute URL with scheme and host."
        )
    hostname = parsed.hostname or ""
    is_loopback = hostname in ("localhost", "127.0.0.1", "::1") or hostname.endswith(".localhost")
    if parsed.scheme != "https" and not is_loopback:
        raise ValueError(
            f"public_url resolver returned {url!r} — scheme must be 'https' for non-loopback hosts."
        )
    return url


_CARD_PATHS: frozenset[str] = frozenset({"/.well-known/agent-card.json", "/.well-known/agent.json"})


class _PerRequestCardMiddleware:
    """ASGI middleware that serves agent-card endpoints per-request.

    Intercepts GET ``/.well-known/agent-card.json`` and
    ``/.well-known/agent.json``; all other scopes (including
    ``lifespan``) pass through unchanged.

    Installed via :meth:`starlette.applications.Starlette.add_middleware`
    so the wrapped object remains a Starlette app — its ``.router``
    stays reachable for lifespan composition in
    :func:`adcp.server.serve._serve_mcp_and_a2a`.
    """

    def __init__(
        self,
        app: Any,
        *,
        resolver: PublicUrlResolver,
        handler: ADCPHandler[Any],
        name: str,
        port: int,
        description: str | None,
        version: str,
        extra_skills: list[pb.AgentSkill] | None,
        advertise_all: bool,
        push_notifications_supported: bool,
        auth: BearerTokenAuth | None,
    ) -> None:
        self.app = app
        self.resolver = resolver
        self.handler = handler
        self.name = name
        self.port = port
        self.description = description
        self.version = version
        self.extra_skills = extra_skills
        self.advertise_all = advertise_all
        self.push_notifications_supported = push_notifications_supported
        self.auth = auth

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        import inspect

        from starlette.requests import Request
        from starlette.responses import JSONResponse

        if (
            scope.get("type") == "http"
            and scope.get("path") in _CARD_PATHS
            and scope.get("method") == "GET"
        ):
            request = Request(scope, receive)
            try:
                raw_url: str | Awaitable[str] = self.resolver(request)
                if inspect.isawaitable(raw_url):
                    raw_url = await raw_url
                assert isinstance(raw_url, str)
                url = _validate_card_url(raw_url)
            except Exception:
                logger.error("public_url resolver raised", exc_info=True)
                error_response: Any = JSONResponse(
                    {"error": "agent-card temporarily unavailable"}, status_code=500
                )
                await error_response(scope, receive, send)
                return
            card = _build_agent_card(
                self.handler,
                name=self.name,
                port=self.port,
                description=self.description,
                version=self.version,
                extra_skills=self.extra_skills,
                advertise_all=self.advertise_all,
                push_notifications_supported=self.push_notifications_supported,
                auth=self.auth,
                public_url=url,
            )
            from a2a.server.routes import agent_card_routes as _card_routes_mod

            agent_card_to_dict = _card_routes_mod.agent_card_to_dict  # type: ignore[attr-defined]
            card_response: Any = JSONResponse(agent_card_to_dict(card))
            await card_response(scope, receive, send)
            return
        await self.app(scope, receive, send)


def create_a2a_server(
    handler: ADCPHandler[Any],
    *,
    unauthenticated_routes: Sequence[Route | Mount] | None = None,
    name: str = "adcp-agent",
    port: int | None = None,
    description: str | None = None,
    version: str = "1.0.0",
    test_controller: TestControllerStore | None = None,
    test_controller_account_resolver: Any | None = None,
    context_factory: ContextFactory | None = None,
    task_store: TaskStore | None = None,
    push_config_store: PushNotificationConfigStore | None = None,
    push_sender: PushNotificationSender | None = None,
    request_handler: RequestHandler | None = None,
    middleware: Sequence[SkillMiddleware] | None = None,
    message_parser: MessageParser | None = None,
    advertise_all: bool = False,
    validation: ValidationHookConfig | None = SERVER_DEFAULT_VALIDATION,
    pre_validation_hooks: PreValidationHooks | None = None,
    context_builder: Any | None = None,
    allowed_hosts: Sequence[str] | None = None,
    allowed_origins: Sequence[str] | None = None,
    enable_dns_rebinding_protection: bool | None = None,
    host_validator: HostValidator | None = None,
    auth: BearerTokenAuth | None = None,
    public_url: str | PublicUrlResolver | None = None,
    response_enhancer: ResponseEnhancer | None = None,
    supported_versions: Sequence[str] | None = None,
    version_aliases: Mapping[str, str] | None = None,
) -> Any:
    """Create an A2A Starlette application from an ADCP handler.

    The returned app dual-serves the a2a-sdk 0.3 and 1.0 wire formats via
    ``create_jsonrpc_routes(enable_v0_3_compat=True)``. Existing 0.3
    clients keep getting lowercase ``"state": "completed"`` and
    ``"kind": "task"`` discriminators; native 1.0 clients get the new
    shape. Do not disable the compat flag.

    Args:
        handler: An ADCPHandler subclass instance.
        name: Agent name shown in the A2A agent card.
        port: Port number (used in the agent card URL).
        description: Agent description for the agent card.
        version: Agent version string.
        test_controller: Optional TestControllerStore for storyboard testing.
        context_factory: Optional callable invoked per skill call to build
            a :class:`ToolContext` from :class:`RequestMetadata`. Mirrors
            the MCP-side ``context_factory=`` on
            :func:`~adcp.server.create_mcp_server` so a single factory
            populates tenant/adapter fields on both transports. When
            unset, the executor falls back to deriving ``caller_identity``
            from ``ServerCallContext.user`` — preserving pre-factory
            behavior. See :data:`~adcp.server.ContextFactory` for the
            recommended contextvars pattern.
        task_store: Optional a2a-sdk :class:`~a2a.server.tasks.task_store.TaskStore`
            instance for persisting A2A task state. Defaults to
            :class:`~a2a.server.tasks.inmemory_task_store.InMemoryTaskStore`,
            which is single-process and non-durable — fine for demos and
            local development, but tasks vanish on restart and don't share
            across workers. Production agents pass a durable subclass
            (Postgres, Redis, etc.). See ``examples/a2a_db_tasks.py`` for
            a reference SQLite-backed implementation and
            ``docs/handler-authoring.md`` for the persistence caveats on
            the default store.
        push_config_store: Optional a2a-sdk
            :class:`~a2a.server.tasks.push_notification_config_store.PushNotificationConfigStore`
            instance for persisting push-notification configs that clients
            register via ``tasks/pushNotificationConfig/set``. **When
            unset, a2a-sdk surfaces push-notif endpoints as
            ``UnsupportedOperationError``** — clients cannot register
            subscriptions at all. Set this only when your agent is ready
            to accept push-notif subscriptions. See
            ``examples/a2a_db_tasks.py`` for a reference SQLite-backed
            implementation that pairs with the ``SqliteTaskStore`` there.

            Security note: a2a-sdk 1.0 passes ``ServerCallContext`` to
            ``set_info`` / ``get_info`` / ``delete_info``. Stores should
            scope normal request-path access by the authenticated principal
            in that context. A ``ContextVar`` is only needed as a fallback
            for direct or background sender calls that lack a context; the
            reference implementation demonstrates both paths.
        push_sender: Optional a2a-sdk
            :class:`~a2a.server.tasks.push_notification_sender.PushNotificationSender`
            that delivers task updates to registered subscriptions. Pair
            this with ``push_config_store`` to enable built-in delivery;
            a store without a sender accepts subscriptions but cannot send
            notifications and emits a startup warning.
        request_handler: Optional prebuilt a2a-sdk
            :class:`~a2a.server.request_handlers.RequestHandler`. When
            supplied, it is wired directly into the JSON-RPC routes instead
            of constructing a :class:`DefaultRequestHandler`. This supports
            staged migrations from an adopter-owned request layer. The
            custom handler owns its executor and persistence, so it cannot
            be combined with ``task_store``, ``push_config_store``, or
            ``push_sender``. For cross-worker task persistence and
            cancellation, prefer ``task_store=`` with a durable backend
            before reaching for ``request_handler=``.
        middleware: Optional sequence of :data:`~adcp.server.SkillMiddleware`
            callables wrapping every A2A skill dispatch. Composes
            outermost-first (first entry sees the call before later
            entries and before the handler). Use for audit logging,
            activity-feed hooks, rate limiting, per-skill tracing. See
            :data:`~adcp.server.SkillMiddleware` for the signature,
            composition semantics, and the exception-capture pattern
            audit hooks need.
        message_parser: Optional :data:`MessageParser` for alternative
            wire shapes. The default parser handles a DataPart carrying
            ``{"skill": ..., "input": ...}`` or the legacy
            ``{"skill": ..., "parameters": ...}`` plus a TextPart JSON
            fallback, and the executor enforces the AdCP A2A profile's
            invocation shape on requests that activate it. A custom parser
            owns its wire shapes, so that check is skipped. Supply this to
            accept JSON-RPC 2.0 message bodies,
            vendor-specific DataPart schemas, or other layouts. The
            callable returns ``(skill_name, params)`` or ``(None, {})``
            for "no parseable skill"; see :data:`MessageParser` and
            :meth:`ADCPAgentExecutor._default_parse_request` for the
            built-in fallback shape to delegate to for legacy clients.
        advertise_all: When True, advertise every tool the handler type
            supports — including ones whose method is still the SDK's
            ``not_supported`` default. Defaults to ``False``, which
            reflects only overridden methods in the agent card's
            ``skills`` list and in the executor's tool-caller registry.
            Turn on for spec-compliance storyboards or when the agent
            deliberately wants clients to see a ``not_supported`` tool.
        validation: :class:`ValidationHookConfig` enabling schema
            validation of every request and response against the
            bundled AdCP JSON schemas. Defaults to
            :data:`~adcp.validation.client_hooks.SERVER_DEFAULT_VALIDATION`
            (strict on both sides). Pass
            ``ValidationHookConfig(responses="warn")`` to log+continue
            on response drift, or ``validation=None`` to disable
            validation entirely.
        auth: Optional :class:`~adcp.server.auth.BearerTokenAuth`
            config. When supplied, the agent card publishes a matching
            ``bearerAuth`` security scheme + requirement so a2a-sdk's
            client auth interceptor attaches credentials automatically.
            Note that ``create_a2a_server`` does **not** install the
            request-time middleware itself — auth gating is wired by
            :func:`adcp.server.serve` via :class:`A2ABearerAuthMiddleware`
            at the ASGI layer. Adopters calling ``create_a2a_server``
            directly must wrap the returned app with
            :class:`A2ABearerAuthMiddleware` themselves.
        public_url: Public base URL for the A2A agent card
            (``/.well-known/agent-card.json``). Accepts either a static
            string or a :data:`PublicUrlResolver` callable for per-request
            resolution.

            *Static string* — replaces ``http://localhost:{port}/`` in
            every ``supported_interfaces`` URL.  Falls back to the
            ``PUBLIC_URL`` environment variable when ``public_url`` is
            ``None``.  Correct for single-host or fixed-URL deployments.

            *Callable* — receives the Starlette
            :class:`~starlette.requests.Request` on each card fetch and
            must return an absolute ``https://`` URL.  Use this for
            multi-tenant subdomain deployments where each tenant has its
            own public host::

                def agent_card_url(request: Request) -> str:
                    host = request.headers.get("host", "localhost")
                    return f"https://{host}/"

                serve(handler, transport="a2a", public_url=agent_card_url)

            When a callable is supplied the a2a-sdk's static
            ``create_agent_card_routes`` is bypassed in favour of an
            ASGI-layer intercept that builds the card per-request.  The
            ``DefaultRequestHandler``'s internal ``GetAgentCard`` RPC
            path retains a ``localhost`` fallback card — buyers probing
            the well-known endpoint always receive the per-request card.

            The ``PUBLIC_URL`` env-var fallback applies only when
            ``public_url`` is ``None``; a callable takes priority.
        response_enhancer: Optional server-wide
            :data:`~adcp.server.ResponseEnhancer` applied to every
            response — successes, ``adcp_error`` envelopes, and the
            ``comply_test_controller`` skill — after the context echo and
            (for successes) before schema validation. Mirrors the MCP-side
            ``create_mcp_server(response_enhancer=...)`` so a single
            callback stamps both transports. See
            :data:`~adcp.server.ResponseEnhancer` for the supported arities
            and failure semantics.

    Returns:
        A Starlette app ready to be run with uvicorn.
    """
    from adcp.server.operational_routes import (
        OperationalRoutesMiddleware,
        prepare_operational_routes,
    )

    operational_routes = prepare_operational_routes(unauthenticated_routes)
    resolved_port = port or int(os.environ.get("PORT", "3001"))
    # A callable resolver takes priority; env-var fallback only applies
    # when public_url is None (not callable).
    resolved_public_url: str | PublicUrlResolver | None = (
        public_url if public_url is not None else os.environ.get("PUBLIC_URL")
    )

    if request_handler is not None:
        if (
            supported_versions is not None
            or version_aliases
            or getattr(handler, "_supported_adcp_versions", None)
        ):
            raise ValueError(
                "supported_versions and version_aliases cannot be combined with "
                "request_handler=: the custom request handler owns dispatch"
            )
        if auth is not None and auth.a2a_discovery_skills is not None:
            raise ValueError(
                "a2a_discovery_skills cannot be combined with request_handler=: "
                "a custom request handler owns dispatch, so the SDK cannot "
                "guarantee that auth and execution use the same parsed skill"
            )
        conflicting_options = [
            option
            for option, value in (
                ("task_store", task_store),
                ("push_config_store", push_config_store),
                ("push_sender", push_sender),
            )
            if value is not None
        ]
        if conflicting_options:
            joined = ", ".join(f"{option}=" for option in conflicting_options)
            raise ValueError(
                f"request_handler= cannot be combined with {joined}; the custom "
                "request handler owns its executor and persistence stores"
            )

    executor = ADCPAgentExecutor(
        handler,
        test_controller=test_controller,
        context_factory=context_factory,
        middleware=middleware,
        message_parser=message_parser,
        advertise_all=advertise_all,
        validation=validation,
        pre_validation_hooks=pre_validation_hooks,
        test_controller_account_resolver=test_controller_account_resolver,
        response_enhancer=response_enhancer,
        supported_versions=supported_versions,
        version_aliases=version_aliases,
    )

    if request_handler is None and task_store is None:
        task_store = InMemoryTaskStore()
    if push_config_store is not None and push_sender is None:
        warnings.warn(
            "push_config_store is configured without push_sender; A2A clients "
            "can register push subscriptions, but task updates will not be delivered.",
            UserWarning,
            stacklevel=2,
        )

    # ``enable_v0_3_compat=True`` is load-bearing: it makes the server
    # dual-serve 0.3 and 1.0 wire formats on the same endpoint so existing
    # 0.3 buyer clients keep working unchanged. Do not disable.
    #
    # ``context_builder`` is the a2a-sdk seam for customising the
    # :class:`ServerCallContext` each handler receives. We thread it
    # through verbatim when supplied — bearer-token auth is wired
    # separately via :class:`A2ABearerAuthMiddleware` at the ASGI
    # layer (see ``serve.py:_wrap_a2a_with_auth``) because the v0.3
    # compat adapter swallows builder-raised ``HTTPException``s. The
    # builder kwarg remains for adopters customising the
    # ``ServerCallContext`` shape (e.g. surfacing additional
    # ``state`` fields from the request).
    jsonrpc_kwargs: dict[str, Any] = {
        "rpc_url": "/",
        "enable_v0_3_compat": True,
    }
    if context_builder is not None:
        jsonrpc_kwargs["context_builder"] = context_builder

    _extra_skills = _test_controller_skills() if test_controller else None
    _push_supported = push_config_store is not None

    if callable(resolved_public_url):
        if request_handler is None:
            assert task_store is not None  # established by the fallback above
            # Per-request path: build a localhost fallback card for
            # DefaultRequestHandler's internal GetAgentCard RPC (buyers probe
            # /.well-known/agent-card.json directly; the RPC fallback is rarely
            # used). The well-known endpoints are served by
            # _PerRequestCardMiddleware which builds a fresh card per GET.
            fallback_card = _build_agent_card(
                handler,
                name=name,
                port=resolved_port,
                description=description,
                version=version,
                extra_skills=_extra_skills,
                advertise_all=advertise_all,
                push_notifications_supported=_push_supported,
                auth=auth,
                public_url=None,
            )
            # DefaultRequestHandler stores push_config_store verbatim and
            # treats None as "push-notif unsupported". Passing None is the
            # correct default; sellers opt in by wiring a store.
            _rpc_handler: RequestHandler = _OwnerCheckedRequestHandler(
                agent_executor=executor,
                task_store=task_store,
                agent_card=fallback_card,
                push_config_store=push_config_store,
                push_sender=push_sender,
            )
        else:
            _rpc_handler = request_handler
        jsonrpc_kwargs["request_handler"] = _rpc_handler
        routes = list(create_jsonrpc_routes(**jsonrpc_kwargs))
        # Install the per-request card intercept via ``add_middleware``
        # so ``app`` stays a Starlette instance — the unified-transport
        # lifespan composer in ``serve._serve_mcp_and_a2a`` reaches
        # ``a2a_inner.router.lifespan_context`` on this object.
        app = Starlette(routes=routes)
        app.add_middleware(
            _PerRequestCardMiddleware,
            resolver=resolved_public_url,
            handler=handler,
            name=name,
            port=resolved_port,
            description=description,
            version=version,
            extra_skills=_extra_skills,
            advertise_all=advertise_all,
            push_notifications_supported=_push_supported,
            auth=auth,
        )
    else:
        # Static card path: existing behaviour — card built once at
        # server init and served unchanged on every card request.
        agent_card = _build_agent_card(
            handler,
            name=name,
            port=resolved_port,
            description=description,
            version=version,
            extra_skills=_extra_skills,
            advertise_all=advertise_all,
            push_notifications_supported=_push_supported,
            auth=auth,
            public_url=resolved_public_url,
        )
        if request_handler is None:
            assert task_store is not None  # established by the fallback above
            # DefaultRequestHandler stores push_config_store verbatim and treats
            # None as "push-notif endpoints unsupported" (UnsupportedOperationError
            # on tasks/pushNotificationConfig/*). Passing None is the correct
            # default; sellers opt in by wiring a store.
            _rpc_handler = _OwnerCheckedRequestHandler(
                agent_executor=executor,
                task_store=task_store,
                agent_card=agent_card,
                push_config_store=push_config_store,
                push_sender=push_sender,
            )
        else:
            _rpc_handler = request_handler
        jsonrpc_kwargs["request_handler"] = _rpc_handler
        routes = (
            list(create_agent_card_routes(agent_card=agent_card))
            # 0.3 alias: A2A 0.3 buyer SDKs probe /.well-known/agent.json
            # as a positive A2A signal. Same handler, no redirect round-trip.
            + list(
                create_agent_card_routes(agent_card=agent_card, card_url="/.well-known/agent.json")
            )
            + list(create_jsonrpc_routes(**jsonrpc_kwargs))
        )
        app = Starlette(routes=routes)

    # a2a-sdk prints every protobuf ``Struct`` number as a double (``7.0``).
    # Write integral values back as JSON integers so a buyer's ``context``
    # (and every integer field) leaves A2A the way it leaves MCP.
    app.add_middleware(A2AStructNumberMiddleware, rpc_path=jsonrpc_kwargs["rpc_url"])

    # Keep the originating Starlette Request available to context factories
    # during executor dispatch. This is installed for direct
    # ``create_a2a_server`` adopters as well as the unified ``serve`` path,
    # independent of whether bearer-auth middleware is configured.
    app.add_middleware(
        _A2ARequestContextMiddleware,
        receipt_ingress="sync_reporting_receipts" in executor.supported_skills
        or getattr(handler, "reporting_feed_store", None) is not None,
    )

    # Startup log lives on the create_a2a_server path (symmetric with
    # MCP's _register_handler_tools). Moved out of
    # ADCPAgentExecutor.__init__ so per-test executor constructions
    # don't pollute caplog with repeated startup messages.
    from adcp.server.serve import _log_advertised_tools

    _log_advertised_tools(
        transport="a2a",
        handler=handler,
        advertise_all=advertise_all,
        registered=list(executor.supported_skills),
    )

    if hasattr(handler, "production"):
        from adcp.reporting.production.service import register_production_mount

        register_production_mount(handler, app, transport="a2a", dispatcher=executor)

    if operational_routes is not None:
        app.state.adcp_operational_routes = operational_routes
        app.add_middleware(OperationalRoutesMiddleware, routes=operational_routes)
    from adcp.server.http_policy import (
        HostOriginMiddleware,
        check_host_policy_once,
        transport_security_settings,
    )

    security_settings = transport_security_settings(
        allowed_hosts, allowed_origins, enable_dns_rebinding_protection, host_validator
    )
    # The listener is unknown here: the adopter (or serve()) runs the app.
    check_host_policy_once(security_settings, bind_host=None)
    app.add_middleware(HostOriginMiddleware, settings=security_settings)
    return app


def _test_controller_skills() -> list[pb.AgentSkill]:
    """Build A2A skill definition for comply_test_controller."""
    return [
        pb.AgentSkill(
            id="comply_test_controller",
            name="comply_test_controller",
            description="Compliance test controller. Sandbox only, not for production use.",
            tags=["adcp", "testing"],
        )
    ]
