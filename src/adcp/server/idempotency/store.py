"""The :class:`IdempotencyStore` coordinator: canonical hashing + backend + decorator.

Responsibilities:

1. Extract ``idempotency_key`` from the incoming request.
2. Scope lookups by ``(scope_key, key)`` via the backend, where ``scope_key``
   composes ``tenant_id`` (when present) with ``caller_identity``.
3. On cache hit with matching canonical payload hash: return the cached response
   and mark ``replayed=True`` on the envelope.
4. On cache hit with a different hash: raise
   :class:`adcp.exceptions.IdempotencyConflictError`.
5. On miss: run the wrapped handler, then commit ``(hash, response)`` to the
   backend.

Per-scope scoping is a hard security requirement (AdCP #2315): a key from
principal A on tenant T has no meaning for principal B or tenant T'. The store
pulls both ``tenant_id`` and ``caller_identity`` from
:class:`adcp.server.base.ToolContext` and composes them into a single scope
key — sellers whose principal ids are only unique *within* a tenant (Okta
group-scoped IDs, seller-internal employee IDs, SCIM per-tenant IDs) must
populate ``tenant_id`` so the store can keep those tenants isolated. When no
``tenant_id`` is set, the scope collapses to ``caller_identity`` alone
(safe for single-tenant deployments).

If no context / no caller_identity is supplied, the store refuses to proceed —
fail-closed rather than collapse every buyer into a shared namespace.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import logging
import time
import warnings
import weakref
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from contextvars import ContextVar
from functools import wraps
from typing import TYPE_CHECKING, Any, overload

from pydantic import BaseModel

from adcp._idempotency import OPTIONAL_KEY_REPLAY_TASKS
from adcp.exceptions import (
    IdempotencyConflictError,
    IdempotencyExpiredError,
    IdempotencyScopeError,
)
from adcp.server.idempotency.backends import (
    CachedResponse,
    IdempotencyBackend,
    PgBackend,
    _legacy_backend_lock_state,
)
from adcp.server.idempotency.canonicalize import canonical_json_sha256
from adcp.server.idempotency.limits import IdempotencyInsertLimit, InsertBudget

if TYPE_CHECKING:
    from psycopg import AsyncConnection

    from adcp.server.idempotency.reservation import PgReservation

logger = logging.getLogger(__name__)

# Set only by the SDK transport dispatcher, never from request metadata. This
# also covers middleware whose wrapped callable is named call_next/execute.
_RECEIPT_BATCH_DISPATCH: ContextVar[bool] = ContextVar("receipt_batch_dispatch", default=False)
_FROZEN_FEED_DISPATCH: ContextVar[bool] = ContextVar("frozen_feed_dispatch", default=False)
_CREATIVE_BATCH_HASH_SOURCE: ContextVar[dict[str, Any] | None] = ContextVar(
    "creative_batch_hash_source", default=None
)
# The key the server-wide layer (``run_tool``) is already protecting for this
# call. ``wrap`` steps aside for it, so a method that is still decorated isn't
# locked, hashed and cached a second time under a different scope.
_SERVER_WIDE_KEY: ContextVar[str | None] = ContextVar("server_wide_idempotency_key", default=None)

# Registry of functions returned by IdempotencyStore.wrap. Read by
# adcp.decisioning.validate_idempotency.is_wrapped() to reconcile the
# adopter's declared IdempotencySupported capability against actual
# decorator application. WeakSet so wrapper functions garbage-collect
# normally when the platform method holding them goes away — the
# registry doesn't pin them in memory.
#
# Defense-in-depth choice over a public attribute on the wrapper: a
# plain attr can be set by any caller (test fixture, monkeypatch) and
# silently defeat the validator. Membership in this private set is
# only granted by IdempotencyStore.wrap itself.
_WRAPPED_FUNCTIONS: weakref.WeakSet[Callable[..., Any]] = weakref.WeakSet()

# Keyed idempotency operations continue after the request task is cancelled:
# cancellation cannot stop a synchronous adopter thread, and dropping the lock
# early would allow a retry to execute concurrently. Keep strong references
# until these detached operations settle.
_SUPERVISED_OPERATIONS: set[asyncio.Task[Any]] = set()


def _finish_supervised_operation(task: asyncio.Task[Any]) -> None:
    """Drop a supervised operation and consume its terminal exception."""
    _SUPERVISED_OPERATIONS.discard(task)
    if task.cancelled():
        return
    task.exception()


def is_wrapped(fn: Any) -> bool:
    """Return whether a callable's chain contains an SDK-registered wrapper.

    Accepts bound methods and plain callables. Outer decorators must use
    ``functools.wraps`` (or set ``__wrapped__``) so the registered wrapper
    remains reachable. Copied attributes alone do not establish membership.
    Used by :mod:`adcp.decisioning.validate_idempotency`.
    """
    seen: set[int] = set()
    # Bound the traversal to guard against pathological __wrapped__ cycles
    # and chains that manufacture a new callable on every attribute access.
    for _ in range(16):
        target = getattr(fn, "__func__", fn)
        if target is None or id(target) in seen:
            return False
        seen.add(id(target))
        try:
            if target in _WRAPPED_FUNCTIONS:
                return True
        except TypeError:
            # Unhashable/non-weak-referenceable objects cannot be registered.
            pass
        fn = getattr(target, "__wrapped__", None)
    return False


# Spec bounds from capabilities.idempotency.replay_ttl_seconds (1h-7d).
_MIN_TTL_SECONDS = 3600
_MAX_TTL_SECONDS = 604800
# A retry just past the window still replays (the spec's clock-skew allowance).
_EXPIRY_SKEW_SECONDS = 60

HandlerFn = Callable[..., Awaitable[Any]]
#: Predicate deciding whether a completed handler result is cached for replay.
CacheResponsePredicate = Callable[[Any], bool]


def _is_handoff(response: Any) -> bool:
    """A ``TaskHandoff`` / ``WorkflowHandoff`` control marker, not a response."""
    # Local import: the server middleware must not import the decisioning
    # package at module import time.
    from adcp.decisioning.types import is_task_handoff, is_workflow_handoff

    return is_task_handoff(response) or is_workflow_handoff(response)


# Task statuses that report an unfinished or failed call. Resource statuses that
# share the field (``rejected`` rights, a ``canceled`` media buy) are results.
_UNSUCCESSFUL_STATUSES = frozenset({"failed", "working", "input-required", "auth-required"})

# What a response can carry beside ``errors`` and still be only a failure.
_ERROR_RESPONSE_FIELDS = frozenset(
    {
        "adcp_major_version",
        "adcp_version",
        "conflicting_standards_id",
        "context",
        "context_id",
        "errors",
        "ext",
        "message",
        "status",
        "success",
        "timestamp",
    }
)


def _is_successful_response(response: Any) -> bool:
    """Whether a tool response may be stored. Only success holds a key (rule 3).

    ``errors`` alone doesn't mean failure: a finished build, a usage report and
    any submitted task may carry advisory entries. Running those again on a
    retry would repeat the write, so they count as success when the response
    carries a result too.
    """
    from adcp.server.base import NotImplementedResponse

    if _is_handoff(response) or isinstance(response, NotImplementedResponse):
        return False
    body = _to_dict(response)
    if (
        body.get("adcp_error")
        or body.get("success") is False
        or body.get("status") in _UNSUCCESSFUL_STATUSES
        or "failed" in (body.get("action"), body.get("outcome"))
    ):
        return False
    if not body.get("errors") or body.get("status") == "submitted":
        return True
    return any(
        value is not None and name not in _ERROR_RESPONSE_FIELDS for name, value in body.items()
    )


def _expired_error(operation: str) -> IdempotencyExpiredError:
    # No ``mutation_outcome``: the first request with this key did succeed, so
    # "not_applied" would invite the duplicate this error exists to prevent.
    return IdempotencyExpiredError(
        operation=operation,
        errors=[
            {
                "code": "IDEMPOTENCY_EXPIRED",
                "message": (
                    "idempotency_key was already used and its replay window has passed. "
                    "Check whether the original request succeeded before sending it again "
                    "with a new key."
                ),
            }
        ],
    )


def _insert_limit_error(operation: str, retry_after: int) -> Exception:
    # Local import: see ``_is_handoff``.
    from adcp.decisioning.errors import RateLimitedError

    error = RateLimitedError(
        message="Too many new idempotency keys. Retry with the same key.",
        retry_after=retry_after,
    )
    if operation not in OPTIONAL_KEY_REPLAY_TASKS:  # Reads make no such claim.
        error.mutation_outcome = "not_applied"
    return error


class IdempotencyStore:
    """Coordinator that binds canonical hashing to a storage backend.

    :param backend: A concrete :class:`IdempotencyBackend`.
    :param ttl_seconds: How long cached responses remain replayable. Must be
        within the spec's ``[3600, 604800]`` range (1h to 7d). 86400 (24h) is
        the recommended floor and matches the compliance storyboard.
    :param hash_fn: Optional override for the canonical hash function. Defaults
        to :func:`canonical_json_sha256`. Exposed for tests and for anyone who
        wants to experiment with alternative equivalence rules — though note
        the spec mandates RFC 8785 JCS for interop.
    :param raise_on_persist_error: When true, translate a backend write failure
        after handler completion to a retryable ``SERVICE_UNAVAILABLE`` error
        instead of returning an unrecorded success. Production handlers using
        this mode must independently deduplicate their business side effects,
        because the handler may already have crossed that boundary.

    The remaining parameters apply only to server-wide protection
    (:meth:`run_tool`), not to :meth:`wrap`:

    :param expired_key_retention_seconds: How long a key is remembered after its
        replay window, so that reusing it is ``IDEMPOTENCY_EXPIRED`` instead of a
        second write. Defaults to ``ttl_seconds``. The stored response is kept
        for as long, so this adds to storage.
    :param insert_limit: How fast one agent may store new keys on one account
        before it gets ``RATE_LIMITED``. Counted in each server process. ``None``
        turns it off; the spec requires sellers to have such a limit.
    :param read_insert_limit: The same for keyed reads (``get_products``), kept
        apart so polling can't use up the budget for writes.
    """

    def __init__(
        self,
        backend: IdempotencyBackend,
        ttl_seconds: int = 86400,
        hash_fn: Callable[[dict[str, Any]], str] = canonical_json_sha256,
        *,
        clock: Callable[[], float] = time.time,
        raise_on_persist_error: bool = False,
        expired_key_retention_seconds: int | None = None,
        insert_limit: IdempotencyInsertLimit | None = IdempotencyInsertLimit(),
        read_insert_limit: IdempotencyInsertLimit | None = IdempotencyInsertLimit(),
    ) -> None:
        if not _MIN_TTL_SECONDS <= ttl_seconds <= _MAX_TTL_SECONDS:
            raise ValueError(
                f"ttl_seconds must be in [{_MIN_TTL_SECONDS}, {_MAX_TTL_SECONDS}] "
                f"per AdCP spec (capabilities.idempotency.replay_ttl_seconds), "
                f"got {ttl_seconds}"
            )
        if expired_key_retention_seconds is None:
            expired_key_retention_seconds = ttl_seconds
        if expired_key_retention_seconds < 0:
            raise ValueError(
                "expired_key_retention_seconds must not be negative, "
                f"got {expired_key_retention_seconds}"
            )
        self.backend = backend
        self.ttl_seconds = ttl_seconds
        self._expired_key_retention_seconds = expired_key_retention_seconds
        self._write_budget = InsertBudget(insert_limit) if insert_limit else None
        self._read_budget = InsertBudget(read_insert_limit) if read_insert_limit else None
        self._hash_fn = hash_fn
        self._clock = clock
        self.raise_on_persist_error = raise_on_persist_error
        self._warned_fallback_hold = False

    @asynccontextmanager
    async def _hold(self, scope_key: str, key: str) -> AsyncIterator[None]:
        """Use native backend locking or a deprecated process-local fallback."""
        if await self.backend.supports_atomic_hold():
            async with self.backend.hold(scope_key, key):
                yield
            return

        if not self._warned_fallback_hold:
            warnings.warn(
                f"{type(self.backend).__name__} does not implement hold(); using "
                "process-local idempotency locking. Implement hold() for "
                "cross-process atomicity; this compatibility fallback is deprecated.",
                DeprecationWarning,
                stacklevel=3,
            )
            self._warned_fallback_hold = True
        slot = (scope_key, key)
        state = _legacy_backend_lock_state(self.backend)
        async with state.guard:
            lock = state.locks.get(slot)
            if lock is None:
                lock = asyncio.Lock()
                state.locks[slot] = lock
        async with lock:
            yield

    def capability(self) -> dict[str, Any]:
        """Return the capabilities fragment declaring this store's replay window.

        Embed under ``capabilities.adcp.idempotency`` on the seller's
        ``get_adcp_capabilities`` response. Buyers read this to reason about
        retry-safe windows (AdCP #2315)::

            caps.adcp.idempotency = idempotency.capability()
            # → {"supported": True, "replay_ttl_seconds": 86400}

        ``supported`` became REQUIRED in AdCP 3.0 GA — agents emitting only
        ``replay_ttl_seconds`` fail strict schema validation on the new
        capabilities response.
        """
        return {"supported": True, "replay_ttl_seconds": self.ttl_seconds}

    def reserve(
        self,
        params: Any,
        context: Any,
        *,
        connection: AsyncConnection[Any] | None = None,
        operation: str = "handler",
    ) -> AbstractAsyncContextManager[PgReservation]:
        """Explicitly reserve a scoped request with PostgreSQL transaction ownership.

        Requires a direct ``PgBackend`` and an authenticated request containing
        an idempotency key. Use instead of ``@wrap`` when business and replay
        writes must commit atomically. Business SQL must use the yielded slot's
        connection; call ``slot.record(response)`` before context exit.
        """
        if not isinstance(self.backend, PgBackend):
            raise TypeError("Transactional reservations require a direct PgBackend")
        scope, key, payload = self._prepare(params, context, operation)
        if scope is None or key is None:
            raise ValueError("Transactional reservations require an idempotency_key")
        return self.backend.reserve(
            scope,
            key,
            self._hash_fn(payload),
            ttl_seconds=self.ttl_seconds,
            connection=connection,
            operation=operation,
        )

    @overload
    def wrap(
        self, handler: HandlerFn, *, cache_response: CacheResponsePredicate | None = None
    ) -> HandlerFn: ...

    @overload
    def wrap(
        self, handler: None = None, *, cache_response: CacheResponsePredicate | None = None
    ) -> Callable[[HandlerFn], HandlerFn]: ...

    def wrap(
        self,
        handler: HandlerFn | None = None,
        *,
        cache_response: CacheResponsePredicate | None = None,
    ) -> HandlerFn | Callable[[HandlerFn], HandlerFn]:
        """Decorator that adds idempotency semantics to an AdCP handler method.

        Supports three calling conventions the framework dispatches with:

        1. **Positional** ``handler(self, params, context)`` — the
           default for non-projected tools (``get_products``,
           ``create_media_buy``, etc.).
        2. **Keyword** ``handler(self, params=..., context=...)`` —
           same shape, just kwargs.
        3. **Arg-projected** ``handler(self, **arg_projector_kwargs, ctx=...)``
           where ``params`` is split into per-field kwargs by the
           framework dispatcher (e.g. ``update_media_buy`` is called
           as ``handler(self, media_buy_id=..., patch=..., ctx=...)``).
           In this mode the wrap searches the kwargs for a Pydantic
           model (``patch`` for update_media_buy) to extract the
           idempotency key and hash payload from. Adopters whose
           projection contains no Pydantic model (e.g. a method
           projecting only a list of ids) get fall-through behavior:
           no key found → handler runs without dedup.

        ``params`` is normalized to a dict before hashing; the return
        value is coerced to a dict for caching (via ``model_dump`` if
        Pydantic). The decorator always returns the handler's original
        object on a cache miss and a best-effort Pydantic
        re-validation on a hit (when the handler's declared return
        type exposes ``model_validate``). Callers that return raw
        dicts get dicts back.

        **Uncached results.** A :class:`~adcp.decisioning.TaskHandoff` or
        :class:`~adcp.decisioning.WorkflowHandoff` is a control marker for
        the dispatcher, not a response, so it is returned uncached: the
        dispatcher allocates the task and owns what happens next. Use
        ``@store.wrap(cache_response=predicate)`` to mark other results
        as not cacheable; ``predicate(result)`` returning ``False``
        returns the result uncached (a handoff is never cached, whatever
        the predicate says). An uncached result holds no replay entry, so
        a retry with the same ``idempotency_key`` runs the method again:
        deduplicate the work a handoff enqueues on that key.
        """
        if handler is None:

            def _decorate(fn: HandlerFn) -> HandlerFn:
                return self.wrap(fn, cache_response=cache_response)

            return _decorate

        @wraps(handler)
        async def _wrapped(*args: Any, **kwargs: Any) -> Any:
            if _FROZEN_FEED_DISPATCH.get() or (
                getattr(handler, "__name__", None) == "get_reporting_status"
                and getattr(getattr(handler, "__self__", None), "reporting_feed_store", None)
                is not None
            ):
                # A frozen page is replayable data, never cached authorization.
                return await handler(*args, **kwargs)
            if (
                _RECEIPT_BATCH_DISPATCH.get()
                or getattr(handler, "__name__", None) == "sync_reporting_receipts"
            ):
                # Receipt ingress owns durable whole-batch replay after exact
                # account/consumer authorization. This generic key omits the
                # resolved account and cached hits bypass that authorization.
                # It also adds replayed=True, changing the immutable response.
                return await handler(*args, **kwargs)
            handler_self, hash_source, context = _resolve_call_args(args, kwargs)
            server_wide_key = _SERVER_WIDE_KEY.get()
            if (
                server_wide_key is not None
                and _to_dict(hash_source).get("idempotency_key") == server_wide_key
            ):
                return await handler(*args, **kwargs)

            operation = getattr(handler, "__name__", "handler")
            scope_key, idempotency_key, params_dict = self._prepare(hash_source, context, operation)
            if scope_key is None or idempotency_key is None:
                # No key → spec says the server MUST reject with INVALID_REQUEST.
                # We let the handler run so validation layers above us (Pydantic,
                # FastAPI, etc.) can reject with a typed error; the middleware's
                # job is only to dedup when a key IS present.
                #
                # Forward the call exactly as received so all three calling
                # conventions (positional / keyword / arg-projected) reach
                # the inner handler unchanged. The wrap is signature-
                # transparent on the no-key path.
                return await handler(*args, **kwargs)

            # Only the first matching boundary owns the original ingress
            # identity. Consuming this hint prevents nested business calls
            # (including same-key calls to another backend) inheriting it.
            # Scope/key extraction always uses the actual incoming request,
            # including an idempotency key supplied by a pre-validation hook.
            creative_source = _CREATIVE_BATCH_HASH_SOURCE.get()
            if (
                operation == "sync_creatives"
                and creative_source is not None
                and creative_source.get("idempotency_key") == idempotency_key
            ):
                params_dict = creative_source
                _CREATIVE_BATCH_HASH_SOURCE.set(None)
            return await self._run_once(
                scope_key,
                idempotency_key,
                self._hash_fn(params_dict),
                lambda: handler(*args, **kwargs),
                operation=operation,
                cacheable=lambda response: not _is_handoff(response)
                and (cache_response is None or cache_response(response)),
            )

        # Register the wrapper for the boot-time validator at
        # adcp.decisioning.validate_idempotency. WeakSet membership —
        # not a public attribute — so adopters can't spoof "wrapped"
        # by stamping an attr on a plain function. The wrapper is
        # registered, not the original handler: re-decorating a forked
        # copy of `handler` would otherwise falsely flag both.
        #
        # ``is_wrapped`` checks registry membership at each __wrapped__ link.
        # Full inspect.unwrap()-then-check would reach the original handler,
        # which is not registered, and miss this closure under outer decorators.
        _WRAPPED_FUNCTIONS.add(_wrapped)
        return _wrapped

    async def _run_once(
        self,
        scope_key: str,
        idempotency_key: str,
        payload_hash: str,
        call: Callable[[], Awaitable[Any]],
        *,
        operation: str,
        cacheable: CacheResponsePredicate,
        remember_expired: bool = False,
        budget: InsertBudget | None = None,
        budget_scope: str = "",
    ) -> Any:
        """Replay the stored response for this scoped key, or run ``call`` once.

        ``remember_expired`` keeps the entry past its replay window and refuses
        the key then. The window's end is stored with the response, because the
        backend's own expiry is when it forgets the key.
        """

        def _replay_cached(cached: CachedResponse) -> Any:
            stored = cached.response
            if remember_expired:
                if self._clock() > stored["replay_until"] + _EXPIRY_SKEW_SECONDS:
                    raise _expired_error(operation)
                stored = stored["response"]
            if cached.payload_hash == payload_hash:
                logger.debug(
                    "idempotency replay: scope=%s key_prefix=%s",
                    _scope_log_id(scope_key),
                    idempotency_key[:8],
                )
                replay = _clone_response(stored)
                replay["replayed"] = True
                return replay
            raise IdempotencyConflictError(
                operation=operation,
                errors=[
                    {
                        "code": "IDEMPOTENCY_CONFLICT",
                        "message": (
                            "idempotency_key reused with a different payload "
                            "(canonical hash mismatch)"
                        ),
                        # Detected on lookup: this request wrote nothing.
                        "mutation_outcome": "not_applied",
                    }
                ],
            )

        # A pure replay does not need an execution lock. Read once before
        # acquiring the backend hold, then re-check inside the hold on a
        # miss to preserve first-writer-wins under concurrent requests.
        cached = await self.backend.get(scope_key, idempotency_key)
        if cached is not None:
            return _replay_cached(cached)

        # Only a new key spends the budget, so an agent at its limit can still
        # retry. Checked before the lock: a refusal must not hold a connection.
        if budget is not None:
            retry_after = budget.take(budget_scope, self._clock())
            if retry_after is not None:
                raise _insert_limit_error(operation, retry_after)

        async def _execute_locked() -> Any:
            stored = False
            try:
                response, stored = await _execute_and_store()
                return response
            finally:
                if budget is not None and not stored:
                    budget.refund(budget_scope)

        async def _execute_and_store() -> tuple[Any, bool]:
            """Return the response and whether it was stored under a new key."""
            # The backend lock spans lookup, handler execution, and commit.
            # This is the critical invariant: a concurrent request for the
            # same scoped key waits, then observes the winner's cached result.
            async with self._hold(scope_key, idempotency_key):
                cached = await self.backend.get(scope_key, idempotency_key)
                if cached is not None:
                    return _replay_cached(cached), False

                response = await call()
                if not cacheable(response):
                    logger.debug(
                        "idempotency: %s result not cached: scope=%s key_prefix=%s",
                        operation,
                        _scope_log_id(scope_key),
                        idempotency_key[:8],
                    )
                    return response, False
                # Deep-copy when caching so post-return mutation of the caller's
                # copy can't poison future replays. `_clone_response` also deep-
                # copies on the hit path, giving independent objects per replay.
                response_dict = copy.deepcopy(_to_dict(response))
                expires_at = self._clock() + self.ttl_seconds
                if remember_expired:
                    response_dict = {"replay_until": expires_at, "response": response_dict}
                    expires_at += _EXPIRY_SKEW_SECONDS + self._expired_key_retention_seconds
                entry = CachedResponse(
                    payload_hash=payload_hash,
                    response=response_dict,
                    expires_at_epoch=expires_at,
                )
                # Commit while the execution lock is still held. This does not
                # make unrelated business writes transactional with the cache,
                # but it prevents a concurrent duplicate handler execution.
                try:
                    await self.backend.put(scope_key, idempotency_key, entry)
                except Exception as exc:
                    logger.warning(
                        "Idempotency cache put failed for scope=%s key_prefix=%s — "
                        "handler completed but a subsequent retry with this key will "
                        "re-execute rather than replay. This indicates an operational "
                        "issue with the idempotency backend.",
                        _scope_log_id(scope_key),
                        idempotency_key[:8],
                        exc_info=True,
                    )
                    if self.raise_on_persist_error:
                        # Local import avoids making the server middleware
                        # module depend on the decisioning package at import
                        # time. The exception is translated consistently by
                        # both MCP and A2A server boundaries.
                        from adcp.decisioning.types import AdcpError

                        raise AdcpError(
                            "SERVICE_UNAVAILABLE",
                            message=(
                                "Idempotency persistence failed after handler completion; "
                                "the outcome may be unknown. Retry with the same key only "
                                "when downstream effects are independently deduplicated."
                            ),
                            recovery="transient",
                        ) from exc
                    return response, False
                return response, True

        execution_task = asyncio.create_task(_execute_locked())
        _SUPERVISED_OPERATIONS.add(execution_task)
        execution_task.add_done_callback(_finish_supervised_operation)
        try:
            return await asyncio.shield(execution_task)
        except asyncio.CancelledError:

            def _log_late_failure(task: asyncio.Task[Any]) -> None:
                if task.cancelled():
                    return
                exc = task.exception()
                if exc is not None:
                    logger.error(
                        "Idempotency operation failed after its request was cancelled",
                        exc_info=(type(exc), exc, exc.__traceback__),
                    )

            execution_task.add_done_callback(_log_late_failure)
            raise

    async def run_tool(
        self,
        tool_name: str,
        request: dict[str, Any],
        call: Callable[[], Awaitable[Any]],
        *,
        idempotency_key: str,
        principal: str,
        tenant_id: str | None = None,
        account_id: str | None = None,
    ) -> Any:
        """Run one AdCP tool call at most once: the server-wide form of :meth:`wrap`.

        The SDK's tool dispatcher calls this for every tool that takes an
        ``idempotency_key`` when the handler has an ``idempotency_store``.
        Keys are scoped to the tenant, authenticated principal and account;
        reusing a key on another tool is a conflict; and only a successful
        response is stored. A key past its replay window is refused, and so is a
        new key from an agent over its insert limit. ``request`` is the request
        as the buyer sent it.
        """
        is_read = tool_name in OPTIONAL_KEY_REPLAY_TASKS
        # JSON keeps the parts apart whatever characters the ids contain.
        scope: list[str | None] = ["tool", tenant_id, principal, account_id]
        budget_scope = json.dumps(scope, separators=(",", ":"))
        if tool_name == "si_send_message":
            session_id = request.get("session_id")
            scope.append(session_id if isinstance(session_id, str) else None)

        async def _call() -> Any:
            # Runs in its own task, so the variable ends with the operation.
            _SERVER_WIDE_KEY.set(idempotency_key)
            return await call()

        return await self._run_once(
            json.dumps(scope, separators=(",", ":")),
            idempotency_key,
            self._hash_fn({**request, "$tool": tool_name}),
            _call,
            operation=tool_name,
            cacheable=_is_successful_response,
            remember_expired=True,
            budget=self._read_budget if is_read else self._write_budget,
            budget_scope=budget_scope,
        )

    def _prepare(
        self, params: Any, context: Any, operation: str
    ) -> tuple[str | None, str | None, dict[str, Any]]:
        """Normalize inputs and extract the (scope_key, key, params_dict) tuple.

        ``scope_key`` composes ``tenant_id`` (when present) with
        ``caller_identity`` so cache entries are isolated across tenants even
        if the seller's principal IDs are only unique within each tenant.

        Returns ``(None, None, params_dict)`` when idempotency doesn't apply
        because no key was supplied. If a key is supplied without caller
        identity, raises :class:`IdempotencyScopeError` so the request fails
        closed before side effects execute.
        """
        params_dict = _to_dict(params)
        idempotency_key = params_dict.get("idempotency_key")
        if not isinstance(idempotency_key, str) or not idempotency_key:
            return None, None, params_dict
        scope_key = _extract_scope_key(context)
        if scope_key is None:
            # No caller identity: we can't safely scope the key. Spec requires
            # per-principal scope; anything else is a cross-principal replay
            # attack surface. Fail closed instead of executing an unscoped
            # idempotent operation.
            self._warn_missing_principal_once()
            raise IdempotencyScopeError(operation=operation)
        return scope_key, idempotency_key, params_dict

    _missing_principal_warned: bool = False

    def _warn_missing_principal_once(self) -> None:
        """Emit a one-time warning when the middleware sees a key but no principal.

        Silent fall-through is the worst DX: the seller drops in
        ``@idempotency.wrap``, ships, and doesn't discover until incident
        review that no dedup ever happened. Fire once per store instance so
        operators see the signal without filling logs on every request.
        """
        if self._missing_principal_warned:
            return
        self._missing_principal_warned = True
        warnings.warn(
            "IdempotencyStore received a request with idempotency_key but no "
            "caller_identity on ToolContext — request is rejected. This usually "
            "means your transport isn't populating the authenticated principal. "
            "A2A: wire an a2a-sdk auth middleware that sets ServerCallContext.user; "
            "MCP: populate ToolContext.caller_identity from your FastMCP auth "
            "middleware (see adcp.server.idempotency README). "
            "This warning fires once per IdempotencyStore instance.",
            UserWarning,
            stacklevel=3,
        )


def _resolve_call_args(args: tuple[Any, ...], kwargs: dict[str, Any]) -> tuple[Any, Any, Any]:
    """Resolve ``(handler_self, hash_source, context)`` across the three
    calling conventions the framework dispatches with.

    Returns ``hash_source`` — what the wrap should hand to
    :meth:`IdempotencyStore._prepare` for ``idempotency_key`` extraction
    and payload hashing. The original ``args`` / ``kwargs`` are
    untouched and forwarded verbatim to the inner handler.

    Calling conventions::

        # 1. Positional (default for non-projected tools)
        _wrapped(self, params, ctx)
        # → handler_self=self, hash_source=params, context=ctx

        # 2. Keyword (same shape, kwargs form)
        _wrapped(self, params=params, context=ctx)
        # → handler_self=self, hash_source=params, context=ctx

        # 3. Arg-projected (update_media_buy: params split into kwargs)
        _wrapped(self, media_buy_id=..., patch=<UpdateMediaBuyRequest>, ctx=...)
        # → handler_self=self,
        #   hash_source=<UpdateMediaBuyRequest>  (first kwarg with model_dump),
        #   context=<ctx>

    For arg-projected calls without a Pydantic-shaped kwarg
    (e.g. ``arg_projector={"audiences": [...]}``), ``hash_source``
    falls back to the kwargs dict itself — :meth:`_prepare` will look
    for ``idempotency_key`` at the top level and skip dedup if absent.
    Same fall-through as a missing key, no regression.
    """
    handler_self = args[0] if args else None
    rest_args = args[1:]

    # Convention 1: positional ``params, ctx`` after self.
    if rest_args:
        params = rest_args[0]
        context = rest_args[1] if len(rest_args) > 1 else kwargs.get("context")
        return handler_self, params, context

    # Convention 2: keyword ``params=, context=``. Use ``in`` rather
    # than ``or`` so an explicitly-passed falsy ``context=`` (None,
    # an object whose ``__bool__`` returns False) doesn't silently
    # fall through to ``ctx``.
    if "params" in kwargs:
        if "context" in kwargs:
            context = kwargs["context"]
        else:
            context = kwargs.get("ctx")
        return handler_self, kwargs["params"], context

    # Convention 3: arg-projected. ``ctx`` (not ``context``) is what
    # dispatch.py:1081 passes; tolerate both for hand-rolled adopters.
    context = kwargs["ctx"] if "ctx" in kwargs else kwargs.get("context")
    # Prefer kwargs literally named ``params`` / ``request`` / ``patch``
    # before falling back to "first kwarg with ``model_dump``". The
    # named lookup is dict-order-independent and matches the framework's
    # explicit projection contract: ``update_media_buy`` projects via
    # ``patch=``; future tools may use ``params=`` or ``request=``.
    # Without this preference, a tool with two Pydantic kwargs would
    # hash the wrong one when iteration order ever shifts (Python 3.7+
    # guarantees dict insertion order, but the call-site insertion
    # order is the framework's choice, not the handler signature).
    for preferred_name in ("params", "request", "patch"):
        candidate = kwargs.get(preferred_name)
        if candidate is not None and isinstance(candidate, BaseModel):
            return handler_self, candidate, context
    # Fall back to first kwarg whose value is a Pydantic ``BaseModel``.
    # ``isinstance`` is stricter than ``hasattr(model_dump)`` — a
    # non-Pydantic duck type with a ``model_dump`` method would no
    # longer accidentally match.
    for key, value in kwargs.items():
        if key in ("ctx", "context"):
            continue
        if isinstance(value, BaseModel):
            return handler_self, value, context

    fallback = {k: v for k, v in kwargs.items() if k not in ("ctx", "context")}
    return handler_self, fallback, context


def _scope_log_id(scope_key: str) -> str:
    """Return a non-reversible short identifier for ``scope_key`` log lines.

    ``scope_key`` carries the buyer's authenticated principal id (and
    possibly tenant id) — that's PII / commercially-sensitive identity
    data that should not land in centralized log sinks verbatim. We hash
    + truncate so operators can correlate log entries without the raw
    identity ever leaving the process.
    """
    digest = hashlib.sha256(scope_key.encode("utf-8")).hexdigest()
    return f"sha256:{digest[:12]}"


def _to_dict(value: Any) -> dict[str, Any]:
    """Coerce a request/response to a plain dict for hashing and caching."""
    if isinstance(value, dict):
        return value
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", exclude_none=True)
    if hasattr(value, "model_dump") and callable(value.model_dump):
        return value.model_dump(mode="json", exclude_none=True)  # type: ignore[no-any-return]
    if hasattr(value, "__dict__"):
        return dict(value.__dict__)
    raise TypeError(f"Cannot coerce {type(value).__name__} to dict for idempotency caching")


# \x1e (ASCII 0x1e "record separator") is used between tenant and principal —
# distinct from anything a tenant/principal id would contain, and the resulting
# scope key stays opaque to callers. Downstream backends compare it as a plain
# string; the separator is only meaningful internally.
_SCOPE_SEP = "\x1e"


def _extract_scope_key(context: Any) -> str | None:
    """Pull the idempotency scope key from a ToolContext or equivalent shape.

    The scope key composes ``tenant_id`` (when present) with
    ``caller_identity`` so cache entries can't collide across tenants whose
    principal IDs are only locally unique. Returns ``None`` when no caller
    identity is available — idempotency then falls through to the handler
    (no dedup, but no cross-principal leakage either).

    Accepts:

    * :class:`adcp.server.base.ToolContext` with ``caller_identity`` and
      optional ``tenant_id``
    * Any object exposing ``caller_identity`` / ``principal_id`` /
      ``principal.id`` (and optional ``tenant_id``)
    * A dict with any of the above keys
    """
    if context is None:
        return None

    principal_id: str | None = None
    tenant_id: str | None = None

    for attr in ("caller_identity", "principal_id"):
        val = getattr(context, attr, None)
        if isinstance(val, str) and val:
            principal_id = val
            break
    if principal_id is None:
        principal = getattr(context, "principal", None)
        if principal is not None:
            val = getattr(principal, "id", None)
            if isinstance(val, str) and val:
                principal_id = val
    val = getattr(context, "tenant_id", None)
    if isinstance(val, str) and val:
        tenant_id = val

    if principal_id is None and isinstance(context, dict):
        for key in ("caller_identity", "principal_id"):
            val = context.get(key)
            if isinstance(val, str) and val:
                principal_id = val
                break
        if principal_id is None:
            principal = context.get("principal")
            if isinstance(principal, dict):
                val = principal.get("id")
                if isinstance(val, str) and val:
                    principal_id = val
        if tenant_id is None:
            val = context.get("tenant_id")
            if isinstance(val, str) and val:
                tenant_id = val

    if principal_id is None:
        return None
    if tenant_id is None:
        # Single-tenant deployments: principal_id alone is the scope.
        # Validate the principal doesn't contain the separator either —
        # if a downstream caller upgrades to multi-tenant, the same
        # scope key string would now collide with a multi-tenant
        # composition.
        if _SCOPE_SEP in principal_id:
            raise ValueError(
                "caller_identity / principal_id contains the reserved "
                "scope separator U+001E; refusing to compose a scope "
                "key that could collide with a tenant-prefixed scope. "
                "Sanitize principal ids before they reach ToolContext."
            )
        return principal_id
    # Multi-tenant: validate neither half carries the separator,
    # otherwise tenant=A + sep + B with principal=X collides with
    # tenant=A and principal=B + sep + X. Fail-closed — the SDK
    # never auto-strips, since either input being injected is a
    # configuration bug an operator needs to fix.
    if _SCOPE_SEP in tenant_id or _SCOPE_SEP in principal_id:
        raise ValueError(
            "tenant_id or caller_identity contains the reserved scope "
            "separator U+001E; refusing to compose a scope key that "
            "could collide with a different (tenant, principal) pair. "
            "Sanitize these values upstream of ToolContext."
        )
    return f"{tenant_id}{_SCOPE_SEP}{principal_id}"


def _clone_response(response: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of the cached response.

    The whole point of a cached replay is "identical response, every time."
    A shallow copy would let a caller mutate nested lists/dicts on first
    replay and poison every subsequent one. Deep copy the whole tree so each
    caller gets an independent object.
    """
    return copy.deepcopy(response)
