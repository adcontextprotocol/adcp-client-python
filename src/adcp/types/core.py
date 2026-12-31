"""Core type definitions."""

from __future__ import annotations

import ipaddress
from datetime import datetime
from enum import Enum
from typing import Any, Generic, Literal, TypeVar
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from adcp._response_limit import DEFAULT_MAX_RESPONSE_BYTES as DEFAULT_MAX_RESPONSE_BYTES
from adcp._response_limit import validate_max_response_bytes


def is_loopback_http_uri(uri: str) -> bool:
    """Return True for HTTP URIs that target the local machine."""
    parsed = urlparse(uri)
    if parsed.scheme != "http":
        return False
    host = parsed.hostname
    if host is None:
        return False
    normalized = host.lower().rstrip(".")
    if normalized == "localhost" or normalized.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


class Protocol(str, Enum):
    """Supported protocols."""

    A2A = "a2a"
    MCP = "mcp"


class AgentConfig(BaseModel):
    """Agent configuration."""

    id: str
    agent_uri: str
    protocol: Protocol
    auth_token: str | None = None
    requires_auth: bool = False
    auth_header: str = "x-adcp-auth"  # Header name for authentication
    auth_type: str = "token"  # "token" for direct value, "bearer" for "Bearer {token}"
    timeout: float = 30.0  # Request timeout in seconds
    max_response_bytes: int | None = DEFAULT_MAX_RESPONSE_BYTES
    """Maximum decoded bytes accepted from this agent in one HTTP response.

    Agent responses are untrusted input: a single oversized reply can exhaust
    the buyer's memory before any parser runs. The budget is enforced **while
    the body streams in** — a declared ``Content-Length`` over the cap is
    rejected before the first body byte, and the running decoded total aborts
    the read the moment it passes the cap. It covers every MCP and A2A
    response: tool calls, ``tools/list``, discovery, and the A2A agent card.
    SSE responses are capped per event and cumulatively per call.

    An oversized response raises
    :class:`~adcp.exceptions.ADCPResponseTooLargeError`; it is never silently
    truncated. Defaults to 4 MiB
    (:data:`~adcp._response_limit.DEFAULT_MAX_RESPONSE_BYTES`).
    Raise it for an agent with a legitimately large catalog, override a single
    call with ``TaskOptions(max_response_bytes=...)``, or set ``None`` to
    disable the budget entirely (not recommended for untrusted agents).
    """
    mcp_reply_max_bytes: int | None = Field(default=None, strict=True, gt=0)
    """Opt in to :attr:`TaskResult.mcp_reply` and cap its size. Off (``None``) by default.

    Set a byte limit to receive the seller's original MCP reply next to any
    validation error, and on successful results. A reply that the MCP library
    cannot parse at all, such as one with no ``content`` or an unknown content
    type, is not available and leaves ``mcp_reply`` as ``None``.

    A reply over the limit is left out whole and marked, never truncated. The
    size is that of the parsed reply as compact UTF-8 JSON, so it can differ
    from the bytes on the wire, which :attr:`max_response_bytes` caps separately.

    Independent of :attr:`debug`. MCP only: A2A results never carry a reply.
    """
    mcp_transport: str = (
        "streamable_http"  # "streamable_http" (default, modern) or "sse" (legacy fallback)
    )
    debug: bool = False  # Enable debug mode to capture request/response details
    extra_headers: dict[str, str] = Field(default_factory=dict)
    """Additional HTTP headers sent on every request to this agent.

    This is a **transport-layer escape hatch**, not an AdCP protocol
    extension point — protocol-defined fields belong in the request
    envelope or ``RequestContext.metadata``. Use this for vendor or
    deployment-specific routing headers (e.g. tenant routing on a
    multi-tenant server).

    Reserved: the configured ``auth_header`` (default ``x-adcp-auth``)
    and the standard ``Authorization`` header — set credentials via
    ``auth_token``/``auth_header`` instead. Header names are rejected
    if they contain CR/LF or other control characters.

    Persisted plaintext at ``~/.adcp/config.json`` when saved via the
    CLI — do not store credentials here.
    """

    @field_validator("agent_uri")
    @classmethod
    def validate_agent_uri(cls, v: str) -> str:
        """Validate agent URI format."""
        if not v:
            raise ValueError("agent_uri cannot be empty")

        if not v.startswith(("http://", "https://")):
            raise ValueError(
                f"agent_uri must start with http:// or https://, got: {v}\n"
                "Example: https://agent.example.com"
            )

        parsed = urlparse(v)
        if parsed.username or parsed.password:
            raise ValueError(
                "agent_uri must not include credentials; use auth_token/auth_header instead"
            )

        return v

    @field_validator("timeout")
    @classmethod
    def validate_timeout(cls, v: float) -> float:
        """Validate timeout is reasonable."""
        if v <= 0:
            raise ValueError(f"timeout must be positive, got: {v}")

        if v > 300:  # 5 minutes
            raise ValueError(
                f"timeout is very large ({v}s). Consider a value under 300 seconds.\n"
                "Large timeouts can cause long hangs if agent is unresponsive."
            )

        return v

    @field_validator("max_response_bytes", mode="before")
    @classmethod
    def reject_boolean_max_response_bytes(cls, v: Any) -> Any:
        """Catch ``True`` before pydantic coerces it into a 1-byte budget."""
        if isinstance(v, bool):
            raise ValueError(f"max_response_bytes must be a positive integer or None, got: {v!r}")
        return v

    @field_validator("max_response_bytes")
    @classmethod
    def validate_max_response_bytes(cls, v: int | None) -> int | None:
        """Validate the per-response byte budget."""
        return validate_max_response_bytes(v, field="max_response_bytes")

    @field_validator("mcp_transport")
    @classmethod
    def validate_mcp_transport(cls, v: str) -> str:
        """Validate MCP transport type."""
        valid_transports = ["streamable_http", "sse"]
        if v not in valid_transports:
            raise ValueError(
                f"mcp_transport must be one of {valid_transports}, got: {v}\n"
                "Use 'streamable_http' for modern agents (recommended)"
            )
        return v

    @field_validator("auth_type")
    @classmethod
    def validate_auth_type(cls, v: str) -> str:
        """Validate auth type."""
        valid_types = ["token", "bearer"]
        if v not in valid_types:
            raise ValueError(
                f"auth_type must be one of {valid_types}, got: {v}\n"
                "Use 'bearer' for OAuth2/standard Authorization header"
            )
        return v

    @model_validator(mode="after")
    def _validate_security_constraints(self) -> AgentConfig:
        non_loopback_http = self.agent_uri.startswith("http://") and not is_loopback_http_uri(
            self.agent_uri
        )
        if self.auth_token and non_loopback_http:
            raise ValueError(
                "auth_token requires an https:// agent_uri for non-loopback hosts; "
                "plain HTTP is only allowed for localhost/loopback development"
            )

        if self.extra_headers and non_loopback_http:
            raise ValueError(
                "extra_headers require an https:// agent_uri for non-loopback hosts; "
                "plain HTTP is only allowed for localhost/loopback development"
            )

        if not self.extra_headers:
            return self
        reserved = {self.auth_header.lower(), "authorization"}
        for key, value in self.extra_headers.items():
            if not key:
                raise ValueError("extra_headers contains an empty header name")
            if any(c in key for c in ("\r", "\n", "\x00")) or any(ord(c) < 0x20 for c in key):
                raise ValueError(f"extra_headers key contains control character: {key!r}")
            if any(c in value for c in ("\r", "\n", "\x00")):
                raise ValueError(f"extra_headers value for {key!r} contains CR/LF/NUL")
            if key.lower() in reserved:
                raise ValueError(
                    f"extra_headers may not override reserved auth header "
                    f"{key!r} (collides with auth_header={self.auth_header!r} "
                    f"or 'Authorization'); set credentials via auth_token + "
                    f"auth_header instead"
                )
        return self


