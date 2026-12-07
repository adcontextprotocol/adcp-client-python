"""``PlatformHandler`` — wire-shape shims that route to a DecisioningPlatform.

This module is the codegen target — ``scripts/generate_decisioning_handler.py``
will (in a follow-up PR) emit this file by walking the per-specialism
Protocols. For v6.0 alpha foundation, the file is hand-written; the
codegen drift test ships in Stage 4.

Each shim:

1. Accepts the typed Pydantic request + framework :class:`ToolContext`.
2. Resolves the account via ``platform.accounts.resolve``.
3. Builds the typed :class:`RequestContext` via
   :func:`_build_request_context` (D2 + D9 + D15).
4. Calls :func:`_invoke_platform_method` to invoke the platform method,
   which projects ``TaskHandoff`` and wraps non-``AdcpError`` exceptions
   to the wire envelope.
5. Returns whatever the platform method returned — typed Pydantic
   response, plain dict matching the wire shape, or the ``Submitted``
   envelope dict from a TaskHandoff projection. The ``cast()`` on each
   shim is a static-typing hint for callers; it is NOT a runtime
   validation pass. The framework's transport layer
   (``adcp.server.serve``) handles wire serialization for both Pydantic
   and dict returns. Adopters relying on Pydantic round-trip validation
   can opt in via ``response_validator`` middleware.

The class-level ``advertised_tools: ClassVar[set[str]]`` declaration is
auto-registered with the framework's tool-discovery seam via
:meth:`adcp.server.base.ADCPHandler.__init_subclass__` (PR #318). Adopters
get a focused ``tools/list`` filter without manual registration.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import warnings
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, ClassVar, Literal, cast

from adcp._version import (
    is_adcp_version_at_least,
    normalize_to_release_precision,
    resolve_adcp_version_alias,
)
from adcp.decisioning._get_products_helpers import _project_product_fields
from adcp.decisioning.account_projection import (
    strip_credentials_from_wire_result,
    to_wire_account,
    to_wire_sync_accounts_row,
)
from adcp.decisioning.accounts import ResolveContext, _call_with_optional_ctx
from adcp.decisioning.context import AuthInfo
from adcp.decisioning.discovery_guards import (
    assert_account_resolved_for_async,
    assert_discovery_push_consistent,
    reject_hand_rolled_submitted,
    reject_wholesale_handoff,
    reject_wholesale_handoff_before_launch,
)
from adcp.decisioning.dispatch import (
    _build_request_context,
    _exception_cause_details,
    _internal_error_details,
    _internal_error_message,
    _invoke_platform_method,
    _is_framework_submitted_projection,
)
from adcp.decisioning.domain_lists import bound_capability_domain_lists
from adcp.decisioning.experimental_reads import (
    EXPERIMENTAL_READ_TOOLS,
    declared_experimental_reads,
    refuse_caller_below_release,
)
from adcp.decisioning.implementation_config import ProductConfigStore
from adcp.decisioning.measurement_terms import check_advertised_measurement_terms
from adcp.decisioning.negotiation import (
    preflight_refinement_batch_or_raise,
    snapshot_refinement_sources,
    validate_finalize_source_states_or_raise,
    validate_refinement_response_or_raise,
)
from adcp.decisioning.pagination import _query_hash, apply_framework_pagination
from adcp.decisioning.platform import DecisioningCapabilities
from adcp.decisioning.property_list import (
    _prepare_compact_property_list_fields,
    _restore_compact_property_list_fields,
    maybe_apply_property_list_filter,
    property_list_capability_enabled,
)
from adcp.decisioning.proposal_dispatch import (
    mark_proposal_consumed,
    maybe_hydrate_recipes_for_create_media_buy,
    maybe_hydrate_recipes_for_media_buy_id,
    maybe_intercept_finalize,
    maybe_persist_draft_after_get_products,
    maybe_validate_refine_proposal_refs,
    release_proposal_reservation,
)
from adcp.decisioning.proposal_store import ProposalState
from adcp.decisioning.refine import (
    RefineResult,
    assert_buying_mode_consistent,
    has_refine_support,
    project_refine_response,
)
from adcp.decisioning.task_queries import project_task, task_is_expired
from adcp.decisioning.task_registry import ListableTaskRegistry
from adcp.decisioning.time_budget import (
    SyncExecutorAdmission,
    project_incomplete_response,
    resolve_time_budget,
)
from adcp.decisioning.types import (
    Account as _DecisioningAccount,
)
from adcp.decisioning.types import AdcpError
from adcp.decisioning.types import (
    SyncAccountsResultRow as _SyncAccountsResultRow,
)
from adcp.decisioning.webhook_emit import (
    _extract_push_notification_url_and_token,
    advertised_webhook_signing_profiles,
    maybe_emit_sync_completion,
    task_webhook_owner_ready,
)
from adcp.property_lists import validate_property_list_identifiers
from adcp.server.base import ADCPHandler, NotImplementedResponse, ToolContext

logger = logging.getLogger(__name__)


class _PublicAccount(_DecisioningAccount[Any]):
    """Unresolved public view; never used as an account or idempotency scope."""


# Pydantic Request/Response types are imported at module scope (NOT
# under TYPE_CHECKING) so that ``typing.get_type_hints(method)`` can
# resolve every shim's ``params`` annotation at runtime. The dispatcher
# at ``adcp.server.mcp_tools._resolve_params_pydantic_model`` walks
# these hints to deserialise wire-shape dicts into the typed Pydantic
# models the shims expect; without runtime visibility, ``get_type_hints``
# raises ``NameError`` on the forward refs (the file uses
# ``from __future__ import annotations``), the resolver swallows the
# exception, and the dispatcher falls back to the dict path — which
# crashes inside the shim with ``'dict' object has no attribute
# 'account'`` (Emma sales-direct backend test, verdict 2/10).
from adcp.types import (
    AcceptProposalRequest,
    AcceptProposalResponse,
    AcquireRightsRequest,
    AcquireRightsResponse,
    ActivateSignalRequest,
    ActivateSignalSuccessResponse,
    BuyProductsRequest,
    BuyProductsResponse,
    CalibrateContentRequest,
    CalibrateContentResponse,
    CheckGovernanceRequest,
    CheckGovernanceResponse,
    ControlMediaBuyRequest,
    ControlMediaBuyResponse,
    CreateCollectionListRequest,
    CreateCollectionListResponse,
    CreateContentStandardsRequest,
    CreateContentStandardsResponse,
    CreateMediaBuyRequest,
    CreateMediaBuyResponse,
    CreatePropertyListRequest,
    CreatePropertyListResponse,
    DeclineProposalsRequest,
    DeclineProposalsResponse,
    DeleteCollectionListRequest,
    DeleteCollectionListResponse,
    DeletePropertyListRequest,
    DeletePropertyListResponse,
    GetAdcpCapabilitiesRequest,
    GetBrandIdentityRequest,
    GetBrandIdentitySuccessResponse,
    GetCollectionListRequest,
    GetCollectionListResponse,
    GetContentStandardsRequest,
    GetContentStandardsResponse,
    GetCreativeDeliveryRequest,
    GetCreativeDeliveryResponse,
    GetCreativeFeaturesRequest,
    GetCreativeFeaturesResponse,
    GetMediaBuyArtifactsRequest,
    GetMediaBuyArtifactsResponse,
    GetMediaBuyDeliveryRequest,
    GetMediaBuyDeliveryResponse,
    GetMediaBuysRequest,
    GetMediaBuysResponse,
    GetPlanAuditLogsRequest,
    GetPlanAuditLogsResponse,
    GetPrincipalRequest,
    GetProductsRequest,
    GetProductsResponse,
    GetPropertyListRequest,
    GetPropertyListResponse,
    GetReportingStatusRequest,
    GetRightsRequest,
    GetRightsSuccessResponse,
    GetSignalsRequest,
    GetSignalsResponse,
    GetTaskStatusRequest,
    ListAccountsRequest,
    ListAccountsResponse,
    ListCollectionListsRequest,
    ListCollectionListsResponse,
    ListCollectionsRequest,
    ListCollectionsResponse,
    ListContentStandardsRequest,
    ListContentStandardsResponse,
    ListCreativesRequest,
    ListCreativesResponse,
    ListProductsRequest,
    ListProductsResponse,
    ListPropertyListsRequest,
    ListPropertyListsResponse,
    ListProposalsRequest,
    ListProposalsResponse,
    ListTasksRequest,
    ProvidePerformanceFeedbackRequest,
    ProvidePerformanceFeedbackResponse,
    RefineProposalsRequest,
    RefineProposalsResponse,
    ReportPlanOutcomeRequest,
    ReportPlanOutcomeResponse,
    RequestAccountRequest,
    RequestProposalsRequest,
    RequestProposalsResponse,
    SyncAccountsRequest,
    SyncAccountsResponse,
    SyncAudiencesRequest,
    SyncAudiencesSuccessResponse,
    SyncCatalogsRequest,
    SyncCatalogsSuccessResponse,
    SyncCreativesRequest,
    SyncCreativesSuccessResponse,
    SyncPlansRequest,
    SyncPlansResponse,
    SyncPrincipalRequest,
    SyncReportingReceiptsRequest,
    SyncReportingStatusRequest,
    UpdateCollectionListRequest,
    UpdateCollectionListResponse,
    UpdateContentStandardsRequest,
    UpdateContentStandardsResponse,
    UpdateMediaBuyRequest,
    UpdateMediaBuySuccess,
    UpdatePropertyListRequest,
    UpdatePropertyListResponse,
    UpdateRightsRequest,
    UpdateRightsResponse,
    ValidateContentDeliveryRequest,
    ValidateContentDeliveryResponse,
    ValidateInputRequest,
    ValidateInputResponse,
    VerifyBrandClaimRequest,
    VerifyBrandClaimResponse,
    VerifyBrandClaimsRequest,
    VerifyBrandClaimsResponseBulk,
    project_geo_postal_areas,
)
from adcp.types.legacy import (
    LegacyBuildCreativeRequest,
    LegacyBuildCreativeResponse,
    LegacyBuildCreativeResponse1,
    LegacyBuildCreativeResponse2,
    LegacyBuildCreativeResponse3,
    LegacyBuildCreativeResponse4,
    LegacyBuildCreativeResponse5,
    LegacyPreviewCreativeRequest,
    LegacyPreviewCreativeResponse,
)
from adcp.types.legacy import (
    LegacyListCreativeFormatsRequest as ListCreativeFormatsRequest,
)
from adcp.types.legacy import (
    LegacyListCreativeFormatsResponse as ListCreativeFormatsResponse,
)

if TYPE_CHECKING:
    from concurrent.futures import ThreadPoolExecutor

    from adcp.decisioning.brand_authz_gate import BrandAuthorizationGate
    from adcp.decisioning.media_buy_store import MediaBuyStore
    from adcp.decisioning.platform import DecisioningPlatform
    from adcp.decisioning.property_list import PropertyListFetcher
    from adcp.decisioning.registry import BuyerAgent, BuyerAgentRegistry
    from adcp.decisioning.resolve import ResourceResolver
    from adcp.decisioning.state import StateReader
    from adcp.decisioning.task_registry import TaskRegistry
    from adcp.decisioning.trust_grants import TrustGrantGate
    from adcp.decisioning.types import Account
    from adcp.reporting.outbox.activity import ReportingActivityProjector
    from adcp.reporting.outbox.status_support import ReportingStatusSupport
    from adcp.reporting.outbox.support import ReportingActivitySupport
    from adcp.webhook_sender import WebhookSender
    from adcp.webhook_supervisor import WebhookDeliverySupervisor


#: Metadata key the framework uses to stash the registry-resolved
#: :class:`BuyerAgent` on :class:`ToolContext.metadata`. Stashed by
#: :meth:`PlatformHandler._resolve_account` and consumed by
#: :meth:`PlatformHandler._build_ctx` (typed :class:`RequestContext`
#: dispatch path) and :meth:`PlatformHandler._make_resolve_context`
#: (:class:`AccountStore` dispatch path). Module-level constant so
#: handler subclasses and adopter-side middleware can reference the
#: same key without repeating the string literal.
_BUYER_AGENT_METADATA_KEY = "adcp.buyer_agent"

#: Metadata key the framework uses to stash verified :class:`AuthInfo`.
#: Populated by :class:`adcp.server.serve` from the canonical principal;
#: consumed by :meth:`PlatformHandler._extract_auth_info`.
_AUTH_INFO_METADATA_KEY = "adcp.auth_info"


def _response_products(response: Any) -> Any:
    """Read ``products`` from a typed or dict discovery response."""
    if isinstance(response, Mapping):
        return response.get("products")
    return getattr(response, "products", None)


def _is_adcp_32_or_newer(version: str | None) -> bool:
    """Whether a response is served at release 3.2 or later (3.3 included).

    An unnegotiated response is the SDK's own release, which is 3.2 or later.
    Bundle precision (``3.3.0``) and wire precision (``3.3``) compare the
    same; a prerelease (``3.3.0-rc.3`` / ``3.3-rc.3``) counts as its line.
    """
    if version is None:
        return True
    try:
        release = normalize_to_release_precision(version).split("-", 1)[0]
        major_raw, minor_raw = release.split(".", 1)
        major, minor = int(major_raw), int(minor_raw)
    except (AttributeError, TypeError, ValueError):
        return False
    return major > 3 or (major == 3 and minor >= 2)


#: The first release that defines ``request_account`` and ``account.requests``.
_ACCOUNT_REQUESTS_MIN_ADCP_VERSION = "3.3.0-beta.0"
_ACCOUNT_REQUESTS_FEATURE = "account.requests"
#: The first release that defines ``account.stable_account_id``.
_STABLE_ACCOUNT_ID_MIN_ADCP_VERSION = "3.3.0-beta.0"


def _served_at_least(version: str | None, minimum: str) -> bool:
    """Whether a response served at ``version`` is at least ``minimum``."""
    if version is None:
        return False
    try:
        return is_adcp_version_at_least(resolve_adcp_version_alias(version.strip()), minimum)
    except ValueError:
        return False


def _serves_account_requests(version: str | None) -> bool:
    """Whether a response served at ``version`` may carry ``account.requests``."""
    return _served_at_least(version, _ACCOUNT_REQUESTS_MIN_ADCP_VERSION)


def _project_stable_account_id(response: dict[str, Any], version: str | None) -> None:
    """Declare ``account.stable_account_id: true`` unless the seller declared it.

    AdCP 3.3 makes the guarantee universal: every seller returns ``account_id``
    from ``sync_accounts``, accepts it on every account-scoped task and never
    changes it. The flag is deprecated, but sellers SHOULD declare it while it
    exists. A caller before 3.3 has no such field and never sees it.
    """
    account = response.get("account")
    if not isinstance(account, dict):
        return
    if _served_at_least(version, _STABLE_ACCOUNT_ID_MIN_ADCP_VERSION):
        account.setdefault("stable_account_id", True)
    else:
        account.pop("stable_account_id", None)


def _validate_account_requests_config(platform: Any) -> None:
    """Refuse an ``account.requests`` configuration the framework would have to invent.

    The advertised block needs ``account.supported_billing``, which only the
    seller can state, and ``list_requests`` rides on ``list_accounts``.
    """
    from adcp.exceptions import ConfigurationError

    accounts = getattr(platform, "accounts", None)
    capabilities = getattr(platform, "capabilities", None)
    serves = callable(getattr(accounts, "request_account", None))
    lists = callable(getattr(accounts, "list_requests", None))
    account_caps = getattr(capabilities, "account", None)
    declared = getattr(account_caps, "requests", None)
    if lists and not callable(getattr(accounts, "list", None)):
        raise ConfigurationError(
            "accounts.list_requests serves account_requests[] on list_accounts and needs "
            "accounts.list. Implement both on the AccountStore."
        )
    if declared is not None and not serves:
        raise ConfigurationError(
            "capabilities.account.requests describes request_account, but the AccountStore "
            "has no request_account hook. Implement accounts.request_account, or remove "
            "account.requests from the capabilities."
        )
    if not serves:
        return
    billing = getattr(account_caps, "supported_billing", None) or getattr(
        capabilities, "supported_billing", None
    )
    if not billing:
        raise ConfigurationError(
            "accounts.request_account advertises account.requests, whose account block "
            "requires supported_billing, and none is declared. Set "
            "capabilities.account=Account(supported_billing=[...]) to the billing parties "
            "this seller invoices."
        )
    if not lists:
        warnings.warn(
            "accounts.request_account is set without accounts.list_requests: list_accounts "
            "(the advertised account.requests read_task) returns no account_requests, so "
            "buyers cannot poll a pending request. Implement accounts.list_requests.",
            UserWarning,
            stacklevel=3,
        )


# ---------------------------------------------------------------------------
# Class-level advertised tool surface
# ---------------------------------------------------------------------------

#: All wire tools the PlatformHandler shim covers. Each Protocol family
#: contributes its required + optional methods. The framework's
#: ``tools/list`` filters to this set; adopters get only the tools their
#: claimed specialism Protocols cover, plus the framework's
#: ``_is_method_overridden`` filter drops shims whose platform method
#: isn't implemented (sales-only adopters don't accidentally advertise
#: ``build_creative``).
_SALES_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "get_products",
        "create_media_buy",
        "update_media_buy",
        "sync_creatives",
        "get_media_buy_delivery",
        "get_media_buys",
        "provide_performance_feedback",
        "list_creative_formats",
        "list_creatives",
    }
)
_COMPACT_LIFECYCLE_TOOLS: frozenset[str] = frozenset(
    {
        "list_products",
        "request_proposals",
        "refine_proposals",
        "decline_proposals",
        "buy_products",
        "accept_proposal",
        "control_media_buy",
        # AdCP 3.3 adds list_proposals to the lifecycle_tools enum.
        "list_proposals",
    }
)
#: Account roster surface unioned into every sales-* claim. Per the
#: ``sync_accounts`` / ``list_accounts`` spec, every sales adopter MUST
#: expose an account roster so buyers can declare implicit accounts
#: (``sync_accounts``) or discover explicit ones (``list_accounts``).
#: The per-instance filter at :meth:`PlatformHandler.advertised_tools_for_instance`
#: drops the tool when the platform's :class:`AccountStore` doesn't
#: expose the corresponding optional Protocol method, so adopters who
#: haven't wired :class:`AccountStoreUpsert` / :class:`AccountStoreList`
#: don't accidentally over-advertise.
_ACCOUNT_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "sync_accounts",
        "list_accounts",
    }
)
_CREATIVE_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "build_creative",
        "preview_creative",
        "get_creative_delivery",
        "validate_input",
    }
)
_SIGNALS_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "get_signals",
        "activate_signal",
    }
)
_OWNED_SIGNALS_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "get_signals",
    }
)
_AUDIENCE_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "sync_audiences",
    }
)
_CATALOG_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "sync_catalogs",
    }
)
_SPONSORED_INTELLIGENCE_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "si_get_offering",
        "si_initiate_session",
        "si_send_message",
        "si_terminate_session",
    }
)
_GOVERNANCE_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "check_governance",
        "sync_plans",
        "report_plan_outcome",
        "get_plan_audit_logs",
    }
)
_BRAND_RIGHTS_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "get_brand_identity",
        "get_rights",
        "acquire_rights",
        "update_rights",
        "verify_brand_claim",
        "verify_brand_claims",
    }
)
_CONTENT_STANDARDS_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "list_content_standards",
        "get_content_standards",
        "create_content_standards",
        "update_content_standards",
        "calibrate_content",
        "validate_content_delivery",
        "get_media_buy_artifacts",
        "get_creative_features",
    }
)
_PROPERTY_LISTS_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "create_property_list",
        "update_property_list",
        "get_property_list",
        "list_property_lists",
        "delete_property_list",
    }
)
_COLLECTION_LISTS_ADVERTISED_TOOLS: frozenset[str] = frozenset(
    {
        "create_collection_list",
        "update_collection_list",
        "get_collection_list",
        "list_collection_lists",
        "delete_collection_list",
    }
)

#: Methods adopters MAY leave unimplemented per their Protocol. The shim
#: surfaces ``AdcpError(code='UNSUPPORTED_FEATURE')`` to buyers calling
#: an unimplemented optional method instead of leaking AttributeError.
#: Required methods (per ``REQUIRED_METHODS_PER_SPECIALISM``) are
#: enforced at server boot by ``validate_platform`` — the optional set
#: complements that gate at runtime.
_OPTIONAL_PLATFORM_METHODS: frozenset[str] = frozenset(
    {
        # Sales-* optional (gated by claim, not method presence)
        "get_media_buys",
        "provide_performance_feedback",
        "list_creative_formats_legacy",
        "list_creatives",
        # CreativeBuilderPlatform optional
        "preview_creative_legacy",
        "validate_input",
        # BrandRightsPlatform optional verification reads.
        "verify_brand_claim",
        "verify_brand_claims",
        # ContentStandardsPlatform optional analyzer reads
        "get_media_buy_artifacts",
        "get_creative_features",
        # signal-owned platforms expose discovery-only owned signals;
        # activate_signal remains required for signal-marketplace.
        "activate_signal",
        # AudiencePlatform adopter-internal helper (not wire-served, but
        # listed here for symmetry should a future shim wire it)
        "poll_audience_statuses",
        # Required for sales-catalog-driven; absent on all other sales-* platforms
        "sync_catalogs",
    }
)

_OPTIONAL_LEGACY_WIRE_TO_ADOPTER = {
    "list_creative_formats": "list_creative_formats_legacy",
    "preview_creative": "preview_creative_legacy",
}


#: Map each spec specialism slug to the tools that specialism's Protocol
#: serves on the wire. Used by :meth:`PlatformHandler.advertised_tools_for_instance`
#: to filter ``tools/list`` to ONLY the tools the platform's claimed
#: specialisms are responsible for — without this filter, a sales-only
#: adopter would see all 40+ shims advertised (Emma cross-cutting P1
#: confirmed by 3 of 3 backend tests).
#:
#: Keys MUST be drawn from
#: :data:`adcp.decisioning.dispatch.SPEC_SPECIALISM_ENUM`. Slugs not in
#: this map (``signed-requests``, ``governance-aware-seller``) are
#: meta-claims that don't expose tools directly; they compose with
#: another specialism that does.
SPECIALISM_TO_ADVERTISED_TOOLS: dict[str, frozenset[str]] = {
    # Sales-* archetypes — all use the unified SalesPlatform surface.
    # Every sales-* claim implies an account roster (``sync_accounts``
    # / ``list_accounts``); the per-instance filter drops them when
    # the platform's AccountStore doesn't expose the optional Protocols.
    "sales-non-guaranteed": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-guaranteed": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-broadcast-tv": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-fixed-rate": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-dooh": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-social": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-exchange": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-streaming-tv": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    "sales-retail-media": (
        _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS | _CATALOG_ADVERTISED_TOOLS
    ),
    "sales-catalog-driven": (
        _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS | _CATALOG_ADVERTISED_TOOLS
    ),
    "sales-proposal-mode": _SALES_ADVERTISED_TOOLS | _ACCOUNT_ADVERTISED_TOOLS,
    # Creative — Builder + Transformers + AdServer. Builder claims expose
    # build_creative + optional preview_creative; AdServer adds
    # get_creative_delivery (per CreativeAdServerPlatform Protocol).
    # The rc.8 transformer slug currently shares the creative builder
    # surface in the decisioning framework; the standalone wire
    # ``list_transformers`` tool is present on ADCPHandler but does not
    # have a decisioning shim yet. The per-method override filter
    # (``_is_method_overridden``) drops unimplemented optionals.
    "creative-generative": _CREATIVE_ADVERTISED_TOOLS,
    "creative-template": _CREATIVE_ADVERTISED_TOOLS,
    "creative-transformers": _CREATIVE_ADVERTISED_TOOLS,
    "creative-ad-server": _CREATIVE_ADVERTISED_TOOLS,
    # Signals — marketplace/provisioned signals need activation;
    # seller-owned signals are discovery-only because they are already
    # usable on that seller's inventory.
    "signal-marketplace": _SIGNALS_ADVERTISED_TOOLS,
    "signal-owned": _OWNED_SIGNALS_ADVERTISED_TOOLS,
    # Audience.
    "audience-sync": _AUDIENCE_ADVERTISED_TOOLS,
    # Governance — spend-authority + delivery-monitor share the
    # CampaignGovernancePlatform Protocol surface.
    "governance-spend-authority": _GOVERNANCE_ADVERTISED_TOOLS,
    "governance-delivery-monitor": _GOVERNANCE_ADVERTISED_TOOLS,
    # Brand rights, content standards, lists — one slug per Protocol.
    "brand-rights": _BRAND_RIGHTS_ADVERTISED_TOOLS,
    "content-standards": _CONTENT_STANDARDS_ADVERTISED_TOOLS,
    "property-lists": _PROPERTY_LISTS_ADVERTISED_TOOLS,
    "collection-lists": _COLLECTION_LISTS_ADVERTISED_TOOLS,
    "sponsored-intelligence": _SPONSORED_INTELLIGENCE_ADVERTISED_TOOLS,
}


#: Map each spec specialism slug to the wire-protocol values it
#: contributes to ``supported_protocols`` on the
#: ``get_adcp_capabilities`` response. Source of truth is the
#: ``supported_protocols`` enum in
#: ``schemas/cache/protocol/get-adcp-capabilities-response.json``
#: (``media_buy | signals | governance | sponsored_intelligence |
#: creative | brand``). Composes with
#: :data:`SPECIALISM_TO_ADVERTISED_TOOLS` — a specialism whose tools
#: cross protocol boundaries (e.g. ``audience-sync`` exposes
#: ``sync_audiences``, a media_buy tool) declares the relevant set
#: explicitly here.
#:
#: Specialisms that are pure meta-claims (``governance-aware-seller``,
#: ``signed-requests``) contribute no protocol — they compose with a
#: non-meta specialism that does.
SPECIALISM_TO_PROTOCOLS: dict[str, frozenset[str]] = {
    # Sales-* archetypes — all live under the media_buy protocol.
    "sales-non-guaranteed": frozenset({"media_buy"}),
    "sales-guaranteed": frozenset({"media_buy"}),
    "sales-broadcast-tv": frozenset({"media_buy"}),
    "sales-fixed-rate": frozenset({"media_buy"}),
    "sales-dooh": frozenset({"media_buy"}),
    "sales-social": frozenset({"media_buy"}),
    "sales-exchange": frozenset({"media_buy"}),
    "sales-streaming-tv": frozenset({"media_buy"}),
    "sales-retail-media": frozenset({"media_buy"}),
    "sales-catalog-driven": frozenset({"media_buy"}),
    "sales-proposal-mode": frozenset({"media_buy"}),
    # Creative — generative / template / transformers / ad-server all expose creative
    # tools; the ad-server variant additionally exposes
    # ``get_creative_delivery`` which is a media_buy companion read,
    # but the wire protocol is still ``creative``.
    "creative-generative": frozenset({"creative"}),
    "creative-template": frozenset({"creative"}),
    "creative-transformers": frozenset({"creative"}),
    "creative-ad-server": frozenset({"creative"}),
    # Signals.
    "signal-marketplace": frozenset({"signals"}),
    "signal-owned": frozenset({"signals"}),
    # Audience-sync's ``sync_audiences`` is a media_buy tool.
    "audience-sync": frozenset({"media_buy"}),
    # Governance.
    "governance-spend-authority": frozenset({"governance"}),
    "governance-delivery-monitor": frozenset({"governance"}),
    # Brand-rights → brand protocol.
    "brand-rights": frozenset({"brand"}),
    # Content-standards / lists are governance-protocol tools per
    # ``HANDLER_TO_DOMAIN`` in ``adcp.server.builder``.
    "content-standards": frozenset({"governance"}),
    "property-lists": frozenset({"governance"}),
    "collection-lists": frozenset({"governance"}),
}


async def _resolve_buyer_agent(
    registry: BuyerAgentRegistry,
    auth_info: AuthInfo | None,
) -> BuyerAgent:
    """Resolve a :class:`BuyerAgent` from a wired registry.

    The framework's commercial-identity gate. Runs before
    :meth:`AccountStore.resolve` so a suspended / blocked / unknown
    agent is rejected with the correct structured error code instead
    of the rejection leaking into the account-resolution path as a
    confused ``ACCOUNT_NOT_FOUND``.

    Dispatches by credential kind:

    * :class:`HttpSigCredential` →
      :meth:`BuyerAgentRegistry.resolve_by_agent_url` with the
      cryptographically-verified ``agent_url``.
    * :class:`ApiKeyCredential` / :class:`OAuthCredential` →
      :meth:`BuyerAgentRegistry.resolve_by_credential`.
    * No credential at all (unauthenticated dev fixture, ``derived``
      auth) → ``PERMISSION_DENIED`` (no ``details.scope``). Adopters
      running a registry have implicitly opted out of unauthenticated
      traffic.

    Per-agent commercial-status rejections surface as dedicated codes
    (``AGENT_SUSPENDED`` / ``AGENT_BLOCKED``) per AdCP 3.1; the
    unrecognized-identity path surfaces as ``PERMISSION_DENIED`` with
    no ``details.scope``. This split prevents the cross-tenant
    onboarding-oracle risk on the unrecognized path (no discriminator
    that would let an attacker distinguish "this agent_url is
    unrecognized at this seller" from a credential-shaped failure
    against a known agent), while the dedicated codes carry their own
    discriminator without needing a ``details`` payload.

    * recognized + suspended → ``code="AGENT_SUSPENDED"``,
      ``recovery="terminal"``, no ``details`` payload.
    * recognized + blocked → ``code="AGENT_BLOCKED"``,
      ``recovery="terminal"``, no ``details`` payload.
    * unrecognized (registry miss / no credential / unknown status) →
      ``code="PERMISSION_DENIED"``, no ``details`` — scope MUST NOT be
      set on the unestablished-identity path
      (omit-on-unestablished-identity rule).

    Timing-oracle defense on ``PERMISSION_DENIED``: both branches that
    surface ``PERMISSION_DENIED`` (registry-miss and unknown-status
    default-reject) flow through
    :class:`adcp.decisioning._permission_denied_budget.PermissionDeniedBudget`
    so registry I/O variance between the cache-hit-returning-None and
    cache-hit-returning-real-row paths is absorbed into a fixed budget
    (default 50 ms, tunable via ``ADCP_PERMISSION_DENIED_BUDGET_MS``).
    The dedicated-code branches (``AGENT_SUSPENDED`` / ``AGENT_BLOCKED``)
    intentionally skip the budget — the code itself is the discriminator,
    so latency parity carries no additional bit.

    :raises AdcpError: ``AGENT_SUSPENDED`` / ``AGENT_BLOCKED`` /
        ``PERMISSION_DENIED`` depending on path (see above). The
        dedicated per-agent codes carry ``recovery="terminal"``: the
        buyer cannot auto-retry a commercial-identity rejection, and
        the code itself is the discriminator surfaced to a human
        operator. ``PERMISSION_DENIED`` on the unrecognized path
        carries ``recovery="correctable"`` per the spec's
        ``enumMetadata``.
    """
    from adcp.decisioning._permission_denied_budget import PermissionDeniedBudget
    from adcp.decisioning.registry import (
        ApiKeyCredential,
        HttpSigCredential,
        OAuthCredential,
    )
    from adcp.decisioning.types import AdcpError

    budget = PermissionDeniedBudget()
    credential = auth_info.credential if auth_info is not None else None
    if (
        isinstance(credential, HttpSigCredential)
        and auth_info is not None
        and auth_info.extra.get("signing_profile") == "web-bot-auth"
        and auth_info.extra.get("principal_id") is None
    ):
        # An established origin cannot inherit a legacy registry row before
        # explicit binding, even if both identities use exactly the same URL.
        # Use the ordinary missing-credential denial and its oracle clamp.
        credential = None
    agent: BuyerAgent | None = None
    if credential is not None:
        if isinstance(credential, HttpSigCredential):
            agent = await registry.resolve_by_agent_url(credential.agent_url)
        elif isinstance(credential, (ApiKeyCredential, OAuthCredential)):
            agent = await registry.resolve_by_credential(credential)
        else:
            # Defensive: a future Credential variant lands and the
            # dispatch path doesn't know how to route it. Fail closed
            # with INTERNAL_ERROR rather than silently passing the
            # request through (which would skip the registry gate
            # entirely and leak the upgrade footgun into production).
            raise AdcpError(
                "INTERNAL_ERROR",
                message=(
                    f"BuyerAgentRegistry dispatch received an unknown "
                    f"Credential variant {type(credential).__name__!r}. "
                    "The framework's resolver doesn't know which registry "
                    "method to call. Update _resolve_buyer_agent in "
                    "adcp.decisioning.handler to dispatch the new variant."
                ),
                recovery="terminal",
            )

    # Generic message used on every denial path — MUST be identical
    # across the unrecognized and the recognized-but-denied paths so
    # the wire-level error.message is not itself a side channel
    # leaking which agent_urls are onboarded with which sellers. The
    # discriminator (when present at all) is in details, only on the
    # recognized-but-denied paths.
    _denied_message = (
        "Buyer agent is not authorized for this seller. The seller's "
        "commercial allowlist did not authorize this credential. "
        "Resolve out-of-band via the seller's onboarding contact; this "
        "is not a request-side error the buyer can correct."
    )

    if agent is None:
        # Registry miss / no credential. ``details`` is OMITTED — the
        # spec's omit-on-unestablished-identity rule says the
        # unrecognized-agent path MUST be indistinguishable on the
        # wire from the recognized-but-denied path, and ``scope``
        # would itself be the discriminator.
        await budget.enforce()
        raise AdcpError(
            "PERMISSION_DENIED",
            message=_denied_message,
            recovery="correctable",
        )

    if agent.status == "active":
        return agent
    if agent.status == "suspended":
        # AdCP 3.1 dedicated code — the code itself is the discriminator,
        # no ``details`` payload. ``recovery="terminal"`` per the spec
        # (the placeholder ``PERMISSION_DENIED + details.status`` shape
        # in 3.0.5 inherited ``correctable`` from PERMISSION_DENIED,
        # which contradicted the no-retry MUST for this path).
        raise AdcpError(
            "AGENT_SUSPENDED",
            message=_denied_message,
            recovery="terminal",
        )
    if agent.status == "blocked":
        raise AdcpError(
            "AGENT_BLOCKED",
            message=_denied_message,
            recovery="terminal",
        )
    # Default-reject any non-active status the framework doesn't
    # recognize (typo, future enum value, adopter-custom string). A
    # silent fall-through to "active" would leak commercial state
    # past the gate. ``details`` is OMITTED for the same reason as
    # the registry-miss branch — the framework treats unknown statuses
    # as the unrecognized-identity path (the row is in the registry
    # but the framework cannot interpret it, which is operationally
    # equivalent to "not authorized" without a defensible status
    # claim to project on the wire).
    await budget.enforce()
    raise AdcpError(
        "PERMISSION_DENIED",
        message=_denied_message,
        recovery="correctable",
    )


async def _enforce_brand_authorization(
    gate: BrandAuthorizationGate,
    account: Account[Any],
    buyer_agent: BuyerAgent | None,
) -> None:
    """Tier 3 per-brand authorization gate.

    Runs after Tier 2 (:func:`_resolve_buyer_agent`) and
    :meth:`AccountStore.resolve` — by this point the framework has a
    verified, active buyer-agent and a resolved account. The gate asks
    the adopter's :class:`BrandAuthorizationResolver`: is this agent
    authorized to act *for this brand*?

    Sourcing the brand identity is the adopter's call — the framework
    delegates via :attr:`BrandAuthorizationGate.extract_identity`. The
    extractor reads whatever signal the seller's account model carries
    (``account.metadata['brand_domain']``, the natural-key reference's
    ``brand.domain``, an internal mapping, etc.) and returns a
    :class:`BrandIdentity` or ``None``. ``None`` means "this request
    isn't brand-scoped" — the gate skips, the platform method runs.

    The extractor MAY be async. Both sync (``-> BrandIdentity | None``)
    and async (``-> Awaitable[BrandIdentity | None]``) shapes are
    supported so adopters can fetch from a remote registry without
    wrapping in :func:`asyncio.to_thread`.

    **No buyer-agent → no gate.** When Tier 2 isn't wired (the
    framework has no ``buyer_agent``), the gate skips: brand
    authorization without a buyer-agent identity has no subject to
    authorize. Adopters wiring Tier 3 without Tier 2 see the gate
    silently pass — the boot validation in :func:`serve` doesn't
    enforce the Tier-2-before-Tier-3 pairing because some adopters
    legitimately want brand identity flowing through dispatch as a
    capability without commercial-identity gating (read-only audit
    paths, etc.). They get a no-op gate, not a rejection.

    **Denial surface.** Rejection emits the generic
    ``PERMISSION_DENIED`` (``recovery="correctable"``) with the same
    cross-tenant-safe message as Tier 2's unrecognized-agent rejection.
    Spec-shape ``request_signature_brand_origin_mismatch`` /
    ``request_signature_agent_not_in_brand_json`` codes belong to the
    verifier-side wire path (issue #776 will plumb the
    ``BrandJsonJwksResolver`` source discriminant through to the
    verifier — this dispatch-layer gate emits the
    framework-cross-cutting denial code).

    Timing-oracle defense: same :class:`PermissionDeniedBudget` shape
    as Tier 2. The brand.json fetch path's natural variance (cache hit
    vs miss vs stale-on-error) is larger than the registry-lookup
    variance Tier 2 absorbs, so the budget here is a floor, not a
    ceiling — it prevents the cache-hit-authorized vs
    cache-hit-rejected paths from leaking timing-distinguishable
    decisions on the happy-cache path, which is the common case.

    :raises AdcpError: ``PERMISSION_DENIED`` when the resolver denies
        authorization. ``recovery="correctable"`` per the spec's
        ``enumMetadata`` for ``PERMISSION_DENIED``.
    """
    import inspect

    from adcp.decisioning._permission_denied_budget import PermissionDeniedBudget
    from adcp.decisioning.types import AdcpError

    if buyer_agent is None:
        return

    maybe_identity = gate.extract_identity(account, buyer_agent)
    if inspect.isawaitable(maybe_identity):
        identity = await maybe_identity
    else:
        identity = maybe_identity
    if identity is None:
        return

    budget = PermissionDeniedBudget()
    authorized = await gate.resolver.is_authorized(
        agent_url=buyer_agent.agent_url,
        brand_domain=identity.domain,
        brand_id=identity.id,
    )
    if authorized:
        return

    # Same generic message as the Tier 2 unrecognized-agent rejection.
    # Identical wire-level error.message across both gates so the
    # message itself is not a side channel discriminating
    # commercial-identity rejection from brand-authorization rejection.
    _denied_message = (
        "Buyer agent is not authorized for this seller. The seller's "
        "commercial allowlist did not authorize this credential. "
        "Resolve out-of-band via the seller's onboarding contact; this "
        "is not a request-side error the buyer can correct."
    )
    await budget.enforce()
    raise AdcpError(
        "PERMISSION_DENIED",
        message=_denied_message,
        recovery="correctable",
    )


def _project_build_creative(result: Any) -> Any:
    """Project the adopter's ``build_creative`` return into the wire
    envelope shape.

    The :class:`CreativeBuilderPlatform.build_creative` Protocol
    declares the return as ``CreativeManifest | Sequence[CreativeManifest]
    | BuildCreativeSuccessResponse`` — three ergonomic arms. The wire
    envelope per ``schemas/cache/media-buy/build-creative-response.json``
    has only two success arms: ``{creative_manifest: ...}`` (single)
    or ``{creative_manifests: [...]}`` (multi). This helper wraps the
    bare-manifest and list cases.

    Mirrors the JS-side ``projectBuildCreativeReturn`` at
    ``src/lib/server/decisioning/runtime/from-platform.ts``. Without
    this, an adopter returning a bare :class:`CreativeManifest` (which
    the Protocol explicitly allows) would ship an unwrapped object that
    fails wire ``oneOf`` validation downstream.
    """
    # Every typed non-Submitted beta.5 response arm is already a complete
    # envelope. In particular, multiplicity and estimate responses do not
    # carry creative_manifest(s) and must not be mistaken for bare manifests.
    if isinstance(
        result,
        (
            LegacyBuildCreativeResponse1,
            LegacyBuildCreativeResponse2,
            LegacyBuildCreativeResponse3,
            LegacyBuildCreativeResponse4,
            LegacyBuildCreativeResponse5,
        ),
    ):
        return result
    if hasattr(result, "creative_manifest") or hasattr(result, "creative_manifests"):
        return result
    if isinstance(result, dict) and (
        "creative_manifest" in result
        or "creative_manifests" in result
        or "creatives" in result
        or "errors" in result
        or result.get("mode") == "estimate"
    ):
        return result
    # Sequence of manifests → multi-success envelope.
    if isinstance(result, list):
        return {
            "creative_manifests": [
                m.model_dump(mode="json") if hasattr(m, "model_dump") else m for m in result
            ]
        }
    # Bare CreativeManifest → single-success envelope.
    if hasattr(result, "model_dump"):
        return {"creative_manifest": result.model_dump(mode="json")}
    # Unknown shape — pass through and let wire validation surface.
    return result


def _project_sync_audiences(result: Any) -> Any:
    """Project the adopter's ``sync_audiences`` return into the wire
    envelope shape.

    The :class:`AudiencePlatform.sync_audiences` Protocol allows
    adopters to return either a list of audience-result rows (the
    JS-side ergonomic) or a fully-shaped
    :class:`SyncAudiencesSuccessResponse`. The wire envelope per
    ``schemas/cache/media-buy/sync-audiences-response.json`` is
    ``{audiences: [rows]}``. This helper wraps the list case.

    Mirrors the JS-side response wrapping at
    ``src/lib/server/decisioning/runtime/from-platform.ts:2242-2249``.
    """
    if isinstance(result, list):
        return {
            "audiences": [
                r.model_dump(mode="json") if hasattr(r, "model_dump") else r for r in result
            ]
        }
    return result


def _project_sync_catalogs(result: Any) -> Any:
    """Project the adopter's ``sync_catalogs`` return into the wire envelope shape.

    Adopters may return a list of catalog-result rows (ergonomic form) or a
    fully-shaped :class:`SyncCatalogsSuccessResponse`. The wire envelope per
    ``schemas/cache/media-buy/sync-catalogs-response.json`` is
    ``{catalogs: [rows]}``. This helper wraps the list case.
    """
    if isinstance(result, list):
        return {
            "catalogs": [
                r.model_dump(mode="json") if hasattr(r, "model_dump") else r for r in result
            ]
        }
    return result


def _project_sync_accounts(result: Any) -> Any:
    """Project the adopter's ``upsert`` return into the
    ``sync_accounts`` wire envelope.

    :class:`AccountStoreUpsert` returns ``list[SyncAccountsResultRow]``
    per the documented Protocol contract; the wire response per
    ``schemas/cache/account/sync-accounts-response.json`` is
    ``{accounts: [rows]}``. Adopters returning a pre-shaped envelope
    (Pydantic ``SyncAccountsResponse`` or a dict carrying ``accounts``)
    are projected through ``model_dump`` so the credential scrubber
    sees a uniform dict shape.

    Each row passes through :func:`to_wire_sync_accounts_row` (applying
    the ``billing_entity.bank`` write-only strip) when it's a typed
    :class:`SyncAccountsResultRow`; loose dicts and Pydantic
    ``extra='allow'`` rows are scrubbed by
    :func:`strip_credentials_from_wire_result` on the final envelope.
    """
    if isinstance(result, list):
        rows: list[Any] = []
        for row in result:
            if isinstance(row, _SyncAccountsResultRow):
                rows.append(to_wire_sync_accounts_row(row))
            elif hasattr(row, "model_dump"):
                rows.append(row.model_dump(mode="json"))
            else:
                rows.append(row)
        envelope: Any = {"accounts": rows}
    elif hasattr(result, "model_dump"):
        # Adopter returned a pre-shaped Pydantic envelope
        # (``SyncAccountsResponse(...)``) — dump to a dict so the
        # credential scrubber's dict-walker reaches every nested
        # ``governance_agents[i].authentication`` and
        # ``billing_entity.bank``. Without the dump the scrubber
        # passes the Pydantic instance through unchanged (response-side
        # codegen schemas don't define those keys, but ``extra='allow'``
        # adopter rows can smuggle them).
        envelope = result.model_dump(mode="json", exclude_none=True)
    elif isinstance(result, dict):
        envelope = result
    else:
        # Adopter returned an unexpected shape (``None``, a tuple, a
        # bare string). Pass through so the wire validator can surface
        # a precise mis-shape error, but warn loudly — the credential
        # scrubber relies on dict-or-list shape, and an unexpected
        # return is an adopter-contract violation that would otherwise
        # fail silently.
        logger.warning(
            "AccountStore.upsert returned an unexpected shape %s; "
            "expected list[SyncAccountsResultRow] or a dict envelope. "
            "Passing through unchanged — credential scrubber may not "
            "reach nested fields.",
            type(result).__name__,
        )
        envelope = result
    return strip_credentials_from_wire_result("sync_accounts", envelope)


def _project_list_accounts(result: Any) -> Any:
    """Project the adopter's ``list`` return into the ``list_accounts``
    wire envelope.

    :class:`AccountStoreList` returns ``list[Account[TMeta]]`` per the
    documented Protocol contract; the wire response per
    ``schemas/cache/account/list-accounts-response.json`` is
    ``{accounts: [accounts]}``. Each :class:`Account` passes through
    :func:`to_wire_account` (stripping framework-internal fields and
    write-only credentials). Pre-shaped Pydantic envelopes are
    projected via ``model_dump``; see :func:`_project_sync_accounts`
    for the rationale.
    """
    if isinstance(result, list):
        accounts: list[Any] = []
        for account in result:
            if isinstance(account, _DecisioningAccount):
                accounts.append(to_wire_account(account))
            elif hasattr(account, "model_dump"):
                accounts.append(account.model_dump(mode="json"))
            else:
                accounts.append(account)
        envelope: Any = {"accounts": accounts}
    elif hasattr(result, "model_dump"):
        envelope = result.model_dump(mode="json", exclude_none=True)
    elif isinstance(result, dict):
        envelope = result
    else:
        logger.warning(
            "AccountStore.list returned an unexpected shape %s; "
            "expected list[Account] or a dict envelope. Passing "
            "through unchanged — credential scrubber may not reach "
            "nested fields.",
            type(result).__name__,
        )
        envelope = result
    return strip_credentials_from_wire_result("list_accounts", envelope)


def _wire(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", exclude_none=True)
    return value


def _project_request_account(result: Any) -> dict[str, Any]:
    """Serve a ``request_account`` hook's return as the wire response.

    An ``AccountRequest`` record becomes ``{"status": "completed",
    "request": ...}``; a full response (a mapping with ``request`` or
    ``errors``) passes through.
    """
    body = _wire(result)
    if not isinstance(body, Mapping):
        raise TypeError(
            "accounts.request_account returns the wire AccountRequest (a dict or model), "
            f"not {type(result).__name__}."
        )
    if "request" in body or "errors" in body:
        response = dict(body)
        response.setdefault("status", "completed" if "request" in body else "failed")
        if "request" in response:
            response["request"] = _wire(response["request"])
        return response
    return {"status": "completed", "request": dict(body)}


def _project_account_requests_page(page: Any) -> dict[str, Any]:
    """``account_requests[]`` and ``account_requests_pagination`` from a ``list_requests`` page."""
    from adcp.decisioning.accounts import AccountRequestsPage

    if isinstance(page, AccountRequestsPage):
        items, cursor, total = page.items, page.next_cursor, page.total_count
    elif isinstance(page, (list, tuple)):
        items, cursor, total = list(page), None, None
    else:
        raise TypeError(
            "accounts.list_requests returns an AccountRequestsPage or a list of wire "
            f"AccountRequest records, not {type(page).__name__}."
        )
    pagination: dict[str, Any] = {"has_more": cursor is not None}
    if cursor is not None:
        pagination["cursor"] = cursor
    if total is not None:
        pagination["total_count"] = total
    return {
        "account_requests": [_wire(item) for item in items],
        "account_requests_pagination": pagination,
    }


def _build_list_accounts_filter(params: Any) -> dict[str, Any]:
    """Build the filter dict :meth:`AccountStoreList.list` expects from
    a parsed :class:`ListAccountsRequest`. Strips ``None`` so adopter
    impls can pattern-match present-vs-absent without explicit None
    checks. Mirrors the JS-side ``buildListAccountsFilter`` shape.
    """
    filter_dict: dict[str, Any] = {}
    account = getattr(params, "account", None)
    if account is not None:
        filter_dict["account"] = (
            account.model_dump(mode="json", exclude_none=True)
            if hasattr(account, "model_dump")
            else account
        )
    status = getattr(params, "status", None)
    if status is not None:
        filter_dict["status"] = status.value if hasattr(status, "value") else status
    sandbox = getattr(params, "sandbox", None)
    if sandbox is not None:
        filter_dict["sandbox"] = sandbox
    pagination = getattr(params, "pagination", None)
    if pagination is not None:
        filter_dict["pagination"] = (
            pagination.model_dump(mode="json", exclude_none=True)
            if hasattr(pagination, "model_dump")
            else pagination
        )
    return filter_dict


def _method_accepts_configs(platform: Any, method_name: str) -> bool:
    """Return True when the platform's ``method_name`` declares a ``configs`` parameter."""
    method = getattr(platform, method_name, None)
    if method is None:
        return False
    try:
        sig = inspect.signature(method)
        return "configs" in sig.parameters
    except (ValueError, TypeError):
        return False


