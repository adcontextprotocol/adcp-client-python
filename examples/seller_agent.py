#!/usr/bin/env python3
"""Reference ADCPHandler seller agent.

A complete, runnable seller for the AdCP media_buy_seller storyboard
(9 steps, all core tools). Used as the reference for the seller,
generative-seller, and retail-media skills.

Run:
    python examples/seller_agent.py

Validate:
    npx -y -p @adcp/client adcp storyboard run \\
        http://localhost:3001/mcp media_buy_seller --json
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal
from typing import Any, ClassVar

from adcp import (
    ActionAvailabilityStatus,
    Creative,
    Format,
    Product,
    assess_update_media_buy_actions,
    project_available_actions,
)
from adcp.canonical_formats import (
    CanonicalFormatLegacyResolutionContext,
    LegacyFormatConversionContext,
    migrated_format_option_id,
)
from adcp.decisioning import assert_media_buy_transition
from adcp.server import (
    INSECURE_ALLOW_ALL,
    ADCPHandler,
    adcp_error,
    cancel_media_buy_response,
    serve,
)
from adcp.server.helpers import valid_actions_for_status
from adcp.server.responses import (
    capabilities_response,
    delivery_response,
    legacy_creative_formats_response,
    list_creatives_response,
    media_buy_response,
    media_buys_response,
    products_response,
    sync_accounts_response,
    sync_creatives_response,
    sync_governance_response,
    update_media_buy_response,
)
from adcp.server.test_controller import TestControllerError, TestControllerStore

PORT = int(os.environ.get("ADCP_PORT") or os.environ.get("PORT") or 3001)
AGENT_URL = f"http://localhost:{PORT}/mcp"
LEGACY_FORMAT_OWNER = "https://creative.adcontextprotocol.org/"
_DEMO_LEGACY_FORMAT_OWNERS = {
    LEGACY_FORMAT_OWNER.rstrip("/"),
    "https://your-platform.example.com",
}


def _adapt_demo_legacy_governance(tool: str, params: dict[str, Any]) -> dict[str, Any]:
    """Acknowledge the demo's existing account-wide mock registration policy.

    This example has never enforced governance categories. Real sellers must
    retain the SDK's unsupported-feature rejection when old category scoping
    cannot be represented by the current account-wide governance contract.
    """
    from adcp._version import normalize_to_release_precision
    from adcp.validation import validate_request

    if tool != "sync_governance" or params.get("adcp_major_version", 3) != 3:
        return params
    version = params.get("adcp_version")
    if version is not None:
        if not isinstance(version, str):
            return params
        try:
            if normalize_to_release_precision(version) != "3.0":
                return params
        except ValueError:
            return params
    if not validate_request(tool, params, version="3.0").valid:
        return params
    entries = params.get("accounts") or []
    # Multiple old agents cannot be collapsed into the current single-agent
    # binding. Keep those requests on the normal rejection path.
    if any(len(entry.get("governance_agents") or []) != 1 for entry in entries):
        return params
    if not any("categories" in entry["governance_agents"][0] for entry in entries):
        return params
    adapted = deepcopy(params)
    for entry in adapted["accounts"]:
        entry["governance_agents"][0].pop("categories", None)
    logging.getLogger(__name__).warning(
        "DemoSeller uses account-wide mock governance registrations and does not apply "
        "legacy category scope"
    )
    return adapted


DEMO_PRE_VALIDATION_HOOKS = {"sync_governance": _adapt_demo_legacy_governance}

# Spec-valid values for ``Product.channels`` (the canonical
# ``MediaChannelSchema`` enum from schemas/cache/enums/channels.json).
# Storyboard fixtures occasionally seed legacy channel names ("video")
# that aren't in the enum; ``seed_product`` filters incoming fixture
# channels against this set so the demo seller doesn't echo invalid
# values back through ``get_products`` and trip strict response
# validation.
_VALID_CHANNELS: frozenset[str] = frozenset(
    {
        "display",
        "olv",
        "social",
        "search",
        "ctv",
        "linear_tv",
        "radio",
        "streaming_audio",
        "podcast",
        "dooh",
        "ooh",
        "print",
        "cinema",
        "email",
        "gaming",
        "retail_media",
        "influencer",
        "affiliate",
        "product_placement",
        "sponsored_intelligence",
    }
)

accounts: dict[str, dict[str, Any]] = {}
media_buys: dict[str, dict[str, Any]] = {}
creatives: dict[str, dict[str, Any]] = {}
open_impairments: dict[tuple[str, str], dict[str, Any]] = {}
proposals: dict[str, dict[str, Any]] = {}
# Used when no account_id is present; single-tenant demo shortcut.
# Real sellers must scope directives and tasks by account_id.
_DEFAULT_ACCOUNT_ID = "__default__"

# Test-controller state (force_*/seed_* scenarios only)
plans: dict[str, dict[str, Any]] = {}
# Seeded creative formats keyed by the string format ID the storyboard supplies.
# list_creative_formats merges these in so storyboard references resolve.
seeded_creative_formats: dict[str, dict[str, Any]] = {}
# Explicit application-owned compatibility routes learned while upgrading
# legacy requests. This state is intentionally separate from canonical models.
legacy_routes_by_option_id: dict[str, dict[str, Any]] = {}


def _now_z() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _package_creative_ids(pkg: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    for assignment in pkg.get("creative_assignments") or []:
        if isinstance(assignment, dict) and assignment.get("creative_id"):
            ids.append(str(assignment["creative_id"]))
    for creative in pkg.get("creatives") or []:
        if isinstance(creative, dict) and creative.get("creative_id"):
            ids.append(str(creative["creative_id"]))
    return list(dict.fromkeys(ids))


def _health_fields_for_media_buy(media_buy_id: str | None, mb: dict[str, Any]) -> dict[str, Any]:
    impaired_packages: dict[str, list[str]] = {}
    for pkg in mb.get("packages", []):
        package_id = pkg.get("package_id")
        if not package_id:
            continue
        creative_ids = _package_creative_ids(pkg)
        if not creative_ids:
            continue
        if any(
            creatives.get(creative_id, {}).get("status") in {"approved", "active"}
            for creative_id in creative_ids
        ):
            continue
        for creative_id in creative_ids:
            creative_status = creatives.get(creative_id, {}).get("status")
            if creative_status in {"rejected"}:
                package_ids = impaired_packages.setdefault(creative_id, [])
                if package_id not in package_ids:
                    package_ids.append(package_id)
    media_buy_key = media_buy_id or "__anonymous__"
    active_keys = {(media_buy_key, creative_id) for creative_id in impaired_packages}
    for key in [
        key for key in open_impairments if key[0] == media_buy_key and key not in active_keys
    ]:
        del open_impairments[key]

    impairments: list[dict[str, Any]] = []
    for creative_id, package_ids in impaired_packages.items():
        creative = creatives.get(creative_id, {})
        key = (media_buy_key, creative_id)
        if key not in open_impairments:
            open_impairments[key] = {
                "impairment_id": f"imp-{uuid.uuid4().hex[:8]}",
                "observed_at": creative.get("status_changed_at") or _now_z(),
            }
        impairment = open_impairments[key]
        impairments.append(
            {
                "impairment_id": impairment["impairment_id"],
                "resource_type": "creative",
                "resource_id": creative_id,
                "package_ids": package_ids,
                "transition": {"from": "approved", "to": "rejected"},
                "reason_code": "content_rejected",
                "reason": "Creative is no longer approved for delivery.",
                "observed_at": impairment["observed_at"],
                "remediation": "Assign an approved replacement creative.",
            }
        )
    if impairments:
        return {"health": "impaired", "impairments": impairments}
    return {"health": "ok", "impairments": []}


# Single-shot directives registered by force_create_media_buy_arm; keyed by account_id.
pending_directives: dict[str, dict[str, Any]] = {}
# Tasks registered when create_media_buy consumes a 'submitted' directive; keyed by task_id.
pending_task_completions: dict[str, dict[str, Any]] = {}


def _image_format_options(
    *,
    format_option_id: str,
    display_name: str,
    v1_format_id: str,
    width: int,
    height: int,
) -> list[dict[str, Any]]:
    """Build a v2 ``format_options[]`` entry pointing back at a v1 ``format_id``.

    Dual-emit pattern: this reference seller publishes the v1
    ``Product.format_ids[]`` for 3.0 buyers and the v2
    ``Product.format_options[]`` for 3.1 buyers. The two carry the
    same underlying format; the v2 declaration's ``v1_format_ref``
    asserts the pairing so SDKs running the v2 → v1 projection (see
    ``adcp.canonical_formats.project_product_to_v1``) round-trip
    format_ids back to the v1 emit.

    Adopters reading this file as a template SHOULD prefer
    publishing both shapes for the duration of the 3.0 → 3.1
    migration window; the storyboard runner exercises both paths
    against this reference.
    """
    return [
        {
            "format_kind": "image",
            "format_option_id": format_option_id,
            "display_name": display_name,
            "v1_format_ref": [{"agent_url": LEGACY_FORMAT_OWNER, "id": v1_format_id}],
            "params": {
                "sizes": [{"width": width, "height": height}],
                "asset_source": "buyer_uploaded",
                "ssl_required": True,
                "image_formats": ["jpg", "png", "gif"],
            },
        }
    ]


def _seeded_format_options(
    *,
    product_id: str,
    name: str,
    format_ids: list[Any],
) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []
    for i, fmt in enumerate(format_ids):
        if not isinstance(fmt, dict):
            continue
        v1_format_id = fmt.get("id") or "display_300x250"
        v1_agent_url = fmt.get("agent_url") or LEGACY_FORMAT_OWNER
        option_id = f"storyboard_{product_id}_{i}"
        display_name = f"{name} - {v1_format_id}"
        if "video" in v1_format_id:
            options.append(
                {
                    "format_kind": "video_hosted",
                    "format_option_id": option_id,
                    "display_name": display_name,
                    "v1_format_ref": [{"agent_url": v1_agent_url, "id": v1_format_id}],
                    "params": {},
                }
            )
            continue

        width, height = (970, 250) if "970x250" in v1_format_id else (300, 250)
        option = _image_format_options(
            format_option_id=option_id,
            display_name=display_name,
            v1_format_id=v1_format_id,
            width=width,
            height=height,
        )[0]
        option["v1_format_ref"][0]["agent_url"] = v1_agent_url
        options.append(option)
    if options:
        return options
    return _image_format_options(
        format_option_id=f"storyboard_{product_id}_0",
        display_name=f"{name} - display_300x250",
        v1_format_id="display_300x250",
        width=300,
        height=250,
    )


def _canonical_product(product: dict[str, Any]) -> Product:
    """Validate a catalog record at the canonical SDK boundary.

    The example keeps the original legacy tuple beside each declaration in its
    in-memory catalog so it can demonstrate negotiated 3.0/3.1 delivery.  A
    ``Format`` captures that tuple as private compatibility state; the primary
    ``Product`` dump therefore remains canonical while the server can still
    project the response for a legacy caller in the same process.
    """

    payload = dict(product)
    payload.pop("format_ids", None)
    payload["format_options"] = [
        option if isinstance(option, Format) else Format.model_validate(option)
        for option in payload.get("format_options") or []
    ]

    placements: list[Any] = []
    for placement in payload.get("placements") or []:
        if not isinstance(placement, dict):
            placements.append(placement)
            continue
        canonical_placement = dict(placement)
        canonical_placement.pop("format_ids", None)
        if canonical_placement.get("format_options"):
            canonical_placement["format_options"] = [
                option if isinstance(option, Format) else Format.model_validate(option)
                for option in canonical_placement["format_options"]
            ]
        placements.append(canonical_placement)
    if placements:
        payload["placements"] = placements

    return Product.model_validate(payload)


def _legacy_format_converter(context: LegacyFormatConversionContext) -> dict[str, Any] | None:
    """Upgrade formats explicitly owned by this demo's legacy catalog."""

    ref = context.format_id
    if str(ref.agent_url).rstrip("/") not in _DEMO_LEGACY_FORMAT_OWNERS:
        return None
    option_id = migrated_format_option_id(ref)
    legacy_routes_by_option_id[option_id] = ref.model_dump(mode="json", exclude_none=True)
    if "video" in ref.id:
        return {"format_kind": "video_hosted", "params": {}}
    return {"format_kind": "image", "params": {}}


