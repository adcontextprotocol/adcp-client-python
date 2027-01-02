"""Build and sign the revocation list an AdCP agent publishes.

The counterpart to :mod:`adcp.signing.revocation_fetcher`, which reads a list.
An agent that signs requests, webhooks or governance tokens serves one signed
list at ``{origin}/.well-known/governance-revocations.json`` so counterparties
can stop trusting a key before their JWKS cache expires.

:func:`build_revocation_list` is pure: no clock unless you omit ``now``, no
storage and no HTTP. Which keys are revoked, and the route that serves the
result, stay with the application::

    payload = build_revocation_list(
        "https://seller.example.com",
        revoked_kids=["seller-2026-01"],
    )
    body = sign_revocation_list(
        payload, private_key=key, key_id="seller-2026-02", alg="ed25519"
    )
    # Serve ``body`` with ``Content-Type: application/jose``.

Adapted from the Prebid Sales Agent's ``src/core/signing/revocation_list.py``
(https://github.com/prebid/salesagent, Apache License 2.0).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta, timezone
from typing import Any

from adcp.signing.crypto import (
    PrivateKey,
    b64url_encode,
    sign_signature_base,
)
from adcp.signing.jws import JWS_ALG_TO_INTERNAL
from adcp.signing.provider import SigningProvider
from adcp.signing.revocation_fetcher import (
    MIN_POLLING_INTERVAL_SECONDS,
    REVOCATION_LIST_TYP,
    _normalize_issuer,
)

DEFAULT_REVOCATION_INTERVAL_SECONDS = 15 * 60

# The specification's ceiling for how far ahead ``next_update`` may be.
MAX_REVOCATION_INTERVAL_SECONDS = 30 * 60

_INTERNAL_ALG_TO_JWS = {internal: name for name, internal in JWS_ALG_TO_INTERNAL.items()}


def build_revocation_list(
    issuer: str,
    *,
    revoked_kids: Iterable[str],
    revoked_jtis: Iterable[str] | None = None,
    now: datetime | None = None,
    interval_seconds: int = DEFAULT_REVOCATION_INTERVAL_SECONDS,
) -> dict[str, Any]:
    """Return the unsigned revocation list for ``issuer``.

    ``updated`` is rounded down to a multiple of ``interval_seconds``, so every
    process serving the list builds the same payload within one interval and the
    document stays cacheable. ``next_update`` is one interval later. A key
    revoked part-way through an interval appears in the next response; the
    timestamps do not move, and readers accept a list whose ``updated`` is equal
    to the one they hold.

    :param issuer: The origin the list governs, such as
        ``https://seller.example.com``. It may not carry a path or query.
    :param revoked_kids: Every key id ever revoked. Revocations are permanent:
        dropping an id from a later list makes the key trusted again.
    :param revoked_jtis: Revoked governance token ids. Omit it for a list that
        covers only request-signing and webhook-signing keys.
    :param now: The current time, timezone-aware. Defaults to the system clock.
    :param interval_seconds: How often readers should poll, from 60 seconds to
        30 minutes.
    """
    if not MIN_POLLING_INTERVAL_SECONDS <= interval_seconds <= MAX_REVOCATION_INTERVAL_SECONDS:
        raise ValueError(
            f"interval_seconds must be between {MIN_POLLING_INTERVAL_SECONDS} and "
            f"{MAX_REVOCATION_INTERVAL_SECONDS}, got {interval_seconds}"
        )
    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    updated_ts = int(now.timestamp()) // interval_seconds * interval_seconds
    updated = datetime.fromtimestamp(updated_ts, tz=timezone.utc)
    payload: dict[str, Any] = {
        "version": updated_ts,
        "issuer": _issuer_origin(issuer),
        "updated": _rfc3339(updated),
        "next_update": _rfc3339(updated + timedelta(seconds=interval_seconds)),
        "revoked_kids": _identifiers("revoked_kids", revoked_kids),
    }
    if revoked_jtis is not None:
        payload["revoked_jtis"] = _identifiers("revoked_jtis", revoked_jtis)
    return payload


def sign_revocation_list(
    payload: Mapping[str, Any],
    *,
    private_key: PrivateKey,
    key_id: str,
    alg: str,
) -> str:
    """Sign ``payload`` and return it as a compact JWS.

    ``key_id`` must name a key in the JWKS readers use for this issuer, and may
    not be one of the keys the list revokes. ``alg`` is ``"ed25519"`` or
    ``"ecdsa-p256-sha256"``, as for :func:`adcp.signing.sign_request`.

    The specification accepts the compact and flattened JSON forms. Compact is
    returned because every released version of this SDK can read it.
    """
    signing_input = _signing_input(payload, key_id=key_id, alg=alg)
    signature = sign_signature_base(
        alg=alg, private_key=private_key, signature_base=signing_input.encode("ascii")
    )
    return f"{signing_input}.{b64url_encode(signature)}"


async def async_sign_revocation_list(
    payload: Mapping[str, Any], *, provider: SigningProvider
) -> str:
    """Like :func:`sign_revocation_list`, with the key held by ``provider``."""
    signing_input = _signing_input(payload, key_id=provider.key_id(), alg=provider.algorithm())
    signature = await provider.sign(signing_input.encode("ascii"))
    return f"{signing_input}.{b64url_encode(signature)}"


def _signing_input(payload: Mapping[str, Any], *, key_id: str, alg: str) -> str:
    if alg not in _INTERNAL_ALG_TO_JWS:
        raise ValueError(f"alg must be one of {sorted(_INTERNAL_ALG_TO_JWS)}, got {alg!r}")
    if not key_id:
        raise ValueError("key_id must be a non-empty string")
    if key_id in payload.get("revoked_kids", ()):
        raise ValueError(f"key {key_id!r} is revoked and cannot sign the list that revokes it")
    header = {"alg": _INTERNAL_ALG_TO_JWS[alg], "kid": key_id, "typ": REVOCATION_LIST_TYP}
    return f"{_segment(header)}.{_segment(payload)}"


def _segment(value: Mapping[str, Any]) -> str:
    return b64url_encode(json.dumps(dict(value), separators=(",", ":")).encode("utf-8"))


def _identifiers(name: str, values: Iterable[str]) -> list[str]:
    if isinstance(values, str):
        raise TypeError(f"{name} must be a collection of strings, not a single string")
    unique = set(values)
    if any(not isinstance(value, str) or not value for value in unique):
        raise ValueError(f"{name} must contain only non-empty strings")
    return sorted(unique)


def _issuer_origin(issuer: str) -> str:
    origin = _normalize_issuer(issuer)
    if not origin.startswith("https://"):
        raise ValueError(f"issuer must be an https origin, got {issuer!r}")
    _, _, rest = issuer.partition("://")
    if rest.rstrip("/").count("/") or "?" in rest or "#" in rest:
        raise ValueError(f"issuer must be an origin without a path or query, got {issuer!r}")
    return origin


def _rfc3339(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "DEFAULT_REVOCATION_INTERVAL_SECONDS",
    "MAX_REVOCATION_INTERVAL_SECONDS",
    "async_sign_revocation_list",
    "build_revocation_list",
    "sign_revocation_list",
]
