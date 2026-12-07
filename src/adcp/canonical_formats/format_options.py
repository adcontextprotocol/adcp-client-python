"""Closed-set ``format_options[]`` validation.

Per AdCP 3.1 ``Format.seller_preference`` (normative):

    `format_options[]` IS the closed set of accepted formats; anything
    outside the list is rejected at `create_media_buy` regardless of
    preference.

Sellers MUST reject a ``create_media_buy`` whose creative manifest
declares a ``format_kind`` outside the product's published
``format_options[]``. This module provides the pre-call guard.

Two helpers:

* :func:`validate_format_kind_in_options` — raises
  :class:`FormatKindNotInClosedSetError` when the kind is absent.
  Seller-side check; pair with an ``UNSUPPORTED_FEATURE`` error
  emitted on the wire response.
* :func:`find_declaration_by_kind` — looks up the matching declaration.
  When the closed set carries two or more declarations of the kind, the
  caller must name one with ``format_option_id``: AdCP 3.3 requires a
  seller to reject a manifest without ``format_option_ref`` there, and
  never to infer the option (adcontextprotocol/adcp#8625).
"""

from __future__ import annotations

from collections.abc import Iterable

from adcp.canonical_formats.identity import canonicalize_agent_url
from adcp.types import CanonicalFormatKind, Error, Format
from adcp.types.legacy import LegacyFormatId

FormatId = LegacyFormatId


class FormatKindNotInClosedSetError(ValueError):
    """Raised when a ``format_kind`` is not in the product's ``format_options[]``.

    Carries the rejected kind plus the closed set on the exception
    instance so handlers can surface them on the wire response (e.g.,
    via ``error.details.accepted_values``). Use :meth:`to_wire_error`
    to construct the response ``Error`` directly.
    """

    def __init__(
        self,
        format_kind: str,
        accepted_kinds: list[str],
    ) -> None:
        self.format_kind = format_kind
        self.accepted_kinds = accepted_kinds
        super().__init__(
            f"format_kind={format_kind!r} is not in the product's format_options[] "
            f"closed set (accepted: {sorted(set(accepted_kinds))!r})."
        )

    def to_wire_error(
        self,
        *,
        field: str = "manifest.format_kind",
        message: str | None = None,
    ) -> Error:
        """Build the wire-correct ``UNSUPPORTED_FEATURE`` ``Error`` for the response.

        Per ``error.json``, closed-set rejections SHOULD use
        ``details.rejected_value`` + ``details.accepted_values`` so
        buyer-side diagnostic tooling can surface the accepted set
        without per-seller pattern matching.

        Args:
            field: JSONPath-lite pointer to the rejected field on the
                buyer's request (default ``"manifest.format_kind"`` —
                the typical ``create_media_buy`` location).
            message: Override the default human-readable message.
        """
        return Error(
            code="UNSUPPORTED_FEATURE",
            message=message or str(self),
            field=field,
            details={
                "rejected_value": self.format_kind,
                "accepted_values": sorted(set(self.accepted_kinds)),
            },
        )


class FormatOptionRefRequiredError(ValueError):
    """Raised when a ``format_kind`` names several declarations and no option is chosen.

    AdCP 3.3: when two or more of a product's ``format_options`` share the
    manifest's ``format_kind``, ``format_option_ref`` is required, and a
    seller MUST reject the manifest without it rather than infer the option
    from which declaration the assets fit (adcontextprotocol/adcp#8625).
    Use :meth:`to_wire_error` to build the response ``Error``.
    """

    def __init__(self, format_kind: str, format_option_ids: list[str | None]) -> None:
        self.format_kind = format_kind
        self.format_option_ids = format_option_ids
        super().__init__(
            f"format_kind={format_kind!r} matches {len(format_option_ids)} declarations in the "
            "product's format_options[]; the manifest must name one with format_option_ref."
        )

    def to_wire_error(
        self,
        *,
        field: str = "manifest.format_option_ref",
        message: str | None = None,
    ) -> Error:
        """Build the ``VALIDATION_ERROR`` ``Error`` for the response.

        ``details.accepted_values`` lists the ``format_option_id`` values the
        manifest may reference, so the buyer can retry with one of them.
        """
        return Error(
            code="VALIDATION_ERROR",
            message=message or str(self),
            field=field,
            details={
                "format_kind": self.format_kind,
                "accepted_values": sorted({i for i in self.format_option_ids if i is not None}),
            },
        )