class TaskStatus(str, Enum):
    """Client-side status of a :class:`TaskResult` (``adcp.TaskStatus``).

    This is the SDK's summary of a call's outcome, not the AdCP wire enum: it
    has ``NEEDS_INPUT`` where the protocol has ``input-required``, and no
    ``canceled``, ``rejected``, ``auth-required`` or ``unknown``. Compare
    :attr:`TaskResult.status` with it. For a ``status`` field on a generated
    request, response or webhook model, use
    :data:`adcp.types.ProtocolTaskStatus` (also exported as
    ``GeneratedTaskStatus``).
    """

    COMPLETED = "completed"
    SUBMITTED = "submitted"
    NEEDS_INPUT = "needs_input"
    FAILED = "failed"
    WORKING = "working"


T = TypeVar("T")


class SubmittedInfo(BaseModel):
    """Information about submitted async task."""

    webhook_url: str
    operation_id: str


class NeedsInputInfo(BaseModel):
    """Information when agent needs clarification."""

    message: str
    field: str | None = None


class DebugInfo(BaseModel):
    """Debug information for troubleshooting."""

    request: dict[str, Any]
    response: dict[str, Any]
    duration_ms: float | None = None


class McpReply(BaseModel):
    """The original MCP reply behind a :class:`TaskResult`.

    SENSITIVE: nothing is redacted. The reply can hold credentials, personal
    data, or an echoed ``idempotency_key``, so do not log or store it as is.
    ``repr()`` leaves it out; ``model_dump()`` on this object does not.
    Pickling a :class:`TaskResult` includes the unredacted reply.
    """

    reply: dict[str, Any] | None = Field(default=None, repr=False)
    """The MCP ``CallToolResult`` as a JSON-compatible dict with wire key names.

    Holds every ``content`` item, ``structuredContent``, ``isError`` and
    ``_meta`` that the seller sent. This is the reply as the MCP library parsed
    it, before any AdCP handling: it is not the raw bytes, and a key the library
    does not know is missing.
    """
    size_bytes: int | None = None
    """Size of the reply as compact UTF-8 JSON, also set when it was over the limit."""
    omitted: Literal["size_limit", "not_serializable"] | None = None
    """Why ``reply`` is ``None``.

    ``"size_limit"``: larger than :attr:`AgentConfig.mcp_reply_max_bytes`.
    ``"not_serializable"``: it could not be copied, for example because an
    injected session returned something other than a ``CallToolResult``.
    """