def _legacy_ref_for_option_id(option_id: str) -> dict[str, Any] | None:
    """Resolve an option only from captured request or catalog evidence."""

    captured = legacy_routes_by_option_id.get(option_id)
    if captured is not None:
        return dict(captured)
    for product in PRODUCTS:
        for option in product.get("format_options") or []:
            if not isinstance(option, dict):
                continue
            for raw_ref in option.get("v1_format_ref") or []:
                if isinstance(raw_ref, dict) and migrated_format_option_id(raw_ref) == option_id:
                    return dict(raw_ref)
    return None


def _canonical_format_legacy_resolver(
    context: CanonicalFormatLegacyResolutionContext,
) -> list[dict[str, Any]] | None:
    option_id = context.declaration.format_option_id
    if option_id is None:
        return None
    legacy_ref = _legacy_ref_for_option_id(option_id)
    return [legacy_ref] if legacy_ref is not None else None


def _canonical_listed_creative(
    creative_id: str,
    creative: dict[str, Any],
) -> tuple[Creative, Format]:
    """Return a canonical listed creative plus its explicit legacy route.

    This demo owns the default ``display_300x250`` mapping used when a seeded
    creative omits a format.  It is compatibility data supplied by the
    application, not a reverse inference by the SDK.
    """

    payload = dict(creative)
    supplied_ref = payload.get("format_option_ref")
    supplied_option_id = (
        supplied_ref.get("format_option_id") if isinstance(supplied_ref, dict) else None
    )
    legacy_value = payload.pop("format_id", None)
    if isinstance(legacy_value, dict):
        legacy_ref = {
            "agent_url": legacy_value.get("agent_url") or LEGACY_FORMAT_OWNER,
            "id": legacy_value.get("id") or "display_300x250",
        }
    elif isinstance(legacy_value, str):
        legacy_ref = {"agent_url": LEGACY_FORMAT_OWNER, "id": legacy_value}
    else:
        legacy_ref = (
            _legacy_ref_for_option_id(supplied_option_id)
            if isinstance(supplied_option_id, str)
            else None
        )
        legacy_ref = legacy_ref or {
            "agent_url": LEGACY_FORMAT_OWNER,
            "id": "display_300x250",
        }

    payload.setdefault("creative_id", creative_id)
    payload.setdefault("name", creative_id)
    payload.setdefault("status", "approved")
    payload.setdefault("created_date", payload.get("status_changed_at") or _now_z())
    payload.setdefault("updated_date", payload.get("status_changed_at") or _now_z())
    payload.setdefault("format_kind", "image")

    if isinstance(supplied_ref, dict) and isinstance(supplied_ref.get("format_option_id"), str):
        option_id = supplied_ref["format_option_id"]
        option_ref = dict(supplied_ref)
    else:
        option_id = migrated_format_option_id(legacy_ref)
        option_ref = {
            "scope": "publisher",
            "publisher_domain": "example.com",
            "format_option_id": option_id,
        }
        payload["format_option_ref"] = option_ref

    declaration_data: dict[str, Any] = {
        "format_option_id": option_id,
        "format_kind": payload["format_kind"],
        "params": payload.get("params") if isinstance(payload.get("params"), dict) else {},
        "v1_format_ref": [legacy_ref],
    }
    if option_ref.get("scope") == "publisher":
        declaration_data["publisher_domain"] = option_ref.get("publisher_domain") or "example.com"

    return Creative.model_validate(payload), Format.model_validate(declaration_data)