def _coerce_kind(value: str | CanonicalFormatKind) -> str:
    """Normalise the input to the wire string the schema uses."""
    if isinstance(value, CanonicalFormatKind):
        return value.value
    return value


def validate_format_kind_in_options(
    format_kind: str | CanonicalFormatKind,
    format_options: Iterable[Format],
) -> None:
    """Raise if ``format_kind`` isn't published in ``format_options[]``.

    Args:
        format_kind: The kind a buyer's manifest targets. Accepts both
            the wire-string form (``"image"``) and the typed enum form
            (``CanonicalFormatKind.image``).
        format_options: The product's closed set of accepted format
            declarations.

    Raises:
        FormatKindNotInClosedSetError: when no declaration in the closed
            set carries that ``format_kind``. The seller MUST surface
            ``UNSUPPORTED_FEATURE`` on the response.
    """
    wanted = _coerce_kind(format_kind)
    accepted = [_coerce_kind(d.format_kind) for d in format_options]
    if wanted not in accepted:
        raise FormatKindNotInClosedSetError(wanted, accepted)


def find_declaration_by_kind(
    format_kind: str | CanonicalFormatKind,
    format_options: Iterable[Format],
    *,
    format_option_id: str | None = None,
) -> Format | None:
    """Look up the declaration in ``format_options[]`` matching the kind.

    Disambiguates with ``format_option_id`` when the closed set carries
    multiple declarations sharing the same ``format_kind``, the case where
    the manifest's ``format_option_ref`` is required by the canonical
    contract.

    Args:
        format_kind: The kind to match. Accepts string or enum.
        format_options: The product's ``format_options[]``.
        format_option_id: When provided, only declarations whose
            ``format_option_id`` equals this value are considered a match.
            Pass the manifest's ``format_option_ref.format_option_id``.

    Returns:
        The matching declaration, or ``None`` when no declaration in the
        closed set satisfies the query.

    Raises:
        FormatOptionRefRequiredError: when ``format_option_id`` is omitted
            and two or more declarations carry ``format_kind``. AdCP 3.3
            requires the seller to reject that manifest, never to pick one
            (adcontextprotocol/adcp#8625).
    """
    wanted = _coerce_kind(format_kind)
    matches = [d for d in format_options if _coerce_kind(d.format_kind) == wanted]
    if format_option_id is None:
        if len(matches) > 1:
            raise FormatOptionRefRequiredError(wanted, [d.format_option_id for d in matches])
        return matches[0] if matches else None
    return next((d for d in matches if d.format_option_id == format_option_id), None)


def find_declaration_by_v1_format_id(
    format_id: FormatId,
    format_options: Iterable[Format],
) -> Format | None:
    """Look up the declaration whose ``v1_format_ref[]`` includes ``format_id``.

    Seller-side helper for processing v1 ``create_media_buy`` requests
    against a product publishing v2 ``format_options[]``. A buyer
    targeting a v1 ``format_id`` lands here: the SDK walks the closed
    set looking for the declaration that asserted this v1 ref.

    Matches on both ``agent_url`` and ``id`` — a v1 format identity is
    the ``(agent_url, id)`` pair, not the id alone. Returns the first
    declaration whose ``v1_format_ref[]`` contains a structurally equal
    entry.

    Args:
        format_id: The v1 ``FormatId`` the buyer's manifest targets.
        format_options: The product's ``format_options[]`` closed set.

    Returns:
        The matching declaration, or ``None`` when no declaration in the
        closed set asserts this v1 ref. ``None`` means the request
        should be rejected with ``UNSUPPORTED_FEATURE`` — the v1
        ``format_id`` is not a recognised entry for this product. If a
        caller expected a legacy ID such as ``display_300x250`` to match a
        parameterized canonical ref, use ``formats_are_equivalent`` or
        ``format_is_supported`` from :mod:`adcp.canonical_formats` instead of
        this closed-set v1 reference lookup.
    """
    target_url = canonicalize_agent_url(format_id.agent_url)
    target_id = format_id.id
    for decl in format_options:
        refs = decl.v1_format_ref or ()
        for ref in refs:
            ref_url = canonicalize_agent_url(ref.agent_url)
            if ref_url == target_url and ref.id == target_id:
                return decl
    return None


__all__ = [
    "FormatKindNotInClosedSetError",
    "FormatOptionRefRequiredError",
    "find_declaration_by_kind",
    "find_declaration_by_v1_format_id",
    "validate_format_kind_in_options",
]
