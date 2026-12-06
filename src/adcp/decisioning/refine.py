"""Refine flow scaffold for ``buying_mode='refine'`` on ``get_products``.

When a buyer sends ``GetProductsRequest`` with ``buying_mode='refine'``, the
spec requires the seller to:

* return ``refinement_applied[]`` in the response, **same length, same order**,
  echoing ``scope`` and the matching ``id`` field from each ``refine[]`` entry;
* not accept a ``brief`` (the refine list is the iteration mechanism); and
* surface per-entry ``status`` and ``notes`` so the buyer knows what the
  seller did.

The position-matched echo is mechanical: every adopter gets it right or
silently breaks orchestrators that cross-validate alignment.  This module
lifts that scaffold into the framework.

Adopter contract — implement an optional :meth:`SalesPlatform.refine_get_products`
returning a :class:`RefineResult`.  The framework constructs the wire
``refinement_applied[]`` from the adopter's per-entry outcomes plus the
request's refine entries.

Adopters who do **not** implement ``refine_get_products`` see no change;
buyers sending ``buying_mode='refine'`` to such a platform receive
``AdcpError(INVALID_REQUEST, field='buying_mode')`` with a message
identifying that refine is not supported by this seller.

Reference pattern: :mod:`adcp.decisioning.webhook_emit` — capability-gated
post-adapter side effect.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from adcp.types import (
        GetProductsRequest,
        GetProductsResponse,
    )

logger = logging.getLogger(__name__)

RefinementStatus = Literal["applied", "partial", "unable"]

#: The two values ``media-buy/get-products-response.json``'s ``cache_scope`` admits.
CacheScope = Literal["public", "account"]


@dataclass(frozen=True)
class RefinementOutcome:
    """Per-refine-entry decision returned by ``refine_get_products``.

    The adopter returns one outcome per entry in ``request.refine[]``, in
    the same order.  Framework constructs the wire ``refinement_applied[]``
    by zipping outcomes with the request's refine entries — adopter does
    NOT echo ``scope``, ``product_id``, or ``proposal_id`` manually.

    :param status: ``'applied'``, ``'partial'``, or ``'unable'`` per the
        wire enum (see :class:`~adcp.types.RefinementApplied1`'s ``status``,
        and its ``RefinementApplied2``/``RefinementApplied3`` siblings).
    :param notes: Adopter's explanation; recommended when status is
        ``'partial'`` or ``'unable'``.
    """

    status: RefinementStatus
    notes: str | None = None


@dataclass(frozen=True)
class RefineResult:
    """Adopter-returned shape from ``refine_get_products``.

    Framework projects this into the wire :class:`GetProductsResponse`,
    constructing ``refinement_applied[]`` from
    :attr:`per_refine_outcome` + the request's ``refine[]`` array.

    :param products: Updated product list (per spec, refine returns a
        revised set — drop omitted, add ``more_like_this`` discoveries,
        update pricing on remaining).
    :param proposals: Updated proposal list.  ``None`` when the seller
        does not produce proposals (sales-non-guaranteed without proposal
        mode).  Empty list when proposals were all omitted.
    :param per_refine_outcome: Exactly ``len(request.refine)`` entries,
        in the same order.  Mismatched length is a developer-facing error
        (raised by the framework before the response is built).
    :param cache_scope: The seller's cache-scope declaration for this
        response, or ``None`` to let the framework derive it from the
        request.  ``media-buy/get-products-response.json``'s ``cache_scope``
        says the SELLER decides: *"When the request included ``account``,
        the seller MUST return either: 'public' (this account prices off the
        public rate card) or 'account' (account-specific overrides exist)."*
        So an adopter whose refined list carries account-specific pricing
        states ``'account'`` here; leaving it ``None`` takes the derivation
        below, which is the document's own default.
    """

    products: list[Any]
    proposals: list[Any] | None
    per_refine_outcome: list[RefinementOutcome] = field(default_factory=list)
    cache_scope: CacheScope | None = None


def assert_buying_mode_consistent(req: GetProductsRequest) -> None:
    """Validate ``buying_mode`` against the wire spec's mutual-exclusion rules.

    Per the wire description on ``GetProductsRequest``:

    * ``buying_mode='wholesale'`` — ``brief`` MUST NOT be provided.
    * ``buying_mode='refine'`` — ``brief`` MUST NOT be provided; ``refine[]``
      drives iteration.
    * ``buying_mode='brief'`` — ``brief`` is required (handled by Pydantic
      validation upstream).

    Raises :class:`AdcpError(INVALID_REQUEST)` with the offending field on
    violation.  Called at the top of the ``get_products`` shim before any
    platform dispatch.
    """
    from adcp.decisioning.types import AdcpError

    mode = _coerce_enum_value(getattr(req, "buying_mode", None))
    brief = getattr(req, "brief", None)
    refine = getattr(req, "refine", None)

    if mode == "wholesale" and brief:
        raise AdcpError(
            "INVALID_REQUEST",
            message=(
                "buying_mode='wholesale' must not be combined with brief. "
                "Wholesale callers request raw inventory and apply their "
                "own audiences; the brief is only meaningful in 'brief' mode."
            ),
            field="brief",
        )

    if mode == "refine":
        if brief:
            raise AdcpError(
                "INVALID_REQUEST",
                message=(
                    "buying_mode='refine' must not be combined with brief. "
                    "The refine[] array drives iteration on a previous "
                    "get_products response."
                ),
                field="brief",
            )
        if not refine:
            raise AdcpError(
                "INVALID_REQUEST",
                message=(
                    "buying_mode='refine' requires a non-empty refine[] "
                    "array — the buyer must declare what to iterate on."
                ),
                field="refine",
            )


def build_refinement_applied(
    refines: list[Any],
    outcomes: list[RefinementOutcome],
) -> list[Any]:
    """Position-match the request's ``refine[]`` with the adopter's outcomes.

    Each ``refines[i]`` entry has a discriminated ``scope`` (``'request'``,
    ``'product'``, or ``'proposal'``).  This function emits a parallel
    ``refinement_applied[i]`` carrying the same scope, the matching ID
    field (``product_id`` / ``proposal_id``), and the adopter's
    ``status`` + ``notes``.

    :param refines: ``request.refine`` (length N).
    :param outcomes: Adopter's per-entry outcomes (must also be length N).
    :returns: Wire-shape ``RefinementApplied`` instances (one per entry).
    :raises ValueError: ``len(outcomes) != len(refines)``.  Developer-facing,
        not buyer-facing — adopter-side bug.
    """
    if len(outcomes) != len(refines):
        raise ValueError(
            f"refine_get_products returned {len(outcomes)} outcomes for "
            f"{len(refines)} refine entries — counts must match. The "
            "framework constructs refinement_applied[] by zipping these "
            "lists; mismatched lengths break the buyer's position-matched "
            "echo contract."
        )

    from adcp.types import (
        RefinementApplied1,
        RefinementApplied2,
        RefinementApplied3,
    )

    # The wire enum on RefinementApplied{1,2,3}.status is the discriminated
    # ``Status`` enum (``applied``/``partial``/``unable``).  Pydantic accepts
    # the matching string at runtime; the model_validate path coerces.
    status_field = {"applied": "applied", "partial": "partial", "unable": "unable"}

    out: list[Any] = []
    for entry, outcome in zip(refines, outcomes, strict=True):
        # Refine is a RootModel discriminated on `scope`; unwrap to the
        # variant.
        inner = getattr(entry, "root", entry)
        scope = getattr(inner, "scope", None)
        status_str = status_field[outcome.status]

        if scope == "request":
            applied: Any = RefinementApplied1.model_validate(
                {"scope": "request", "status": status_str, "notes": outcome.notes}
            )
        elif scope == "product":
            applied = RefinementApplied2.model_validate(
                {
                    "scope": "product",
                    "product_id": str(getattr(inner, "product_id")),
                    "status": status_str,
                    "notes": outcome.notes,
                }
            )
        elif scope == "proposal":
            applied = RefinementApplied3.model_validate(
                {
                    "scope": "proposal",
                    "proposal_id": str(getattr(inner, "proposal_id")),
                    "status": status_str,
                    "notes": outcome.notes,
                }
            )
        else:
            raise ValueError(
                f"Unknown refine scope {scope!r}; expected " "'request' | 'product' | 'proposal'."
            )
        out.append(applied)
    return out


def refine_cache_scope(
    result: RefineResult,
    request: GetProductsRequest | None = None,
) -> CacheScope:
    """Decide the ``cache_scope`` a refine response declares.

    ``media-buy/get-products-response.json``'s ``cache_scope`` is normative about
    who decides and what the no-account case MUST be:

        *"When the request did NOT include ``account``, the seller MUST return
        ``cache_scope: 'public'``. When the request included ``account``, the
        seller MUST return either: 'public' (this account prices off the public
        rate card) or 'account' (account-specific overrides exist)."*

    So the order is: the adopter's own declaration wins, because on an
    account-scoped request the choice is the seller's and only the seller knows
    whether overrides were applied; failing that the request decides, which is
    the same derivation :mod:`adcp.decisioning.proposal_dispatch` already makes
    for the committed-proposal body.  An absent request falls to ``public`` --
    the branch a request carrying no ``account`` MUST be answered with.

    The hazard the document names is under-scoping, not over-scoping: *"a seller
    silently omitting the field on an account-scoped response would cause buyers
    to mis-key the cache and serve account-overlay payloads to other accounts."*
    Deriving ``account`` from the request's ``account`` rather than defaulting to
    ``public`` is what keeps that from happening to an adopter who states nothing.
    """
    if result.cache_scope is not None:
        return result.cache_scope
    return "account" if getattr(request, "account", None) is not None else "public"


def project_refine_response(
    result: RefineResult,
    refines: list[Any],
    request: GetProductsRequest | None = None,
) -> GetProductsResponse:
    """Project a :class:`RefineResult` into a wire :class:`GetProductsResponse`.

    Builds ``refinement_applied[]`` from the request's ``refine[]`` and
    the adopter's ``per_refine_outcome``, then attaches ``products``,
    ``proposals`` and the response's ``cache_scope``.

    :param request: The buyer's request, read for ``account`` so
        :func:`refine_cache_scope` can derive the scope the document requires.
        Optional so an adopter calling this directly keeps the two-argument
        spelling; the derivation then answers ``public``.
    :raises ValueError: When ``len(per_refine_outcome) != len(refines)``
        (developer-facing — adopter contract violation).
    """
    from adcp.types import GetProductsResponse

    refinement_applied = build_refinement_applied(refines, result.per_refine_outcome)

    # ``status`` is required by ``core/protocol-envelope.json``, which
    # ``media-buy/get-products-response.json`` composes at ``#/allOf/1`` -- so it is
    # required here even though this document's own root states no ``required`` at
    # all.  ``completed`` is what this projection knows to be true: the platform's
    # ``refine_get_products`` returned, every ask in ``refine[]`` has an outcome in
    # ``refinement_applied[]``, and this is the seller's final answer.  It is NOT
    # ``rejected`` -- the document reserves that for a deliberate decline and
    # requires ``reason`` with it (``#/allOf/3``, ``#/definitions/Shared5``), while
    # ``#/allOf/2`` forbids ``reason``/``suggestions`` on any other status.  A
    # per-ask ``status`` of ``unable`` is a task-body outcome
    # (``applied``/``partial``/``unable``) and does not demote the envelope.
    #
    # ``cache_scope`` is REQUIRED of this arm and this projection was not stating
    # it, so EVERY refine response was refused -- the document's innermost ``else``
    # requires ``['products', 'cache_scope']`` of every response that is neither
    # ``rejected`` nor ``failed``, which this one is.  See
    # :func:`refine_cache_scope` for who decides the value.
    payload: dict[str, Any] = {
        "status": "completed",
        "products": list(result.products),
        "cache_scope": refine_cache_scope(result, request),
        "refinement_applied": refinement_applied,
    }
    # **OMITTED, NEVER NULL.**  ``proposals`` is an ARRAY in the document, so a
    # ``null`` is a value it refuses outright -- and under the SDK's
    # ``None``-is-absence rule ``proposals=None`` and an absent ``proposals`` are
    # the same SDK state anyway (``model_dump`` excludes it either way).  Writing
    # the key as ``None`` therefore buys nothing and costs the whole response.
    # An adopter's EMPTY LIST is a different statement -- "proposals were all
    # omitted" -- and is carried through as ``[]``.
    if result.proposals is not None:
        payload["proposals"] = list(result.proposals)
    return GetProductsResponse.model_validate(payload)


def has_refine_support(platform: Any) -> bool:
    """Return True when refine is reachable through this platform.

    A platform supports refine if it implements ``refine_get_products``
    directly OR — in the case of a ``PlatformRouter`` — if any of its
    wired ProposalManagers declares the refine capability. The router
    itself doesn't expose ``refine_get_products``; refine routes
    through the ProposalManager's ``refine_products`` method on the
    proposal-side surface.
    """
    if callable(getattr(platform, "refine_get_products", None)):
        return True
    proposal_managers = getattr(platform, "_proposal_managers", None)
    if isinstance(proposal_managers, dict):
        for manager in proposal_managers.values():
            caps = getattr(manager, "capabilities", None)
            if getattr(caps, "refine", False) and callable(
                getattr(manager, "refine_products", None)
            ):
                return True
    return False


def _coerce_enum_value(value: Any) -> str | None:
    """Return a plain string for an enum or string value (None passthrough)."""
    if value is None:
        return None
    return value.value if hasattr(value, "value") else str(value)


__all__ = [
    "CacheScope",
    "RefineResult",
    "RefinementOutcome",
    "RefinementStatus",
    "assert_buying_mode_consistent",
    "build_refinement_applied",
    "has_refine_support",
    "project_refine_response",
    "refine_cache_scope",
]