def _allowed_actions_for_packages(packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    products_by_id = {p.get("product_id"): p for p in PRODUCTS}
    actions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for package in packages:
        product = products_by_id.get(package.get("product_id")) or {}
        for action in product.get("allowed_actions") or []:
            if not isinstance(action, dict):
                continue
            action_id = action.get("action")
            if not action_id or action_id in seen:
                continue
            seen.add(action_id)
            actions.append(action)
    return actions


def _resolve_available_actions(
    packages: list[dict[str, Any]],
    status: str,
) -> list[dict[str, Any]]:
    available: list[dict[str, Any]] = []
    for action in _allowed_actions_for_packages(packages):
        allowed_statuses = action.get("allowed_statuses")
        if allowed_statuses and status not in allowed_statuses:
            continue
        modes = action.get("modes") or []
        if not modes:
            continue
        item: dict[str, Any] = {
            "action": action["action"],
            "mode": modes[0],
        }
        for field in ("sla", "terms_ref"):
            if action.get(field) is not None:
                item[field] = action[field]
        available.append(item)
    return available


def _change_terms_for_buy(media_buy: dict[str, Any]) -> list[dict[str, Any]] | None:
    proposal = media_buy.get("accepted_proposal")
    if not isinstance(proposal, dict):
        return None
    commercial_terms = proposal.get("commercial_terms")
    if not isinstance(commercial_terms, dict) or "change_terms" not in commercial_terms:
        return None
    change_terms = commercial_terms.get("change_terms")
    return change_terms if isinstance(change_terms, list) else []


def _available_actions_for_buy(media_buy: dict[str, Any]) -> list[dict[str, Any]]:
    change_terms = _change_terms_for_buy(media_buy)
    if change_terms is not None:
        return project_available_actions(change_terms, media_buy["status"]).to_wire()
    return _resolve_available_actions(media_buy.get("packages", []), media_buy["status"])


def _attempted_action_for_update(
    params: dict[str, Any],
    mb: dict[str, Any],
) -> str | None:
    if params.get("canceled") is True:
        return "cancel"
    if params.get("paused") is True:
        return "pause"
    if params.get("paused") is False:
        return "resume"
    if params.get("end_time") is not None:
        return "extend_flight"

    existing_by_id = {p.get("package_id"): p for p in mb.get("packages", [])}
    for pkg_update in params.get("packages") or []:
        pkg_id = pkg_update.get("package_id")
        current = existing_by_id.get(pkg_id) if pkg_id else None
        if not current or pkg_update.get("budget") is None:
            continue
        current_budget = current.get("budget") or 0
        new_budget = pkg_update["budget"]
        if new_budget > current_budget:
            return "increase_budget"
        if new_budget < current_budget:
            return "decrease_budget"
    return None


def _action_not_allowed_response(
    *,
    attempted_action: str,
    reason: str,
    currently_available_actions: list[dict[str, Any]],
    compact: bool = False,
) -> dict[str, Any]:
    recovery = (
        "terminal"
        if reason in {"not_supported_on_product", "not_supported_on_buy"}
        else "correctable"
    )
    response: dict[str, Any] = {
        "errors": [
            {
                "code": "ACTION_NOT_ALLOWED",
                "message": f"Action '{attempted_action}' is not currently available",
                "recovery": recovery,
                "details": {
                    "attempted_action": attempted_action,
                    "reason": reason,
                    "currently_available_actions": currently_available_actions,
                },
            }
        ]
    }
    if compact:
        response["status"] = "failed"
    return response


def _requote_required_response(
    *,
    field: str,
    change_term_id: str,
    constraint: str,
) -> dict[str, Any]:
    return {
        "status": "failed",
        "errors": [
            {
                "code": "REQUOTE_REQUIRED",
                "message": "Requested change exceeds the accepted commercial envelope",
                "recovery": "correctable",
                "details": {
                    "envelope_field": field,
                    "change_term_id": change_term_id,
                    "constraint": constraint,
                },
            }
        ],
    }


_SUPPORTED_PRODUCT_FILTERS = {
    "channels",
    "delivery_type",
    "exclusivity",
    "pricing_currencies",
    "pricing_structures",
    "is_fixed_price",
    "format_kinds",
    "required_metrics",
}


def _products_for_request(params: dict[str, Any]) -> list[dict[str, Any]]:
    filters = params.get("filters") or {}
    products = []
    for original in PRODUCTS:
        product = deepcopy(original)
        if any(
            filters.get(field) is not None and product.get(field) != filters[field]
            for field in ("delivery_type", "exclusivity")
        ):
            continue
        if filters.get("channels") and not set(filters["channels"]).intersection(
            product.get("channels", [])
        ):
            continue
        if filters.get("format_kinds") and not any(
            option.get("format_kind") in filters["format_kinds"]
            for option in product.get("format_options", [])
        ):
            continue
        available_metrics = set(
            product.get("reporting_capabilities", {}).get("available_metrics", [])
        )
        if "viewability" in available_metrics:
            available_metrics.update(
                {
                    "viewable_rate",
                    "viewable_impressions",
                    "measurable_impressions",
                    "viewed_seconds",
                }
            )
        if "quartile_data" in available_metrics:
            available_metrics.update({"quartile_25", "quartile_50", "quartile_75", "quartile_100"})
        if not set(filters.get("required_metrics", [])).issubset(available_metrics):
            continue
        options = []
        for option in product.get("pricing_options", []):
            structure = (
                "contingent"
                if option.get("pricing_model") == "revenue_share"
                else "fixed" if option.get("fixed_price") is not None else "auction"
            )
            if (
                filters.get("pricing_currencies")
                and option.get("currency") not in filters["pricing_currencies"]
            ):
                continue
            if filters.get("pricing_structures") and structure not in filters["pricing_structures"]:
                continue
            if "is_fixed_price" in filters and structure != (
                "fixed" if filters["is_fixed_price"] else "auction"
            ):
                continue
            options.append(option)
        if not options:
            continue
        product["pricing_options"] = options
        products.append(product)
    brief = str(params.get("brief") or "").lower()
    if not brief:
        return products

    matches: list[dict[str, Any]] = []
    rest: list[dict[str, Any]] = []
    for product in products:
        product_id = str(product.get("product_id") or "")
        product_key = product_id.replace("-", " ").replace("_", " ").lower()
        product_name = str(product.get("name") or "").lower()
        if (product_key and product_key in brief) or (product_name and product_name in brief):
            matches.append(product)
        else:
            rest.append(product)
    if not matches:
        return products
    return matches + rest


def _package_budget_total(packages: list[dict[str, Any]]) -> Decimal:
    return sum((Decimal(str(pkg.get("budget") or 0)) for pkg in packages), Decimal(0))


def _delivery_totals(events: list[dict[str, Any]]) -> dict[str, Any]:
    totals: dict[str, Any] = {
        "spend": float(sum((Decimal(str(event.get("spend", 0))) for event in events), Decimal(0))),
    }
    # AdCP 3.3: an impression count nobody measured is absent, never zero.
    for metric in ("impressions", "clicks", "conversions"):
        if any(metric in event for event in events):
            totals[metric] = sum(event.get(metric, 0) for event in events)
    views = [event["viewability"] for event in events if event.get("viewability")]
    # AdCP 3.3: viewability reported under more than one standard has no flat
    # total; one row is one (metric, qualifier) key.
    if views and len({view.get("standard") for view in views}) == 1:
        measurable = sum(view.get("measurable_impressions", 0) for view in views)
        viewable = sum(view.get("viewable_impressions", 0) for view in views)
        totals["viewability"] = {
            "measurable_impressions": measurable,
            "viewable_impressions": viewable,
        }
        if measurable:
            totals["viewability"]["viewable_rate"] = viewable / measurable
        timed = [view for view in views if "viewed_seconds" in view]
        weight = sum(view.get("measurable_impressions", 0) for view in timed)
        if weight:
            totals["viewability"]["viewed_seconds"] = (
                sum(
                    view["viewed_seconds"] * view.get("measurable_impressions", 0) for view in timed
                )
                / weight
            )
        standards = {view.get("standard") for view in views}
        if len(standards) == 1 and None not in standards:
            totals["viewability"]["standard"] = views[0]["standard"]
    return totals


def _split_delivery(totals: dict[str, Any], weights: list[Decimal]) -> list[dict[str, Any]]:
    """Allocate sandbox traffic deterministically, preserving additive totals."""
    denominator = sum(weights, Decimal(0))
    if not denominator:
        weights = [Decimal(1)] * len(weights)
        denominator = Decimal(len(weights))
    results: list[dict[str, Any]] = [{} for _ in weights]
    for metric in ("impressions", "clicks", "conversions", "spend"):
        if metric not in totals:
            continue
        amount = Decimal(str(totals[metric]))
        allocated = Decimal(0)
        quantum = Decimal("0.01") if metric == "spend" else Decimal(1)
        for index, weight in enumerate(weights):
            value = (
                amount - allocated
                if index == len(weights) - 1
                else (amount * weight / denominator).quantize(quantum, rounding=ROUND_DOWN)
            )
            results[index][metric] = float(value) if metric == "spend" else int(value)
            allocated += value
    return results


def _serves_impressionless_rows(context: Any) -> bool:
    """Whether the caller's release (AdCP 3.3+) allows rows without ``impressions``.

    Below 3.3 a dimensional row with no impression count is omitted, never
    sent as ``impressions: 0``.
    """
    version = getattr(context, "resolved_adcp_version", None)
    if not version:
        return True
    major, _, rest = str(version).partition(".")
    minor = rest.split(".", 1)[0].split("-", 1)[0]
    return not (major.isdigit() and minor.isdigit()) or (int(major), int(minor)) >= (3, 3)


#: (reporting_dimensions key, product reporting flag, by_package field) for the
#: AdCP 3.3 breakdowns the sandbox serves from controller-injected rows only.
_INJECTED_BREAKDOWNS = (
    ("property", "supports_property_breakdown", "by_property"),
    ("installment_property", "supports_installment_property_breakdown", "by_installment_property"),
)


def _injected_breakdown(
    rows: list[dict[str, Any]], request: dict[str, Any], field: str
) -> dict[str, Any]:
    """Sort, then limit, exactly the injected rows; never infer delivery."""
    sort_by = request.get("sort_by", "spend")
    direction = request.get("sort_direction", "desc")
    if not any(sort_by in row for row in rows):
        sort_by, direction = "spend", "desc"
    ordered = sorted(rows, key=lambda row: row.get(sort_by, 0), reverse=direction == "desc")
    limit = request.get("limit", len(ordered))
    return {
        field: deepcopy(ordered[:limit]),
        f"{field}_truncated": len(ordered) > limit,
        f"{field}_suppressed": False,
        f"{field}_sorted_by": sort_by,
        f"{field}_sort_direction": direction,
    }


def _narrow_metrics(metrics: dict[str, Any], requested: list[str] | None) -> dict[str, Any]:
    if not requested:
        return metrics
    narrowed = {
        key: value for key, value in metrics.items() if key in {"impressions", "spend", *requested}
    }
    viewability = metrics.get("viewability", {})
    if "viewability" not in requested:
        leaves = {key: value for key, value in viewability.items() if key in requested}
        if leaves:
            narrowed["viewability"] = leaves
    return narrowed


PRODUCTS: list[dict[str, Any]] = [
    {
        "product_id": "premium-homepage",
        "name": "Homepage Takeover",
        "description": "Full-page homepage placement with 100% SOV",
        "delivery_type": "guaranteed",
        "publisher_properties": [{"publisher_domain": "example.com", "selection_type": "all"}],
        "format_ids": [{"agent_url": LEGACY_FORMAT_OWNER, "id": "display_970x250"}],
        "format_options": _image_format_options(
            format_option_id="example_billboard_970x250",
            display_name="Example.com Homepage — Billboard",
            v1_format_id="display_970x250",
            width=970,
            height=250,
        ),
        "pricing_options": [
            {
                "pricing_option_id": "po-cpm-homepage",
                "pricing_model": "cpm",
                "fixed_price": 15.00,
                "currency": "USD",
            }
        ],
        "reporting_capabilities": {
            "available_metrics": ["impressions", "spend", "clicks", "ctr"],
            "available_reporting_frequencies": ["hourly", "daily"],
            "date_range_support": "date_range",
            "supports_webhooks": False,
            "expected_delay_minutes": 60,
            "timezone": "UTC",
        },
        "delivery_measurement": {"provider": "internal"},
    },
    {
        "product_id": "run-of-site",
        "name": "Run of Site Display",
        "description": "300x250 display ads across example.com",
        "delivery_type": "non_guaranteed",
        "publisher_properties": [{"publisher_domain": "example.com", "selection_type": "all"}],
        "format_ids": [{"agent_url": LEGACY_FORMAT_OWNER, "id": "display_300x250"}],
        "format_options": _image_format_options(
            format_option_id="example_mrec_300x250",
            display_name="Example.com RoS — MREC",
            v1_format_id="display_300x250",
            width=300,
            height=250,
        ),
        "pricing_options": [
            {
                "pricing_option_id": "po-cpm-ros",
                "pricing_model": "cpm",
                "fixed_price": 5.00,
                "currency": "USD",
            }
        ],
        "reporting_capabilities": {
            "available_metrics": ["impressions", "spend", "clicks", "ctr"],
            "available_reporting_frequencies": ["hourly", "daily"],
            "date_range_support": "date_range",
            "supports_webhooks": False,
            "expected_delay_minutes": 60,
            "timezone": "UTC",
        },
        "delivery_measurement": {"provider": "internal"},
    },
    # Storyboard test fixtures referenced by @adcp/client compliance YAMLs.
    # The runner's media_buy_seller suite expects these product IDs to be
    # discoverable without an explicit seed_product call.
    {
        "product_id": "outdoor_display_q2",
        "name": "Outdoor Display Q2",
        "description": "Outdoor display inventory for Q2 storyboards",
        "delivery_type": "non_guaranteed",
        "publisher_properties": [{"publisher_domain": "example.com", "selection_type": "all"}],
        "format_ids": [{"agent_url": LEGACY_FORMAT_OWNER, "id": "display_300x250"}],
        "format_options": _image_format_options(
            format_option_id="storyboard_outdoor_display_300x250",
            display_name="Outdoor Display Q2 — MREC",
            v1_format_id="display_300x250",
            width=300,
            height=250,
        ),
        "pricing_options": [
            {
                "pricing_option_id": "cpm_standard",
                "pricing_model": "cpm",
                "fixed_price": 5.00,
                "currency": "USD",
            }
        ],
        "reporting_capabilities": {
            "available_metrics": ["impressions", "spend", "clicks", "ctr"],
            "available_reporting_frequencies": ["hourly", "daily"],
            "date_range_support": "date_range",
            "supports_webhooks": False,
            "expected_delay_minutes": 60,
            "timezone": "UTC",
        },
        "delivery_measurement": {"provider": "internal"},
    },
    {
        "product_id": "outdoor_video_q2",
        "name": "Outdoor Video Q2",
        "description": "Outdoor video inventory for Q2 storyboards",
        "delivery_type": "non_guaranteed",
        "publisher_properties": [{"publisher_domain": "example.com", "selection_type": "all"}],
        "format_ids": [{"agent_url": LEGACY_FORMAT_OWNER, "id": "display_300x250"}],
        "format_options": _image_format_options(
            format_option_id="storyboard_outdoor_video_300x250",
            display_name="Outdoor Video Q2 — MREC fallback",
            v1_format_id="display_300x250",
            width=300,
            height=250,
        ),
        "pricing_options": [
            {
                "pricing_option_id": "cpm_standard",
                "pricing_model": "cpm",
                "fixed_price": 8.00,
                "currency": "USD",
            }
        ],
        "reporting_capabilities": {
            "available_metrics": ["impressions", "spend", "clicks", "ctr"],
            "available_reporting_frequencies": ["hourly", "daily"],
            "date_range_support": "date_range",
            "supports_webhooks": False,
            "expected_delay_minutes": 60,
            "timezone": "UTC",
        },
        "delivery_measurement": {"provider": "internal"},
    },
    {
        "product_id": "sports_preroll_q2",
        "name": "Sports Preroll Q2",
        "description": "Sports preroll video inventory for Q2 storyboards",
        "delivery_type": "guaranteed",
        "publisher_properties": [{"publisher_domain": "example.com", "selection_type": "all"}],
        "format_ids": [{"agent_url": LEGACY_FORMAT_OWNER, "id": "display_970x250"}],
        "format_options": _image_format_options(
            format_option_id="storyboard_sports_preroll_970x250",
            display_name="Sports Preroll Q2 — Billboard",
            v1_format_id="display_970x250",
            width=970,
            height=250,
        ),
        "pricing_options": [
            {
                "pricing_option_id": "cpm_guaranteed",
                "pricing_model": "cpm",
                "fixed_price": 25.00,
                "currency": "USD",
            }
        ],
        "reporting_capabilities": {
            "available_metrics": ["impressions", "spend", "clicks", "ctr"],
            "available_reporting_frequencies": ["hourly", "daily"],
            "date_range_support": "date_range",
            "supports_webhooks": False,
            "expected_delay_minutes": 60,
            "timezone": "UTC",
        },
        "delivery_measurement": {"provider": "internal"},
    },
    {
        "product_id": "lifestyle_display_q2",
        "name": "Lifestyle Display Q2",
        "description": "Lifestyle display inventory for Q2 storyboards",
        "delivery_type": "non_guaranteed",
        "publisher_properties": [{"publisher_domain": "example.com", "selection_type": "all"}],
        "format_ids": [{"agent_url": LEGACY_FORMAT_OWNER, "id": "display_300x250"}],
        "format_options": _image_format_options(
            format_option_id="storyboard_lifestyle_display_300x250",
            display_name="Lifestyle Display Q2 — MREC",
            v1_format_id="display_300x250",
            width=300,
            height=250,
        ),
        "pricing_options": [
            {
                "pricing_option_id": "cpm_standard",
                "pricing_model": "cpm",
                "fixed_price": 6.00,
                "currency": "USD",
            }
        ],
        "reporting_capabilities": {
            "available_metrics": ["impressions", "spend", "clicks", "ctr"],
            "available_reporting_frequencies": ["hourly", "daily"],
            "date_range_support": "date_range",
            "supports_webhooks": False,
            "expected_delay_minutes": 60,
            "timezone": "UTC",
        },
        "delivery_measurement": {"provider": "internal"},
    },
]


class DemoSeller(ADCPHandler):
    #: The tools this seller actually serves. Without it, a handler that
    #: subclasses ``ADCPHandler`` directly inherits the full 78-tool universe
    #: and relies on the framework's override detection to narrow it — which
    #: works, but leaves the declared surface implicit and warns at startup.
    #: Declaring it registers the class with the tool-discovery registry, so
    #: ``tools/list`` is a statement of intent rather than a byproduct of
    #: which methods happen to exist. The framework adds the always-on
    #: protocol/discovery tools (``get_adcp_capabilities``) on top.
    #:
    #: One consequence worth knowing before copying this: declaring it also
    #: registers ``DemoSeller`` as a tool-discovery base, so a subclass of
    #: *this* class is measured against it and advertises only what it
    #: overrides itself. Subclass ``ADCPHandler`` and declare your own set
    #: rather than subclassing a concrete seller.
    advertised_tools: ClassVar[set[str]] = {
        "control_media_buy",
        "create_media_buy",
        "get_media_buy_delivery",
        "get_media_buys",
        "get_products",
        "list_creative_formats",
        "list_creatives",
        "list_products",
        "sync_accounts",
        "sync_creatives",
        "sync_governance",
        "update_media_buy",
    }

    legacy_format_converter = staticmethod(_legacy_format_converter)
    canonical_format_legacy_resolver = staticmethod(_canonical_format_legacy_resolver)

    async def get_adcp_capabilities(
        self, params: dict[str, Any], context: Any = None
    ) -> dict[str, Any]:
        response = capabilities_response(
            ["media_buy"],
            idempotency={"supported": False},
            compliance_testing={
                # AdCP 3.0.1's capabilities-response schema constrains this
                # enum to the original six scenarios. The new force_* and
                # seed_* scenarios (added to comply-test-controller-request
                # in 3.0.1) live on the dynamic list_scenarios response and
                # are reported there — not advertised here. Once the
                # capabilities schema's enum catches up, the rest land too.
                # force_session_status is schema-allowed even for media_buy
                # sellers; DemoStore provides a stub so list_scenarios
                # includes it and the storyboard runner's controller
                # detection check succeeds.
                "scenarios": [
                    "force_account_status",
                    "force_media_buy_status",
                    "force_creative_status",
                    "force_session_status",
                    "simulate_delivery",
                    "simulate_budget_spend",
                ],
            },
        )
        response["account"] = {
            "require_operator_auth": False,
            "supported_billing": ["operator", "advertiser", "agent"],
            "required_for_products": False,
            "account_financials": False,
            "sandbox": True,
        }
        response["media_buy"] = {
            "supported_pricing_models": ["cpm"],
            "buying_modes": ["brief", "wholesale", "refine"],
            "lifecycle_tools": ["list_products"],
            # Native responses use canonical formats; the explicit converters
            # above retain the negotiated AdCP 3.0 compatibility wire.
            "features": {
                "canonical_creatives": True,
                # AdCP 3.3: products that set the matching reporting flag
                # return these breakdowns from controller-injected rows.
                "supports_property_breakdown": True,
                "supports_installment_property_breakdown": True,
            },
            "creative_sync": True,
            "reporting": True,
            "cancellation": True,
        }
        return response

    async def sync_accounts(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        results = []
        for acct in params.get("accounts", []):
            account_id = f"acct-{uuid.uuid4().hex[:8]}"
            accounts[account_id] = {
                "status": "active",
                "brand": acct.get("brand"),
                "operator": acct.get("operator"),
            }
            results.append(
                {
                    "account_id": account_id,
                    "brand": acct.get("brand"),
                    "operator": acct.get("operator"),
                    "action": "created",
                    "status": "active",
                    "account_scope": "operator_brand",
                }
            )
        return sync_accounts_response(results)

    async def sync_governance(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        results = []
        for entry in params.get("accounts", []):
            acct_ref = entry.get("account", {})
            agents = entry.get("governance_agents", [])
            results.append(
                {
                    "account": acct_ref,
                    "status": "synced",
                    "governance_agents": [{"url": a.get("url")} for a in agents],
                }
            )
        return sync_governance_response(results)

    async def get_products(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        unsupported = set(params.get("filters") or {}) - _SUPPORTED_PRODUCT_FILTERS
        if unsupported:
            field = sorted(unsupported)[0]
            return adcp_error(
                "UNSUPPORTED_FEATURE",
                f"Unsupported product filters: {', '.join(sorted(unsupported))}",
                field=f"filters.{field}",
                suggestion="Use the filters listed in this demo's _SUPPORTED_PRODUCT_FILTERS",
            )
        products = _products_for_request(params)
        canonical_products = [_canonical_product(product) for product in products]
        if params.get("buying_mode") == "refine" and params.get("proposal") and products:
            proposal = params.get("proposal", {}) or {}
            proposal_id = proposal.get("proposal_id") or f"prop-{uuid.uuid4().hex[:8]}"
            incoming_packages = proposal.get("packages", []) or []
            proposals[proposal_id] = {
                "status": "draft",
                "packages": incoming_packages,
            }
            # proposal.json requires: proposal_id, name, allocations (minItems: 1).
            # Each allocation requires product_id + allocation_percentage (sum to 100).
            if incoming_packages:
                even_split = round(100 / len(incoming_packages), 2)
                allocations = [
                    {
                        "product_id": p["product_id"],
                        "allocation_percentage": even_split,
                    }
                    for p in incoming_packages
                ]
            else:
                allocations = [
                    {
                        "product_id": products[0]["product_id"],
                        "allocation_percentage": 100.0,
                    }
                ]
            return products_response(
                canonical_products,
                cache_scope="public",
                proposals=[
                    {
                        "proposal_id": proposal_id,
                        "name": proposal.get("name", "Draft proposal"),
                        "proposal_status": "draft",
                        "allocations": allocations,
                    }
                ],
            )
        return products_response(canonical_products, cache_scope="public")

    async def list_products(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        criteria = params.get("criteria") or {}
        unsupported = set(criteria) - {"product_ids", "offer_filters", "outcome_target"}
        if unsupported:
            return adcp_error(
                "UNSUPPORTED_FEATURE",
                "Unsupported catalog criteria",
                field=f"criteria.{sorted(unsupported)[0]}",
            )
        # outcome_target is explicitly inert on list_products.
        response = await self.get_products({"filters": criteria.get("offer_filters", {})})
        if response.get("errors"):
            return response
        products = response["products"]
        if "product_ids" in criteria:
            products = [p for p in products if p["product_id"] in criteria["product_ids"]]
        # Compact discovery omits the deprecated get_products-only fields.
        #
        # AND THE V1 LINK, BECAUSE THIS DOCUMENT IS THE ONE THAT LEAVES IT OUT.
        # `media-buy/list-products-response.json` answers through
        # `core/canonical-product.json` into `core/canonical-format-option.json`, whose own
        # description is "Compact canonical creative-format declaration. Legacy named-format
        # links are intentionally absent" -- `additionalProperties: false` and no
        # `v1_format_ref` among its 16 properties. `core/product-format-declaration.json`,
        # which `get_products` answers through, STATES `v1_format_ref` and this seller
        # dual-emits it on purpose (`_image_format_options`). One field, two documents,
        # opposite verdicts: it stays on the get_products declaration and goes from the
        # compact one, which is what makes this a projection and not a deletion.
        for product in products:
            product.pop("property_targeting_allowed", None)
            for option in product.get("pricing_options", []):
                option.pop("max_bid", None)
            for option in product.get("format_options", []):
                option.pop("v1_format_ref", None)
        feed_version = hashlib.sha256(json.dumps(products, sort_keys=True).encode()).hexdigest()
        if params.get("cursor") is None and params.get("if_feed_version") == feed_version:
            return {"outcome": "unchanged", "feed_version": feed_version, "cache_scope": "public"}
        try:
            offset = int(params.get("cursor", "0"))
            if offset < 0 or offset > len(products):
                raise ValueError("cursor out of range")
        except (TypeError, ValueError):
            return adcp_error("INVALID_REQUEST", "Invalid catalog cursor", field="cursor")
        limit = params.get("max_results", len(products))
        fields = set(params["fields"]) | {"product_id", "name"} if params.get("fields") else None
        page = [
            {
                key: value
                for key, value in product.items()
                if key != "delivery_measurement" and (fields is None or key in fields)
            }
            for product in products[offset : offset + limit]
        ]
        result: dict[str, Any] = {
            "outcome": "listed",
            "products": page,
            "feed_version": feed_version,
            "cache_scope": "public",
        }
        if offset + limit < len(products):
            result["next_cursor"] = str(offset + limit)
        return result

    async def create_media_buy(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        account_id = (params.get("account") or {}).get("account_id") or _DEFAULT_ACCOUNT_ID
        directive = pending_directives.pop(account_id, None)
        if directive:
            arm = directive.get("arm")
            if arm == "input-required":
                # CreateMediaBuyInputRequired shape per AdCP spec.
                return {"reason": "APPROVAL_REQUIRED"}
            if arm == "submitted":
                # CreateMediaBuyResponse (submitted-task envelope) per AdCP spec.
                task_id = directive.get("task_id")
                if task_id:
                    pending_task_completions[task_id] = {
                        "state": "submitted",
                        "account_id": account_id,
                    }
                resp: dict[str, Any] = {"status": "submitted"}
                if task_id:
                    resp["task_id"] = task_id
                if directive.get("message"):
                    resp["message"] = directive["message"]
                return resp

        if not params.get("packages"):
            return adcp_error(
                "INVALID_REQUEST",
                "At least one package required",
                field="packages",
            )

        if (params.get("budget_allocation") or {}).get("mode") == "seller_optimized":
            return adcp_error(
                "UNSUPPORTED_FEATURE",
                "This demo supports fixed package budgets",
                field="budget_allocation",
            )

        valid_ids = {p["product_id"] for p in PRODUCTS}
        packages = []
        for pkg in params["packages"]:
            product_id = pkg.get("product_id")
            if product_id not in valid_ids:
                return adcp_error(
                    "PRODUCT_NOT_FOUND",
                    f"Product '{product_id}' not found",
                    field="product_id",
                    suggestion="Use get_products to discover available products",
                )
            # Reject aggressive measurement_terms. The compliance runner
            # sends max_variance_percent=0 with a c30 window (unworkable)
            # on the rejection path, then retries with c7 + 10% variance
            # (and possibly a third-party vendor — vendor identity is
            # buyer's choice, not the seller's). Defensive coercion —
            # storyboard fixtures occasionally send measurement_terms as
            # a string or other non-dict shape; treat that as "no terms"
            # rather than crashing.
            raw_terms = pkg.get("measurement_terms")
            pkg_terms = raw_terms if isinstance(raw_terms, dict) else {}
            raw_billing = pkg_terms.get("billing_measurement")
            billing = raw_billing if isinstance(raw_billing, dict) else {}
            window = billing.get("measurement_window")
            variance = billing.get("max_variance_percent")
            if (variance is not None and variance < 5) or (
                window is not None and window not in ("c3", "c7")
            ):
                return adcp_error(
                    "TERMS_REJECTED",
                    "Measurement terms unworkable: variance must be >=5%, "
                    "measurement_window must be c3 or c7.",
                    field="measurement_terms",
                    recovery="correctable",
                )

            built_pkg: dict[str, Any] = {
                "package_id": f"pkg-{uuid.uuid4().hex[:8]}",
                "product_id": product_id,
                "pricing_option_id": pkg.get("pricing_option_id"),
                "budget": pkg.get("budget"),
            }
            # Persist caller-supplied package fields the runner expects to
            # round-trip on get_media_buys (targeting_overlay) or to drive
            # status transitions (creative_assignments, creatives,
            # measurement_terms).
            for field in (
                "targeting_overlay",
                "creative_assignments",
                "creatives",
                "measurement_terms",
                "context",
            ):
                if pkg.get(field) is not None:
                    built_pkg[field] = deepcopy(pkg[field]) if field == "context" else pkg[field]
            packages.append(built_pkg)

        if params.get("total_budget") is not None:
            total = params["total_budget"]
            if total["currency"] != "USD" or Decimal(str(total["amount"])) != _package_budget_total(
                packages
            ):
                return adcp_error(
                    "VALIDATION_ERROR",
                    "total_budget must match the USD package budget sum",
                    field="total_budget",
                )

        has_creatives = any(
            pkg.get("creative_assignments") or pkg.get("creatives") for pkg in params["packages"]
        )
        status = "active" if has_creatives else "pending_creatives"
        available_actions = _resolve_available_actions(packages, status)

        mb_id = f"mb-{uuid.uuid4().hex[:8]}"
        confirmed_at = _now_z()
        media_buys[mb_id] = {
            "status": status,
            "currency": "USD",
            "packages": packages,
            "confirmed_at": confirmed_at,
            "revision": 1,
            "available_actions": available_actions,
        }
        if params.get("context") is not None:
            media_buys[mb_id]["context"] = deepcopy(params["context"])
        # Pull valid_actions from the SDK's authoritative state machine —
        # tracks any future spec churn without manual list maintenance.
        resp = media_buy_response(
            mb_id,
            packages,
            status=status,
            revision=1,
            confirmed_at=confirmed_at,
            valid_actions=valid_actions_for_status(status) or None,
        )
        if available_actions:
            resp["available_actions"] = available_actions
        resp["total_budget"] = float(_package_budget_total(packages))
        return resp

    async def get_media_buys(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        requested_ids = params.get("media_buy_ids")
        status_filter = params.get("status_filter", ["active"] if requested_ids is None else None)
        statuses = {status_filter} if isinstance(status_filter, str) else set(status_filter or [])
        results = []
        for mb_id, mb in media_buys.items():
            if requested_ids is not None and mb_id not in requested_ids:
                continue
            if statuses and mb["status"] not in statuses:
                continue
            total_budget = float(_package_budget_total(mb.get("packages", [])))
            result = {
                "media_buy_id": mb_id,
                "status": mb["status"],
                "confirmed_at": mb.get("confirmed_at") or _now_z(),
                "revision": mb.get("revision", 1),
                "currency": mb.get("currency", "USD"),
                "packages": mb.get("packages", []),
                "total_budget": total_budget,
                "valid_actions": valid_actions_for_status(mb["status"]),
                **_health_fields_for_media_buy(mb_id, mb),
            }
            if mb.get("context") is not None:
                result["context"] = mb["context"]
            available_actions = _available_actions_for_buy(mb)
            if available_actions:
                result["available_actions"] = available_actions
            if mb.get("accepted_proposal") is not None:
                accepted_proposal = deepcopy(mb["accepted_proposal"])
                result["accepted_proposal"] = accepted_proposal
                result["accepted_proposal_id"] = accepted_proposal["proposal_id"]
                result["accepted_proposal_terms_digest"] = accepted_proposal["terms_digest"]
            results.append(result)
        return media_buys_response(results)

    async def control_media_buy(
        self, params: dict[str, Any], context: Any = None
    ) -> dict[str, Any]:
        mb_id = params.get("media_buy_id")
        mb = media_buys.get(mb_id) if isinstance(mb_id, str) else None
        if mb is None or not isinstance(mb_id, str):
            error = adcp_error("MEDIA_BUY_NOT_FOUND", "Media buy not found")
            return {"status": "failed", **error}

        revision = mb.get("revision", 1)
        if params.get("revision") != revision:
            error = adcp_error("CONFLICT", "Revision mismatch - refetch and retry")
            return {"status": "failed", **error}

        current = deepcopy(mb)
        current["available_actions"] = _available_actions_for_buy(mb)
        proposal = mb.get("accepted_proposal")
        assessments = assess_update_media_buy_actions(
            params,
            current,
            proposal=proposal,
        )
        attempted = assessments[0] if assessments else None
        if attempted is None:
            error = adcp_error("INVALID_REQUEST", "No supported control field supplied")
            return {"status": "failed", **error}

        violated = next(
            (check for check in attempted.constraints if check.outcome.value == "violated"),
            None,
        )
        if violated is not None:
            return _requote_required_response(
                field=(
                    "total_budget.amount"
                    if attempted.action in {"increase_budget", "decrease_budget"}
                    else violated.field or "control"
                ),
                change_term_id=attempted.change_term_id or "unknown",
                constraint=violated.constraint,
            )

        if attempted.status is not ActionAvailabilityStatus.available_now:
            term = next(
                (
                    value
                    for value in (_change_terms_for_buy(mb) or [])
                    if value.get("action") == attempted.action
                ),
                None,
            )
            if (
                term is not None
                and term.get("allowed_statuses")
                and mb["status"] not in term["allowed_statuses"]
            ):
                reason = "wrong_status"
            elif term is not None and term.get("conditions"):
                reason = "condition_unresolved"
            else:
                reason = "not_supported_on_buy"
            return _action_not_allowed_response(
                attempted_action=attempted.action,
                reason=reason,
                currently_available_actions=current["available_actions"],
                compact=True,
            )

        if params.get("paused") is True:
            assert_media_buy_transition(mb["status"], "paused", media_buy_id=mb_id)
            mb["status"] = "paused"
        elif params.get("paused") is False:
            assert_media_buy_transition(mb["status"], "active", media_buy_id=mb_id)
            mb["status"] = "active"
        elif params.get("canceled") is True:
            assert_media_buy_transition(mb["status"], "canceled", media_buy_id=mb_id)
            mb["status"] = "canceled"
        if "total_budget" in params:
            mb["total_budget"] = deepcopy(params["total_budget"])

        mb["revision"] = revision + 1
        mb["available_actions"] = _available_actions_for_buy(mb)
        return {
            "status": "completed",
            "media_buy_id": mb_id,
            "revision": mb["revision"],
            "media_buy_status": mb["status"],
            "available_actions": mb["available_actions"],
        }

    async def update_media_buy(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        mb_id = params.get("media_buy_id")
        mb = media_buys.get(mb_id) if mb_id else None
        if not mb or not mb_id:
            if any(pkg.get("package_id") for pkg in params.get("packages") or []):
                return adcp_error(
                    "PACKAGE_NOT_FOUND",
                    f"Package not found in media buy {mb_id}",
                    field="package_id",
                )
            return adcp_error("MEDIA_BUY_NOT_FOUND", f"Media buy {mb_id} not found")

        if params.get("revision") and params["revision"] != mb.get("revision", 1):
            return adcp_error("CONFLICT", "Revision mismatch - refetch and retry")

        # Validate and mutate a candidate so any rejected patch leaves the buy intact.
        mb = deepcopy(mb)
        if params.get("new_packages"):
            return adcp_error(
                "UNSUPPORTED_FEATURE",
                "This demo cannot add packages to an existing buy",
                field="new_packages",
            )

        product_actions = _allowed_actions_for_packages(mb.get("packages", []))
        attempted_action = _attempted_action_for_update(params, mb)
        if product_actions and attempted_action:
            currently_available = mb.get("available_actions") or _resolve_available_actions(
                mb.get("packages", []),
                mb["status"],
            )
            available_by_action = {a.get("action"): a for a in currently_available}
            product_by_action = {a.get("action"): a for a in product_actions}
            if attempted_action not in product_by_action:
                return _action_not_allowed_response(
                    attempted_action=attempted_action,
                    reason="not_supported_on_product",
                    currently_available_actions=currently_available,
                )
            available = available_by_action.get(attempted_action)
            if available is None:
                return _action_not_allowed_response(
                    attempted_action=attempted_action,
                    reason="wrong_status",
                    currently_available_actions=currently_available,
                )
            if available.get("mode") != "self_serve":
                return _action_not_allowed_response(
                    attempted_action=attempted_action,
                    reason="mode_mismatch",
                    currently_available_actions=currently_available,
                )

        if params.get("packages"):
            existing_by_id = {p["package_id"]: p for p in mb.get("packages", [])}
            affected_packages = []
            for pkg_update in params["packages"]:
                pkg_id = pkg_update.get("package_id")
                if pkg_id and pkg_id not in existing_by_id:
                    return adcp_error(
                        "PACKAGE_NOT_FOUND",
                        f"Package '{pkg_id}' not found in media buy {mb_id}",
                        field="package_id",
                    )
                # Apply incoming targeting/budget/creative deltas to the
                # persisted package so a subsequent get_media_buys reflects
                # the change. Storyboard inventory_list_targeting/update
                # asserts targeting_overlay round-trips through this path.
                if pkg_id and pkg_id in existing_by_id:
                    target = existing_by_id[pkg_id]
                    for field in (
                        "targeting_overlay",
                        "creative_assignments",
                        "creatives",
                        "measurement_terms",
                        "budget",
                        "canceled",
                    ):
                        if pkg_update.get(field) is not None:
                            target[field] = pkg_update[field]
                    affected_packages.append(deepcopy(target))
        else:
            affected_packages = []

        if params.get("total_budget") is not None:
            total = params["total_budget"]
            amount = Decimal(str(total["amount"]))
            if total["currency"] != mb.get("currency", "USD"):
                return adcp_error(
                    "VALIDATION_ERROR",
                    "Budget currency must match the media buy",
                    field="total_budget.currency",
                )
            packages = mb.get("packages", [])
            current_total = _package_budget_total(packages)
            if params.get("packages"):
                if amount != current_total:
                    return adcp_error(
                        "VALIDATION_ERROR",
                        "total_budget must equal the resulting package budget sum",
                        field="total_budget",
                    )
            else:
                active = [pkg for pkg in packages if not pkg.get("canceled")]
                frozen = _package_budget_total([pkg for pkg in packages if pkg.get("canceled")])
                distributable = amount - frozen
                active_total = _package_budget_total(active)
                if active_total <= 0 or distributable < 0:
                    return adcp_error(
                        "VALIDATION_ERROR",
                        "Cannot proportionally allocate a buy with no committed budget",
                        field="total_budget",
                    )
                allocated = Decimal(0)
                for index, pkg in enumerate(active):
                    budget = (
                        distributable - allocated
                        if index == len(active) - 1
                        else (
                            distributable * Decimal(str(pkg.get("budget") or 0)) / active_total
                        ).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
                    )
                    pkg["budget"] = float(budget)
                    allocated += budget
                affected_packages = deepcopy(active)

        status = mb["status"]
        if status == "pending_creatives" and params.get("packages"):
            if any(
                pkg.get("creative_assignments") or pkg.get("creatives")
                for pkg in params["packages"]
            ):
                mb["status"] = "active"
                status = "active"
                mb["available_actions"] = _resolve_available_actions(
                    mb.get("packages", []),
                    status,
                )
        if params.get("paused") is True and status == "active":
            mb["status"] = "paused"
            mb["available_actions"] = _resolve_available_actions(mb.get("packages", []), "paused")
        elif params.get("paused") is False and status == "paused":
            mb["status"] = "active"
            mb["available_actions"] = _resolve_available_actions(mb.get("packages", []), "active")
        elif params.get("canceled") is True:
            if status in ("completed", "rejected", "canceled"):
                return adcp_error("NOT_CANCELLABLE", f"Cannot cancel a {status} media buy")
            mb["status"] = "canceled"
            mb["available_actions"] = []
            mb["revision"] = mb.get("revision", 1) + 1
            media_buys[mb_id] = mb
            return cancel_media_buy_response(mb_id, "buyer", revision=mb["revision"])

        mb["revision"] = mb.get("revision", 1) + 1
        media_buys[mb_id] = mb
        resp = update_media_buy_response(
            mb_id,
            affected_packages=affected_packages or None,
            status=mb["status"],
            revision=mb["revision"],
            valid_actions=valid_actions_for_status(mb["status"]) or None,
        )
        if mb.get("available_actions"):
            resp["available_actions"] = mb["available_actions"]
        resp["total_budget"] = float(_package_budget_total(mb.get("packages", [])))
        return resp

    async def list_creative_formats_legacy(
        self, params: dict[str, Any], context: Any = None
    ) -> dict[str, Any]:
        all_formats: list[dict[str, Any]] = [
            {
                "format_id": {
                    "agent_url": LEGACY_FORMAT_OWNER,
                    "id": "display_300x250",
                },
                "name": "Display 300x250",
                "renders": [{"role": "primary", "dimensions": {"width": 300, "height": 250}}],
                "assets": [
                    {
                        "item_type": "individual",
                        "asset_id": "image",
                        "asset_type": "image",
                        "required": True,
                        "accepted_media_types": [
                            "image/png",
                            "image/jpeg",
                        ],
                    }
                ],
            },
            {
                "format_id": {
                    "agent_url": LEGACY_FORMAT_OWNER,
                    "id": "display_970x250",
                },
                "name": "Display 970x250",
                "renders": [{"role": "primary", "dimensions": {"width": 970, "height": 250}}],
                "assets": [
                    {
                        "item_type": "individual",
                        "asset_id": "image",
                        "asset_type": "image",
                        "required": True,
                        "accepted_media_types": [
                            "image/png",
                            "image/jpeg",
                        ],
                    }
                ],
            },
        ]
        all_formats = all_formats + list(seeded_creative_formats.values())
        filter_ids = params.get("format_ids")
        if filter_ids:
            wanted = {(fid.get("agent_url"), fid["id"]) for fid in filter_ids if "id" in fid}
            formats = [
                f
                for f in all_formats
                if (f["format_id"].get("agent_url"), f["format_id"]["id"]) in wanted
            ]
        else:
            formats = all_formats
        return legacy_creative_formats_response(formats)

    async def sync_creatives(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        results = []
        for c in params.get("creatives", []):
            creative_id = c.get("creative_id") or f"c-{uuid.uuid4().hex[:8]}"
            creatives[creative_id] = {**c, "status": "approved", "status_changed_at": _now_z()}
            results.append(
                {
                    "creative_id": creative_id,
                    "action": "created",
                }
            )
        # Transition any media buys waiting on creatives to pending_start
        # now that creatives are approved (storyboard creative_fate_after_sync
        # asserts this). Real sellers would scope by media_buy_id linkage —
        # the example uses a single-tenant simplification.
        for mb in media_buys.values():
            if mb.get("status") == "pending_creatives":
                mb["status"] = "pending_start"
                mb["revision"] = mb.get("revision", 1) + 1
                mb.setdefault("confirmed_at", _now_z())
        return sync_creatives_response(results)

    async def list_creatives(self, params: dict[str, Any], context: Any = None) -> dict[str, Any]:
        filters = params.get("filters") or {}
        requested_ids = set(filters.get("creative_ids") or params.get("creative_ids") or [])
        requested_statuses = set(filters.get("statuses") or [])
        results: list[Creative] = []
        format_declarations: list[Format] = []
        for creative_id, creative in creatives.items():
            if requested_ids and creative_id not in requested_ids:
                continue
            listed = dict(creative)
            listed.setdefault("status", "approved")
            if requested_statuses and listed["status"] not in requested_statuses:
                continue
            canonical, declaration = _canonical_listed_creative(creative_id, listed)
            results.append(canonical)
            format_declarations.append(declaration)
        return list_creatives_response(results, format_declarations=format_declarations)

    async def get_media_buy_delivery(
        self, params: dict[str, Any], context: Any = None
    ) -> dict[str, Any]:
        deliveries = []
        today = datetime.now(timezone.utc).date().isoformat()
        tomorrow = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()
        start = params.get("start_date")
        end = params.get("end_date")
        if start is not None and end is not None and start >= end:
            return adcp_error(
                "VALIDATION_ERROR", "end_date must be later than start_date", field="end_date"
            )
        dates = [
            event["delivery_date"]
            for mb_id in params.get("media_buy_ids", [])
            for event in media_buys.get(mb_id, {}).get("delivery_events", [])
        ]
        period_start = start or (min(dates) if dates else today)
        period_end = end or (
            (datetime.fromisoformat(max(dates)) + timedelta(days=1)).date().isoformat()
            if dates
            else tomorrow
        )
        requested = params.get("requested_metrics")
        format_request = (params.get("reporting_dimensions") or {}).get("format")
        for mb_id in params.get("media_buy_ids", []):
            mb = media_buys.get(mb_id)
            if mb is None:
                continue
            events = [
                event
                for event in mb.get("delivery_events", [])
                if (start is None or event["delivery_date"] >= start)
                and (end is None or event["delivery_date"] < end)
            ]
            totals = _delivery_totals(events)
            packages = mb.get("packages", [])
            package_metrics = _split_delivery(
                totals, [Decimal(str(pkg.get("budget") or 0)) for pkg in packages]
            )
            by_package = []
            video_impressions = 0
            for pkg, metrics in zip(packages, package_metrics, strict=True):
                product = next(
                    (p for p in PRODUCTS if p["product_id"] == pkg.get("product_id")), {}
                )
                reporting = product.get("reporting_capabilities", {})
                # The demo has no serving engine. Split injected sandbox traffic
                # across declared kinds using descending catalog-order weights.
                kinds = list(
                    dict.fromkeys(
                        option["format_kind"] for option in product.get("format_options", [])
                    )
                )
                format_metrics = _split_delivery(
                    metrics, [Decimal(len(kinds) - i) for i in range(len(kinds))]
                )
                rows = [
                    {"format_kind": kind, **values}
                    for kind, values in zip(kinds, format_metrics, strict=True)
                ]
                video_count = sum(
                    row.get("impressions", 0)
                    for row in rows
                    if row["format_kind"] in {"video_hosted", "video_vast"}
                )
                if "time_based_views" in reporting.get("available_metrics", []):
                    # Sandbox video impressions represent two-second play events.
                    metrics["time_based_views"] = [
                        {"threshold_seconds": 2, "basis": "play_time", "views": video_count}
                    ]
                    video_impressions += video_count
                    for row in rows:
                        row["time_based_views"] = [
                            {
                                "threshold_seconds": 2,
                                "basis": "play_time",
                                "views": (
                                    row.get("impressions", 0)
                                    if row["format_kind"] in {"video_hosted", "video_vast"}
                                    else 0
                                ),
                            }
                        ]
                pricing = next(
                    (
                        option
                        for option in product.get("pricing_options", [])
                        if option.get("pricing_option_id") == pkg.get("pricing_option_id")
                    ),
                    {},
                )
                entry = {
                    "package_id": pkg["package_id"],
                    "pricing_model": pricing.get("pricing_model", "cpm"),
                    "rate": pricing.get("fixed_price", pricing.get("floor_price", 0)),
                    "currency": mb.get("currency", "USD"),
                    **_narrow_metrics(metrics, requested),
                }
                if not _serves_impressionless_rows(context):
                    rows = [row for row in rows if "impressions" in row]
                if format_request is not None and reporting.get("supports_format_breakdown"):
                    sort_by = format_request.get("sort_by", "spend")
                    direction = format_request.get("sort_direction", "desc")
                    if not any(sort_by in row for row in rows):
                        sort_by, direction = "spend", "desc"
                    rows.sort(key=lambda row: row.get(sort_by, 0), reverse=direction == "desc")
                    limit = format_request.get("limit", len(rows))
                    entry.update(
                        {
                            "by_format": [
                                {
                                    "format_kind": row["format_kind"],
                                    **_narrow_metrics(
                                        {k: v for k, v in row.items() if k != "format_kind"},
                                        requested,
                                    ),
                                }
                                for row in rows[:limit]
                            ],
                            "by_format_truncated": len(rows) > limit,
                            "by_format_sorted_by": sort_by,
                            "by_format_sort_direction": direction,
                        }
                    )
                dimensions = params.get("reporting_dimensions") or {}
                for dimension, flag, field in _INJECTED_BREAKDOWNS:
                    if dimension in dimensions and reporting.get(flag):
                        entry.update(
                            _injected_breakdown(
                                mb.get("injected_delivery", {}).get(field, []),
                                dimensions[dimension],
                                field,
                            )
                        )
                by_package.append(entry)
            if any("time_based_views" in metrics for metrics in package_metrics):
                totals["time_based_views"] = [
                    {"threshold_seconds": 2, "basis": "play_time", "views": video_impressions}
                ]
            deliveries.append(
                {
                    "media_buy_id": mb_id,
                    "status": mb["status"],
                    "currency": mb.get("currency", "USD"),
                    "totals": _narrow_metrics(totals, requested),
                    "by_package": by_package,
                }
            )
        return delivery_response(
            deliveries,
            reporting_period={
                "start": f"{period_start}T00:00:00Z",
                "end": f"{period_end}T00:00:00Z",
            },
        )


class DemoStore(TestControllerStore):
    async def force_account_status(self, account_id: str, status: str) -> dict[str, Any]:
        acct = accounts.get(account_id)
        if not acct:
            raise TestControllerError("NOT_FOUND", f"Account {account_id} not found")
        prev = acct["status"]
        acct["status"] = status
        return {"previous_state": prev, "current_state": status}

    async def force_media_buy_status(
        self,
        media_buy_id: str,
        status: str,
        rejection_reason: str | None = None,
    ) -> dict[str, Any]:
        mb = media_buys.get(media_buy_id)
        if not mb:
            raise TestControllerError("NOT_FOUND", f"Media buy {media_buy_id} not found")
        prev = mb["status"]
        if prev in ("completed", "rejected", "canceled"):
            raise TestControllerError(
                "INVALID_TRANSITION",
                f"Cannot transition from {prev}",
                current_state=prev,
            )
        mb["status"] = status
        return {"previous_state": prev, "current_state": status}

    async def force_creative_status(
        self,
        creative_id: str,
        status: str,
        rejection_reason: str | None = None,
    ) -> dict[str, Any]:
        c = creatives.get(creative_id)
        if not c:
            c = {
                "creative_id": creative_id,
                "name": creative_id,
                "format_id": {
                    "agent_url": LEGACY_FORMAT_OWNER,
                    "id": "display_300x250",
                },
                "status": "unknown",
            }
            creatives[creative_id] = c
        prev = c.get("status", "unknown")
        if prev == "archived":
            raise TestControllerError(
                "INVALID_TRANSITION",
                "Cannot transition from archived",
                current_state=prev,
            )
        c["status"] = status
        c["status_changed_at"] = _now_z()
        return {"previous_state": prev, "current_state": status}

    async def simulate_delivery(
        self,
        media_buy_id: str,
        impressions: int | None = None,
        clicks: int | None = None,
        conversions: int | None = None,
        reported_spend: dict[str, Any] | None = None,
        delivery_date: str | None = None,
        viewability: dict[str, Any] | None = None,
        property_delivery: list[dict[str, Any]] | None = None,
        installment_property_delivery: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        mb = media_buys.get(media_buy_id)
        if mb is None:
            raise TestControllerError("NOT_FOUND", f"Media buy {media_buy_id} not found")
        injected = {
            "by_property": property_delivery,
            "by_installment_property": installment_property_delivery,
        }
        if any(rows is not None for rows in injected.values()):
            if len(mb.get("packages", [])) != 1:
                raise TestControllerError(
                    "INVALID_PARAMS", "injected breakdown rows need a single-package buy"
                )
            # Each array replaces the previous one; it is undated and never
            # added to totals.
            for field, rows in injected.items():
                if rows is not None:
                    mb.setdefault("injected_delivery", {})[field] = deepcopy(rows)
        event: dict[str, Any] = {
            "delivery_date": delivery_date or datetime.now(timezone.utc).date().isoformat(),
        }
        for metric, value in (
            ("impressions", impressions),
            ("clicks", clicks),
            ("conversions", conversions),
        ):
            if value is not None:
                event[metric] = value
        if reported_spend is not None:
            if reported_spend["currency"] != mb.get("currency", "USD"):
                raise TestControllerError(
                    "INVALID_REQUEST", "Spend currency must match the media buy"
                )
            event["spend"] = reported_spend["amount"]
        if viewability is not None:
            event["viewability"] = deepcopy(viewability)
        mb.setdefault("delivery_events", []).append(event)
        return {
            "simulated": {"media_buy_id": media_buy_id, **event},
            "cumulative": _delivery_totals(mb["delivery_events"]),
        }

    async def simulate_budget_spend(
        self,
        spend_percentage: float,
        account_id: str | None = None,
        media_buy_id: str | None = None,
    ) -> dict[str, Any]:
        return {"simulated": {"spend_percentage": spend_percentage}}

    async def force_session_status(
        self,
        session_id: str,
        status: str,
        termination_reason: str | None = None,
        *,
        context: Any = None,
    ) -> dict[str, Any]:
        # DemoSeller has no SI session state; return a canned transition so
        # the storyboard runner's controller-detection probe succeeds and the
        # force_session_status storyboard can run (it will simply report the
        # canned previous_state).
        return {"previous_state": "active", "current_state": status}

    async def force_create_media_buy_arm(
        self,
        arm: str,
        task_id: str | None = None,
        message: str | None = None,
        *,
        account: dict[str, Any] | None = None,
        context: Any = None,
    ) -> dict[str, Any]:
        account_id = (account or {}).get("account_id") or _DEFAULT_ACCOUNT_ID
        pending_directives[account_id] = {"arm": arm, "task_id": task_id, "message": message}
        forced: dict[str, Any] = {"arm": arm}
        if arm == "submitted" and task_id:
            forced["task_id"] = task_id
        return {"success": True, "forced": forced}

    async def force_task_completion(
        self,
        task_id: str,
        result: dict[str, Any],
        *,
        account: dict[str, Any] | None = None,
        context: Any = None,
    ) -> dict[str, Any]:
        task = pending_task_completions.get(task_id)
        if task is None:
            raise TestControllerError("NOT_FOUND", f"Task {task_id} not found")
        caller_id = (account or {}).get("account_id") or _DEFAULT_ACCOUNT_ID
        if task.get("account_id", _DEFAULT_ACCOUNT_ID) != caller_id:
            raise TestControllerError("NOT_FOUND", f"Task {task_id} not found")
        prev = task.get("state", "submitted")
        if prev == "completed":
            if task.get("result") != result:
                raise TestControllerError(
                    "INVALID_TRANSITION",
                    "Task already completed with different result",
                    current_state="completed",
                )
            return {
                "success": True,
                "previous_state": task.get("previous_state", "submitted"),
                "current_state": "completed",
            }
        pending_task_completions[task_id] = {
            **task,
            "state": "completed",
            "result": result,
            "previous_state": prev,
        }
        return {"success": True, "previous_state": prev, "current_state": "completed"}

    async def seed_product(
        self,
        fixture: dict[str, Any] | None = None,
        product_id: str | None = None,
        *,
        context: Any = None,
    ) -> dict[str, Any]:
        data = dict(fixture or {})
        pid = product_id or data.get("product_id") or f"seeded-{uuid.uuid4().hex[:8]}"
        data["product_id"] = pid
        # Filter ``channels`` to spec-valid values from the canonical
        # ``MediaChannelSchema`` enum. Upstream storyboard fixtures
        # occasionally ship legacy names like ``"video"`` that aren't
        # in the enum; surfacing them through get_products would fail
        # strict response validation.
        if "channels" in data:
            valid = [c for c in data.get("channels") or [] if c in _VALID_CHANNELS]
            if valid:
                data["channels"] = valid
            else:
                data.pop("channels", None)
        # Ensure schema-required fields are present so downstream validation
        # passes even when the runner sends a minimal fixture with only
        # product_id. Defaults are spec-valid (non-empty arrays where
        # ``minItems: 1`` applies, format_ids carrying agent_url) so the
        # storyboard runner's get-products-response.json validation succeeds
        # against any product the runner seeds.
        data.setdefault("name", pid)
        data.setdefault("description", f"Seeded product {pid}")
        data.setdefault("delivery_type", "non_guaranteed")
        data.setdefault(
            "publisher_properties",
            [{"publisher_domain": "example.com", "selection_type": "all"}],
        )
        data.setdefault(
            "format_ids",
            [{"agent_url": LEGACY_FORMAT_OWNER, "id": "display_300x250"}],
        )
        # Normalize any caller-supplied format_ids items that omit
        # agent_url. Storyboard fixtures commonly send
        # ``format_ids: [{"id": "..."}]`` — the bare id without the
        # canonical agent_url. The schema requires both fields, so fill
        # in the local AGENT_URL when missing.
        data["format_ids"] = [
            (
                {**fmt, "agent_url": fmt.get("agent_url") or LEGACY_FORMAT_OWNER}
                if isinstance(fmt, dict)
                else fmt
            )
            for fmt in data["format_ids"]
        ]
        if not data.get("format_options"):
            data["format_options"] = _seeded_format_options(
                product_id=pid,
                name=data["name"],
                format_ids=data["format_ids"],
            )
        data.setdefault(
            "pricing_options",
            [
                {
                    "pricing_option_id": f"storyboard_{pid}_cpm",
                    "pricing_model": "cpm",
                    "currency": "USD",
                    "fixed_price": 5.0,
                }
            ],
        )
        data.setdefault(
            "reporting_capabilities",
            {
                "available_metrics": ["impressions", "spend"],
                "available_reporting_frequencies": ["hourly", "daily"],
                "date_range_support": "date_range",
                "supports_webhooks": False,
                "expected_delay_minutes": 60,
                "timezone": "UTC",
            },
        )
        data.setdefault("delivery_measurement", {"provider": "internal"})
        for i, p in enumerate(PRODUCTS):
            if p.get("product_id") == pid:
                PRODUCTS[i] = data
                return {"product_id": pid}
        PRODUCTS.append(data)
        return {"product_id": pid}

    async def seed_pricing_option(
        self,
        fixture: dict[str, Any] | None = None,
        product_id: str | None = None,
        pricing_option_id: str | None = None,
        *,
        context: Any = None,
    ) -> dict[str, Any]:
        data = dict(fixture or {})
        po_id = (
            pricing_option_id
            or data.get("pricing_option_id")
            or f"po-seeded-{uuid.uuid4().hex[:8]}"
        )
        data["pricing_option_id"] = po_id
        for prod in PRODUCTS:
            if product_id and prod.get("product_id") != product_id:
                continue
            options: list[dict[str, Any]] = prod.setdefault("pricing_options", [])
            for i, opt in enumerate(options):
                if opt.get("pricing_option_id") == po_id:
                    options[i] = data
                    return {"pricing_option_id": po_id}
            options.append(data)
            return {"pricing_option_id": po_id}
        raise TestControllerError("NOT_FOUND", f"Product '{product_id}' not found")

    async def seed_creative(
        self,
        fixture: dict[str, Any] | None = None,
        creative_id: str | None = None,
        *,
        context: Any = None,
    ) -> dict[str, Any]:
        data = dict(fixture or {})
        cid = creative_id or data.get("creative_id") or f"c-seeded-{uuid.uuid4().hex[:8]}"
        data["creative_id"] = cid
        data.setdefault("status_changed_at", _now_z())
        creatives[cid] = data
        return {"creative_id": cid}

    async def seed_plan(
        self,
        fixture: dict[str, Any] | None = None,
        plan_id: str | None = None,
        *,
        context: Any = None,
    ) -> dict[str, Any]:
        data = dict(fixture or {})
        pid = plan_id or data.get("plan_id") or f"plan-seeded-{uuid.uuid4().hex[:8]}"
        data["plan_id"] = pid
        plans[pid] = data
        return {"plan_id": pid}

    async def seed_media_buy(
        self,
        fixture: dict[str, Any] | None = None,
        media_buy_id: str | None = None,
        *,
        context: Any = None,
    ) -> dict[str, Any]:
        data = dict(fixture or {})
        mb_id = media_buy_id or data.get("media_buy_id") or f"mb-seeded-{uuid.uuid4().hex[:8]}"
        data["media_buy_id"] = mb_id
        data.setdefault("status", "active")
        data.setdefault("currency", "USD")
        data.setdefault("packages", [])
        data.setdefault("confirmed_at", _now_z())
        data.setdefault("revision", 1)
        data["available_actions"] = _available_actions_for_buy(data)
        media_buys[mb_id] = data
        return {"media_buy_id": mb_id}

    async def seed_creative_format(
        self,
        fixture: dict[str, Any] | None = None,
        format_id: str | None = None,
        *,
        context: Any = None,
    ) -> dict[str, Any]:
        data = dict(fixture or {})
        fid = (
            format_id
            or (data.get("format_id") or {}).get("id")
            or f"fmt-seeded-{uuid.uuid4().hex[:8]}"
        )
        data.setdefault("format_id", {"agent_url": LEGACY_FORMAT_OWNER, "id": fid})
        data.setdefault("name", fid)
        data.setdefault("renders", [])
        data.setdefault("assets", [])
        seeded_creative_formats[fid] = data
        return {"format_id": fid}


if __name__ == "__main__":
    serve(
        DemoSeller(),
        name="demo-seller",
        port=PORT,
        pre_validation_hooks=DEMO_PRE_VALIDATION_HOOKS,
        test_controller=DemoStore(),
        # Demo example: bypass the comply_test_controller sandbox-mode gate
        # so storyboard runs work without an Account.mode-aware AccountStore.
        # Production sellers MUST populate Account.mode (live/sandbox/mock) on
        # resolved accounts and let the framework's gate enforce it.
        test_controller_account_resolver=INSECURE_ALLOW_ALL,
    )