class TaskResult(BaseModel, Generic[T]):
    """Result from task execution."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    status: TaskStatus
    data: T | None = None
    message: str | None = None  # Human-readable message from agent (e.g., MCP content text)
    submitted: SubmittedInfo | None = None
    needs_input: NeedsInputInfo | None = None
    error: str | None = None
    # Structured AdCP error per transport-errors.mdx (``adcp_error`` object:
    # ``code``, ``message``, ``detail``, ``field_path``, ``recovery`` ...).
    # Always populated on the MCP FAILED path when the seller returned a
    # spec-shaped ``adcp_error`` — independent of ``debug``. Callers should
    # branch on ``adcp_error.code`` rather than regex-matching ``error``.
    adcp_error: dict[str, Any] | None = None
    success: bool = Field(default=True)
    metadata: dict[str, Any] | None = None
    debug_info: DebugInfo | None = None
    # The original MCP reply, set only when ``AgentConfig.mcp_reply_max_bytes``
    # is. SENSITIVE and unredacted: left out of ``repr()`` and ``model_dump()``
    # so that logging a TaskResult does not emit it. See :class:`McpReply`.
    mcp_reply: McpReply | None = Field(default=None, repr=False, exclude=True)
    # The full idempotency_key the SDK used for this request — echoed here so
    # buyers can correlate against their own records. SENSITIVE inside the
    # seller's replay_ttl_seconds window (serves as a retry-pattern oracle);
    # do not emit to shared logs. The SDK's debug capture redacts keys by
    # default; avoid ``model_dump_json()``-ing a TaskResult into shared sinks.
    idempotency_key: str | None = None
    # True when the seller returned a cached response for a replayed key.
    # Agents that emit side effects on success (notifications, memory writes,
    # downstream tool calls) must check this flag and suppress duplicates.
    replayed: bool = False
    # False when the SDK refused the task locally and no bytes of its request
    # left the process (request schema validation, version and feature gates):
    # the failure says nothing about the agent's health. None otherwise. See
    # ``adcp.exceptions.is_pre_dispatch_error``.
    dispatched: Literal[False] | None = None

    @property
    def expected_confirmation_at(self) -> datetime | None:
        """The seller's estimate of when a submitted task confirms (AdCP 3.3).

        Read from the response (``create_media_buy``, ``buy_products``,
        ``accept_proposal`` and finalize-only ``refine_proposals`` submitted
        envelopes). ``None`` when the seller sent none. An estimate, not a
        deadline: schedule the next status check with
        :func:`adcp.next_status_check_delay`, never treat a passed time as
        failure.
        """
        from adcp.status_checks import expected_confirmation_at

        return expected_confirmation_at(self)

    @property
    def mutation_outcome(self) -> Literal["not_applied", "unknown", "applied"] | None:
        """AdCP 3.3: whether the failed state-changing request changed seller state.

        Read off ``adcp_error``, else the first payload ``errors[]`` entry.
        ``"not_applied"``: nothing was written, re-plan freely.
        ``"unknown"``: resend with the same ``idempotency_key`` only.
        ``"applied"``: the change committed. ``None``: the seller made no
        claim. An unrecognized value reads as ``"unknown"``.
        """
        from adcp.exceptions import normalize_mutation_outcome

        if self.adcp_error is not None:
            return normalize_mutation_outcome(self.adcp_error)
        errors = getattr(self.data, "errors", None)
        if errors is None and isinstance(self.data, dict):
            errors = self.data.get("errors")
        if isinstance(errors, list) and errors:
            return normalize_mutation_outcome(errors[0])
        return None


class ActivityType(str, Enum):
    """Types of activity events."""

    PROTOCOL_REQUEST = "protocol_request"
    PROTOCOL_RESPONSE = "protocol_response"
    WEBHOOK_RECEIVED = "webhook_received"
    HANDLER_CALLED = "handler_called"
    STATUS_CHANGE = "status_change"


class Activity(BaseModel):
    """Activity event for observability."""

    model_config = {"frozen": True}

    type: ActivityType
    operation_id: str
    agent_id: str
    task_type: str
    status: TaskStatus | None = None
    timestamp: str
    metadata: dict[str, Any] | None = None


class WebhookMetadata(BaseModel):
    """Metadata passed to webhook handlers."""

    operation_id: str
    agent_id: str
    task_type: str
    status: TaskStatus
    sequence_number: int | None = None
    notification_type: Literal["scheduled", "final", "delayed"] | None = None
    timestamp: str


class ResolvedBrand(BaseModel):
    """Brand identity resolved from the AdCP registry."""

    model_config = ConfigDict(extra="allow")

    canonical_id: str
    canonical_domain: str
    brand_name: str
    names: list[dict[str, str]] | None = None
    keller_type: str | None = None
    parent_brand: str | None = None
    house_domain: str | None = None
    house_name: str | None = None
    brand_agent_url: str | None = None
    brand: dict[str, Any] | None = None
    source: str


class Member(BaseModel):
    """An organization registered in the AAO member directory."""

    model_config = ConfigDict(extra="allow")

    id: str
    slug: str
    display_name: str
    description: str | None = None
    tagline: str | None = None
    logo_url: str | None = None
    logo_light_url: str | None = None
    logo_dark_url: str | None = None
    contact_email: str | None = None
    contact_website: str | None = None
    offerings: list[str] = Field(default_factory=list)
    markets: list[str] = Field(default_factory=list)
    agents: list[dict[str, Any]] = Field(default_factory=list)
    brands: list[dict[str, Any]] = Field(default_factory=list)
    is_public: bool = True
    is_founding_member: bool = False
    featured: bool = False
    si_enabled: bool = False


class ResolvedProperty(BaseModel):
    """Property information resolved from the AdCP registry."""

    model_config = ConfigDict(extra="allow")

    publisher_domain: str
    source: str
    authorized_agents: list[dict[str, Any]]
    properties: list[dict[str, Any]]
    verified: bool


# ========================================================================
# Policy Registry Types
# ========================================================================


class PolicyExemplar(BaseModel):
    """A pass/fail scenario used to calibrate governance agent interpretation."""

    model_config = ConfigDict(extra="allow")

    scenario: str
    explanation: str


class PolicyExemplars(BaseModel):
    """Collection of pass/fail exemplars for a policy."""

    model_config = ConfigDict(extra="allow")

    pass_: list[PolicyExemplar] = Field(default_factory=list, alias="pass")
    fail: list[PolicyExemplar] = Field(default_factory=list)


class PolicySummary(BaseModel):
    """Summary of a governance policy from the registry."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    policy_id: str
    version: str
    name: str
    description: str | None = None
    category: str
    enforcement: str
    jurisdictions: list[str] = Field(default_factory=list)
    region_aliases: dict[str, list[str]] = Field(default_factory=dict)
    policy_categories: list[str] = Field(default_factory=list)
    verticals: list[str] = Field(default_factory=list)
    channels: list[str] | None = None
    governance_domains: list[str] = Field(default_factory=list)
    effective_date: str | None = None
    sunset_date: str | None = None
    source_url: str | None = None
    source_name: str | None = None
    source_type: str | None = None
    review_status: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class Policy(PolicySummary):
    """Full governance policy including policy text and calibration exemplars."""

    policy: str
    issuer: dict[str, Any] | None = None
    acceptance_profile: dict[str, Any] | None = None
    content_digest: str | None = None
    canonical_content: dict[str, Any] | None = None
    guidance: str | None = None
    exemplars: PolicyExemplars | None = None
    ext: dict[str, Any] | None = None


class PolicyRevision(BaseModel):
    """A single revision in a policy's edit history."""

    model_config = ConfigDict(extra="allow")

    revision_number: int
    editor_name: str
    edit_summary: str
    is_rollback: bool
    rolled_back_to: int | None = None
    created_at: str


class PolicyHistory(BaseModel):
    """Edit history for a policy."""

    model_config = ConfigDict(extra="allow")

    policy_id: str
    total: int
    revisions: list[PolicyRevision] = Field(default_factory=list)
