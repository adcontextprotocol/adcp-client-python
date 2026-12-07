"""Response builder helpers for ADCP servers.

These functions produce correctly-shaped AdCP response dicts that match
the generated Pydantic response schemas. They reduce boilerplate and
ensure schema compliance.

Every builder here matches the field names in the corresponding
generated response type (e.g., SyncAccountsResponse uses "accounts",
SyncCreativesResponse uses "creatives").

Usage:
    from adcp.server.responses import capabilities_response, products_response

    @mcp.tool()
    async def get_adcp_capabilities():
        return capabilities_response(["media_buy"])

    @mcp.tool()
    async def get_products():
        return products_response(MY_PRODUCTS)
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from pydantic import RootModel

from adcp._version import ADCP_MAJOR_VERSION, get_supported_adcp_versions
from adcp.server.helpers import valid_actions_for_status
from adcp.types import Format


def _rfc3339_now() -> str:
    """Current UTC time as an RFC 3339 timestamp with ``Z`` suffix.

    Python's :meth:`datetime.isoformat` emits ``+00:00`` for UTC, but
    several strict schema validators in the AdCP ecosystem — notably
    the ``zod.string().datetime()`` check that the AdCP storyboard
    runner uses — reject the offset form by default. Normalizing to
    the Zulu form (``...Z``) keeps response timestamps acceptable to
    every common validator without losing precision.
    """
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


_logger = logging.getLogger("adcp.server")


def _is_adcp_31_or_newer(version: str) -> bool:
    try:
        major_text, rest = version.split(".", 1)
        release_text = rest.split("-", 1)[0].split(".", 1)[0]
        return int(major_text) > 3 or (int(major_text) == 3 and int(release_text) >= 1)
    except (AttributeError, TypeError, ValueError):
        return True


def _apply_canonical_creatives_capability(
    response: dict[str, Any],
    *,
    adcp_version: str | None = None,
) -> dict[str, Any]:
    """Apply the SDK-owned canonical-creative capability declaration.

    Canonical creative models are the native server/framework surface from
    AdCP 3.1 onward, so adopters should not have to repeat the feature flag in
    every capability declaration.  AdCP 3.0 predates the flag; remove it from
    that negotiated response rather than emitting a field its schema does not
    know.

    The helper mutates and returns ``response`` so it can be applied both by
    :func:`capabilities_response` and by the transport boundary after a custom
    ``get_adcp_capabilities`` handler has added its media-buy block.
    """
    supported_protocols = response.get("supported_protocols")
    if not isinstance(supported_protocols, list) or "media_buy" not in supported_protocols:
        return response

    if adcp_version is None:
        advertised_version = response.get("adcp_version")
        if isinstance(advertised_version, str):
            adcp_version = advertised_version
        else:
            from adcp._version import resolve_adcp_version

            adcp_version = resolve_adcp_version(None)

    media_buy = response.get("media_buy")
    if not _is_adcp_31_or_newer(adcp_version):
        if not isinstance(media_buy, dict):
            return response
        features = media_buy.get("features")
        if not isinstance(features, dict):
            return response
        features.pop("canonical_creatives", None)
        if not features:
            media_buy.pop("features", None)
        return response

    if not isinstance(media_buy, dict):
        media_buy = {}
        response["media_buy"] = media_buy
    features = media_buy.get("features")
    if not isinstance(features, dict):
        features = {}
        media_buy["features"] = features
    # Framework construction supplies the modern default, while an adopter
    # may still explicitly declare a legacy-only implementation. This mirrors
    # the TypeScript server convention and keeps compatibility examples honest.
    features.setdefault("canonical_creatives", True)
    return response


def _major_version_values(major_versions: list[Any]) -> list[int]:
    values: list[int] = []
    for version in major_versions:
        # Scalar schemas are plain ints; only a RootModel wrapper needs unwrapping (#1277).
        raw = version.root if isinstance(version, RootModel) else version
        if isinstance(raw, int):
            values.append(raw)
    return values


def _normalize_capabilities_adcp_version(
    adcp_version: str,
    supported_versions: list[str] | None,
) -> str:
    from adcp._version import normalize_to_release_precision
    from adcp.exceptions import ConfigurationError

    try:
        normalized = normalize_to_release_precision(adcp_version)
    except ValueError as exc:
        raise ConfigurationError(str(exc)) from exc

    if supported_versions is None:
        raise ConfigurationError(
            "capabilities_response(adcp_version=...) requires supported_versions "
            "when the helper cannot infer exact SDK-supported versions. Pass "
            "supported_versions with exact release values, or omit adcp_version."
        )
    if normalized not in supported_versions:
        raise ConfigurationError(
            f"adcp_version={adcp_version!r} is not included in supported_versions "
            f"({supported_versions}). Pass an adcp_version from supported_versions, "
            "or omit adcp_version."
        )
    return normalized


def _strip_none_values(value: Any) -> Any:
    """Recursively strip None-valued keys from dicts and lists.

    Applied to loose-dict items in asset-bearing response builders so that
    optional Pydantic fields (e.g. ``ImageAsset.format``) which default to
    ``None`` in Python do not appear as ``null`` on the wire.  The bundled
    JSON schemas declare those fields as non-nullable (``"type": "string"``,
    not ``["string", "null"]``), so a null value causes ``oneOf``/discriminator
    validation to fail at the buyer's schema validator.

    Pydantic model items are not passed through this function — their
    ``model_dump(exclude_none=True)`` call in :func:`_serialize` already
    handles null exclusion.
    """
    if isinstance(value, dict):
        return {k: _strip_none_values(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_strip_none_values(v) for v in value]
    return value


def _strip_write_only_fields(value: Any) -> Any:
    """Delegate response sanitization to the canonical account scrubber.

    Public response builders are an independent wire boundary: adopters can
    call them without going through the decisioning dispatcher. Keep one
    security rule set by routing every serialized value through
    :func:`adcp.decisioning.account_projection.strip_credentials_from_wire_result`
    under a credential-bearing method name.

    This covers write-only account fields, public-only ``authorization``
    projection, and code-specific error-detail sanitization. The canonical
    helper normalizes nested Pydantic models before recursing and does not
    mutate the caller's value.
    """
    from adcp.decisioning.account_projection import strip_credentials_from_wire_result

    return strip_credentials_from_wire_result("sync_accounts", value)


def _serialize(items: list[Any]) -> list[Any]:
    """Serialize a list of dicts or Pydantic models to plain dicts.

    Every item gets canonical public-response sanitization via
    :func:`_strip_write_only_fields` so
    credentials, private authorization metadata, and private error details
    can't smuggle through, followed by :func:`_strip_none_values` to
    remove ``null``-valued keys that the bundled JSON schemas declare as
    non-nullable (e.g. ``ImageAsset.format``). Pydantic models are first
    converted through ``model_dump(exclude_none=True)`` and then scrubbed.
    """
    out: list[Any] = []
    for p in items:
        if hasattr(p, "model_dump"):
            dumped = p.model_dump(mode="json", exclude_none=True)
            out.append(_strip_write_only_fields(dumped))
        elif isinstance(p, dict):
            out.append(_strip_none_values(_strip_write_only_fields(p)))
        else:
            out.append(p)
    return out


def _value(value: Any) -> Any:
    """One item, serialized the way :func:`_serialize` does a list of them.

    This was ``_canonical_value``, and the word it has lost was the legacy-identity
    screen: it compared the payload against a legacy-identity strip of itself -- the
    hand-written canonical-creative module's, deleted in this release -- and refused
    a response builder whose own document STATES ``format_id``/``format_ids`` as
    deprecated-but-present.  ``_serialize_canonical`` was that screen and nothing else on
    top of :func:`_serialize`, so it is gone rather than renamed.
    """
    return (
        value.model_dump(mode="json", exclude_none=True)
        if hasattr(value, "model_dump")
        else _strip_none_values(value)
    )


class _CanonicalResponse(dict[str, Any]):
    """Dict wire payload retaining private same-process projection sources."""

    def __init__(self, payload: dict[str, Any], *sources: Any) -> None:
        super().__init__(payload)
        self._canonical_sources = sources


def _with_canonical_sources(payload: dict[str, Any], *sources: Any) -> dict[str, Any]:
    return _CanonicalResponse(payload, *sources)


def _check_unchanged(
    unchanged: bool | None,
    items_field: str,
    items: list[Any] | None,
    wholesale_feed_version: str | None,
) -> None:
    """Reject an ``unchanged: true`` wholesale answer the schema would reject.

    ``cache_scope`` is not checked: the MCP dispatcher fills ``public`` for a
    request without an account, as it does for a full response.
    """
    if not unchanged:
        return
    if items is not None:
        raise ValueError(f"an unchanged: true response must omit {items_field}")
    if wholesale_feed_version is None:
        raise ValueError("an unchanged: true response must echo wholesale_feed_version")


# ============================================================================
# Protocol Discovery
# ============================================================================


def capabilities_response(
    supported_protocols: list[str],
    *,
    major_versions: list[int] | None = None,
    adcp_version: str | None = None,
    supported_versions: list[str] | None = None,
    build_version: str | None = None,
    sandbox: bool = True,
    features: dict[str, Any] | None = None,
    idempotency: dict[str, Any] | None = None,
    compliance_testing: dict[str, Any] | None = None,
    implementation: Any = None,
) -> dict[str, Any]:
    """Build a get_adcp_capabilities response.

    Args:
        supported_protocols: e.g. ["media_buy"], ["media_buy", "signals"].
            Valid values: media_buy, signals, governance, creative, brand,
            sponsored_intelligence. ``compliance_testing`` is NOT a protocol —
            pass it via the ``compliance_testing`` kwarg.
        major_versions: AdCP major versions. Defaults to [3]. Deprecated in
            favor of ``supported_versions`` (release-precision); both are
            emitted through 3.x for backwards compatibility.
        adcp_version: Server's pinned release this response was built
            for. Must match one of ``supported_versions`` exactly. When
            set, included on the response envelope so buyers can read what
            release the server actually served. Typically passed by
            ``ADCPServerBuilder``'s auto-capabilities handler from its
            per-instance pin.
        supported_versions: Release-precision versions this server speaks
            (e.g. ``["3.0", "3.1"]``). Authoritative for buyer-side
            release pinning per the version-negotiation RFC. When omitted,
            defaults to the SDK's stable aliases plus the exact packaged
            prerelease line when applicable.
        build_version: Optional advisory metadata — full
            VERSION.RELEASE.PATCH of the server's build (e.g.
            ``"3.1.2"``). Useful for incident triage; not part of the
            wire negotiation contract.
        sandbox: Whether this is a sandbox agent. Defaults to True.
        features: Additional feature flags.
        idempotency: Optional idempotency declaration, nested under
            ``capabilities["adcp"]["idempotency"]`` per AdCP #2315. Pass the
            output of
            :meth:`adcp.server.idempotency.IdempotencyStore.capability` here
            to declare the seller's ``replay_ttl_seconds``.
        compliance_testing: Optional top-level ``compliance_testing`` block
            to advertise compliance-testing capabilities. When provided,
            emitted as a sibling of ``adcp`` in the response.
        implementation: Optional AdCP 3.3 ``adcp.implementation`` block
            (a dict or the generated ``Implementation`` model), emitted
            verbatim. Leave it unset to let :func:`adcp.server.serve`
            self-report this SDK (see :mod:`adcp.server.implementation`); a
            declared block replaces that report.
            :func:`adcp.server.implementation.adcp_sdk_entry` builds this
            SDK's entry for a hand-written block.

    Example::

        from adcp.server.responses import capabilities_response
        from adcp.server.idempotency import IdempotencyStore, MemoryBackend

        store = IdempotencyStore(backend=MemoryBackend(), ttl_seconds=86400)
        return capabilities_response(
            ["media_buy"],
            idempotency=store.capability(),
        )
    """
    if compliance_testing is not None and not idempotency:
        _logger.warning(
            "capabilities_response: adcp.idempotency not declared. "
            "The AdCP 3.0.1 storyboard runner may downgrade to v2 mode and "
            "cascade failures across idempotency-dependent tracks. "
            "Pass idempotency={'supported': False} to declare non-support, "
            "or idempotency=store.capability() to declare support."
        )
    effective_major_versions = major_versions or [ADCP_MAJOR_VERSION]
    adcp_info: dict[str, Any] = {"major_versions": effective_major_versions}
    if supported_versions is None:
        majors = _major_version_values(effective_major_versions)
        if majors and all(major == ADCP_MAJOR_VERSION for major in majors):
            supported_versions = list(get_supported_adcp_versions())
    if supported_versions:
        adcp_info["supported_versions"] = supported_versions
    if build_version is not None:
        adcp_info["build_version"] = build_version
    if idempotency:
        adcp_info["idempotency"] = idempotency
    if implementation is not None:
        adcp_info["implementation"] = (
            implementation.model_dump(mode="json", exclude_none=True)
            if hasattr(implementation, "model_dump")
            else _strip_none_values(dict(implementation))
        )
    resp: dict[str, Any] = {
        "status": "completed",
        "adcp": adcp_info,
        "supported_protocols": supported_protocols,
        "sandbox": sandbox,
    }
    if adcp_version is not None:
        resp["adcp_version"] = _normalize_capabilities_adcp_version(
            adcp_version,
            supported_versions,
        )
    if features:
        resp["features"] = features
    if compliance_testing is not None:
        resp["compliance_testing"] = compliance_testing
    return _apply_canonical_creatives_capability(resp, adcp_version=adcp_version)


# ============================================================================
# Account Operations
# ============================================================================


def sync_accounts_response(
    accounts: list[dict[str, Any]],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a sync_accounts success response.

    Each account dict should include: account_id, brand, operator,
    action ("created"|"updated"), status ("active"|"pending_approval").

    Matches SyncAccountsResponse1 schema (field: "accounts").

    Items pass through :func:`_serialize` so loose-dict adopters who
    spread an input ``governance_agents`` (with ``authentication``)
    or ``billing_entity`` (with ``bank``) onto the response get the
    write-only credential strip.
    """
    return {"accounts": _serialize(accounts), "sandbox": sandbox}


