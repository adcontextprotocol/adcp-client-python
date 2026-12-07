"""Core types for the DecisioningPlatform layer.

Defines:

* :class:`TaskHandoff` — marker the framework recognizes as "promote this
  call to a long-running task." Plain class with ``__slots__`` so adopters
  can't accidentally subclass it into framework dispatch.
* :class:`Account` — generic over per-platform metadata (``TMeta``) so
  adopter-defined fields (``adapter``, ``credentials``, ``network_id``,
  etc.) typecheck inside method bodies without ``cast``.
* :data:`MaybeAsync`, :data:`SalesResult` — named return-type aliases.
  Coding agents (Cursor, Claude Code, etc.) handle one named alias far
  better than a nested ``Awaitable[T | TaskHandoff[T]] | T | TaskHandoff[T]``.
* :class:`AdcpError` — re-exported from :mod:`adcp.exceptions` for
  one-stop import.

The :class:`RequestContext` lives in ``context.py`` to keep this module
free of ``adcp.server`` dependencies — pure types adopters can import
without dragging in the transport stack.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Generic, Literal

# PEP 696 TypeVar defaults + PEP 695 / PEP 718 generic TypeAlias both
# need ``typing_extensions`` backports for Python 3.10-3.12 (the package
# floor). ``TypeVar`` with ``default=`` lands in stdlib at 3.13;
# ``TypeAliasType`` (used to declare generic aliases like
# ``MaybeAsync[T]``) lands at 3.12. Importing both from
# ``typing_extensions`` keeps the same source compatible across the
# supported range.
from typing_extensions import TypeAliasType, TypeVar

from adcp.error_sanitization import sanitize_error_details

# Wire-aligned optional Account fields use the codegen'd wire models so
# adopters set the same shapes that land on the wire. Imported under
# TYPE_CHECKING because the generated types pull in the heavy
# adcp.types dependency tree; the framework runs without forcing that
# import at decisioning module load time. Imports go through the public
# adcp.types surface (not adcp.types.domains) per the type-import
# layering rule documented in CLAUDE.md.
if TYPE_CHECKING:
    from adcp.types import (
        AccountAuthorization,
        AccountReference,
        AccountScope,
        BusinessEntity,
        Error,
        GovernanceAgent,
        PaymentTerms,
        ReportingBucket,
    )

    # The flat surface spells one class three ways -- `AccountCreditLimit`,
    # `CoreCreditLimit` and `SyncAccountsCreditLimit` all bind
    # `adcp.types._schemas.core.account.CreditLimit` -- and binds the bare word to nothing,
    # so the account spelling is the one this module means.
    from adcp.types import (
        AccountCreditLimit as CreditLimit,
    )
    from adcp.types import (
        Setup as AccountSetup,
    )


#: AdCP 3.3 ``error.mutation_outcome`` values (``core/error.json``).
MutationOutcome = Literal["not_applied", "unknown", "applied"]


class AdcpError(Exception):
    """Wire-shaped structured error raised by platform methods.

    Distinct from :class:`adcp.exceptions.ADCPError` (the client-side
    connection-failure exception). This is the *server-side* structured
    error the framework's dispatcher catches and projects to the wire
    ``adcp_error`` envelope:

    .. code-block:: json

        {
          "code": "BUDGET_TOO_LOW",
          "message": "total_budget below floor (0.50 CPM × 1000 imp)",
          "recovery": "correctable",
          "field": "total_budget",
          "suggestion": "Increase budget to at least $0.50",
          "retry_after": null,
          "details": {"errors": [...]}
        }

    Adopters raise this from inside Protocol method bodies for any
    buyer-fixable rejection. The framework catches at the dispatch
    seam, serializes to the structured-error envelope, and returns
    the wire response. Adopters do NOT serialize themselves.

    :param code: AdCP error code (e.g. ``BUDGET_TOO_LOW``,
        ``POLICY_VIOLATION``, ``INVALID_REQUEST``,
        ``ACCOUNT_NOT_FOUND``). The full enum is at
        ``schemas/cache/3.0.0/enums/error-code.json``; vendor codes
        outside the enum are accepted (``str``) but buyers won't have
        first-class handling for them.
    :param message: Human-readable error message. Always set.
    :param recovery: Buyer's retry strategy:

        * ``'retry_with_changes'`` — fix the indicated field and retry
        * ``'correctable'`` — same as retry_with_changes (legacy alias)
        * ``'transient'`` — retry as-is after a backoff
        * ``'terminal'`` — do not retry; the request is rejected

    :param field: The request field path that caused the error
        (e.g. ``'total_budget'``, ``'package[2].targeting'``). Buyers
        use this to highlight inputs in their UI.
    :param suggestion: Optional human-readable hint for fixing the
        error.
    :param retry_after: Seconds to wait before retrying. Only
        meaningful with ``recovery='transient'``.
    :param details: Free-form extras for codes that need them.
    :param mutation_outcome: Whether the failed state-changing request
        changed seller state (AdCP 3.3 ``error.mutation_outcome``):
        ``'not_applied'`` only with pre-commit evidence that no write was
        attempted (a typed rejection from validation that runs before the
        first write), ``'unknown'`` when some of the change may have
        committed and the idempotency claim is fenced, ``'applied'`` when
        the change committed and the error reports a later failure. Leave
        it ``None`` on reads and whenever the seller makes no claim. The
        framework sets ``'not_applied'`` on the rejections it raises
        before a mutating handler runs.
    :param errors: Every problem found, for a request rejected with
        several at once (a whole-request preflight). Each entry is an
        :class:`AdcpError`, a generated ``Error`` model or a wire mapping
        with string ``code`` and ``message``; an entry without
        ``recovery`` takes this error's. The framework writes the list to
        the payload ``errors[]`` and this error to the envelope
        ``adcp_error``. :meth:`from_errors` builds the error from the
        list, so ``adcp_error`` is the first entry. Without ``errors``,
        ``errors[]`` carries this error alone, unless ``details['errors']``
        holds entries of that shape (the slot this class documented for
        multi-error preflight before ``errors`` existed), which are
        lifted into ``errors[]``.

    Example — reject a whole request with every problem::

        raise AdcpError.from_errors([
            AdcpError("BUDGET_TOO_LOW", message="budget below minimum",
                      recovery="correctable", field="packages[0].budget"),
            AdcpError("INVALID_REQUEST", message="end_time before start_time",
                      recovery="correctable", field="end_time"),
        ])
    """

    def __init__(
        self,
        code: str,
        *,
        message: str = "",
        recovery: Literal[
            "retry_with_changes", "correctable", "transient", "terminal"
        ] = "terminal",
        field: str | None = None,
        suggestion: str | None = None,
        retry_after: int | None = None,
        details: dict[str, Any] | None = None,
        errors: Sequence[AdcpError | Error | Mapping[str, Any]] | None = None,
        mutation_outcome: MutationOutcome | None = None,
    ) -> None:
        super().__init__(message or code)
        self.code = code
        self.recovery = recovery
        self.field = field
        self.suggestion = suggestion
        self.retry_after = retry_after
        self.details = details or {}
        self.mutation_outcome = mutation_outcome
        if errors is not None:
            self.errors: list[dict[str, Any]] = [
                _error_entry_to_wire(entry, recovery) for entry in errors
            ]
        else:
            self.errors = _lift_detail_errors(self.details, recovery)

    @classmethod
    def from_errors(cls, errors: Sequence[AdcpError | Error | Mapping[str, Any]], /) -> AdcpError:
        """Build one raisable error that rejects a request for every entry.

        The first entry fills the envelope ``adcp_error``; all of them,
        in order, fill the payload ``errors[]``. Entries are as for the
        ``errors`` parameter; one without ``recovery`` takes the first
        entry's (``terminal`` when the first has none).

        :raises ValueError: if ``errors`` is empty.
        """
        if not errors:
            raise ValueError("AdcpError.from_errors needs at least one error")
        first = _error_entry_to_wire(errors[0], "terminal")
        details = first.get("details")
        return AdcpError(
            first["code"],
            message=first["message"],
            recovery=first["recovery"],
            field=first.get("field"),
            suggestion=first.get("suggestion"),
            retry_after=first.get("retry_after"),
            details=dict(details) if isinstance(details, Mapping) else None,
            errors=errors,
            mutation_outcome=first.get("mutation_outcome"),
        )

    def __str__(self) -> str:
        return f"AdcpError[{self.code} / {self.recovery}]: {self.args[0]}"

    def to_wire(self) -> dict[str, Any]:
        """Project to the AdCP wire ``adcp_error`` envelope.

        Called by the framework dispatcher when serializing the
        rejection. Adopters don't typically call this directly; it's
        public for testing and for adopter middleware that wants to
        inspect the projection shape.
        """
        out: dict[str, Any] = {
            "code": self.code,
            "message": self.args[0] if self.args else "",
            "recovery": self.recovery,
        }
        if self.field is not None:
            out["field"] = self.field
        if self.suggestion is not None:
            out["suggestion"] = self.suggestion
        if self.retry_after is not None:
            out["retry_after"] = self.retry_after
        if self.mutation_outcome is not None:
            out["mutation_outcome"] = self.mutation_outcome
        if self.details:
            details = sanitize_error_details(self.code, self.details)
            if details:
                out["details"] = details
        return out

    def errors_to_wire(self) -> list[dict[str, Any]]:
        """Project to the payload ``errors[]``: every entry, else this error."""
        if self.errors:
            return [dict(entry) for entry in self.errors]
        return [self.to_wire()]


def _error_entry_to_wire(entry: Any, recovery: str) -> dict[str, Any]:
    """Normalize one ``errors`` entry to its wire dict."""
    if isinstance(entry, AdcpError):
        return entry.to_wire()
    if hasattr(entry, "model_dump"):
        entry = entry.model_dump(mode="json", exclude_none=True)
    if not isinstance(entry, Mapping):
        raise TypeError(
            "AdcpError errors entries must be AdcpError, Error or a mapping, "
            f"got {type(entry).__name__}"
        )
    code, message = entry.get("code"), entry.get("message")
    if not isinstance(code, str) or not code or not isinstance(message, str):
        raise ValueError("AdcpError errors entries need a non-empty string code and a message")
    out = {key: value for key, value in entry.items() if value is not None}
    out.setdefault("recovery", recovery)
    if out.get("details"):
        details = sanitize_error_details(code, out["details"])
        if details:
            out["details"] = details
        else:
            del out["details"]
    return out


def _lift_detail_errors(details: Mapping[str, Any], recovery: str) -> list[dict[str, Any]]:
    """Read the documented ``details['errors']`` multi-error slot, if well formed."""
    entries = details.get("errors")
    if not isinstance(entries, Sequence) or isinstance(entries, (str, bytes)) or not entries:
        return []
    if not all(
        isinstance(entry, Mapping)
        and isinstance(entry.get("code"), str)
        and entry["code"]
        and isinstance(entry.get("message"), str)
        for entry in entries
    ):
        return []
    return [_error_entry_to_wire(entry, recovery) for entry in entries]


#: Per-platform metadata generic. Defaults to ``dict[str, Any]`` for
#: adopters who don't define a typed metadata shape; multi-tenant adopters
#: typically define a TypedDict and parameterize ``Account[TenantMeta]``,
#: ``RequestContext[TenantMeta]`` so ``ctx.account.metadata`` typechecks
#: without ``cast``.
TMeta = TypeVar("TMeta", default=dict[str, Any])

#: Generic return-type variable for hybrid handoff results.
T = TypeVar("T")


class TaskHandoff(Generic[T]):
    """Marker the framework recognizes as 'promote this call to a task.'

    Adopters obtain instances via :meth:`RequestContext.handoff_to_task`;
    the framework dispatches based on type-identity (``type(obj) is
    TaskHandoff``) so a buyer-supplied request body can never become a
    handoff (it would never have the right ``type``), and adopter
    subclasses don't accidentally trigger the handoff path.

    The Python implementation deliberately omits the JS-side
    ``Symbol.for(...)``-keyed brand. JS needs the brand to defend against
    untrusted code in the same realm forging markers; Python adopter code
    is trusted, and a buyer-supplied wire body cannot reach this type
    because :class:`TaskHandoff` is a return type — never deserialized
    from JSON. The adversary doesn't exist; the ceremony to defend
    against them shouldn't either.

    Example::

        def create_media_buy(self, req, ctx):
            if self._is_pre_approved(req, ctx.account):
                # Sync fast path — return Success directly
                return CreateMediaBuySuccess(media_buy_id="mb_1", ...)
            # Framework-async slow path — hand off to background work
            return ctx.handoff_to_task(self._review_async)

    **What TaskHandoff is for** — short, framework-mediated async work
    where the adopter awaits an external system (DSP API call,
    classifier inference, third-party brand-safety scan, generative
    creative render) inside a coroutine. The handoff fn runs in the
    same process, the framework awaits it, and persists the terminal
    artifact. An external durable publisher may emit a webhook on
    completion; otherwise the buyer polls. Typical wall-clock: seconds
    to minutes.

    **What TaskHandoff is NOT for** — external workflows that complete
    on their own schedule (human queue review, nightly batch jobs,
    Airflow DAGs, ML pipelines that run hours later). The handoff fn
    would either block the framework's background runner indefinitely
    (until the external system acts), or poll an external queue (which
    doesn't fit the "fn returns terminal artifact" contract). Use
    :class:`WorkflowHandoff` instead — obtained via
    :meth:`RequestContext.handoff_to_workflow`. The framework allocates
    a ``task_id``, persists ``submitted`` state, and returns the wire
    envelope; the adopter's external system later calls
    ``registry.complete(task_id, result)`` or
    ``registry.fail(task_id, error)`` directly.

    Buyer experience is identical across the three paths — sync return,
    TaskHandoff, WorkflowHandoff — asynchronous work surfaces as polled
    completion or through an adopter-owned durable webhook publisher. The split is about
    where the work runs (in-process / framework-managed / adopter-owned).
    """

    __slots__ = ("_fn", "_expected_confirmation_at")

    def __init__(
        self,
        fn: Callable[[Any], Awaitable[T] | T],
        *,
        expected_confirmation_at: str | None = None,
    ) -> None:
        # ``fn`` is ``Callable[[TaskHandoffContext], Awaitable[T] | T]``
        # but TaskHandoffContext lives in dispatch.py to avoid a cycle.
        # The framework calls ``handoff._fn(task_ctx)`` at dispatch time;
        # adopters pass either a coroutine function or a sync callable
        # and the dispatcher detects via ``inspect.iscoroutine``.
        self._fn = fn
        # RFC 3339 estimate projected onto the Submitted envelope (AdCP 3.3).
        self._expected_confirmation_at = expected_confirmation_at

    def __repr__(self) -> str:
        return "TaskHandoff(<sealed>)"


def is_task_handoff(obj: Any) -> bool:
    """Type-identity dispatch helper.

    Uses ``type(obj) is TaskHandoff`` — NOT ``isinstance`` — so any
    adopter subclass of :class:`TaskHandoff` is rejected at dispatch.
    Subclassing is not supported; an adopter who tries gets the
    sync-return path and silently delivers their result as a normal
    response. Documented as a deliberate non-feature.
    """
    return type(obj) is TaskHandoff


class WorkflowHandoff:
    """Marker the framework recognizes as 'register this call as a task
    completed externally.'

    Adopters obtain instances via :meth:`RequestContext.handoff_to_workflow`;
    the framework dispatches based on type-identity (``type(obj) is
    WorkflowHandoff``) — same posture as :class:`TaskHandoff`.

    **Distinct from :class:`TaskHandoff`.** TaskHandoff is for
    framework-managed in-process async work — the adopter's coroutine
    runs in the background and returns a terminal artifact within
    seconds-to-minutes. WorkflowHandoff is for adopter-owned external
    workflows that complete on their own schedule (human queue review,
    nightly batch jobs, Airflow DAGs, ML pipelines, scheduled cron).
    The framework allocates a ``task_id``, calls the adopter's enqueue
    fn ONCE synchronously to register the work into the adopter's
    external system, persists ``submitted`` state, and returns the
    wire envelope. NO background coroutine runs.

    The adopter's external workflow later calls
    ``registry.complete(task_id, result)`` or
    ``registry.fail(task_id, error)`` directly — the registry handle
    is plumbed through the platform's own DI / app-level config.

    Example::

        class TraffickerSeller(DecisioningPlatform):
            def __init__(self, review_queue, task_registry):
                self.review_queue = review_queue
                # Stash the registry so the trafficker UI can call
                # registry.complete(task_id, result) when the human acts.
                self.task_registry = task_registry

            def create_media_buy(self, req, ctx):
                if self._needs_human_approval(req):
                    # Framework allocates task_id, calls _enqueue with
                    # task_ctx, persists 'submitted', returns Submitted.
                    # No background work runs in the framework.
                    return ctx.handoff_to_workflow(
                        lambda task_ctx: self._enqueue(task_ctx, req)
                    )
                return CreateMediaBuySuccess(media_buy_id="mb_1", ...)

            def _enqueue(self, task_ctx, req):
                # Persist for the trafficker UI. ``task_ctx.id`` is the
                # framework-allocated task_id; the buyer polls/webhooks
                # on this id.
                self.review_queue.add(
                    task_id=task_ctx.id,
                    request_snapshot=req.model_dump(),
                )
                # Return — no work done here. Trafficker UI completes
                # via self.task_registry.complete() when they decide.

    **Wire-shape parity.** The buyer cannot tell whether the seller
    used sync, TaskHandoff, or WorkflowHandoff. All three project to
    the same Submitted envelope (``{task_id, status: 'submitted'}``);
    completion (whenever it happens, by whatever path) flows via
    ``tasks/get`` or push-notification webhook with the same payload
    shape.

    **Rollback.** If the enqueue fn raises, the framework discards
    the just-allocated task_id from the registry and propagates the
    exception (wrapped to ``AdcpError`` per the dispatch contract).
    The buyer never sees an orphan task_id they can't reach. Adopter
    enqueue fns that need transactional persistence wrap their own DB
    write in their own transaction; the framework's rollback is
    registry-side only.
    """

    __slots__ = ("_fn", "_expected_confirmation_at")

    def __init__(
        self,
        fn: Callable[[Any], Awaitable[None] | None],
        *,
        expected_confirmation_at: str | None = None,
    ) -> None:
        # ``fn`` is ``Callable[[TaskHandoffContext], Awaitable[None] |
        # None]`` — the framework calls it once synchronously (or
        # awaits it if a coroutine) at handoff time. Return value
        # unused; the adopter's external workflow completes via
        # ``registry.complete()`` later, NOT via fn return.
        # TaskHandoffContext lives in task_registry.py to avoid a cycle.
        self._fn = fn
        # RFC 3339 estimate projected onto the Submitted envelope (AdCP 3.3).
        self._expected_confirmation_at = expected_confirmation_at

    def __repr__(self) -> str:
        return "WorkflowHandoff(<sealed>)"


def is_workflow_handoff(obj: Any) -> bool:
    """Type-identity dispatch helper for :class:`WorkflowHandoff`.

    Same posture as :func:`is_task_handoff`: ``type(obj) is
    WorkflowHandoff``, not ``isinstance``. Adopter subclasses are not
    supported.
    """
    return type(obj) is WorkflowHandoff


# ---------------------------------------------------------------------------
# Result type aliases
# ---------------------------------------------------------------------------

#: Sync result OR async result. Use directly on tools whose response
#: schema does NOT include the ``Submitted`` arm (i.e. read-only +
#: synchronous mutations).
MaybeAsync = TypeAliasType("MaybeAsync", "Awaitable[T] | T", type_params=(T,))

#: Hybrid sync-or-handoff result. Read as: "return ``T`` directly for
#: the sync fast path, ``TaskHandoff[T]`` for framework-managed work, or
#: ``WorkflowHandoff`` for an adopter-owned external workflow, in either
#: a sync or async method body." Coding agents misread the
#: equivalent inline four-way union; the named alias is materially
#: more legible and matches the TS-side ``SalesResult<T>``.
SalesResult = TypeAliasType(
    "SalesResult",
    (
        "Awaitable[T] | T | TaskHandoff[T] | Awaitable[TaskHandoff[T]] "
        "| WorkflowHandoff | Awaitable[WorkflowHandoff]"
    ),
    type_params=(T,),
)

#: Hybrid sync-or-handoff result for the async discovery verbs
#: (``get_products`` / ``get_signals``). Identical arm set to
#: :data:`SalesResult` — return ``T`` directly for the synchronous
#: catalog read, ``ctx.handoff_to_task(fn)`` for work the seller
#: backgrounds, or ``ctx.handoff_to_workflow(fn)`` for externally
#: completed work. Named distinctly from ``SalesResult`` so the discovery
#: Protocols read self-documenting at the call site even though the
#: underlying union is the same — coding agents and reviewers shouldn't
#: have to infer that a "sales" alias also governs signal discovery. The
#: framework projects the ``TaskHandoff`` to the wire ``submitted``
#: envelope; the buyer polls ``tasks/get`` for the terminal artifact.
DiscoveryResult = TypeAliasType(
    "DiscoveryResult",
    (
        "Awaitable[T] | T | TaskHandoff[T] | Awaitable[TaskHandoff[T]] "
        "| WorkflowHandoff | Awaitable[WorkflowHandoff]"
    ),
    type_params=(T,),
)


# ---------------------------------------------------------------------------
# Account
# ---------------------------------------------------------------------------


@dataclass
class Account(Generic[TMeta]):
    """The resolved account a request operates on.

    Constructed by the platform's :class:`AccountStore` and threaded
    through every dispatch via :class:`RequestContext`. ``metadata``
    is the typed extension point — adopters define a TypedDict (or
    dataclass) carrying their per-account data (``adapter`` instance,
    OAuth credentials, network IDs, sandbox flags, etc.) and
    parameterize ``Account[TenantMeta]`` so ``ctx.account.metadata.adapter``
    typechecks inside method bodies.

    The framework's idempotency middleware scopes its cache by
    ``account.id``. Adopters in ``'derived'`` resolution mode MUST
    synthesize per-principal IDs (e.g. ``f"training-agent:{principal}"``)
    or buyer-to-buyer cache leakage is possible — see
    :class:`adcp.decisioning.SingletonAccounts`.

    :param id: Stable, globally-unique account identifier within the
        adopter's deployment. Used as the idempotency cache scope key
        and the ``caller_identity`` the framework's idempotency middleware
        reads.
    :param name: Human-readable account name for logging and admin
        UIs. Not used for routing or scoping.
    :param status: Account lifecycle state — ``'pending_approval'``,
        ``'active'``, ``'disabled'``, etc. Adopters consuming the
        ``account-status.json`` enum can use this directly.
    :param metadata: Adopter-defined typed metadata. Defaults to an
        untyped dict for adopters who don't care. Two framework-reserved
        keys when ``metadata`` is a dict-shaped payload:

        - ``mock_upstream_url`` (``str``): For ``mode='mock'`` accounts
          only. Tells :meth:`DecisioningPlatform.upstream_for` which
          mock-server fixture URL to point the adapter's
          :class:`UpstreamHttpClient` at. Read via
          :func:`get_mock_upstream_url`. The adopter populates this in
          ``AccountStore.resolve`` for mock-mode accounts; the framework
          fail-closes when missing.
        - All other keys are adopter-defined.
    :param auth_info: The verified principal that authenticated this
        request, if any. Distinct from ``id`` because one principal
        can act on multiple accounts in 'explicit' resolution mode.

    Wire-aligned optional fields (all default ``None``) carry the AdCP
    v3 commercial / lifecycle / reporting shape. Adopters who don't
    populate these see no behavior change; populated fields project
    through :func:`to_wire_account` onto the wire ``Account`` shape on
    every emit path that surfaces an :class:`Account`. The projection
    strips :attr:`BusinessEntity.bank` (write-only per spec) and
    :attr:`GovernanceAgent.authentication.credentials` (defense-in-depth
    — Python type hints aren't enforced at runtime, so the strip runs
    even if an adopter returns a loosely-typed governance-agent record
    that smuggles credentials through ``cast`` / ``Any``).

    :param billing_entity: Business entity invoiced on this account.
        Carries legal name, tax IDs, address, contacts, and (write-only)
        bank details. The framework's :func:`to_wire_account` strips
        ``bank`` on emit; adopters who load and return a full entity
        from their store no longer leak bank coordinates to buyers.
    :param setup: Setup payload for accounts in ``pending_approval``.
        Carries ``url`` / ``message`` / ``expires_at`` driving the
        ``pending_approval → active`` lifecycle.
    :param governance_agents: Governance agent endpoints registered on
        this account. The wire schema marks ``authentication.credentials``
        write-only — the framework strips ``authentication`` on emit
        regardless of what the adopter populates.
    :param account_scope: ``operator`` / ``brand`` / ``operator_brand``
        / ``agent``.
    :param payment_terms: ``net_15`` / ``net_30`` / ``net_45`` /
        ``net_60`` / ``net_90`` / ``prepay``.
    :param credit_limit: Maximum outstanding balance allowed
        (``{amount, currency}``).
    :param rate_card: Identifier for the rate card applied. Opaque
        seller-side string; emitted unchanged.
    :param reporting_bucket: Cloud storage bucket where the seller
        delivers offline reporting files for this account.
    :param authorization: Caller-specific scope metadata for this
        account on ``list_accounts`` responses. Used when one upstream
        platform exposes multiple account-like grants for a caller, such
        as a TikTok ads-manager account plus separate creator/channel
        publisher-identity grants. This is response metadata about the
        authenticated caller's access, not proof of downstream serving
        authorization for any individual request.
    :param timezone: The account's IANA timezone, emitted as ``timezone``.
    :param operator: The account's operator domain, emitted as ``operator``.
    :param revision: The account's revision, emitted as ``revision`` to
        AdCP 3.2+ callers.
    :param mode: SDK-internal account mode — ``'live'`` (default,
        production), ``'sandbox'`` (adopter's test infra), or
        ``'mock'`` (Phase 2 — SDK routes to mock-server backend).
        Sourced from the adopter's :class:`AccountStore.resolve`
        return value; never echoed to the wire. Drives the
        sandbox-authority gate on ``comply_test_controller`` and other
        test-only surfaces. See
        ``docs/proposals/lifecycle-state-and-sandbox-authority.md``.
    """

    id: str
    name: str = ""
    status: str = "active"
    metadata: TMeta = field(default_factory=lambda: {})  # type: ignore[assignment]
    auth_info: dict[str, Any] | None = None

    # Wire-aligned optional fields. All default to ``None``; adopters
    # populate as their commercial / lifecycle / reporting model
    # requires. The framework projects through ``to_wire_account`` on
    # every emit path that surfaces an Account, applying the
    # write-only strips for ``billing_entity.bank`` and
    # ``governance_agents[].authentication``.
    billing_entity: BusinessEntity | None = None
    setup: AccountSetup | None = None
    governance_agents: list[GovernanceAgent] | None = None
    account_scope: AccountScope | None = None
    payment_terms: PaymentTerms | None = None
    credit_limit: CreditLimit | None = None
    rate_card: str | None = None
    reporting_bucket: ReportingBucket | None = None
    authorization: AccountAuthorization | dict[str, Any] | None = None
    #: The account's IANA timezone (wire ``timezone``). Sellers advertising
    #: reporting subscriptions populate it: account-timezone offerings never
    #: fall back to UTC.
    timezone: str | None = None
    #: The operator domain the account belongs to (wire ``operator``).
    operator: str | None = None
    #: The account's optimistic-concurrency revision (wire ``revision``, AdCP
    #: 3.2+). Buyers read it from ``list_accounts`` and send it with a
    #: ``request_account`` change, so a concurrent change is never overwritten.
    revision: int | None = None

    # SDK-internal account mode for sandbox-authority gating. Default
    # ``'live'`` preserves all existing-adopter behavior — pre-mode
    # adopters' accounts read as live. Adopters mark conformance /
    # test accounts ``'sandbox'`` (or ``'mock'`` in Phase 2) in their
    # ``AccountStore.resolve``. Not echoed to the wire by
    # ``to_wire_account`` — purely internal to dispatch.
    mode: Literal["live", "sandbox", "mock"] = "live"

    # Explicit-vs-implicit marker for the observed-modes tracker.
    # Set ``True`` when an :class:`AccountStore` deliberately populated
    # ``mode``; left ``False`` when ``mode`` was left at its default.
    # The fail-closed env-fallback guard in ``observed_modes.py`` only
    # tracks explicit mode values — pre-mode adopters whose resolvers
    # don't stamp this don't trip the guard, preserving back-compat.
    # Built-in stores (``SingletonAccounts(mode=...)``) set this when
    # the adopter passed an explicit mode. Custom :class:`AccountStore`
    # implementations set it on the returned :class:`Account`
    # directly (``account._mode_explicit = True``) when they want the
    # observed-modes tracker to count them. Hidden from ``repr`` to
    # keep test diffs clean.
    _mode_explicit: bool = field(default=False, repr=False, compare=False)

    @property
    def sandbox(self) -> bool:
        """Back-compat accessor for ``account.sandbox``.

        ``True`` when :attr:`mode` is ``'sandbox'`` or ``'mock'``;
        ``False`` for ``'live'``. Adopters reading the legacy
        ``account.sandbox`` boolean keep working — the property
        derives from :attr:`mode`. New code should read :attr:`mode`
        directly to distinguish ``'sandbox'`` from ``'mock'``.
        """
        return self.mode in ("sandbox", "mock")


# ---------------------------------------------------------------------------
# Sync_accounts / sync_governance row shapes
# ---------------------------------------------------------------------------


@dataclass
class SyncAccountsResultRow:
    """Per-account result row returned by an adopter's ``accounts.upsert``
    implementation. Maps to one element of the wire ``sync_accounts``
    response's ``accounts[]`` array.

    Carries the same optional commercial / lifecycle fields as the wire
    shape so adopters can echo ``setup`` (for ``pending_approval``
    accounts), ``billing_entity``, ``payment_terms``, etc. on creation.
    The framework projects through :func:`to_wire_sync_accounts_row`
    before emit, applying the same ``billing_entity.bank`` strip as
    :func:`to_wire_account` (write-only contract).

    **MUST NOT carry auth-derived fields.** This shape is emitted on
    the ``sync_accounts`` response wire. Adopters MUST NOT add an
    ``auth_info`` key on returned rows — same MUST-NOT-LEAK rule the
    framework enforces on :attr:`Account.auth_info`.

    :param brand: Required. Echoed from the request's ``account.brand``.
    :param operator: Required. Echoed from the request's
        ``account.operator``.
    :param action: Required. ``created`` / ``updated`` / ``unchanged``
        / ``failed``.
    :param status: Required. AdCP account-status enum value.
    :param account_id: Seller-assigned account identifier (when
        ``action`` is ``created``).
    :param name: Human-readable account name assigned by the seller.
    :param billing: Invoiced-to party
        (``operator`` / ``agent`` / ``advertiser``).
    :param billing_entity: Business entity invoiced.
        ``bank`` is stripped on emit (write-only).
    :param setup: Setup payload for ``pending_approval`` accounts.
    :param account_scope: Account scope.
    :param rate_card: Rate card applied to this account.
    :param payment_terms: Payment terms.
    :param credit_limit: Credit limit.
    :param errors: Per-account errors (only when action is ``failed``).
    :param warnings: Non-fatal warnings about this account.
    :param sandbox: Sandbox-account marker, echoed from the request.
    """

    brand: dict[str, Any]
    operator: str
    # The wire schema uses an Enum on the response side; adopters can
    # pass either the Enum value or the literal string. Typed as the
    # literal union (Pydantic enum-or-string coercion handles the
    # rest); the framework projects via ``_enum_value`` on emit.
    action: Literal["created", "updated", "unchanged", "failed"] | str
    status: str
    account_id: str | None = None
    name: str | None = None
    billing: Literal["operator", "agent", "advertiser"] | None = None
    billing_entity: BusinessEntity | None = None
    setup: AccountSetup | None = None
    account_scope: AccountScope | None = None
    rate_card: str | None = None
    payment_terms: PaymentTerms | None = None
    credit_limit: CreditLimit | None = None
    errors: list[dict[str, Any]] | None = None
    warnings: list[str] | None = None
    sandbox: bool | None = None


@dataclass
class SyncGovernanceEntry:
    """One entry from the wire ``sync_governance`` request's ``accounts[]``.

    The framework strips wire metadata (``idempotency_key``,
    ``adcp_major_version``, ``context``, ``ext``) before invoking
    :meth:`AccountStore.sync_governance`. Each entry pairs an
    :class:`AccountReference` with its ``governance_agents[]``.

    The ``governance_agents`` list carries ``authentication.credentials``
    on the input — adopters persist these for outbound
    ``check_governance`` calls. The framework strips ``authentication``
    on emit (see :func:`to_wire_sync_governance_row`); the input shape
    here keeps credentials present for the adopter's persistence step.

    :param account: AccountReference for the account being synced.
    :param governance_agents: Wire ``governance_agents[]``, including
        ``authentication`` (which carries the write-only credentials).
        Pass-through from the request — the framework does not strip
        credentials before this point so adopters can persist them.
    """

    account: AccountReference
    governance_agents: list[dict[str, Any]]


@dataclass
class SyncGovernanceResultRow:
    """Per-entry result row returned by ``AccountStore.sync_governance``.

    Maps to one element of the wire ``sync_governance`` response's
    ``accounts[]`` array. The framework projects through
    :func:`to_wire_sync_governance_row` before emit, stripping
    ``authentication`` (write-only) from every governance agent.

    **Replace semantics, per spec.** Each ``sync_governance`` call
    REPLACES the previously synced governance agents for the
    referenced account. An entry whose ``governance_agents`` is empty
    clears the binding for that account.

    Per-entry rejection (vs. operation-level throw) so a single bad
    entry doesn't fail the whole batch — return a row with
    ``status='failed'`` and ``errors=[{code: 'PERMISSION_DENIED', ...}]``
    for the rejected entry.

    :param account: AccountReference, echoed from the request.
    :param status: ``synced`` (governance agents persisted) or
        ``failed`` (could not complete; see ``errors``).
    :param governance_agents: Governance agents now synced on this
        account. Reflects the persisted state after sync.
    :param errors: Per-account errors (only when status is ``failed``).
    """

    account: AccountReference
    status: Literal["synced", "failed"] | str
    governance_agents: list[dict[str, Any]] | None = None
    errors: list[dict[str, Any]] | None = None