def _specialism_slugs(caps: DecisioningCapabilities) -> tuple[str, ...]:
    return tuple(
        entry.value if hasattr(entry, "value") else str(entry) for entry in caps.specialisms
    )


def _effective_supported_protocols(caps: DecisioningCapabilities) -> tuple[str, ...]:
    if caps.supported_protocols is not None:
        return tuple(
            sorted(p.value if hasattr(p, "value") else str(p) for p in caps.supported_protocols)
        )
    protocols: set[str] = set()
    for slug in _specialism_slugs(caps):
        protocols.update(SPECIALISM_TO_PROTOCOLS.get(slug, frozenset()))
    return tuple(sorted(protocols))


def _validate_scoped_capabilities_static_contract(
    *,
    static_caps: DecisioningCapabilities,
    scoped_caps: DecisioningCapabilities,
) -> None:
    """Reject scoped overrides that would desynchronize discovery from dispatch."""
    static_specialisms = _specialism_slugs(static_caps)
    scoped_specialisms = _specialism_slugs(scoped_caps)
    if scoped_specialisms != static_specialisms:
        from adcp.decisioning.types import AdcpError

        raise AdcpError(
            "INVALID_REQUEST",
            message=(
                "DecisioningPlatform.get_adcp_capabilities_for_request() may "
                "enrich request-scoped capability blocks, but it must not "
                "change specialisms. Tool advertisement and platform method "
                "validation are derived from the static capabilities "
                "declaration at server boot."
            ),
            recovery="terminal",
            details={
                "field": "specialisms",
                "static_specialisms": list(static_specialisms),
                "scoped_specialisms": list(scoped_specialisms),
            },
        )

    static_protocols = _effective_supported_protocols(static_caps)
    scoped_protocols = _effective_supported_protocols(scoped_caps)
    if scoped_protocols != static_protocols:
        from adcp.decisioning.types import AdcpError

        raise AdcpError(
            "INVALID_REQUEST",
            message=(
                "DecisioningPlatform.get_adcp_capabilities_for_request() may "
                "enrich request-scoped capability blocks, but it must not "
                "change supported_protocols. Discovery must stay aligned with "
                "the handler's advertised tools and boot-time method "
                "validation."
            ),
            recovery="terminal",
            details={
                "field": "supported_protocols",
                "static_supported_protocols": list(static_protocols),
                "scoped_supported_protocols": list(scoped_protocols),
            },
        )