def sync_governance_response(
    accounts: list[dict[str, Any]],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a sync_governance response.

    Each account dict should include: account, status ("synced"),
    governance_agents ([{url, categories}]).

    Items pass through :func:`_serialize` so loose-dict adopters who
    spread an input ``governance_agents`` (with ``authentication``)
    onto the response get the write-only credential strip.
    """
    return {"accounts": _serialize(accounts), "sandbox": sandbox}


# ============================================================================
# Product Catalog
# ============================================================================


def products_response(
    products: list[Any] | None = None,
    *,
    item_count: int | None = None,
    proposals: list[Any] | None = None,
    incomplete: list[Any] | None = None,
    pagination: dict[str, Any] | None = None,
    wholesale_feed_version: str | None = None,
    pricing_version: str | None = None,
    cache_scope: str | None = None,
    unchanged: bool | None = None,
    status: str = "completed",
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a get_products response.

    Matches GetProductsResponse schema, including beta 3 wholesale feed
    metadata for cache/version-aware enumeration. Pass ``cache_scope``
    explicitly for spec-valid wholesale responses; the dispatcher only infers
    ``public`` for request paths without an account.

    ``unchanged=True`` builds the conditional-read answer (see
    :func:`adcp.server.feed_version.feed_unchanged`): ``products`` must be
    omitted and ``wholesale_feed_version`` echoed, with ``cache_scope``.
    ``unchanged=False`` emits nothing — the spec forbids ``unchanged: false``.
    """
    _check_unchanged(unchanged, "products", products, wholesale_feed_version)
    serialized = _serialize(products) if products is not None else None
    resp: dict[str, Any] = {
        "status": status,
        "sandbox": sandbox,
    }
    if serialized is not None:
        resp["products"] = serialized
    if item_count is not None:
        resp["item_count"] = item_count
    elif serialized is not None:
        resp["item_count"] = len(serialized)
    if proposals is not None:
        resp["proposals"] = _serialize(proposals)
    if incomplete is not None:
        resp["incomplete"] = _serialize(incomplete)
    if pagination is not None:
        resp["pagination"] = pagination
    if wholesale_feed_version is not None:
        resp["wholesale_feed_version"] = wholesale_feed_version
    if pricing_version is not None:
        resp["pricing_version"] = pricing_version
    if cache_scope is not None:
        resp["cache_scope"] = cache_scope
    if unchanged:
        resp["unchanged"] = True
    return _with_canonical_sources(resp, products, proposals)


# ============================================================================
# Media Buy Operations
# ============================================================================

_UNSET = object()


def media_buy_response(
    media_buy_id: str,
    packages: list[Any],
    *,
    buyer_ref: str | None = None,
    status: str | None = None,
    valid_actions: list[str] | None = None,
    revision: int | None = None,
    confirmed_at: str | None | object = _UNSET,
    adcp_version: str | None = None,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a create_media_buy success response.

    Each package should include: package_id, product_id, pricing_option_id, budget.
    Matches CreateMediaBuyResponse1 (success) schema.

    Auto-populates valid_actions from status if not provided.
    Auto-sets revision to 1 and confirmed_at to now if omitted. Pass
    ``confirmed_at=None`` explicitly only on AdCP 3.1+ shapes when the
    commitment timestamp is unavailable; pre-confirmation workflows such as
    IO signing or governance review should use the submitted task envelope
    rather than a synchronous media-buy success. Treat
    ``revision`` as the optimistic-concurrency token clients pass back on
    ``update_media_buy``. Treat ``confirmed_at`` as the seller commitment
    timestamp: once a buy is confirmed, pass the original value when rebuilding
    later create/get-style media-buy objects rather than stamping the current
    lifecycle transition time.
    ``confirmed_at=None`` is only schema-valid for AdCP 3.1+ response shapes;
    when ``adcp_version="3.0"`` is requested this helper raises ``ValueError``
    rather than emitting 3.0-invalid ``null``.
    Pass ``adcp_version="3.0"`` for the 3.0 top-level lifecycle status
    shape, or an exact 3.1+ supported version for the task-envelope shape
    (``status="completed"`` plus ``media_buy_status``). When omitted, the
    dispatcher projects by the buyer's requested version.
    """
    if adcp_version is not None and not _is_adcp_31_or_newer(adcp_version) and confirmed_at is None:
        raise ValueError("confirmed_at=None is not valid for AdCP 3.0 media_buy_response")

    resp: dict[str, Any] = {
        "media_buy_id": media_buy_id,
        "packages": _serialize(packages),
        "revision": revision if revision is not None else 1,
        "sandbox": sandbox,
    }
    if confirmed_at is _UNSET:
        resp["confirmed_at"] = _rfc3339_now()
    else:
        resp["confirmed_at"] = confirmed_at
    if buyer_ref is not None:
        resp["buyer_ref"] = buyer_ref
    if status is not None:
        if adcp_version is None or _is_adcp_31_or_newer(adcp_version):
            resp["media_buy_status"] = status
        else:
            resp["status"] = status
        if valid_actions is None:
            resp["valid_actions"] = valid_actions_for_status(status)
        else:
            resp["valid_actions"] = valid_actions
    elif valid_actions is not None:
        resp["valid_actions"] = valid_actions
    if adcp_version is not None and _is_adcp_31_or_newer(adcp_version):
        resp["status"] = "completed"
    return _with_canonical_sources(resp, packages)


def media_buy_error_response(errors: list[dict[str, str]]) -> dict[str, Any]:
    """Build a create_media_buy error response.

    Each error dict: {"code": "...", "message": "..."}.
    Matches CreateMediaBuyResponse2 (error) schema.
    """
    return {"errors": errors}


def update_media_buy_response(
    media_buy_id: str,
    *,
    affected_packages: list[Any] | None = None,
    status: str | None = None,
    valid_actions: list[str] | None = None,
    revision: int | None = None,
    adcp_version: str | None = None,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build an update_media_buy success response.

    Matches UpdateMediaBuyResponse1 (success) schema.
    Auto-populates valid_actions from status if not provided. ``revision`` is
    the new optimistic-concurrency token after the update; clients should use
    it on their next mutating ``update_media_buy`` call. Current AdCP response
    shapes require ``revision``. Only explicit pre-3.1 compatibility output may
    omit it.
    Pass ``adcp_version="3.0"`` for the 3.0 top-level lifecycle status
    shape, or an exact 3.1+ supported version for the task-envelope shape
    (``status="completed"`` plus ``media_buy_status``). When omitted, the
    dispatcher projects by the buyer's requested version.
    """
    if (adcp_version is None or _is_adcp_31_or_newer(adcp_version)) and revision is None:
        raise ValueError("revision is required for AdCP 3.1+ update_media_buy_response")

    resp: dict[str, Any] = {
        "media_buy_id": media_buy_id,
        "sandbox": sandbox,
    }
    if revision is not None:
        resp["revision"] = revision
    if affected_packages is not None:
        resp["affected_packages"] = _serialize(affected_packages)
    if status is not None:
        if adcp_version is None or _is_adcp_31_or_newer(adcp_version):
            resp["media_buy_status"] = status
        else:
            resp["status"] = status
        if valid_actions is None:
            resp["valid_actions"] = valid_actions_for_status(status)
        else:
            resp["valid_actions"] = valid_actions
    elif valid_actions is not None:
        resp["valid_actions"] = valid_actions
    if adcp_version is not None and _is_adcp_31_or_newer(adcp_version):
        resp["status"] = "completed"
    return _with_canonical_sources(resp, affected_packages)


def media_buys_response(
    media_buys: list[Any],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a get_media_buys response.

    Each media buy should include: media_buy_id, status, currency, packages.
    Matches GetMediaBuysResponse schema.
    """
    return _with_canonical_sources(
        {
            "media_buys": _serialize(media_buys),
            "sandbox": sandbox,
            "status": "completed",
        },
        media_buys,
    )


def delivery_response(
    media_buy_deliveries: list[dict[str, Any]],
    *,
    reporting_period: dict[str, str] | None = None,
    currency: str = "USD",
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a get_media_buy_delivery response.

    Each media_buy_delivery should include:
        media_buy_id, status, totals (impressions, spend, etc.), by_package.

    Matches GetMediaBuyDeliveryResponse schema.

    Args:
        media_buy_deliveries: Array of delivery data per media buy.
        reporting_period: {"start": ISO timestamp, "end": ISO timestamp}.
            Defaults to current timestamp for both.
        currency: ISO 4217 currency code.
        sandbox: Whether this is simulated data.
    """
    now = _rfc3339_now()
    return _with_canonical_sources(
        {
            "reporting_period": reporting_period or {"start": now, "end": now},
            "media_buy_deliveries": _value(media_buy_deliveries),
            "currency": currency,
            "sandbox": sandbox,
        },
        media_buy_deliveries,
    )


# ============================================================================
# Creative Operations
# ============================================================================


def legacy_creative_formats_response(
    formats: list[Any],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build the explicit legacy-only list_creative_formats response.

    Each format should include: format_id ({agent_url, id}), name.
    Matches ListCreativeFormatsResponse schema.
    """
    return {
        "formats": _serialize(formats),
        "sandbox": sandbox,
    }


def sync_creatives_response(
    creatives: list[dict[str, Any]],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a sync_creatives success response.

    Each creative dict should include: creative_id, action ("created"|"updated").
    Optionally: status ("processing"|"pending_review"|"approved"|"rejected"|"archived").
    Matches SyncCreativesResponse1 schema (field: "creatives").
    """
    return _with_canonical_sources(
        {"creatives": _serialize(creatives), "sandbox": sandbox}, creatives
    )


def list_creatives_response(
    creatives: list[Any],
    *,
    format_declarations: list[Format] | None = None,
    pagination: dict[str, Any] | None = None,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a list_creatives response.

    Each creative should include: creative_id, name, format_kind, status.
    Matches ListCreativesResponse schema.

    Timestamp defaults: every Creative item in the spec requires
    ``created_date`` and ``updated_date`` (ISO 8601 UTC). For any dict
    item that omits either field, this helper fills it with the current
    UTC timestamp via :func:`_rfc3339_now` (Zulu suffix, RFC 3339).
    Both fields default to the same value when neither is provided,
    which matches the intuitive meaning for a freshly-listed item.
    Explicit caller-provided values are always preserved. Pydantic
    model items are passed through ``_serialize`` unchanged — callers
    using typed Creative models should set timestamps on the model.

    ``format_declarations`` supplies canonical declarations as private,
    same-process compatibility evidence. They are never emitted in the
    response payload, but allow the server boundary to resolve a creative's
    ``format_option_ref`` back to its exact captured legacy tuple when serving
    an explicitly negotiated legacy dialect.
    """
    now = _rfc3339_now()
    filled: list[Any] = []
    for item in creatives:
        if isinstance(item, dict):
            has_created = "created_date" in item and item["created_date"] is not None
            has_updated = "updated_date" in item and item["updated_date"] is not None
            if has_created and has_updated:
                filled.append(item)
                continue
            patched = dict(item)
            if not has_created:
                patched["created_date"] = now
            if not has_updated:
                patched["updated_date"] = now
            filled.append(patched)
        else:
            filled.append(item)

    count = len(filled)
    return _with_canonical_sources(
        {
            "creatives": _serialize(filled),
            "pagination": pagination or {"total_count": count, "has_more": False},
            "query_summary": {"total_results": count, "total_matching": count, "returned": count},
            "sandbox": sandbox,
        },
        creatives,
        format_declarations,
    )


def preview_creative_response(
    previews: list[dict[str, Any]],
    *,
    expires_at: str | None = None,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a preview_creative single response.

    Each preview should include:
        preview_id, input ({format_kind, name, assets}),
        renders ([{render_id, output_format, preview_url, role, dimensions}]).

    Matches PreviewCreativeResponse1 (single) schema.
    """
    return {
        "response_type": "single",
        "previews": _serialize(previews),
        "expires_at": expires_at or "2099-12-31T23:59:59Z",
        "sandbox": sandbox,
    }


def build_creative_response(
    creative_manifest: dict[str, Any] | list[dict[str, Any]],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a build_creative success response.

    Accepts either a single manifest dict or a list of manifests.
    Each manifest should include: format_kind, name, assets.

    Single manifest matches BuildCreativeResponse1.
    List matches BuildCreativeResponse3 (multi-format).
    """
    # ``core/creative-manifest.json``'s own class.  It was the hand-written
    # canonical-creative module's ``CreativeManifest``, which subclassed this one and
    # suppressed its ``format_id`` -- a field the document STATES, typed here as
    # ``FormatReferenceStructuredObject | None``.
    from adcp.types.core import CreativeManifest

    # A ``None`` in a dict handed to this builder means "not supplied" (the
    # builder's contract); it is not a wire ``null``, which a validated dict
    # would otherwise carry through (#1615).
    if isinstance(creative_manifest, list):
        validated_manifests = [
            CreativeManifest.model_validate(_strip_none_values(item)) for item in creative_manifest
        ]
        return {
            "creative_manifests": _serialize(validated_manifests),
            "sandbox": sandbox,
        }
    validated_manifest = CreativeManifest.model_validate(_strip_none_values(creative_manifest))
    return {
        "creative_manifest": _value(validated_manifest),
        "sandbox": sandbox,
    }


# ============================================================================
# Signal Operations
# ============================================================================


def signals_response(
    signals: list[Any] | None = None,
    *,
    incomplete: list[Any] | None = None,
    pagination: dict[str, Any] | None = None,
    wholesale_feed_version: str | None = None,
    pricing_version: str | None = None,
    cache_scope: str | None = None,
    unchanged: bool | None = None,
    status: str = "completed",
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a get_signals response.

    Each signal should include: signal_agent_segment_id, name, description,
    signal_type, data_provider, coverage_percentage, deployments, pricing_options, signal_id.
    Matches GetSignalsResponse schema, including beta 3 wholesale feed
    metadata for cache/version-aware enumeration. Pass ``cache_scope``
    explicitly for spec-valid wholesale responses; the dispatcher only infers
    ``public`` for request paths without an account. ``unchanged`` follows
    :func:`products_response`.
    """
    _check_unchanged(unchanged, "signals", signals, wholesale_feed_version)
    resp: dict[str, Any] = {"status": status, "sandbox": sandbox}
    if signals is not None:
        resp["signals"] = _serialize(signals)
    if incomplete is not None:
        resp["incomplete"] = _serialize(incomplete)
    if pagination is not None:
        resp["pagination"] = pagination
    if wholesale_feed_version is not None:
        resp["wholesale_feed_version"] = wholesale_feed_version
    if pricing_version is not None:
        resp["pricing_version"] = pricing_version
    if cache_scope is not None:
        resp["cache_scope"] = cache_scope
    if unchanged:
        resp["unchanged"] = True
    return resp


def activate_signal_response(
    deployments: list[dict[str, Any]],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build an activate_signal success response.

    Each deployment should include: type, is_live, activation_key.
    For platform: platform, account.
    For agent: agent_url.
    Matches ActivateSignalResponse1 (success) schema.
    """
    return {
        "deployments": deployments,
        "sandbox": sandbox,
    }


# ============================================================================
# Event & Catalog Operations
# ============================================================================


def log_event_response(
    events_received: int,
    events_processed: int,
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a log_event success response.

    Matches LogEventResponse1 (success) schema.
    """
    return {
        "events_received": events_received,
        "events_processed": events_processed,
        "sandbox": sandbox,
    }


def sync_catalogs_response(
    catalogs: list[dict[str, Any]],
    *,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Build a sync_catalogs success response.

    Each catalog should include: catalog_id, action, item_count, items_approved.
    Matches SyncCatalogsResponse1 (success) schema.
    """
    return {
        "catalogs": catalogs,
        "sandbox": sandbox,
    }


# ============================================================================
# Submitted tasks
# ============================================================================

#: Tasks whose AdCP 3.3 ``submitted`` envelope carries ``expected_confirmation_at``.
#: ``refine_proposals`` carries it only for a finalize-only or extend_hold-only
#: request; sellers SHOULD NOT send it on revise requests.
EXPECTED_CONFIRMATION_TASKS: frozenset[str] = frozenset(
    {"create_media_buy", "buy_products", "accept_proposal", "refine_proposals"}
)


def format_expected_confirmation_at(value: datetime | str) -> str:
    """Normalize an ``expected_confirmation_at`` estimate to an RFC 3339 UTC string.

    Accepts a timezone-aware :class:`~datetime.datetime` or an RFC 3339
    string with an offset. A naive datetime or an offset-less string is
    refused: the estimate must name an instant. A time in the past is
    allowed (the spec says sellers SHOULD NOT send one) and logged.
    """
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("expected_confirmation_at must be an RFC 3339 date-time") from exc
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise TypeError("expected_confirmation_at must be a datetime or an RFC 3339 string")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("expected_confirmation_at must carry a timezone")
    parsed = parsed.astimezone(timezone.utc)
    if parsed < datetime.now(timezone.utc):
        _logger.warning("expected_confirmation_at %s is in the past", parsed.isoformat())
    return parsed.isoformat().replace("+00:00", "Z")


def submitted_response(
    task_id: str,
    *,
    expected_confirmation_at: datetime | str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    """Build a ``submitted`` task envelope.

    ``expected_confirmation_at`` (AdCP 3.3) is the seller's estimate of when
    it will confirm, for confirmation that waits on a scheduled event such as
    a booking round or a review window. It is valid on ``create_media_buy``,
    ``buy_products``, ``accept_proposal`` and finalize-only or
    extend_hold-only ``refine_proposals``. Sellers SHOULD set it when they
    know that event. The dispatcher drops it for a ``buy_products``,
    ``accept_proposal`` or ``refine_proposals`` caller below 3.3, recording a
    conversion loss; ``create_media_buy`` keeps it for every release, whose
    submitted envelope is open.

    Decisioning platforms pass the same value to
    ``ctx.handoff_to_task(fn, expected_confirmation_at=...)`` or
    ``ctx.handoff_to_workflow(...)`` instead.
    """
    if not task_id:
        raise ValueError("task_id must be non-empty")
    response: dict[str, Any] = {"status": "submitted", "task_id": task_id}
    if expected_confirmation_at is not None:
        response["expected_confirmation_at"] = format_expected_confirmation_at(
            expected_confirmation_at
        )
    if message is not None:
        response["message"] = message
    return response


# ============================================================================
# Generic Helpers
# ============================================================================


def error_response(code: str, message: str) -> dict[str, Any]:
    """Build a single AdCP error object (not a full error response).

    .. deprecated::
        Use ``adcp_error()`` from ``adcp.server.helpers`` instead.
        It returns a properly wrapped ``{"errors": [...]}`` response with
        auto-recovery classification. This function returns an unwrapped
        single error dict ``{"code": ..., "message": ...}`` which is not
        a valid ADCP error response on its own.
    """
    return {"code": code, "message": message}