def _extract_media_buy_id(result: Any) -> str | None:
    """Pull ``media_buy_id`` off a ``create_media_buy`` return — handles
    Pydantic models, plain dicts, and the ``Submitted`` envelope shape.

    Returns ``None`` for handoff returns (no media_buy_id yet) or when
    the field is missing — the caller skips ``mark_consumed`` in that
    case and the proposal stays in ``COMMITTED`` state until a
    subsequent successful create_media_buy hits the same ID.
    """
    if result is None:
        return None
    if isinstance(result, dict):
        # Submitted envelope path doesn't carry media_buy_id; the
        # standard success shape does.
        if result.get("status") == "submitted":
            return None
        value = result.get("media_buy_id")
    else:
        value = getattr(result, "media_buy_id", None)
    if value is None:
        return None
    return str(value)


def _to_store_dict(value: Any, *, patch: bool = False) -> Any:
    """Normalize a Pydantic model OR plain dict to a JSON-compatible
    dict for the :class:`MediaBuyStore` adopter contract.

    The store Protocol uses ``Any`` typing, but the reference impl (and
    the JS-side port) expects dict-shaped payloads — ``.get("packages")``,
    ``["media_buy_id"]``, etc. Adopters writing against the Protocol
    benefit from a stable shape regardless of whether their platform
    method returned a typed Pydantic response or a hand-built dict.

    ``mode='json'`` serializes ``AnyUrl`` to ``str`` and ``datetime``
    to ISO-8601 ``str`` so the dict matches what would go over the wire
    — adopters serializing to JSON for persistence don't have to
    re-normalize.

    ``patch`` selects between the two shapes, and the distinction is not
    cosmetic:

    * ``patch=True`` (a caller-supplied mutation input) uses
      ``exclude_unset=True``. Explicit nulls survive where the schema admits
      ``null``, because the merge contract below treats ``None`` as "clear
      this field" — but fields the caller never mentioned are *dropped*. A
      field whose schema admits no ``null`` (``NoExplicitNull``) never emits
      one, whatever ``exclude_none`` says (#1587): ``null`` is not a valid
      clear there, so a ``None`` on it reads as "not mentioned". Dumping them as ``None`` handed
      the adopter store a patch asserting "clear every targeting dimension,
      remove the aggregate frequency cap, drop every package budget", none of
      which the caller asked for. Per ``core/targeting-input.json``, omission
      leaves a stored dimension unchanged on update and only ``null`` clears
      it; the two states are different commands and ``exclude_unset`` is what
      keeps them apart.
    * ``patch=False`` (a platform *response*) keeps every field, including
      unset ones. A response is a whole-state snapshot rather than a patch, so
      a platform that relied on a model default must still see that default
      land in the store.
    """
    if hasattr(value, "model_dump"):
        if patch:
            # **``model_dump_as_received`` AND NOT ``model_dump(exclude_none=False)``,
            # because the flag alone never reached the omission.** An optional property
            # whose document admits ``null`` carries
            # ``adcp.types._base.OmittedWhenNone``, whose serialisation half is an
            # ``exclude_if`` ON THE FIELD -- and pydantic applies that before any dump
            # flag, so ``exclude_none=False`` was read and then overruled. Measured at
            # ``media-buy/update-media-buy-request.json#/properties/frequency_cap``,
            # whose own description reads "null removes it": the document ADMITS the
            # property absent and ADMITS it ``null``, and this function answered both
            # with the key missing, so "clear this cap" reached the store as "leave it
            # unchanged".
            #
            # ``adcp.types.base._restore_supplied_nulls`` is the mechanism that tells
            # the three states apart, it fires from the model serializer so it reaches
            # every nesting depth, and its gate is the ``_SUPPLIED_NULLS`` context flag
            # that only ``model_dump_as_received`` sets. Its docstring names this
            # function as one of the two callers that need those states.
            # ``exclude_unset=True`` still drops a property the caller never mentioned,
            # which is the half that must not move: an unset ``None`` is absence under
            # every reading and restoring it would invent the one command the document
            # distinguishes.
            return value.model_dump_as_received(mode="json", exclude_unset=True, by_alias=False)
        return value.model_dump(mode="json", exclude_none=False, by_alias=False)
    return value


class PlatformHandler(ADCPHandler[ToolContext]):
    """ADCPHandler subclass that routes wire requests to a
    :class:`DecisioningPlatform` via :func:`_invoke_platform_method`.

    Constructed by :func:`adcp.decisioning.serve.create_adcp_server_from_platform`
    — adopters never instantiate directly. The handler holds:

    * ``platform`` — the adopter's :class:`DecisioningPlatform` subclass
      instance. Method dispatches read/call this.
    * ``executor`` — the framework-allocated thread-pool for sync platform
      methods (D5).
    * ``registry`` — the :class:`TaskRegistry` for handoff lifecycle.
    * Optional ``state_reader`` / ``resource_resolver`` — Stage-3+ wiring
      for v6.1 backing-store impls; defaults to the v6.0 stubs.

    Per-method shims follow the same template:

    1. Extract ``account_ref`` from the typed request (when the tool
       carries ``account`` on the wire).
    2. Resolve via ``platform.accounts.resolve(ref, auth_info=...)``.
    3. Build :class:`RequestContext` via :func:`_build_request_context`.
    4. Invoke the platform method via :func:`_invoke_platform_method`.

    Adopters who don't override a given platform method get the framework's
    ``not_supported`` baseline (per ADCPHandler) on those tools — and the
    override-detection filter drops the tool from ``tools/list`` unless
    they pass ``advertise_all=True``.
    """

    #: Class-level union of every tool the shim CAN serve. Used by the
    #: framework's ``__init_subclass__`` registration so the class shows
    #: up in :data:`adcp.server.mcp_tools._HANDLER_TOOLS`. The actual
    #: per-instance advertisement is computed by
    #: :meth:`advertised_tools_for_instance` from the platform's claimed
    #: specialisms — without that intersection, a sales-only adopter
    #: would advertise all 40+ shims (Emma cross-cutting P1).
    advertised_tools: ClassVar[set[str]] = (
        set(_SALES_ADVERTISED_TOOLS)
        | set(_COMPACT_LIFECYCLE_TOOLS)
        | set(_ACCOUNT_ADVERTISED_TOOLS)
        | set(_CREATIVE_ADVERTISED_TOOLS)
        | set(_SIGNALS_ADVERTISED_TOOLS)
        | set(_AUDIENCE_ADVERTISED_TOOLS)
        | set(_CATALOG_ADVERTISED_TOOLS)
        | set(_GOVERNANCE_ADVERTISED_TOOLS)
        | set(_BRAND_RIGHTS_ADVERTISED_TOOLS)
        | set(_CONTENT_STANDARDS_ADVERTISED_TOOLS)
        | set(_PROPERTY_LISTS_ADVERTISED_TOOLS)
        | set(_COLLECTION_LISTS_ADVERTISED_TOOLS)
        | set(EXPERIMENTAL_READ_TOOLS)
        | {
            # AdCP 3.3 account.requests, when the AccountStore implements it.
            "request_account",
            "get_reporting_status",
            "sync_reporting_status",
            "sync_reporting_receipts",
            # Served only when an installed ReliableReportingService serves
            # reporting subscriptions on the managed path.
            "get_principal",
            "sync_principal",
            "get_task_status",
            "list_tasks",
        }
    )

    _agent_type = "decisioning platform"

    def advertised_tools_for_instance(self) -> frozenset[str]:
        """Tools this handler advertises GIVEN ITS PLATFORM'S CLAIMED
        SPECIALISMS.

        Without this hook, ``get_tools_for_handler`` walks the class's
        MRO + ``_is_method_overridden`` filter — both keyed on
        ``PlatformHandler``, which defines all 40+ shims as concrete
        methods. Result: a sales-only adopter advertises
        ``acquire_rights``, ``build_creative``, every signals/audience
        tool, etc. Buyers see a giant menu of tools that 501 on call;
        Emma sales/creative/signals backend tests all flagged this as
        P1 ("advertising 42 of 42 tools").

        Per-instance advertisement intersects the universe of shim
        coverage with what the platform's claimed specialisms are
        responsible for via :data:`SPECIALISM_TO_ADVERTISED_TOOLS`.
        Specialisms not in that map (``signed-requests``,
        ``governance-aware-seller``) are meta-claims and contribute no
        tools — they compose with a non-meta claim that does.

        :returns: The intersection of ``advertised_tools`` (universe)
            with the per-specialism-allowed set. Empty when no
            recognized specialisms are claimed (e.g., adopter still
            piloting a novel slug not in the spec enum); transport
            layer should fall back to the class-level set in that case
            so the handler isn't accidentally muted.
        """
        from adcp.decisioning.platform_router import _implements_optional_method

        claimed = self._platform.capabilities.specialisms
        serving: set[str] = set()
        for entry in claimed:
            # ``specialisms`` is ``list[Specialism | str]`` — spec-known
            # entries are coerced to enum by ``__post_init__``; novel /
            # pre-spec slugs pass through as strings.
            slug = entry.value if hasattr(entry, "value") else entry
            tools = SPECIALISM_TO_ADVERTISED_TOOLS.get(slug)
            if tools is not None:
                serving |= set(tools)
        media_buy_caps = self._platform.capabilities.media_buy
        lifecycle_tools = getattr(media_buy_caps, "lifecycle_tools", None) or []
        for entry in lifecycle_tools:
            tool_name = entry.value if hasattr(entry, "value") else str(entry)
            if tool_name in _COMPACT_LIFECYCLE_TOOLS and _implements_optional_method(
                self._platform, tool_name
            ):
                serving.add(tool_name)
        for _declaration, method_name in declared_experimental_reads(self._platform.capabilities):
            if _implements_optional_method(self._platform, method_name):
                serving.add(method_name)
        if not serving:
            # Preserve the existing class-universe fallback for novel specialisms.
            serving.update(self.advertised_tools)
            serving.discard("list_tasks")
        # Drop sync_accounts / list_accounts when the platform's
        # AccountStore doesn't expose the corresponding optional
        # Protocol method. ``sales-*`` claims union both tools in by
        # default (account roster is required by spec) but adopters who
        # haven't wired :class:`AccountStoreUpsertRequest`,
        # :class:`AccountStoreUpsert`, or :class:`AccountStoreList`
        # would otherwise advertise tools that always answer
        # OPERATION_NOT_SUPPORTED.
        #
        # Log once per (handler, dropped-tool) when the claim asked for
        # a tool the store can't serve — actionable signal for adopters
        # whose storyboard scenarios stay ``skipped (missing_tool)``
        # without the polyfill.
        accounts = getattr(self._platform, "accounts", None)
        can_sync_accounts = accounts is not None and (
            callable(getattr(accounts, "upsert_request", None))
            or callable(getattr(accounts, "upsert", None))
        )
        if "sync_accounts" in serving and not can_sync_accounts:
            serving.discard("sync_accounts")
            self._log_account_tool_dropped("sync_accounts", "upsert")
        if "list_accounts" in serving and (
            accounts is None or not callable(getattr(accounts, "list", None))
        ):
            serving.discard("list_accounts")
            self._log_account_tool_dropped("list_accounts", "list")
        if accounts is not None and callable(getattr(accounts, "request_account", None)):
            # AdCP 3.3 account.requests: served whenever the store implements it.
            serving.add("request_account")
        for wire_name, adopter_name in _OPTIONAL_LEGACY_WIRE_TO_ADOPTER.items():
            if wire_name in serving and not _implements_optional_method(
                self._platform, adopter_name
            ):
                serving.discard(wire_name)
        reporting = getattr(self._platform, "_reliable_reporting_service", None)
        if reporting is not None:
            serving.update(reporting.reporting_tools)
        serving.add("get_task_status")
        if isinstance(self._registry, ListableTaskRegistry):
            serving.add("list_tasks")
        return frozenset(serving)

    def _log_account_tool_dropped(self, tool_name: str, method_name: str) -> None:
        """Log once per dropped account tool, then suppress.

        Adopter signal: a ``sales-*`` specialism implies an account
        roster (``sync_accounts`` / ``list_accounts``) but the
        platform's :class:`AccountStore` doesn't expose the optional
        Protocol method. Without this log, a downstream storyboard
        scenario stuck on ``skipped (missing_tool)`` has no
        breadcrumb pointing at the missing optional Protocol.

        Dedupe state lives on the handler instance, so deployments
        wiring a per-tenant handler via :class:`LazyPlatformRouter`
        emit one log per (tenant, dropped tool) — intentional, since
        different tenants can be wired with different stores and
        adopters need the per-tenant signal.
        """
        seen: set[str] = self.__dict__.setdefault("_account_tool_drop_logged", set())
        if tool_name in seen:
            return
        seen.add(tool_name)
        logger.info(
            "PlatformHandler dropped %r from advertised_tools — "
            "platform.accounts does not implement %r. "
            "Implement the optional AccountStore%s Protocol method "
            "(see adcp.decisioning.accounts) to surface this tool on the wire.",
            tool_name,
            method_name,
            "Upsert" if method_name == "upsert" else "List",
        )

    def get_advertised_tools(self, *, advertise_all: bool | None = None) -> frozenset[str]:
        """Names ``tools/list`` will return when this handler is served.

        The class-level :attr:`advertised_tools` set is the *universe*
        of tools the handler base supports across all specialisms (~50
        entries on :class:`PlatformHandler`). What buyers actually see
        on the wire is narrower:

        1. Per-instance specialism filter — :meth:`advertised_tools_for_instance`
           intersects the universe with the platform's claimed
           specialisms (a sales-only adopter drops audience/governance
           tools).
        2. Override-detection filter — tools whose handler method is
           still the SDK's ``not_supported`` default are dropped
           (``advertise_all=False``, the spec-aligned default).

        This method runs the same pipeline :func:`adcp.server.serve`
        runs at boot, so adopters can inspect the effective set without
        standing up a network port. The default ``advertise_all`` value
        is whatever was configured on
        :func:`adcp.decisioning.create_adcp_server_from_platform`
        (``False`` when not set).

        :param advertise_all: Override the configured value for this
            call. ``True`` returns the per-specialism set without the
            override filter; ``False`` applies the full filter.
        :returns: Frozen set of tool names.
        """
        from adcp.server.mcp_tools import get_tools_for_handler

        effective = self._advertise_all if advertise_all is None else advertise_all
        return frozenset(
            tool["name"] for tool in get_tools_for_handler(self, advertise_all=effective)
        )

    def __init__(
        self,
        platform: DecisioningPlatform,
        *,
        executor: ThreadPoolExecutor,
        registry: TaskRegistry,
        state_reader: StateReader | None = None,
        resource_resolver: ResourceResolver | None = None,
        webhook_sender: WebhookSender | None = None,
        webhook_supervisor: WebhookDeliverySupervisor | None = None,
        auto_emit_completion_webhooks: bool = False,
        auto_emit_task_webhooks: bool = True,
        buyer_agent_registry: BuyerAgentRegistry | None = None,
        brand_authorization_gate: BrandAuthorizationGate | None = None,
        trust_grant_gate: TrustGrantGate | None = None,
        config_store: ProductConfigStore | None = None,
        property_list_fetcher: PropertyListFetcher | None = None,
        property_list_filter_mode: Literal["sdk", "platform"] = "sdk",
        media_buy_store: MediaBuyStore | None = None,
        advertise_all: bool = False,
        timed_sync_get_products_limit: int | None = None,
        adcp_version: str | None = None,
        supported_versions: Sequence[str] | None = None,
        account_activity: ReportingActivityProjector | None = None,
        reporting_activity: ReportingActivitySupport | None = None,
        reporting_status: ReportingStatusSupport | None = None,
    ) -> None:
        super().__init__()
        # ``None`` resolves to the protocol version bundled with this SDK, so
        # every PlatformHandler has a concrete pin for schema discovery and
        # unnegotiated dispatch.
        from adcp.server.version_policy import (
            resolve_application_adcp_version,
            resolve_supported_versions,
        )

        self._adcp_version = resolve_application_adcp_version(
            adcp_version=adcp_version, supported_versions=supported_versions
        )
        self._supported_adcp_versions = resolve_supported_versions(
            supported_versions, adcp_version=self._adcp_version
        )
        self._platform = platform
        _validate_account_requests_config(platform)
        installed_reporting = getattr(platform, "_reliable_reporting_service", None)
        if installed_reporting is not None:
            # Managed reporting subscriptions read accounts and buys through
            # this handler, under each principal's identity.
            installed_reporting._bind_handler(self)
        self._account_activity = account_activity
        self._reporting_activity = reporting_activity
        self._reporting_status = reporting_status
        reporting = getattr(platform, "_reliable_reporting_service", None)
        if reporting_status is not None and reporting is not None:
            self.reporting_status_handler = reporting._reporting_status_handler_for_support()
        self._executor = executor
        self._registry = registry
        self._state_reader = state_reader
        self._resource_resolver = resource_resolver
        self._webhook_sender = webhook_sender
        self._webhook_supervisor = webhook_supervisor
        if auto_emit_completion_webhooks:
            warnings.warn(
                "auto_emit_completion_webhooks is deprecated and ignored under "
                "AdCP 3.2; synchronous terminal responses remain silent on the "
                "task-webhook channel.",
                DeprecationWarning,
                stacklevel=2,
            )
        self._auto_emit_completion_webhooks = False
        self._auto_emit_task_webhooks = auto_emit_task_webhooks
        self._buyer_agent_registry = buyer_agent_registry
        self._brand_authorization_gate = brand_authorization_gate
        self._trust_grant_gate = trust_grant_gate
        self._config_store = config_store
        from adcp.property_lists import MCPPropertyListFetcher

        self._property_list_fetcher = (
            property_list_fetcher if property_list_fetcher is not None else MCPPropertyListFetcher()
        )
        self._property_list_filter_mode = property_list_filter_mode
        self._media_buy_store = media_buy_store
        self._advertise_all = advertise_all
        # Compatibility adapters are authored by the adopter platform, while
        # the wire boundary operates on this handler. Forward them explicitly
        # so request normalization and response downgrade use the adopter's
        # declared mappings without exposing legacy identity to platform
        # method inputs.
        self.legacy_format_converter = getattr(platform, "legacy_format_converter", None)
        self.canonical_format_legacy_resolver = getattr(
            platform, "canonical_format_legacy_resolver", None
        )
        # Direct PlatformHandler construction has no public way to inspect a
        # BYO executor's capacity. The adopter-facing composition root passes
        # an explicit resolved value; direct construction defaults to one.
        admission_limit = (
            timed_sync_get_products_limit if timed_sync_get_products_limit is not None else 1
        )
        self._timed_sync_get_products_admission = SyncExecutorAdmission(admission_limit)

        # Cache whether the platform's create_media_buy accepts 'configs'
        # so we only pay the inspect.signature cost at construction time.
        self._create_media_buy_accepts_configs = _method_accepts_configs(
            platform, "create_media_buy"
        )
        if config_store is None and self._create_media_buy_accepts_configs:
            warnings.warn(
                "create_media_buy declares a 'configs' parameter but no "
                "ProductConfigStore was wired — the framework will inject "
                "configs={} (empty dict) on every call. Wire a store via "
                "config_store= in create_adcp_server_from_platform to enable "
                "automatic implementation_config lookup.",
                UserWarning,
                stacklevel=2,
            )

    def get_adcp_version(self) -> str:
        """Return the concrete AdCP protocol version pinned to this handler."""
        return self._adcp_version

    # ----- account resolution helper -----

    async def _prime_auth_context(self, ctx: ToolContext) -> None:
        """Resolve the registry buyer-agent (if a registry is wired) and
        stash it on ``ctx.metadata`` so the :class:`AccountStore`
        dispatch path's :class:`ResolveContext` can read it without
        invoking :meth:`AccountStore.resolve`.

        Used by tools that operate above the per-account scope —
        ``sync_accounts`` and ``list_accounts``, which the spec uses to
        bootstrap or enumerate the roster. ``explicit``-mode stores
        raise ``ACCOUNT_NOT_FOUND`` on a no-ref resolve, which would
        deadlock the bootstrap path: every account is unknown until
        ``sync_accounts`` creates it, but ``sync_accounts`` requires an
        already-resolved account.

        The suspended / blocked / unrecognized buyer-agent gate still
        runs (via :func:`_resolve_buyer_agent`) so commercial-identity
        rejection happens before the adopter's store ever sees the
        request — same surface as :meth:`_resolve_account`.
        """
        auth_info = self._extract_auth_info(ctx)
        if self._buyer_agent_registry is not None:
            buyer_agent = await _resolve_buyer_agent(
                self._buyer_agent_registry,
                auth_info,
            )
            ctx.metadata[_BUYER_AGENT_METADATA_KEY] = buyer_agent

    async def _resolve_account(
        self,
        ref: object | None,
        ctx: ToolContext,
        *,
        tool_name: str | None = None,
        request_params: Any = None,
    ) -> Account[Any]:
        """Resolve a wire :class:`AccountReference` to a typed
        :class:`Account` via the platform's :class:`AccountStore`.

        Pulls auth info from ``ctx.metadata['auth_info']`` when the
        operator's ``context_factory`` populates it; otherwise None.
        Adopter ``AccountStore`` impls handle missing-auth cases per
        their own resolution mode (``'derived'`` tolerates None;
        ``'implicit'`` raises ``AUTH_INVALID``; ``'explicit'`` resolves
        by ref).
        ``AccountStore.resolve`` takes a dict — convert the typed
        Pydantic ``AccountReference`` via ``model_dump()`` so adopter
        store impls see a normalized shape.

        When a :class:`adcp.decisioning.BuyerAgentRegistry` is wired,
        this method ALSO resolves the commercial buyer-agent identity
        BEFORE calling ``AccountStore.resolve`` and stashes the result
        on the ``buyer_agent`` metadata key for :meth:`_build_ctx`
        to read into the typed :class:`RequestContext`. Suspended /
        blocked / unrecognized agents are rejected here with the
        dedicated per-agent codes per AdCP 3.1:
        suspended → ``AGENT_SUSPENDED``, blocked → ``AGENT_BLOCKED``
        (both ``recovery="terminal"``, no ``details`` payload);
        unrecognized → ``PERMISSION_DENIED`` with no ``details.scope``
        so the wire shape does not enumerate which ``agent_url``s are
        onboarded with this seller. This prevents the registry miss
        from leaking into AccountStore as ``ACCOUNT_NOT_FOUND``.
        """
        await self._prime_auth_context(ctx)
        auth_info = self._extract_auth_info(ctx)
        # Handle both Pydantic AccountReference (typical wire path) and
        # raw dict (test fixtures using model_construct, custom dispatch
        # paths). Adopter stores implementing custom shapes are
        # responsible for whatever they accept.
        ref_dict: dict[str, Any] | None
        if ref is None:
            ref_dict = None
        elif hasattr(ref, "model_dump"):
            ref_dict = ref.model_dump()
        elif isinstance(ref, dict):
            ref_dict = ref
        else:
            ref_dict = cast("dict[str, Any]", ref)
        from adcp.account_identity import is_provisioning_task
        from adcp.decisioning.accounts import ResolveContext

        store = self._platform.accounts
        if hasattr(store, "resolve_for_task"):
            result = store.resolve_for_task(
                ref_dict,
                ResolveContext(
                    auth_info=auth_info,
                    tool_name=tool_name,
                    agent=ctx.metadata.get(_BUYER_AGENT_METADATA_KEY),
                    is_provisioning=is_provisioning_task(tool_name),
                ),
            )
        else:
            result = store.resolve(ref_dict, auth_info=auth_info)
        resolved: Account[Any] | None
        if inspect.isawaitable(result):
            resolved = cast("Account[Any] | None", await result)
        else:
            resolved = cast("Account[Any] | None", result)
        if resolved is None:
            from adcp.decisioning.types import AdcpError

            # Checked only when the store cannot establish an account, so
            # stores resolving an absent ref from auth keep serving products.
            if ref is None and tool_name in {"get_products", "list_products"}:
                caps, _ = await self._effective_capabilities_for_request(None, ctx)
                if getattr(caps.account, "required_for_products", False):
                    raise AdcpError(
                        "ACCOUNT_REQUIRED",
                        message="An account is required for product discovery",
                        recovery="correctable",
                        field="account",
                    )
            if ref is None and tool_name in {
                "get_products",
                "list_products",
                "get_signals",
                "request_proposals",
                "refine_proposals",
                "decline_proposals",
                "list_collections",
            }:
                return _PublicAccount(id="")
            raise AdcpError(
                "ACCOUNT_NOT_FOUND",
                message="Account reference could not be resolved",
                recovery="terminal",
                field="account",
            )
        # Phase 1 sandbox-authority — track explicit mode values for the
        # comply controller's env-fallback fail-closed guard. Implicit
        # default-live (resolver didn't populate mode) is intentionally
        # NOT recorded so pre-migration adopters keep working with
        # ADCP_SANDBOX=1.
        from adcp.decisioning.observed_modes import record_resolved_account_mode

        record_resolved_account_mode(resolved)

        # Tier 3 brand-authorization gate (issue #350 stage 5). Opt-in
        # via ``serve(brand_authz_resolver=..., brand_identity_resolver=...)``.
        # Runs AFTER ``accounts.resolve`` so the gate has the resolved
        # :class:`Account` available — adopters source the brand identity
        # from whatever signal their account model carries (the wire
        # :class:`AccountReference` natural-key shape, ``account.metadata``,
        # an internal mapping, etc.). The gate is a no-op when no buyer
        # agent has been resolved (Tier 2 not wired) — see
        # :func:`_enforce_brand_authorization` for the rationale.
        if self._trust_grant_gate is not None:
            # The trust gate owns source selection, including any explicit
            # legacy callback. A second brand.json gate would violate the
            # successful-trust-record precedence rule.
            await self._trust_grant_gate.require_account(
                resolved,
                ctx.metadata.get(_BUYER_AGENT_METADATA_KEY),
                signing_profile=self._grant_signing_profile(ctx),
                operation=tool_name,
                operation_params=(
                    request_params.model_dump(mode="json", exclude_unset=True)
                    if hasattr(request_params, "model_dump")
                    else request_params
                ),
                spend_committing=self._wba_spend_decision(ctx),
                wba_revocation=self._wba_revocation(ctx),
            )
        elif self._brand_authorization_gate is not None:
            buyer_agent_for_gate = cast(
                "BuyerAgent | None",
                ctx.metadata.get(_BUYER_AGENT_METADATA_KEY) if ctx.metadata else None,
            )
            await _enforce_brand_authorization(
                self._brand_authorization_gate,
                resolved,
                buyer_agent_for_gate,
            )
        return resolved

    @classmethod
    def _wba_spend_decision(cls, ctx: ToolContext) -> bool | None:
        auth_info = cls._extract_auth_info(ctx)
        value = auth_info.extra.get("wba_spend_committing") if auth_info is not None else None
        return value if isinstance(value, bool) else None

    @classmethod
    def _wba_revocation(cls, ctx: ToolContext) -> str | None:
        """The verified signer's revocation state, from trusted transport metadata."""
        auth_info = cls._extract_auth_info(ctx)
        if auth_info is None or auth_info.extra.get("signing_profile") != "web-bot-auth":
            return None
        value = auth_info.extra.get("wba_revocation")
        return value if isinstance(value, str) else None

    @classmethod
    def _grant_signing_profile(
        cls, ctx: ToolContext
    ) -> Literal["web-bot-auth", "adcp/request-signing/v1"]:
        """Read trusted transport metadata, never an account declaration field."""
        auth_info = cls._extract_auth_info(ctx)
        if auth_info is not None and auth_info.extra.get("signing_profile") == "web-bot-auth":
            return "web-bot-auth"
        return "adcp/request-signing/v1"

    @staticmethod
    def _extract_auth_info(ctx: ToolContext) -> AuthInfo | None:
        """Pull AuthInfo from ToolContext.metadata when present.

        The framework's existing auth integrations (BearerTokenAuthMiddleware,
        custom context_factory) populate ``ctx.metadata`` with
        principal/scope info. Adopter conventions vary; this helper checks
        for the framework's ``auth_info`` metadata key — Stage 3 ``serve()`` wiring sets
        this from the canonical principal. Returns None when no auth key
        is present (dev / ``'derived'`` fixtures).
        """
        raw = ctx.metadata.get(_AUTH_INFO_METADATA_KEY) if ctx.metadata else None
        if isinstance(raw, AuthInfo):
            return raw
        if isinstance(raw, dict):
            # Translate the legacy dict-shape into typed AuthInfo via
            # the framework-internal classmethod that pre-synthesizes
            # the bearer credential without firing the
            # DeprecationWarning. The warning's actionable target is
            # adopter code constructing AuthInfo directly — pointing
            # it at this framework shim every request would be noise
            # the adopter can't fix by changing their code.
            return AuthInfo._from_legacy_dict(raw)
        return None

    def _maybe_auto_emit_sync_completion(
        self,
        method_name: str,
        params: Any,
        result: Any,
    ) -> None:
        """Retain the legacy hook while keeping inline terminal results silent.

        Skips TaskHandoff projections — on the async (handoff) arm the
        terminal completion / failure webhook is delivered from the
        background completion path in
        :func:`adcp.decisioning.dispatch._project_handoff`
        (:func:`adcp.decisioning.webhook_emit.emit_terminal_completion_webhook`),
        fired exactly once after ``registry.complete`` / ``registry.fail``
        when the buyer registered ``push_notification_config``. This gate
        runs on the sync-success arm only. AdCP 3.2 forbids synthesizing a
        task webhook for an inline terminal response, so the deprecated
        option is ignored and emits only a warning.

        TaskHandoff projection returns the exact 2-key dict ``{"task_id":
        ..., "status": "submitted"}`` from ``_project_handoff``; we
        match the full key set rather than the loose ``status ==
        "submitted"`` predicate so an adopter who legitimately returns a
        sync ``{"status": "submitted", ...}`` remains an inline result.
        """
        if _is_framework_submitted_projection(result) or (
            isinstance(result, dict)
            and set(result.keys()) == {"task_id", "status"}
            and result.get("status") == "submitted"
        ):
            # TaskHandoff projection — the background completion path in
            # _project_handoff owns the terminal webhook for this task
            # (delivered once when push config is present); skipping here
            # prevents a double-delivery.
            return
        maybe_emit_sync_completion(
            sender=self._webhook_sender,
            supervisor=self._webhook_supervisor,
            enabled=self._auto_emit_completion_webhooks,
            method_name=method_name,
            params=params,
            result=result,
        )

    async def _effective_capabilities_for_request(
        self,
        params: Any,
        context: ToolContext | None,
    ) -> tuple[DecisioningCapabilities, bool]:
        """Resolve the same scoped capability set for discovery and admission."""
        from adcp.decisioning.types import AdcpError

        caps = self._platform.capabilities
        try:
            scoped_caps = self._platform.get_adcp_capabilities_for_request(params, context)
            if inspect.isawaitable(scoped_caps):
                scoped_caps = await scoped_caps
        except AdcpError:
            raise
        except Exception as exc:
            logger.exception(
                "Unhandled exception in platform.get_adcp_capabilities_for_request — "
                "wrapping to INTERNAL_ERROR"
            )
            raise AdcpError(
                "INTERNAL_ERROR",
                message=_internal_error_message("get_adcp_capabilities_for_request", exc),
                recovery="terminal",
                details=_internal_error_details(exc),
            ) from exc

        has_scoped_caps = scoped_caps is not None
        if scoped_caps is not None:
            caps = scoped_caps
        if not isinstance(caps, DecisioningCapabilities):
            raise AdcpError(
                "INVALID_REQUEST",
                message=(
                    "DecisioningPlatform.get_adcp_capabilities_for_request() "
                    "must return DecisioningCapabilities or None; got "
                    f"{type(caps).__name__}"
                ),
                recovery="terminal",
            )
        if has_scoped_caps:
            _validate_scoped_capabilities_static_contract(
                static_caps=self._platform.capabilities,
                scoped_caps=caps,
            )
        return caps, has_scoped_caps

    async def _declared_capabilities_for_request(
        self, params: Any, context: ToolContext | None = None
    ) -> DecisioningCapabilities:
        """Admission reads the same scoped capabilities discovery projects."""
        capabilities, _ = await self._effective_capabilities_for_request(params, context)
        return capabilities

    async def _handoff_webhook_kwargs(
        self,
        params: Any,
        context: ToolContext | None,
    ) -> dict[str, Any]:
        """Webhook delivery kwargs threaded into :func:`_invoke_platform_method`
        for the async (handoff) completion path.

        A registry-backed atomic outbox owns SDK-managed publication. The
        low-level target remains available for manual compatibility paths;
        an externally managed publisher instead leaves it unwired.

        ``webhook_signing_profiles`` comes from this request's effective
        capabilities (a tenant-scoped override included): dispatch refuses a
        push registration selecting a profile outside it.
        """
        capabilities = self._platform.capabilities
        if _extract_push_notification_url_and_token(params) is not None:
            capabilities, has_scoped_caps = await self._effective_capabilities_for_request(
                params, context
            )
            if has_scoped_caps:
                from adcp.decisioning.webhook_emit import (
                    validate_webhook_signing_for_capabilities,
                )

                validate_webhook_signing_for_capabilities(
                    capabilities=capabilities,
                    sender=self._webhook_sender,
                    supervisor=self._webhook_supervisor,
                    auto_emit_task_webhooks=self._auto_emit_task_webhooks,
                    registry=self._registry,
                )

        owner_ready = task_webhook_owner_ready(
            capabilities=capabilities,
            sender=self._webhook_sender,
            supervisor=self._webhook_supervisor,
            auto_emit_task_webhooks=self._auto_emit_task_webhooks,
            registry=self._registry,
        )
        registry_owns_delivery = (
            owner_ready and getattr(self._registry, "task_webhook_outbox", None) is not None
        )
        return {
            "webhook_target": self._webhook_supervisor or self._webhook_sender,
            # Registry-owned delivery is enqueued by complete()/fail() in the
            # same transaction; the post-terminal compatibility emitter must
            # remain off or it would create a second notification.
            "webhook_auto_emit": self._auto_emit_task_webhooks and not registry_owns_delivery,
            "webhook_external_owner_ready": owner_ready,
            "webhook_signing_profiles": advertised_webhook_signing_profiles(capabilities),
        }

    def _build_ctx(
        self,
        tool_ctx: ToolContext,
        account: Account[Any],
    ) -> Any:
        """Wrap :func:`_build_request_context` with the handler's
        wired StateReader / ResourceResolver overrides AND the
        platform's AccountStore (for D9 round-3 composite cache
        scope-key derivation).

        Reads the resolved :class:`BuyerAgent` from
        the ``buyer_agent`` metadata key (stashed by
        :meth:`_resolve_account` when a registry is wired) and passes
        it through to the typed :class:`RequestContext`. Uses
        ``pop`` so the value is consumed once — protects against
        the pathological case where a misconfigured ``context_factory``
        returns the same ``ToolContext`` across requests, which would
        otherwise leak the prior request's resolved buyer-agent into
        the next dispatch.
        """
        auth_info = self._extract_auth_info(tool_ctx)
        # Pop the auth_info metadata key after extraction so the AuthInfo object doesn't
        # survive into RequestContext.metadata, where it would be opaque to
        # downstream serializers. Mirrors the buyer_agent key on the next line.
        if tool_ctx.metadata:
            tool_ctx.metadata.pop(_AUTH_INFO_METADATA_KEY, None)
        buyer_agent = (
            tool_ctx.metadata.pop(_BUYER_AGENT_METADATA_KEY, None) if tool_ctx.metadata else None
        )
        return _build_request_context(
            tool_ctx,
            account,
            auth_info,
            store=None if isinstance(account, _PublicAccount) else self._platform.accounts,
            state_reader=self._state_reader,
            resource_resolver=self._resource_resolver,
            buyer_agent=buyer_agent,
        )

    # ----- Protocol discovery -----

    async def get_adcp_capabilities(
        self,
        params: GetAdcpCapabilitiesRequest | dict[str, Any] | None = None,
        context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Project the platform's :class:`DecisioningCapabilities` into a
        spec-conformant ``get_adcp_capabilities`` response.

        The projection mirrors the wire spec block-by-block. Each
        top-level capability block (``account``, ``media_buy``,
        ``signals``, ``governance``, ``sponsored_intelligence``,
        ``brand``, ``creative``, ``request_signing``, ``webhook_signing``,
        ``identity``, ``compliance_testing``) is emitted via
        ``model_dump(mode="json", exclude_none=True)`` when the
        adopter has declared a value.

        Auto-derives:

        * ``capabilities["adcp"]["idempotency"]`` from
          :attr:`DecisioningCapabilities.adcp` (when set) or defaults
          to ``{"supported": False}`` so the response stays spec-valid.
        * ``supported_protocols`` from
          :attr:`DecisioningCapabilities.supported_protocols` (override)
          or, when None, the union of :data:`SPECIALISM_TO_PROTOCOLS`
          over the platform's claimed specialisms.
        * Wire-level ``specialisms`` field from spec-known entries in
          :attr:`DecisioningCapabilities.specialisms` (novel / typo
          strings are filtered — only spec-defined slugs reach the wire).
        * ``media_buy.execution.targeting.geo_postal_areas`` from one
          typed declaration into the caller's negotiated postal shape:
          native country-keyed systems for explicit AdCP 3.1+ callers,
          deprecated fused booleans for unversioned / 3.0 callers.

        Legacy-field projection (deprecation warnings emitted):

        * ``account.supported_billing`` falls back to
          :attr:`DecisioningCapabilities.supported_billing` when
          ``account`` isn't set. ``DeprecationWarning``.
        * ``media_buy.supported_pricing_models`` falls back to
          :attr:`DecisioningCapabilities.pricing_models` when
          ``media_buy`` isn't set. ``DeprecationWarning``.
        * ``channels`` is no longer projected — the spec's
          ``portfolio.primary_channels`` requires
          ``portfolio.publisher_domains`` alongside, which the flat
          ``channels`` field can't supply. Adopters who set ``channels``
          get a ``DeprecationWarning`` pointing at
          ``media_buy.portfolio``.

        Adopters who need request-scoped capability blocks (for
        example tenant-specific publisher domains or webhook-signing
        support) override
        :meth:`DecisioningPlatform.get_adcp_capabilities_for_request`.
        That hook returns a typed :class:`DecisioningCapabilities`
        override before the automatic postal projection runs; this method
        remains responsible for the canonical wire projection.
        """
        caps, has_scoped_caps = await self._effective_capabilities_for_request(params, context)
        if has_scoped_caps:
            from adcp.decisioning.validate_idempotency import (
                validate_idempotency_wiring_for_capabilities,
            )
            from adcp.decisioning.webhook_emit import validate_webhook_signing_for_capabilities

            validate_idempotency_wiring_for_capabilities(self._platform, caps)
            validate_webhook_signing_for_capabilities(
                capabilities=caps,
                sender=self._webhook_sender,
                supervisor=self._webhook_supervisor,
                auto_emit_task_webhooks=self._auto_emit_task_webhooks,
                registry=self._registry,
            )

        # ----- supported_protocols: explicit override > derive from specialisms -----
        supported_protocols: list[str]
        if caps.supported_protocols is not None:
            supported_protocols = [
                p.value if hasattr(p, "value") else str(p) for p in caps.supported_protocols
            ]
        else:
            protocols: set[str] = set()
            for entry in caps.specialisms:
                slug = entry.value if hasattr(entry, "value") else entry
                protocols.update(SPECIALISM_TO_PROTOCOLS.get(slug, frozenset()))
            # ``supported_protocols`` is the storyboard commitment per
            # spec. When no declared specialism resolves to a protocol
            # (e.g. only meta specialisms like ``governance-aware-seller``
            # claimed, or no specialisms at all), emit an empty list
            # rather than silently default to ``["media_buy"]`` — claiming
            # a protocol the adopter never declared forces them to fail
            # the baseline storyboard for that protocol. The boot-time
            # validator
            # (:func:`adcp.decisioning.validate_capabilities.validate_capabilities_response_shape`)
            # catches the empty list as an explicit configuration error,
            # giving adopters a clean failure pointing at the declaration
            # site rather than a wire-shaped lie. Adopters who claim a
            # protocol without an enumerated specialism set
            # ``supported_protocols`` explicitly.
            supported_protocols = sorted(protocols)

        # ----- adcp block: structured > default -----
        # Route structured overrides through the response helper so its
        # supported_versions defaults stay aligned with major_versions.
        # A custom Adcp(major_versions=[2, 3]) without exact
        # supported_versions must not inherit the SDK's 3.x exact list.
        from adcp.server.responses import capabilities_response

        adcp = caps.adcp.model_dump(mode="json", exclude_none=True) if caps.adcp is not None else {}
        response = capabilities_response(
            supported_protocols,
            major_versions=adcp.get("major_versions"),
            supported_versions=adcp.get("supported_versions"),
            build_version=adcp.get("build_version"),
            idempotency=adcp.get("idempotency") or {"supported": False},
            # A declared AdCP 3.3 ``adcp.implementation`` wins over the
            # self-report ``serve()`` adds (adcp.server.implementation).
            implementation=adcp.get("implementation"),
        )

        from adcp.server.version_policy import project_supported_versions

        response = project_supported_versions(response, self._supported_adcp_versions)

        # ----- structured capability blocks (model_dump for each) -----
        # Each block emits only when the adopter has declared a value.
        # ``exclude_none=True`` keeps the wire shape minimal (every
        # nested optional collapses cleanly).
        if caps.account is not None:
            response["account"] = caps.account.model_dump(mode="json", exclude_none=True)
        if caps.media_buy is not None:
            media_buy = caps.media_buy.model_dump(mode="json", exclude_none=True)
            reporting_model = getattr(caps.media_buy, "reporting_delivery", None)
            if reporting_model is not None:
                # Generated defaults are not evidence of mounted features.
                media_buy["reporting_delivery"] = reporting_model.model_dump(
                    mode="json", exclude_none=True, exclude_unset=True
                )
            execution_model = getattr(caps.media_buy, "execution", None)
            targeting_model = getattr(execution_model, "targeting", None)
            geo_postal_areas = getattr(targeting_model, "geo_postal_areas", None)
            if geo_postal_areas is not None:
                projected_geo_postal_areas = project_geo_postal_areas(
                    geo_postal_areas,
                    context.resolved_adcp_version if context is not None else None,
                )
                execution = media_buy.get("execution")
                if isinstance(execution, dict):
                    targeting = execution.get("targeting")
                    if isinstance(targeting, dict):
                        if projected_geo_postal_areas:
                            targeting["geo_postal_areas"] = projected_geo_postal_areas
                        else:
                            targeting.pop("geo_postal_areas", None)
                        if not targeting:
                            execution.pop("targeting", None)
                        if not execution:
                            media_buy.pop("execution", None)
            response["media_buy"] = media_buy
            capability_ctx = context or ToolContext()
            account_resolution = getattr(self._platform.accounts, "resolution", None)
            capability_version = capability_ctx.resolved_adcp_version or self._adcp_version
            can_resolve_manager = account_resolution == "derived" or (
                account_resolution == "implicit"
                and self._extract_auth_info(capability_ctx) is not None
            )
            if (
                is_adcp_version_at_least(resolve_adcp_version_alias(capability_version), "3.2")
                and hasattr(self._platform, "proposal_manager_for_tenant")
                and can_resolve_manager
            ):
                account = await self._resolve_account(
                    None, capability_ctx, tool_name="get_adcp_capabilities"
                )
                metadata = getattr(account, "metadata", None)
                tenant_id = metadata.get("tenant_id") if isinstance(metadata, Mapping) else None
                if isinstance(tenant_id, str):
                    manager = self._platform.proposal_manager_for_tenant(tenant_id)
                    manager_caps = getattr(manager, "capabilities", None)
                    manager_refinement = getattr(manager_caps, "proposal_refinement", None)
                    if manager_refinement is not None:
                        media_buy["proposal_refinement"] = dict(manager_refinement)
                        lifecycle_tools = list(media_buy.get("lifecycle_tools") or [])
                        if "refine_proposals" not in lifecycle_tools:
                            lifecycle_tools.append("refine_proposals")
                        media_buy["lifecycle_tools"] = lifecycle_tools
        if caps.signals is not None:
            response["signals"] = caps.signals.model_dump(mode="json", exclude_none=True)
        if caps.governance is not None:
            response["governance"] = caps.governance.model_dump(mode="json", exclude_none=True)
        if caps.sponsored_intelligence is not None:
            response["sponsored_intelligence"] = caps.sponsored_intelligence.model_dump(
                mode="json", exclude_none=True
            )
        if caps.brand is not None:
            response["brand"] = caps.brand.model_dump(mode="json", exclude_none=True)
        if caps.creative is not None:
            response["creative"] = caps.creative.model_dump(mode="json", exclude_none=True)
        if caps.measurement is not None:
            response["measurement"] = caps.measurement.model_dump(mode="json", exclude_none=True)
        if caps.request_signing is not None:
            request_signing = caps.request_signing.model_dump(mode="json", exclude_none=True)
            resolved_version = context.resolved_adcp_version if context is not None else None
            if (
                request_signing.get("supported") is True
                and "covers_content_digest" not in request_signing
                and _is_adcp_32_or_newer(resolved_version)
            ):
                request_signing["covers_content_digest"] = "required"
            response["request_signing"] = request_signing
        if caps.webhook_signing is not None:
            webhook_signing = caps.webhook_signing.model_dump(mode="json", exclude_none=True)
            resolved_version = context.resolved_adcp_version if context is not None else None
            if not _is_adcp_32_or_newer(resolved_version):
                webhook_signing.pop("delivery_retry_horizon_seconds", None)
            response["webhook_signing"] = webhook_signing
        if caps.identity is not None:
            response["identity"] = caps.identity.model_dump(mode="json", exclude_none=True)
        if caps.compliance_testing is not None:
            response["compliance_testing"] = caps.compliance_testing.model_dump(
                mode="json", exclude_none=True
            )
        if caps.experimental_features:
            response["experimental_features"] = [
                feature.model_dump(mode="json") if hasattr(feature, "model_dump") else feature
                for feature in caps.experimental_features
            ]

        # ----- wire ``specialisms`` field: spec-known entries only -----
        # Only spec-defined enum members reach the wire — novel / typo
        # strings stay diagnostic-only at the dispatch layer and don't
        # leak into the capabilities response.
        wire_specialisms = [entry.value for entry in caps.specialisms if hasattr(entry, "value")]
        if wire_specialisms:
            response["specialisms"] = wire_specialisms

        # ----- legacy flat-field projection -----
        # Deprecation warnings for legacy fields fire at construction in
        # ``DecisioningCapabilities.__post_init__`` — they point at the
        # adopter's declaration site, not at the dispatcher. Here we only
        # project the legacy values when the structured equivalent isn't
        # set. ``channels`` doesn't project to anything because the spec's
        # ``portfolio.primary_channels`` requires ``publisher_domains``
        # alongside, which the flat field can't supply.
        if caps.supported_billing and caps.account is None:
            response["account"] = {"supported_billing": list(caps.supported_billing)}
        served_version = (
            context.resolved_adcp_version if context is not None else None
        ) or self._adcp_version
        self._project_account_requests(response, served_version)
        _project_stable_account_id(response, served_version)
        if caps.pricing_models and caps.media_buy is None and "media_buy" in supported_protocols:
            # Spec requires uniqueItems on supported_pricing_models;
            # dedupe via dict.fromkeys to preserve declaration order.
            response["media_buy"] = {
                "supported_pricing_models": list(dict.fromkeys(caps.pricing_models)),
            }

        # Canonical creative models are framework-native for AdCP 3.1+.
        # Apply this after adopter capability projection so examples and
        # downstream platforms do not need to repeat the SDK-owned flag.
        # A negotiated 3.0 response omits the unknown feature entirely.
        from adcp.server.responses import _apply_canonical_creatives_capability

        _apply_canonical_creatives_capability(
            response,
            adcp_version=(context.resolved_adcp_version if context is not None else None),
        )

        # AdCP 3.3: counterparty-asserted domain lists (portfolio
        # publisher_domains, signals data_provider_domains) are bounded;
        # truncate and flag *_complete: false rather than serve them whole.
        bound_capability_domain_lists(response)

        from adcp.reporting.outbox.status_support import _project_ready_status_claims
        from adcp.reporting.outbox.support import validate_activity_claims

        reporting = getattr(self._platform, "_reliable_reporting_service", None)
        if reporting is not None:
            if getattr(reporting, "_agent_offerings", None) is not None:
                if reporting._capability_projection != "manual":
                    response = await reporting.inject_context_capabilities(response, context)
            else:
                response = reporting.inject_capabilities(
                    response,
                    adcp_version=context.resolved_adcp_version if context is not None else None,
                )

        signing = response.get("webhook_signing", {})
        signing_supported = isinstance(signing, dict) and signing.get("supported") is True
        advertised_status: dict[str, str] = {}
        if signing_supported and self._reporting_status is not None:
            advertised_status = await self._reporting_status.advertised_notifications()
        _project_ready_status_claims(
            response,
            advertised=advertised_status,
            support=self._reporting_status,
            handler=self,
        )

        await validate_activity_claims(
            response,
            support=self._reporting_activity,
            account_activity=self._account_activity,
            account_listing=callable(getattr(self._platform.accounts, "list", None)),
        )

        if has_scoped_caps:
            from adcp.decisioning.validate_capabilities import _validate_response_dict

            _validate_response_dict(response)

        return response

    def _project_account_requests(self, response: dict[str, Any], version: str | None) -> None:
        """Advertise AdCP 3.3 ``account.requests`` when the store serves ``request_account``.

        ``supported``, ``request_task`` and ``read_task`` are always the
        framework's; the advisory lists come from the declared
        ``account.requests``. A caller before 3.3 sees neither the block nor
        the ``account.requests`` feature id, and neither does any caller when
        the store has no ``request_account`` hook.
        """
        serves = callable(getattr(self._platform.accounts, "request_account", None))
        advertise = serves and _serves_account_requests(version)
        account = response.get("account")
        features = [
            item
            for item in response.get("experimental_features") or ()
            if item != _ACCOUNT_REQUESTS_FEATURE
        ]
        if advertise:
            if not isinstance(account, dict) or not account.get("supported_billing"):
                from adcp.exceptions import ConfigurationError

                raise ConfigurationError(
                    "accounts.request_account advertises account.requests, whose account "
                    "block requires supported_billing, and these capabilities declare none. "
                    "Set account=Account(supported_billing=[...])."
                )
            declared = account.get("requests")
            account["requests"] = {
                **(declared if isinstance(declared, dict) else {}),
                "supported": True,
                "request_task": "request_account",
                "read_task": "list_accounts",
            }
            features.append(_ACCOUNT_REQUESTS_FEATURE)
        elif isinstance(account, dict):
            account.pop("requests", None)
        if features:
            response["experimental_features"] = features
        else:
            response.pop("experimental_features", None)

    # ----- Sales tools -----

    async def _invoke_compact_lifecycle(
        self,
        method_name: str,
        params: Any,
        context: ToolContext | None,
        *,
        on_complete: Callable[[Any], Awaitable[None]] | None = None,
        allow_workflow_handoff: bool = True,
    ) -> Any:
        """Resolve account context and dispatch one compact 3.2 lifecycle task."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name=method_name, request_params=params
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            method_name,
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            on_complete=on_complete,
            allow_workflow_handoff=allow_workflow_handoff,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion(method_name, params, result)
        return result

    async def list_products(  # type: ignore[override]
        self, params: ListProductsRequest, context: ToolContext | None = None
    ) -> ListProductsResponse:
        capability_enabled = property_list_capability_enabled(self._platform)
        platform_params, added = _prepare_compact_property_list_fields(
            params,
            capability_enabled=capability_enabled,
            filter_mode=self._property_list_filter_mode,
        )
        result = await self._invoke_compact_lifecycle("list_products", platform_params, context)
        check_advertised_measurement_terms(_response_products(result))
        result = await maybe_apply_property_list_filter(
            params=params,
            response=result,
            fetcher=self._property_list_fetcher,
            capability_enabled=capability_enabled,
            filter_mode=self._property_list_filter_mode,
        )
        return cast(
            "ListProductsResponse",
            _restore_compact_property_list_fields(result, added),
        )

    async def request_proposals(  # type: ignore[override]
        self, params: RequestProposalsRequest, context: ToolContext | None = None
    ) -> RequestProposalsResponse:
        result = await self._invoke_compact_lifecycle("request_proposals", params, context)
        return cast(
            "RequestProposalsResponse",
            await maybe_apply_property_list_filter(
                params=params,
                response=result,
                fetcher=self._property_list_fetcher,
                capability_enabled=property_list_capability_enabled(self._platform),
                filter_mode=self._property_list_filter_mode,
            ),
        )

    async def refine_proposals(  # type: ignore[override]
        self, params: RefineProposalsRequest, context: ToolContext | None = None
    ) -> RefineProposalsResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="refine_proposals"
        )
        ctx = self._build_ctx(tool_ctx, account)
        capabilities, _ = await self._effective_capabilities_for_request(params, context)
        media_buy = capabilities.media_buy
        proposal_refinement: Any = media_buy.proposal_refinement if media_buy is not None else None

        metadata = getattr(ctx.account, "metadata", None)
        tenant_id = metadata.get("tenant_id") if isinstance(metadata, Mapping) else None
        manager = None
        if isinstance(tenant_id, str) and hasattr(self._platform, "proposal_manager_for_tenant"):
            manager = self._platform.proposal_manager_for_tenant(tenant_id)
            manager_caps = getattr(manager, "capabilities", None)
            manager_refinement = getattr(manager_caps, "proposal_refinement", None)
            if manager_refinement is not None:
                proposal_refinement = manager_refinement

        preflight_refinement_batch_or_raise(params, proposal_refinement)

        source_proposals: dict[str, Any] = {}
        source_provider = manager or self._platform
        source_hook = getattr(source_provider, "get_refinement_source_proposals", None)
        if callable(source_hook):
            resolved = source_hook(params, ctx)
            if inspect.isawaitable(resolved):
                resolved = await resolved
            if not isinstance(resolved, Mapping):
                raise AdcpError(
                    "INTERNAL_ERROR",
                    message="get_refinement_source_proposals must return a mapping",
                    recovery="terminal",
                )
            source_proposals.update(resolved)
        elif isinstance(tenant_id, str) and hasattr(self._platform, "proposal_store_for_tenant"):
            store = self._platform.proposal_store_for_tenant(tenant_id)
            if store is not None:
                wire_refinements = params.model_dump(mode="json").get("refinements", [])
                for refinement in wire_refinements:
                    proposal_id = refinement.get("proposal_id")
                    if not isinstance(proposal_id, str):
                        continue
                    record = store.get(
                        proposal_id,
                        expected_account_id=ctx.account.id,
                    )
                    if inspect.isawaitable(record):
                        record = await record
                    if record is not None:
                        if (
                            refinement.get("action") == "finalize"
                            and record.state != ProposalState.DRAFT
                        ):
                            raise AdcpError(
                                "INVALID_STATE",
                                message="finalize requires a draft source proposal",
                                recovery="correctable",
                                field="refinements.proposal_id",
                                details={"proposal_id": proposal_id},
                            )
                        source_proposals[proposal_id] = record.proposal_payload

        source_proposals = snapshot_refinement_sources(source_proposals)
        validate_finalize_source_states_or_raise(params, source_proposals)

        async def validate_completed(result: Any) -> None:
            validate_refinement_response_or_raise(
                params,
                result,
                proposal_refinement=proposal_refinement,
                source_proposals=source_proposals,
            )

        result = await _invoke_platform_method(
            self._platform,
            "refine_proposals",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            on_complete=validate_completed,
            allow_workflow_handoff=False,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("refine_proposals", params, result)
        return cast(
            "RefineProposalsResponse",
            result,
        )

    async def decline_proposals(  # type: ignore[override]
        self, params: DeclineProposalsRequest, context: ToolContext | None = None
    ) -> DeclineProposalsResponse:
        return cast(
            "DeclineProposalsResponse",
            await self._invoke_compact_lifecycle("decline_proposals", params, context),
        )

    async def buy_products(  # type: ignore[override]
        self, params: BuyProductsRequest, context: ToolContext | None = None
    ) -> BuyProductsResponse:
        return cast(
            "BuyProductsResponse",
            await self._invoke_compact_lifecycle("buy_products", params, context),
        )

    async def accept_proposal(  # type: ignore[override]
        self, params: AcceptProposalRequest, context: ToolContext | None = None
    ) -> AcceptProposalResponse:
        return cast(
            "AcceptProposalResponse",
            await self._invoke_compact_lifecycle("accept_proposal", params, context),
        )

    async def control_media_buy(  # type: ignore[override]
        self, params: ControlMediaBuyRequest, context: ToolContext | None = None
    ) -> ControlMediaBuyResponse:
        return cast(
            "ControlMediaBuyResponse",
            await self._invoke_compact_lifecycle("control_media_buy", params, context),
        )

    async def list_proposals(  # type: ignore[override]
        self, params: ListProposalsRequest, context: ToolContext | None = None
    ) -> ListProposalsResponse:
        """AdCP 3.3 experimental proposal read; the spec makes it synchronous."""
        refuse_caller_below_release(
            "list_proposals", context.resolved_adcp_version if context is not None else None
        )
        return cast(
            "ListProposalsResponse",
            await self._invoke_compact_lifecycle(
                "list_proposals", params, context, allow_workflow_handoff=False
            ),
        )

    async def list_collections(  # type: ignore[override]
        self, params: ListCollectionsRequest, context: ToolContext | None = None
    ) -> ListCollectionsResponse:
        """AdCP 3.3 experimental collection-card read; ``account`` is optional."""
        refuse_caller_below_release(
            "list_collections", context.resolved_adcp_version if context is not None else None
        )
        return cast(
            "ListCollectionsResponse",
            await self._invoke_compact_lifecycle(
                "list_collections", params, context, allow_workflow_handoff=False
            ),
        )

    async def get_task_status(  # type: ignore[override]
        self,
        params: GetTaskStatusRequest,
        context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Read an authenticated account's application task; hide missing references."""
        account = await self._resolve_account(
            params.account, context or ToolContext(), tool_name="get_task_status"
        )
        record = await self._registry.get(params.task_id, expected_account_id=account.id)
        if record is None or task_is_expired(record):
            raise AdcpError(
                "REFERENCE_NOT_FOUND",
                message="Task reference not found",
                recovery="terminal",
                field="task_id",
            )
        return project_task(record, include_result=bool(params.include_result))

    async def list_tasks(  # type: ignore[override]
        self,
        params: ListTasksRequest,
        context: ToolContext | None = None,
    ) -> dict[str, Any] | NotImplementedResponse:
        """Reconcile tasks when the registry supports the optional list protocol."""
        if not isinstance(self._registry, ListableTaskRegistry):
            return self._not_supported("list_tasks")
        account = await self._resolve_account(
            params.account, context or ToolContext(), tool_name="list_tasks"
        )
        return await self._registry.list(
            account_id=account.id,
            filters=(
                params.filters.model_dump(mode="json", exclude_none=True)
                if params.filters
                else None
            ),
            sort=params.sort.model_dump(mode="json", exclude_none=True) if params.sort else None,
            pagination=(
                params.pagination.model_dump(mode="json", exclude_none=True)
                if params.pagination
                else None
            ),
        )

    async def get_products(  # type: ignore[override]
        self,
        params: GetProductsRequest,
        context: ToolContext | None = None,
    ) -> GetProductsResponse:
        """Invoke the platform's ``get_products`` method and apply fields projection.

        When the platform is a :class:`PlatformRouter` with per-tenant
        ``proposal_managers`` wired, the router's own ``get_products``
        method handles the proposal-side dispatch (per-tenant
        :class:`ProposalManager` lookup, refine-mode selection,
        fall-through to the tenant's :class:`DecisioningPlatform`).
        The handler delegates uniformly via
        :func:`_invoke_platform_method`; the routing decision lives
        on the router.

        When ``params.fields`` is set the framework drops unrequested product
        fields after the platform method returns, always retaining the eight
        schema-required fields.  When ``params.fields`` is ``None`` the
        response passes through unchanged.
        """
        tool_ctx = context or ToolContext()
        # Pre-adapter: validate buying_mode against the wire spec's
        # mutual-exclusion rules (refine+brief, wholesale+brief, refine
        # without refine[]).
        assert_buying_mode_consistent(params)
        # Guard (a): wholesale + push_notification_config is rejected
        # before the platform method runs — wholesale discovery is a
        # synchronous rate-card read with no async lifecycle. The
        # platform method is never invoked on this path.
        assert_discovery_push_consistent(params, mode_field="buying_mode")
        account = await self._resolve_account(params.account, tool_ctx, tool_name="get_products")
        # Guard (c) pre-dispatch: a buyer-supplied push_notification_config
        # makes the request async up front. If the account is unresolved
        # (sentinel/empty id) the eventual task_id would be unreachable —
        # reject before invoking the platform method.
        _has_push = getattr(params, "push_notification_config", None) is not None
        if _has_push:
            assert_account_resolved_for_async(None, account_id=account.id, has_push=True)
        ctx = self._build_ctx(tool_ctx, account)
        # Refine flow: when buying_mode='refine' the framework dispatches
        # to refine_get_products() (when present) and projects the result
        # into the wire response — adopters return a RefineResult and
        # framework constructs position-matched refinement_applied[].
        buying_mode_attr = getattr(params, "buying_mode", None)
        mode = (
            (
                buying_mode_attr.value
                if hasattr(buying_mode_attr, "value")
                else str(buying_mode_attr)
            )
            if buying_mode_attr is not None
            else None
        )
        if mode == "refine":
            from adcp.decisioning.types import AdcpError

            # v1.5 finalize interception (D2 + D7). When the request
            # carries a refine[i].action='finalize' AND the resolved
            # tenant has a finalize-capable manager + wired store, the
            # framework intercepts before refine_products and runs the
            # finalize lifecycle: hydrate draft → call finalize_proposal →
            # commit → project wire response. No-op when finalize isn't
            # in scope; falls through to the v1 refine path.
            finalize_response = await maybe_intercept_finalize(
                self._platform,
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            )
            if finalize_response is not None:
                return cast("GetProductsResponse", finalize_response)

            await maybe_validate_refine_proposal_refs(self._platform, params, ctx)

            if not has_refine_support(self._platform):
                raise AdcpError(
                    "INVALID_REQUEST",
                    message=(
                        "buying_mode='refine' is not supported by this "
                        "seller. The platform does not implement "
                        "refine_get_products(). Buyers should retry with "
                        "buying_mode='brief' or 'wholesale'."
                    ),
                    field="buying_mode",
                )
            refine_result = await _invoke_platform_method(
                self._platform,
                "refine_get_products",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            )
            # Two refine return shapes coexist:
            # - Direct platform.refine_get_products returns a RefineResult
            #   (typed object with per_refine_outcome) — framework projects
            #   to wire response.
            # - PlatformRouter.refine_get_products forwards to the per-tenant
            #   ProposalManager.refine_products which returns a wire-shaped
            #   GetProductsResponse directly. Skip projection in that case.
            if isinstance(refine_result, RefineResult):
                projected: GetProductsResponse = project_refine_response(
                    refine_result, params.refine or [], params
                )
                await maybe_persist_draft_after_get_products(self._platform, projected, ctx)
                return projected
            await maybe_persist_draft_after_get_products(self._platform, refine_result, ctx)
            return cast("GetProductsResponse", refine_result)
        # Resolve time_budget to a seconds deadline. _resolve_account and
        # _build_ctx are intentionally outside this try/except so their
        # AdcpErrors propagate unmodified; only the platform call is deadline-
        # wrapped.
        deadline = resolve_time_budget(params.time_budget)

        # Terminal side-effect (persist draft proposals) threaded as an
        # on_complete hook so it fires on COMPLETION in BOTH the sync and
        # handoff paths — never at submit. On the handoff path the bg task
        # awaits the adopter's coroutine, then fires this hook with the
        # terminal GetProductsResponse before registry.complete; on the
        # sync path it fires inline with the adapter's return. This mirrors
        # create_media_buy's consumption-finalize hook (handler.py
        # create_media_buy). The hook persists the raw adapter result;
        # buyer-presentation projections (property-list, pagination,
        # fields) shape only the wire response, not the stored draft.
        captured_platform = self._platform
        captured_ctx = ctx

        async def _persist_draft_hook(get_products_result: Any) -> None:
            await maybe_persist_draft_after_get_products(
                captured_platform, get_products_result, captured_ctx
            )

        # Guard (b) pre-launch: a wholesale call that hands off is rejected
        # the instant dispatch detects the TaskHandoff — before any registry
        # row, persist-draft, background coroutine, or completion webhook.
        # Belt-and-braces post-dispatch check stays below.
        pre_handoff_reject = (
            (lambda: reject_wholesale_handoff_before_launch("buying_mode"))
            if mode == "wholesale"
            else None
        )

        coro = _invoke_platform_method(
            self._platform,
            "get_products",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            on_complete=_persist_draft_hook,
            pre_handoff_reject=pre_handoff_reject,
            sync_admission=(
                self._timed_sync_get_products_admission if deadline is not None else None
            ),
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        try:
            result = await (
                asyncio.wait_for(coro, timeout=deadline) if deadline is not None else coro
            )
        except asyncio.TimeoutError:
            # Deadline expired. The platform coroutine is cancelled; for
            # sync adopters an admitted underlying thread runs to completion,
            # retaining its bounded admission permit. Saturated calls that
            # never acquired a permit were not submitted to the executor.
            tb = params.time_budget
            interval = tb.interval if tb is not None else 0
            unit_raw = tb.unit if tb is not None else None
            unit = (
                (unit_raw.value if hasattr(unit_raw, "value") else str(unit_raw))
                if unit_raw is not None
                else "unknown"
            )
            logger.warning(
                "[adcp.decisioning] get_products timed out after %ds "
                "(time_budget=%d %s); returning incomplete response. "
                "To avoid timeout cancellations, optimise get_products "
                "latency or reduce the platform's search scope. Saturated "
                "sync calls wait behind timed_sync_get_products_limit and "
                "are not submitted after their budget expires.",
                deadline,
                interval,
                unit,
            )
            # ``status`` is stated HERE and not defaulted on the class.
            # ``core/protocol-envelope.json`` has ``required: ['status']`` and
            # ``media-buy/get-products-response.json`` composes it through an
            # ``allOf``, so a timeout response without it is a document this
            # SDK's own protocol refuses -- it would be rejected by any
            # conforming peer, not merely by a test.  It never surfaced
            # upstream because their generator wrote
            # ``status: Literal['completed'] = 'completed'``, a value the
            # document states nowhere; our emitter states the field as the
            # document does, required from the nine of
            # ``enums/task-status.json``.
            #
            # ``'completed'`` is the value this branch knows to be true: the
            # deadline fired, the platform coroutine was cancelled, and this
            # return is the seller's final answer for the request.  No task is
            # handed off and no ``task_id`` is minted, so there is nothing for
            # the buyer to poll -- the task is over.  What the seller did NOT
            # finish is carried by ``incomplete[]``, which is the field the
            # spec provides for exactly that, and which
            # ``project_incomplete_response`` fills.
            # ``cache_scope`` is REQUIRED on this arm and we were not setting it.
            # ``media-buy/get-products-response.json``'s innermost ``else`` requires
            # ``['products', 'cache_scope']`` of every response that is neither
            # ``rejected`` nor ``failed``, which is this one -- and ``model_validate``
            # never enforced the document's ``if/then/else``, so the omission was
            # invisible until the tower became a status-keyed ``oneOf``
            # (``patches/9302``).  The timeout response carried no scope at all.
            #
            # ``public`` is the value this branch knows to be true rather than a
            # placeholder: ``products`` is EMPTY, so nothing account-specific is being
            # returned and there is nothing an ``account`` scope would protect.  A
            # seller that finishes the request and returns account-scoped products says
            # so on the success path; a deadline that fired before any product was
            # assembled has no account-scoped content to declare.
            return GetProductsResponse.model_validate(
                {
                    "status": "completed",
                    "cache_scope": "public",
                    **project_incomplete_response(interval=interval, unit=unit),
                }
            )
        # Post-dispatch discovery guards (run on the raw result before any
        # success-shape projection). ``result`` is either a typed
        # GetProductsResponse (sync) or the framework's submitted
        # projection dict (handoff). Both reject with
        # INVALID_REQUEST / correctable.
        #   (d) hand-rolled submitted: adopter built {'status':'submitted'}
        #       by hand instead of ctx.handoff_to_task — no registry row.
        #   (b) wholesale + handoff: wholesale MUST be synchronous. The
        #       pre-launch arm (pre_handoff_reject above) already rejected
        #       it before any task/draft/webhook side effect; this is the
        #       belt-and-braces post-dispatch check.
        # Guard (c) — async + unresolved account — is NOT re-checked here.
        # The push arm is rejected pre-dispatch above (correctable
        # field='account'); the no-push handoff arm is owned by
        # compose_caller_identity, which fails closed inside _build_ctx
        # (terminal INVALID_REQUEST) BEFORE the platform method runs, so no
        # task row is ever minted against an unresolved account. A
        # post-dispatch (c) re-check would be unreachable: reaching this
        # line means _build_ctx succeeded, i.e. the account resolved.
        reject_hand_rolled_submitted(result)
        reject_wholesale_handoff(result, mode=mode, mode_field="buying_mode")
        # Handoff path: the submitted envelope is returned verbatim, the
        # same as create_media_buy. Success-shape projections (property
        # list, pagination, fields, draft persist) apply only to the sync
        # success arm. When the buyer registered push_notification_config,
        # the terminal completion / failure webhook is delivered from the
        # background completion path in _project_handoff exactly once; with
        # no push config the buyer polls tasks/get. Either way nothing fires
        # here at submit time.
        if isinstance(result, dict) and result.get("status") == "submitted":
            return cast("GetProductsResponse", result)
        response = cast("GetProductsResponse", result)
        # AdCP 3.3: an advertised measurement_window must name a declared
        # reporting_capabilities.measurement_windows[].window_id.
        check_advertised_measurement_terms(_response_products(response))
        # Post-adapter: capability-gated property-list filter.
        response = cast(
            "GetProductsResponse",
            await maybe_apply_property_list_filter(
                params=params,
                response=response,
                fetcher=self._property_list_fetcher,
                capability_enabled=property_list_capability_enabled(self._platform),
                filter_mode=self._property_list_filter_mode,
            ),
        )
        if self._platform.capabilities.auto_paginate and params.pagination is not None:
            response = cast(
                "GetProductsResponse",
                apply_framework_pagination(
                    response,
                    params.pagination,
                    _query_hash(params),
                ),
            )
        if params.fields:
            response = _project_product_fields(response, params.fields)
        # Draft proposals are persisted by the _persist_draft_hook
        # on_complete seam (threaded above) so the same side-effect fires
        # on both the sync and handoff completion paths. The hook ran
        # inline on the sync path before this point.
        return response

    async def create_media_buy(  # type: ignore[override]
        self,
        params: CreateMediaBuyRequest,
        context: ToolContext | None = None,
    ) -> CreateMediaBuyResponse:
        from adcp.decisioning.types import AdcpError

        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            params.account, tool_ctx, tool_name="create_media_buy"
        )
        ctx = self._build_ctx(tool_ctx, account)
        # Capability resolution may await adopter code and fail validation.
        # Keep it ahead of proposal reservation so a scoped-hook failure cannot
        # strand a committed proposal in CONSUMING before on_failure exists.
        webhook_kwargs = await self._handoff_webhook_kwargs(params, tool_ctx)

        configs: dict[str, Any] = {}
        if self._config_store is not None:
            # proposal_id flows have packages=None — skip lookup, inject {}
            if params.packages:
                product_ids = list(dict.fromkeys(p.product_id for p in params.packages))
                try:
                    configs = await self._config_store.lookup_implementation_configs(
                        product_ids, ctx
                    )
                except AdcpError:
                    raise
                except Exception as exc:
                    logger.exception(
                        "[adcp.decisioning] ProductConfigStore.lookup_implementation_configs "
                        "raised for create_media_buy — translating to SERVICE_UNAVAILABLE"
                    )
                    raise AdcpError(
                        "SERVICE_UNAVAILABLE",
                        message=(
                            "implementation_config lookup failed for "
                            f"{len(product_ids)} product(s). Retry the request; "
                            "if the problem persists contact the seller."
                        ),
                        recovery="transient",
                        details=_exception_cause_details(exc),
                    ) from exc

        # v1.5: when params.proposal_id is set AND a tenant store is
        # wired, hydrate ctx.recipes from the committed proposal +
        # validate expiry / capability overlap before the adapter runs.
        # Returns the ProposalRecord (state=CONSUMING) so we can
        # finalize_consumption on success or release_consumption on
        # failure. The two-phase commit prevents the inventory
        # double-spend race that a check-then-act sequence would expose.
        proposal_record = await maybe_hydrate_recipes_for_create_media_buy(
            self._platform, params, ctx
        )

        extra: dict[str, Any] | None = (
            {"configs": configs} if self._create_media_buy_accepts_configs else None
        )

        # Build the consumption-lifecycle hooks. Used inline on the
        # sync return path AND forwarded into _project_handoff on the
        # TaskHandoff path — same closure, two firing points. Single
        # source of truth for "what to do when create_media_buy lands"
        # regardless of whether it lands now or after HITL approval.
        on_complete: Callable[[Any], Awaitable[None]] | None = None
        on_failure: Callable[[BaseException], Awaitable[None]] | None = None
        if proposal_record is not None:
            captured_record = proposal_record
            captured_ctx = ctx
            captured_platform = self._platform

            async def _finalize_consumption_hook(create_result: Any) -> None:
                # Idempotent on re-call with the same media_buy_id
                # (idempotency_key replays land here too). For the
                # handoff path the create_result is the typed
                # CreateMediaBuySuccess from the bg task, NOT the
                # Submitted envelope — _extract_media_buy_id reads .id
                # off either shape.
                media_buy_id = _extract_media_buy_id(create_result)
                if media_buy_id is not None:
                    await mark_proposal_consumed(
                        captured_platform,
                        captured_record,
                        media_buy_id=media_buy_id,
                        ctx=captured_ctx,
                    )

            async def _release_reservation_hook(_exc: BaseException) -> None:
                # Adapter raised (sync) OR handoff fn raised (HITL) OR
                # finalize_consumption raised: release the reservation
                # so the buyer can retry without PROPOSAL_NOT_COMMITTED
                # blocking them.
                await release_proposal_reservation(captured_platform, captured_record, captured_ctx)

            on_complete = _finalize_consumption_hook
            on_failure = _release_reservation_hook

        # MediaBuyStore persist hook — fires on the same on_complete seam
        # so both sync and HITL completions persist the per-package
        # ``targeting_overlay`` for later echo on ``get_media_buys``.
        # Chains with the proposal hook (if any) so both side effects run.
        if self._media_buy_store is not None:
            prior_on_complete = on_complete
            captured_store = self._media_buy_store
            captured_account_id = account.id

            async def _persist_overlay_hook(create_result: Any) -> None:
                if prior_on_complete is not None:
                    await prior_on_complete(create_result)
                await captured_store.persist_from_create(
                    captured_account_id,
                    _to_store_dict(params, patch=True),
                    _to_store_dict(create_result),
                )

            on_complete = _persist_overlay_hook

        result = await _invoke_platform_method(
            self._platform,
            "create_media_buy",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            extra_kwargs=extra,
            on_complete=on_complete,
            on_failure=on_failure,
            **webhook_kwargs,
        )
        self._maybe_auto_emit_sync_completion("create_media_buy", params, result)
        await self._reporting_subscription_write(account.id, tool_ctx)
        return cast("CreateMediaBuyResponse", result)

    async def update_media_buy(  # type: ignore[override]
        self,
        params: UpdateMediaBuyRequest,
        context: ToolContext | None = None,
    ) -> UpdateMediaBuySuccess:
        """Wire shape carries ``media_buy_id`` + the patch fields at the
        same level on ``UpdateMediaBuyRequest``. The platform method
        signature is ``update_media_buy(media_buy_id, patch, ctx)`` —
        cleaner adopter ergonomics. Arg-projection per D1.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            params.account, tool_ctx, tool_name="update_media_buy", request_params=params
        )
        ctx = self._build_ctx(tool_ctx, account)
        # v1.5: hydrate ctx.recipes from the consumed proposal via the
        # ProposalStore reverse-index. Re-validates capability overlap
        # against any packages on the patch (Resolutions §5).
        await maybe_hydrate_recipes_for_media_buy_id(
            self._platform,
            params.media_buy_id,
            ctx,
            packages=list(getattr(params, "packages", None) or []),
        )

        # MediaBuyStore merge hook — fires on the on_complete seam so the
        # patch is recorded for both sync and HITL completions. Spec:
        # ``targeting_overlay`` is echoed from the most recent
        # ``create_media_buy`` OR ``update_media_buy`` per the
        # ``get-media-buys-response`` schema.
        on_complete: Callable[[Any], Awaitable[None]] | None = None
        if self._media_buy_store is not None:
            captured_store = self._media_buy_store
            captured_account_id = account.id
            captured_media_buy_id = params.media_buy_id

            async def _merge_overlay_hook(_update_result: Any) -> None:
                await captured_store.merge_from_update(
                    captured_account_id,
                    captured_media_buy_id,
                    _to_store_dict(params, patch=True),
                )

            on_complete = _merge_overlay_hook

        result = await _invoke_platform_method(
            self._platform,
            "update_media_buy",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            arg_projector={"media_buy_id": params.media_buy_id, "patch": params},
            on_complete=on_complete,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("update_media_buy", params, result)
        await self._reporting_subscription_write(account.id, tool_ctx)
        return cast("UpdateMediaBuySuccess", result)

    # Partial creative admission is finalized at the managed completion seam,
    # before task persistence, completion webhooks, or the inline response.
    _supports_partial_creative_completion = True

    async def sync_creatives(  # type: ignore[override]
        self,
        params: SyncCreativesRequest,
        context: ToolContext | None = None,
    ) -> SyncCreativesSuccessResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(params.account, tool_ctx, tool_name="sync_creatives")
        ctx = self._build_ctx(tool_ctx, account)
        from adcp.server._creative_batch import partial_creative_batch

        batch = partial_creative_batch.get()

        async def finalize_batch(result: Any) -> None:
            if batch is not None:
                batch.merge(result)

        result = await _invoke_platform_method(
            self._platform,
            "sync_creatives",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            on_complete=finalize_batch if batch is not None else None,
            allow_workflow_handoff=batch is None,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("sync_creatives", params, result)
        return cast("SyncCreativesSuccessResponse", result)

    async def get_media_buy_delivery(  # type: ignore[override]
        self,
        params: GetMediaBuyDeliveryRequest,
        context: ToolContext | None = None,
    ) -> GetMediaBuyDeliveryResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            params.account, tool_ctx, tool_name="get_media_buy_delivery"
        )
        ctx = self._build_ctx(tool_ctx, account)
        if (
            getattr(self._platform, "_reliable_reporting_service", None) is not None
            and params.reporting_revision_id is not None
        ):
            return cast(
                "GetMediaBuyDeliveryResponse",
                await _invoke_platform_method(
                    self._platform,
                    "_get_reporting_revision_content",
                    params,
                    ctx,
                    executor=self._executor,
                    registry=self._registry,
                ),
            )
        # v1.5: hydrate ctx.recipes for the consumed proposal — adapter
        # reads ``ctx.recipes[product_id]`` for per-product delivery
        # logic. Hydrates from the first media_buy_id on the request;
        # multi-buy responses re-hydrate per call.
        media_buy_ids = list(getattr(params, "media_buy_ids", None) or [])
        first_id = str(media_buy_ids[0]) if media_buy_ids else ""
        if first_id:
            await maybe_hydrate_recipes_for_media_buy_id(self._platform, first_id, ctx)
        return cast(
            "GetMediaBuyDeliveryResponse",
            await _invoke_platform_method(
                self._platform,
                "get_media_buy_delivery",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    # ----- Optional sales tools (gated by capabilities + override) -----

    async def _invoke_reporting_method(
        self, name: str, params: Any, context: ToolContext | None
    ) -> Any:
        reporting = getattr(self._platform, "_reliable_reporting_service", None)
        if reporting is None or name not in reporting.reporting_tools:
            return self._not_supported(name)
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            params.account, tool_ctx, tool_name="_invoke_reporting_method"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return await _invoke_platform_method(
            self._platform,
            name,
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
        )

    async def _reporting_subscription_write(
        self, account_id: str | None, tool_ctx: ToolContext
    ) -> None:
        """Reconcile managed reporting subscriptions after a served write."""
        reporting = getattr(self._platform, "_reliable_reporting_service", None)
        if reporting is not None:
            await reporting._subscription_write(account_id, tool_ctx)

    async def _invoke_principal_method(
        self, name: str, params: Any, context: ToolContext | None
    ) -> Any:
        reporting = getattr(self._platform, "_reliable_reporting_service", None)
        if reporting is None or name not in reporting.reporting_tools:
            return self._not_supported(name)
        from adcp.reporting._errors import installed_reporting_call

        tool_ctx = context or ToolContext()
        await self._prime_auth_context(tool_ctx)
        return await installed_reporting_call(
            name, lambda: getattr(reporting, name)(params, tool_ctx), decisioning=True
        )

    async def get_principal(  # type: ignore[override]
        self, params: GetPrincipalRequest, context: ToolContext | None = None
    ) -> Any:
        """Served by an installed ``ReliableReportingService(subscriptions=...)``."""
        return await self._invoke_principal_method("get_principal", params, context)

    async def sync_principal(  # type: ignore[override]
        self, params: SyncPrincipalRequest, context: ToolContext | None = None
    ) -> Any:
        """Served by an installed ``ReliableReportingService(subscriptions=...)``."""
        return await self._invoke_principal_method("sync_principal", params, context)

    async def get_reporting_status(  # type: ignore[override]
        self, params: GetReportingStatusRequest, context: ToolContext | None = None
    ) -> Any:
        return await self._invoke_reporting_method("get_reporting_status", params, context)

    async def sync_reporting_status(  # type: ignore[override]
        self, params: SyncReportingStatusRequest, context: ToolContext | None = None
    ) -> Any:
        return await self._invoke_reporting_method("sync_reporting_status", params, context)

    async def sync_reporting_receipts(  # type: ignore[override]
        self, params: SyncReportingReceiptsRequest, context: ToolContext | None = None
    ) -> Any:
        return await self._invoke_reporting_method("sync_reporting_receipts", params, context)

    async def get_media_buys(  # type: ignore[override]
        self,
        params: GetMediaBuysRequest,
        context: ToolContext | None = None,
    ) -> GetMediaBuysResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(params.account, tool_ctx, tool_name="get_media_buys")
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "get_media_buys",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
        )
        # MediaBuyStore backfill — fill in ``packages[].targeting_overlay``
        # from the persisted store for sellers claiming
        # ``property-lists`` / ``collection-lists``. Packages the
        # platform already echoed are left untouched (the in-memory
        # reference impl checks ``pkg.get("targeting_overlay") is not None``
        # before injecting). Normalize to dict before the store sees it
        # so the adopter contract is consistent regardless of whether the
        # platform returned a typed Pydantic response or a dict.
        if self._media_buy_store is not None:
            result = await self._media_buy_store.backfill(account.id, _to_store_dict(result))
        return cast("GetMediaBuysResponse", result)

    async def provide_performance_feedback(  # type: ignore[override]
        self,
        params: ProvidePerformanceFeedbackRequest,
        context: ToolContext | None = None,
    ) -> ProvidePerformanceFeedbackResponse:
        """Wire request has no ``account`` field — resolve via auth only.
        Adopters in ``explicit`` resolution mode get an
        ``ACCOUNT_NOT_FOUND`` from their AccountStore unless they wire
        a derived/singleton path or extend ``AccountStore.resolve`` to
        handle the no-ref case (see python-port-v2 RFC TODO(rc.1))."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            None, tool_ctx, tool_name="provide_performance_feedback"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ProvidePerformanceFeedbackResponse",
            await _invoke_platform_method(
                self._platform,
                "provide_performance_feedback",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def list_creative_formats_legacy(  # type: ignore[override]
        self,
        params: ListCreativeFormatsRequest,
        context: ToolContext | None = None,
    ) -> ListCreativeFormatsResponse:
        """Wire request has no ``account`` field. See
        :meth:`provide_performance_feedback` for the no-ref account
        resolution caveat."""
        self._require_platform_method("list_creative_formats_legacy")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            None, tool_ctx, tool_name="list_creative_formats_legacy"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ListCreativeFormatsResponse",
            await _invoke_platform_method(
                self._platform,
                "list_creative_formats_legacy",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def list_creatives(  # type: ignore[override]
        self,
        params: ListCreativesRequest,
        context: ToolContext | None = None,
    ) -> ListCreativesResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(params.account, tool_ctx, tool_name="list_creatives")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ListCreativesResponse",
            await _invoke_platform_method(
                self._platform,
                "list_creatives",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    # ----- Account roster (AccountStoreUpsert / AccountStoreList) -----

    def _make_resolve_context(self, tool_ctx: ToolContext, tool_name: str) -> ResolveContext:
        """Build a :class:`ResolveContext` for the account-store dispatch path.
        Carries the caller's verified :class:`AuthInfo` and resolved
        :class:`BuyerAgent` (when a registry is wired) so adopter
        ``upsert`` / ``list`` impls can implement principal-keyed gates
        (e.g. spec ``BILLING_NOT_PERMITTED_FOR_AGENT``) off the same
        canonical context :meth:`AccountStore.resolve` already reads.
        """
        auth_info = self._extract_auth_info(tool_ctx)
        buyer_agent = (
            tool_ctx.metadata.get(_BUYER_AGENT_METADATA_KEY) if tool_ctx.metadata else None
        )
        from adcp.account_identity import is_provisioning_task

        return ResolveContext(
            auth_info=auth_info,
            tool_name=tool_name,
            agent=buyer_agent,
            is_provisioning=is_provisioning_task(tool_name),
        )

    async def sync_accounts(  # type: ignore[override]
        self,
        params: SyncAccountsRequest,
        context: ToolContext | None = None,
    ) -> SyncAccountsResponse | NotImplementedResponse:
        """Route ``sync_accounts`` through the account-store upsert surface.

        ``sync_accounts`` lives on the AccountStore Protocol surface,
        not on per-specialism platform methods —
        :data:`adcp.decisioning.platform_router._ACCOUNT_STORE_METHODS`
        already excludes it from per-tenant delegation. Surface
        ``OPERATION_NOT_SUPPORTED`` (via :meth:`_not_supported`) when
        the store doesn't expose either the optional full-request
        ``upsert_request`` hook or the legacy
        :class:`AccountStoreUpsert` Protocol — distinct from
        ``AttributeError`` (which is what an unguarded
        ``getattr().()`` would produce).

        ``ResolveContext`` carries the caller's :class:`AuthInfo` and
        resolved :class:`BuyerAgent` so adopter impls implementing
        principal-keyed gates (e.g. spec
        ``BILLING_NOT_PERMITTED_FOR_AGENT``) read the principal off the
        canonical context — same threading
        :meth:`AccountStore.resolve` already uses.
        """
        upsert_request = getattr(self._platform.accounts, "upsert_request", None)
        upsert = getattr(self._platform.accounts, "upsert", None)
        if not callable(upsert_request) and not callable(upsert):
            return self._not_supported("sync_accounts")
        tool_ctx = context or ToolContext()
        # Prime auth-context only — DON'T call ``_resolve_account``.
        # ``sync_accounts`` is the bootstrap tool buyers use to
        # populate an explicit-mode store; routing through the store's
        # no-ref ``resolve()`` would deadlock the bootstrap path
        # (``ACCOUNT_NOT_FOUND`` until the account exists, but the
        # account exists only after this call succeeds).
        await self._prime_auth_context(tool_ctx)
        if self._trust_grant_gate is not None:
            for declaration in getattr(params, "accounts", []) or []:
                row = (
                    declaration.model_dump(mode="json", exclude_none=True)
                    if hasattr(declaration, "model_dump")
                    else declaration
                )
                if isinstance(row, dict) and row.get("account_id"):
                    # An existing account's authority comes from seller-owned
                    # state, never from brand/operator fields beside its id.
                    await self._resolve_account(
                        {"account_id": row["account_id"]}, tool_ctx, tool_name="sync_accounts"
                    )
                    if "brand" not in row and "operator" not in row:
                        continue
                await self._trust_grant_gate.require_declaration(
                    row if isinstance(row, Mapping) else {},
                    tool_ctx.metadata.get(_BUYER_AGENT_METADATA_KEY),
                    signing_profile=self._grant_signing_profile(tool_ctx),
                    wba_revocation=self._wba_revocation(tool_ctx),
                )
        resolve_ctx = self._make_resolve_context(tool_ctx, "sync_accounts")
        if callable(upsert_request):
            result = _call_with_optional_ctx(upsert_request, params, ctx=resolve_ctx)
        else:
            assert callable(upsert)
            refs = list(getattr(params, "accounts", []) or [])
            result = _call_with_optional_ctx(upsert, refs, ctx=resolve_ctx)
        if inspect.isawaitable(result):
            result = await result
        projected = _project_sync_accounts(result)
        reporting = getattr(self._platform, "_reliable_reporting_service", None)
        if reporting is not None:
            projected = await reporting._project_accounts(projected, tool_ctx)
        await self._reporting_subscription_write(None, tool_ctx)
        return cast("SyncAccountsResponse", projected)

    async def list_accounts(  # type: ignore[override]
        self,
        params: ListAccountsRequest,
        context: ToolContext | None = None,
    ) -> ListAccountsResponse | NotImplementedResponse:
        """Route ``list_accounts`` through :meth:`AccountStore.list`.

        See :meth:`sync_accounts` for the OPERATION_NOT_SUPPORTED gate
        and ``ResolveContext`` threading rationale.
        """
        listing = getattr(self._platform.accounts, "list", None)
        if not callable(listing):
            return self._not_supported("list_accounts")
        tool_ctx = context or ToolContext()
        # Prime auth-context only — see :meth:`sync_accounts` for the
        # explicit-mode-bootstrap rationale. ``list_accounts`` is also
        # used to enumerate accounts in stores keyed solely by auth
        # principal; a no-ref ``resolve()`` is the wrong shape there.
        await self._prime_auth_context(tool_ctx)
        resolve_ctx = self._make_resolve_context(tool_ctx, "list_accounts")
        filter_dict = _build_list_accounts_filter(params)
        result = _call_with_optional_ctx(listing, filter_dict, ctx=resolve_ctx)
        if inspect.isawaitable(result):
            result = await result
        projected = _project_list_accounts(result)
        if self._account_activity is not None:
            limit = getattr(params, "webhook_activity_limit", None)
            projected = await self._account_activity.enrich(
                projected,
                context=resolve_ctx,
                include=getattr(params, "include_webhook_activity", False) is True,
                limit=50 if limit is None else limit,
            )
        else:
            from adcp.reporting.outbox.activity import omit_account_activity

            projected = omit_account_activity(projected)
        served = strip_credentials_from_wire_result("list_accounts", projected)
        version = tool_ctx.resolved_adcp_version or self._adcp_version
        if isinstance(served, dict) and not _is_adcp_32_or_newer(version):
            # Account.revision is an AdCP 3.2 field.
            for row in served.get("accounts") or ():
                if isinstance(row, dict):
                    row.pop("revision", None)
        list_requests = getattr(self._platform.accounts, "list_requests", None)
        if (
            isinstance(served, dict)
            and callable(list_requests)
            and _serves_account_requests(version)
            and (
                getattr(params, "include_requests", None) is True
                or getattr(params, "request_ids", None) is not None
                or getattr(params, "requests_pagination", None) is not None
            )
        ):
            page = _call_with_optional_ctx(list_requests, params, ctx=resolve_ctx)
            if inspect.isawaitable(page):
                page = await page
            # The rows above were scrubbed before the requests were attached;
            # a resolved request carries a full Account, so scrub them too.
            served.update(
                strip_credentials_from_wire_result(
                    "list_accounts", _project_account_requests_page(page)
                )
            )
        reporting = getattr(self._platform, "_reliable_reporting_service", None)
        if reporting is not None:
            # Managed reporting subscriptions serve the grant journal's
            # authorized_at, the value coverage uses.
            served = await reporting._project_accounts(served, tool_ctx)
        return cast("ListAccountsResponse", served)

    async def request_account(  # type: ignore[override]
        self,
        params: RequestAccountRequest,
        context: ToolContext | None = None,
    ) -> Any:
        """Route ``request_account`` to :meth:`AccountStoreRequestAccount.request_account`.

        AdCP 3.3 ``account.requests``. ``OPERATION_NOT_SUPPORTED`` when the
        store has no hook. Like ``sync_accounts``, this is a bootstrap
        task: it primes the caller's identity without resolving an
        account. The hook scopes a change to the caller.
        """
        request_account = getattr(self._platform.accounts, "request_account", None)
        if not callable(request_account):
            return self._not_supported("request_account")
        tool_ctx = context or ToolContext()
        await self._prime_auth_context(tool_ctx)
        resolve_ctx = self._make_resolve_context(tool_ctx, "request_account")
        result = _call_with_optional_ctx(request_account, params, ctx=resolve_ctx)
        if inspect.isawaitable(result):
            result = await result
        return strip_credentials_from_wire_result(
            "request_account", _project_request_account(result)
        )

    # ----- Optional-method gate -----

    def _require_platform_method(self, method_name: str) -> None:
        """Raise ``UNSUPPORTED_FEATURE`` if the adopter's platform
        doesn't implement ``method_name``.

        Used by shims for OPTIONAL Protocol methods (per
        ``_OPTIONAL_PLATFORM_METHODS``). Required methods are caught
        at server boot by ``validate_platform``; optional methods can
        legitimately be absent and need a runtime gate. Without this,
        a buyer calling an optional method on a platform that doesn't
        implement it would see ``INTERNAL_ERROR`` from the
        AttributeError wrapper in ``_invoke_platform_method`` —
        adopter contract violation, not buyer-fixable.
        """
        if not hasattr(self._platform, method_name):
            from adcp.decisioning.types import AdcpError

            raise AdcpError(
                "UNSUPPORTED_FEATURE",
                message=(
                    f"This platform doesn't implement {method_name!r}. "
                    "The method is optional on the per-specialism Protocol; "
                    "the adopter chose not to wire it."
                ),
                recovery="terminal",
            )

    # ----- CreativeBuilderPlatform / CreativeAdServerPlatform -----

    async def build_creative_legacy(  # type: ignore[override]
        self,
        params: LegacyBuildCreativeRequest,
        context: ToolContext | None = None,
    ) -> LegacyBuildCreativeResponse:
        """Build / retrieve a creative.

        The beta.5 response also admits a submitted task arm. Synchronous
        adapters retain the three ergonomic return arms from the per-specialism
        Protocol: a single :class:`CreativeManifest`, a list of
        manifests (multi-format), or a fully-shaped
        :class:`BuildCreativeSuccessResponse`. The shim projects bare
        manifests / lists to the wire envelope shape so adopters can
        return the ergonomic form (per the JS-side
        ``projectBuildCreativeReturn`` parity).

        Wire envelope per
        ``schemas/cache/media-buy/build-creative-response.json``:
        ``{creative_manifest: ...}`` (single) or
        ``{creative_manifests: [...]}`` (multi).
        """
        self._require_platform_method("build_creative_legacy")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="build_creative_legacy"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "build_creative_legacy",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            task_type="build_creative",
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        reject_hand_rolled_submitted(result, operation="build_creative")
        projected = _project_build_creative(result)
        self._maybe_auto_emit_sync_completion("build_creative", params, projected)
        return cast("LegacyBuildCreativeResponse", projected)

    async def preview_creative_legacy(  # type: ignore[override]
        self,
        params: LegacyPreviewCreativeRequest,
        context: ToolContext | None = None,
    ) -> LegacyPreviewCreativeResponse:
        """Optional on :class:`CreativeBuilderPlatform`; required on
        :class:`CreativeAdServerPlatform`. Surface
        ``UNSUPPORTED_FEATURE`` when the adopter's platform doesn't
        implement it (Builder adopters who don't render preview). Async
        handoff is accepted only when ``allow_async`` is true."""
        self._require_platform_method("preview_creative_legacy")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="preview_creative_legacy"
        )
        ctx = self._build_ctx(tool_ctx, account)

        def _reject_unrequested_async_preview() -> None:
            if getattr(params, "allow_async", False) is not True:
                from adcp.decisioning.types import AdcpError

                raise AdcpError(
                    "INVALID_REQUEST",
                    message=(
                        "preview_creative may return a task handoff only when "
                        "the request explicitly sets allow_async=true"
                    ),
                    recovery="correctable",
                    field="allow_async",
                )

        result = await _invoke_platform_method(
            self._platform,
            "preview_creative_legacy",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            task_type="preview_creative",
            pre_handoff_reject=_reject_unrequested_async_preview,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        reject_hand_rolled_submitted(result, operation="preview_creative")
        if isinstance(result, dict) and result.get("status") == "submitted":
            result = {"response_type": "submitted", **result}
        self._maybe_auto_emit_sync_completion("preview_creative", params, result)
        return cast("LegacyPreviewCreativeResponse", result)

    async def get_creative_delivery(  # type: ignore[override]
        self,
        params: GetCreativeDeliveryRequest,
        context: ToolContext | None = None,
    ) -> GetCreativeDeliveryResponse:
        """Required on :class:`CreativeAdServerPlatform` — per-creative
        delivery actuals (impressions, spend, pacing)."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="get_creative_delivery"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "get_creative_delivery",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("get_creative_delivery", params, result)
        return cast("GetCreativeDeliveryResponse", result)

    async def validate_input(  # type: ignore[override]
        self,
        params: ValidateInputRequest,
        context: ToolContext | None = None,
    ) -> ValidateInputResponse:
        """Optional creative preflight validation for beta 3 inputs."""
        self._require_platform_method("validate_input")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="validate_input"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ValidateInputResponse",
            await _invoke_platform_method(
                self._platform,
                "validate_input",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    # ----- SignalsPlatform -----

    async def get_signals(  # type: ignore[override]
        self,
        params: GetSignalsRequest,
        context: ToolContext | None = None,
    ) -> GetSignalsResponse:
        """Catalog discovery for signal-marketplace / signal-owned.

        Synchronous by default; ``discovery_mode='brief'`` MAY hand off to
        a background task (submitted / working arms — no input_required).
        ``discovery_mode='wholesale'`` MUST stay synchronous.
        """
        tool_ctx = context or ToolContext()
        # Guard (a): wholesale + push_notification_config is rejected
        # before the platform method runs. Wholesale signal discovery is a
        # synchronous catalog read with no async lifecycle.
        assert_discovery_push_consistent(params, mode_field="discovery_mode")
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="get_signals"
        )
        # Guard (c) pre-dispatch: push_notification_config makes the request
        # async up front; reject against an unresolved account before
        # _build_ctx (whose compose_caller_identity would otherwise raise a
        # less-specific terminal error on the sentinel id) and before the
        # platform method runs.
        _has_push = getattr(params, "push_notification_config", None) is not None
        if _has_push:
            assert_account_resolved_for_async(None, account_id=account.id, has_push=True)
        ctx = self._build_ctx(tool_ctx, account)
        mode = getattr(params, "discovery_mode", None)
        if mode is None:
            mode_str = None
        else:
            mode_str = mode.value if hasattr(mode, "value") else str(mode)
        # Guard (b) pre-launch: a wholesale call that hands off is rejected
        # before any registry row / background coroutine / completion
        # webhook. Belt-and-braces post-dispatch check stays below.
        pre_handoff_reject = (
            (lambda: reject_wholesale_handoff_before_launch("discovery_mode"))
            if mode_str == "wholesale"
            else None
        )
        result = await _invoke_platform_method(
            self._platform,
            "get_signals",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            pre_handoff_reject=pre_handoff_reject,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        # Post-dispatch discovery guards (mirror get_products):
        #   (d) hand-rolled submitted, (b) wholesale + handoff. Both
        #       INVALID_REQUEST / correctable. Guard (b) here is the
        #       belt-and-braces check; the pre-launch arm above already
        #       rejected a wholesale handoff before any side effect.
        # Guard (c) — async + unresolved account — is NOT re-checked here:
        # the push arm is rejected pre-dispatch above (correctable
        # field='account'), and the no-push handoff arm is owned by
        # compose_caller_identity, which fails closed terminally inside
        # _build_ctx before the platform method runs. Reaching this line
        # means the account resolved, so a post-dispatch (c) check is
        # unreachable.
        reject_hand_rolled_submitted(result)
        reject_wholesale_handoff(result, mode=mode_str, mode_field="discovery_mode")
        # On the handoff arm the terminal completion / failure webhook is
        # delivered from _project_handoff's background path when the buyer
        # registered push_notification_config; the sync auto-emit gate below
        # skips the {task_id, status} submitted projection so there is no
        # double-delivery.
        self._maybe_auto_emit_sync_completion("get_signals", params, result)
        return cast("GetSignalsResponse", result)

    async def activate_signal(  # type: ignore[override]
        self,
        params: ActivateSignalRequest,
        context: ToolContext | None = None,
    ) -> ActivateSignalSuccessResponse:
        """Provision a signal onto destination platforms."""
        self._require_platform_method("activate_signal")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="activate_signal"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "activate_signal",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("activate_signal", params, result)
        return cast("ActivateSignalSuccessResponse", result)

    # ----- AudiencePlatform -----

    async def sync_audiences(  # type: ignore[override]
        self,
        params: SyncAudiencesRequest,
        context: ToolContext | None = None,
    ) -> SyncAudiencesSuccessResponse:
        """Push audiences to the platform.

        Wire shape carries ``audiences[]`` on the request; the platform
        method signature is ``sync_audiences(audiences, ctx)`` — adopter
        ergonomic per the JS reference. Arg-projection extracts the
        list.

        Two return arms per the per-specialism Protocol: a list of
        audience-result rows (the JS-side ergonomic) or a fully-shaped
        :class:`SyncAudiencesSuccessResponse`. The shim projects the
        list arm to the wire envelope ``{audiences: [...]}`` so adopters
        can return the ergonomic form.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="sync_audiences"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "sync_audiences",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            arg_projector={"audiences": getattr(params, "audiences", []) or []},
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        projected = _project_sync_audiences(result)
        self._maybe_auto_emit_sync_completion("sync_audiences", params, projected)
        return cast("SyncAudiencesSuccessResponse", projected)

    async def sync_catalogs(  # type: ignore[override]
        self,
        params: SyncCatalogsRequest,
        context: ToolContext | None = None,
    ) -> SyncCatalogsSuccessResponse:
        """Sync product catalogs with the platform.

        The platform method receives the full :class:`SyncCatalogsRequest`
        so adopters can inspect ``req.catalogs``, ``req.delete_missing``,
        ``req.dry_run``, and ``req.validation_mode``. Discovery mode
        (``req.catalogs is None``) returns existing synced catalogs without
        modification — the platform method must handle ``req.catalogs is None``
        as a read-only path.

        Two return arms per the per-specialism Protocol: a list of
        :class:`SyncCatalogResult` rows (ergonomic form) or a fully-shaped
        :class:`SyncCatalogsSuccessResponse`. The shim projects the list arm
        to the wire envelope ``{catalogs: [...]}`` so adopters can return
        the ergonomic form.
        """
        self._require_platform_method("sync_catalogs")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="sync_catalogs"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "sync_catalogs",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        projected = _project_sync_catalogs(result)
        self._maybe_auto_emit_sync_completion("sync_catalogs", params, projected)
        return cast("SyncCatalogsSuccessResponse", projected)

    # ----- CampaignGovernancePlatform -----

    async def check_governance(  # type: ignore[override]
        self,
        params: CheckGovernanceRequest,
        context: ToolContext | None = None,
    ) -> CheckGovernanceResponse:
        """Runtime governance decision (approved / denied / conditions).

        Wire request has no ``account`` field per
        ``schemas/cache/governance/check-governance-request.json``
        (``additionalProperties: false`` — account is forbidden);
        resolve via auth only. See :meth:`provide_performance_feedback`
        for the no-ref account resolution caveat.
        """
        from adcp.governance import (
            governance_request_check_type,
            validate_governance_request,
            validate_governance_verdict,
        )

        tool_ctx = context or ToolContext()
        try:
            expected_check_type = governance_request_check_type(
                params,
                resolved_version=tool_ctx.resolved_adcp_version,
            )
            if expected_check_type is not None:
                validate_governance_request(params)
        except ValueError as exc:
            from adcp.decisioning.types import AdcpError

            raise AdcpError(
                "INVALID_REQUEST",
                message=str(exc),
                recovery="correctable",
            ) from exc
        account = await self._resolve_account(None, tool_ctx, tool_name="check_governance")
        ctx = self._build_ctx(tool_ctx, account)
        result = cast(
            "CheckGovernanceResponse",
            await _invoke_platform_method(
                self._platform,
                "check_governance",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )
        if expected_check_type is not None:
            validate_governance_verdict(result, expected_check_type=expected_check_type)
        return result

    async def sync_plans(  # type: ignore[override]
        self,
        params: SyncPlansRequest,
        context: ToolContext | None = None,
    ) -> SyncPlansResponse:
        """Plan CRUD with delta upsert into governance agent.

        Wire request has no ``account`` field per
        ``schemas/cache/governance/sync-plans-request.json``
        (``additionalProperties: false``); resolve via auth only.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="sync_plans")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "SyncPlansResponse",
            await _invoke_platform_method(
                self._platform,
                "sync_plans",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def report_plan_outcome(  # type: ignore[override]
        self,
        params: ReportPlanOutcomeRequest,
        context: ToolContext | None = None,
    ) -> ReportPlanOutcomeResponse:
        """Outcome reporting from buyers after an approved action.

        Wire request has no ``account`` field per
        ``schemas/cache/governance/report-plan-outcome-request.json``
        (``additionalProperties: false``); resolve via auth only.
        """
        from adcp.governance import validate_governance_outcome_request

        tool_ctx = context or ToolContext()
        try:
            validate_governance_outcome_request(
                params,
                allow_legacy_delivery=True,
                resolved_version=tool_ctx.resolved_adcp_version,
            )
        except ValueError as exc:
            from adcp.decisioning.types import AdcpError

            raise AdcpError(
                "INVALID_REQUEST",
                message=str(exc),
                recovery="correctable",
            ) from exc
        account = await self._resolve_account(None, tool_ctx, tool_name="report_plan_outcome")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ReportPlanOutcomeResponse",
            await _invoke_platform_method(
                self._platform,
                "report_plan_outcome",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def get_plan_audit_logs(  # type: ignore[override]
        self,
        params: GetPlanAuditLogsRequest,
        context: ToolContext | None = None,
    ) -> GetPlanAuditLogsResponse:
        """Audit log read for governance decisions + outcomes.

        Wire request has no ``account`` field per
        ``schemas/cache/governance/get-plan-audit-logs-request.json``
        (``additionalProperties: false``); resolve via auth only.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="get_plan_audit_logs")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "GetPlanAuditLogsResponse",
            await _invoke_platform_method(
                self._platform,
                "get_plan_audit_logs",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    # ----- BrandRightsPlatform -----

    async def get_brand_identity(  # type: ignore[override]
        self,
        params: GetBrandIdentityRequest,
        context: ToolContext | None = None,
    ) -> GetBrandIdentitySuccessResponse:
        """Read brand identity record (catalog + identity record).

        Wire request has no ``account`` field per
        ``schemas/cache/brand-rights/get-brand-identity-request.json``
        (``additionalProperties: false``); resolve via auth only. See
        :meth:`provide_performance_feedback` for the no-ref account
        resolution caveat.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="get_brand_identity")
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "get_brand_identity",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("get_brand_identity", params, result)
        return cast("GetBrandIdentitySuccessResponse", result)

    async def get_rights(  # type: ignore[override]
        self,
        params: GetRightsRequest,
        context: ToolContext | None = None,
    ) -> GetRightsSuccessResponse:
        """List rights matching a brand + use query.

        Wire request has no ``account`` field per
        ``schemas/cache/brand-rights/get-rights-request.json``
        (``additionalProperties: false``); resolve via auth only.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="get_rights")
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "get_rights",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("get_rights", params, result)
        return cast("GetRightsSuccessResponse", result)

    async def acquire_rights(  # type: ignore[override]
        self,
        params: AcquireRightsRequest,
        context: ToolContext | None = None,
    ) -> AcquireRightsResponse:
        """Acquire rights — 4-arm discriminated success union
        (acquired / pending / rejected / error). Rejection-as-data per
        the Protocol; the ``error`` arm covers rights-system failures
        the buyer can retry against (vs. ``AdcpError`` for adopter
        infrastructure failures).

        The beta.5 wire request may carry an explicit ``account``; preserve it
        so multi-account and governance-bound routing selects the right scope.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="acquire_rights"
        )
        ctx = self._build_ctx(tool_ctx, account)

        def _reject_handoff() -> None:
            from adcp.decisioning.types import AdcpError

            raise AdcpError(
                "INTERNAL_ERROR",
                message=(
                    "acquire_rights returned a task handoff, but its beta.5 "
                    "response schema has no Submitted arm. Return the acquired, "
                    "pending_approval, rejected, or error response inline."
                ),
                recovery="terminal",
            )

        result = await _invoke_platform_method(
            self._platform,
            "acquire_rights",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            pre_handoff_reject=_reject_handoff,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("acquire_rights", params, result)
        return cast("AcquireRightsResponse", result)

    async def update_rights(  # type: ignore[override]
        self,
        params: UpdateRightsRequest,
        context: ToolContext | None = None,
    ) -> UpdateRightsResponse:
        """Mutate an existing rights acquisition (extend term, change
        usage scope, revoke).

        The beta.5 wire request may carry an explicit ``account``; preserve it
        so governance-bound updates select the intended relationship.

        AdCP 3.2 beta.5 permits ``push_notification_config`` for later rights
        notifications, but the update response has no Submitted arm. The
        platform must therefore return the update result inline rather than a
        task or workflow handoff.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="update_rights"
        )
        ctx = self._build_ctx(tool_ctx, account)

        def _reject_handoff() -> None:
            from adcp.decisioning.types import AdcpError

            raise AdcpError(
                "INTERNAL_ERROR",
                message=(
                    "update_rights returned a task handoff, but its beta.5 "
                    "response schema has no Submitted arm. Return the success "
                    "or error response inline."
                ),
                recovery="terminal",
            )

        result = await _invoke_platform_method(
            self._platform,
            "update_rights",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            pre_handoff_reject=_reject_handoff,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("update_rights", params, result)
        return cast("UpdateRightsResponse", result)

    async def verify_brand_claim(  # type: ignore[override]
        self,
        params: VerifyBrandClaimRequest,
        context: ToolContext | None = None,
    ) -> VerifyBrandClaimResponse:
        """Optional brand claim verification for beta 3 brand agents."""
        self._require_platform_method("verify_brand_claim")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="verify_brand_claim")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "VerifyBrandClaimResponse",
            await _invoke_platform_method(
                self._platform,
                "verify_brand_claim",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def verify_brand_claims(  # type: ignore[override]
        self,
        params: VerifyBrandClaimsRequest,
        context: ToolContext | None = None,
    ) -> VerifyBrandClaimsResponseBulk:
        """Optional bulk brand claim verification for beta 3 brand agents."""
        self._require_platform_method("verify_brand_claims")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="verify_brand_claims")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "VerifyBrandClaimsResponseBulk",
            await _invoke_platform_method(
                self._platform,
                "verify_brand_claims",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    # ----- ContentStandardsPlatform -----

    async def list_content_standards(  # type: ignore[override]
        self,
        params: ListContentStandardsRequest,
        context: ToolContext | None = None,
    ) -> ListContentStandardsResponse:
        """Discover content standards published by this agent.

        Wire request has no ``account`` field per
        ``schemas/cache/content-standards/list-content-standards-request.json``;
        resolve via auth only.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="list_content_standards")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ListContentStandardsResponse",
            await _invoke_platform_method(
                self._platform,
                "list_content_standards",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def get_content_standards(  # type: ignore[override]
        self,
        params: GetContentStandardsRequest,
        context: ToolContext | None = None,
    ) -> GetContentStandardsResponse:
        """Wire request has no ``account`` field per
        ``schemas/cache/content-standards/get-content-standards-request.json``;
        resolve via auth only."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="get_content_standards")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "GetContentStandardsResponse",
            await _invoke_platform_method(
                self._platform,
                "get_content_standards",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def create_content_standards(  # type: ignore[override]
        self,
        params: CreateContentStandardsRequest,
        context: ToolContext | None = None,
    ) -> CreateContentStandardsResponse:
        """Wire request has no ``account`` field; resolve via auth only."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="create_content_standards")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "CreateContentStandardsResponse",
            await _invoke_platform_method(
                self._platform,
                "create_content_standards",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def update_content_standards(  # type: ignore[override]
        self,
        params: UpdateContentStandardsRequest,
        context: ToolContext | None = None,
    ) -> UpdateContentStandardsResponse:
        """Wire request has no ``account`` field; resolve via auth only."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="update_content_standards")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "UpdateContentStandardsResponse",
            await _invoke_platform_method(
                self._platform,
                "update_content_standards",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def calibrate_content(  # type: ignore[override]
        self,
        params: CalibrateContentRequest,
        context: ToolContext | None = None,
    ) -> CalibrateContentResponse:
        """Calibrate content against published standards.

        Wire request has no ``account`` field per
        ``schemas/cache/content-standards/calibrate-content-request.json``;
        resolve via auth only.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="calibrate_content")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "CalibrateContentResponse",
            await _invoke_platform_method(
                self._platform,
                "calibrate_content",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def validate_content_delivery(  # type: ignore[override]
        self,
        params: ValidateContentDeliveryRequest,
        context: ToolContext | None = None,
    ) -> ValidateContentDeliveryResponse:
        """Post-flight conformance check.

        Wire request has no ``account`` field per
        ``schemas/cache/content-standards/validate-content-delivery-request.json``;
        resolve via auth only.
        """
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(None, tool_ctx, tool_name="validate_content_delivery")
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ValidateContentDeliveryResponse",
            await _invoke_platform_method(
                self._platform,
                "validate_content_delivery",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def get_media_buy_artifacts(  # type: ignore[override]
        self,
        params: GetMediaBuyArtifactsRequest,
        context: ToolContext | None = None,
    ) -> GetMediaBuyArtifactsResponse:
        """Optional analyzer read — adopters without artifact archival
        surface ``UNSUPPORTED_FEATURE``."""
        self._require_platform_method("get_media_buy_artifacts")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="get_media_buy_artifacts"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "GetMediaBuyArtifactsResponse",
            await _invoke_platform_method(
                self._platform,
                "get_media_buy_artifacts",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def get_creative_features(  # type: ignore[override]
        self,
        params: GetCreativeFeaturesRequest,
        context: ToolContext | None = None,
    ) -> GetCreativeFeaturesResponse:
        """Optional analyzer read — adopters without analyzer pipelines
        surface ``UNSUPPORTED_FEATURE``."""
        self._require_platform_method("get_creative_features")
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="get_creative_features"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "GetCreativeFeaturesResponse",
            await _invoke_platform_method(
                self._platform,
                "get_creative_features",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    # ----- PropertyListsPlatform -----

    async def create_property_list(  # type: ignore[override]
        self,
        params: CreatePropertyListRequest,
        context: ToolContext | None = None,
    ) -> CreatePropertyListResponse:
        # AdCP 3.3: malformed domain identifiers reject the whole request.
        validate_property_list_identifiers(params)
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="create_property_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "create_property_list",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("create_property_list", params, result)
        return cast("CreatePropertyListResponse", result)

    async def update_property_list(  # type: ignore[override]
        self,
        params: UpdatePropertyListRequest,
        context: ToolContext | None = None,
    ) -> UpdatePropertyListResponse:
        # AdCP 3.3: malformed domain identifiers reject the whole request.
        validate_property_list_identifiers(params)
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="update_property_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "update_property_list",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("update_property_list", params, result)
        return cast("UpdatePropertyListResponse", result)

    async def get_property_list(  # type: ignore[override]
        self,
        params: GetPropertyListRequest,
        context: ToolContext | None = None,
    ) -> GetPropertyListResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="get_property_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "get_property_list",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("get_property_list", params, result)
        return cast("GetPropertyListResponse", result)

    async def list_property_lists(  # type: ignore[override]
        self,
        params: ListPropertyListsRequest,
        context: ToolContext | None = None,
    ) -> ListPropertyListsResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="list_property_lists"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "list_property_lists",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("list_property_lists", params, result)
        return cast("ListPropertyListsResponse", result)

    async def delete_property_list(  # type: ignore[override]
        self,
        params: DeletePropertyListRequest,
        context: ToolContext | None = None,
    ) -> DeletePropertyListResponse:
        """Security-critical: revokes the per-seller fetch_token and
        signals cache invalidation. Compromise-driven revocation MUST
        also trigger this path."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="delete_property_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        result = await _invoke_platform_method(
            self._platform,
            "delete_property_list",
            params,
            ctx,
            executor=self._executor,
            registry=self._registry,
            **await self._handoff_webhook_kwargs(params, tool_ctx),
        )
        self._maybe_auto_emit_sync_completion("delete_property_list", params, result)
        return cast("DeletePropertyListResponse", result)

    # ----- CollectionListsPlatform -----

    async def create_collection_list(  # type: ignore[override]
        self,
        params: CreateCollectionListRequest,
        context: ToolContext | None = None,
    ) -> CreateCollectionListResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="create_collection_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "CreateCollectionListResponse",
            await _invoke_platform_method(
                self._platform,
                "create_collection_list",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def update_collection_list(  # type: ignore[override]
        self,
        params: UpdateCollectionListRequest,
        context: ToolContext | None = None,
    ) -> UpdateCollectionListResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="update_collection_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "UpdateCollectionListResponse",
            await _invoke_platform_method(
                self._platform,
                "update_collection_list",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def get_collection_list(  # type: ignore[override]
        self,
        params: GetCollectionListRequest,
        context: ToolContext | None = None,
    ) -> GetCollectionListResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="get_collection_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "GetCollectionListResponse",
            await _invoke_platform_method(
                self._platform,
                "get_collection_list",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def list_collection_lists(  # type: ignore[override]
        self,
        params: ListCollectionListsRequest,
        context: ToolContext | None = None,
    ) -> ListCollectionListsResponse:
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="list_collection_lists"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "ListCollectionListsResponse",
            await _invoke_platform_method(
                self._platform,
                "list_collection_lists",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )

    async def delete_collection_list(  # type: ignore[override]
        self,
        params: DeleteCollectionListRequest,
        context: ToolContext | None = None,
    ) -> DeleteCollectionListResponse:
        """Security-critical: revokes the fetch_token. See
        :meth:`delete_property_list` for the same security contract."""
        tool_ctx = context or ToolContext()
        account = await self._resolve_account(
            getattr(params, "account", None), tool_ctx, tool_name="delete_collection_list"
        )
        ctx = self._build_ctx(tool_ctx, account)
        return cast(
            "DeleteCollectionListResponse",
            await _invoke_platform_method(
                self._platform,
                "delete_collection_list",
                params,
                ctx,
                executor=self._executor,
                registry=self._registry,
            ),
        )


__all__ = ["PlatformHandler"]
