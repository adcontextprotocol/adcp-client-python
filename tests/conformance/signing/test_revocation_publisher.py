"""The list this SDK publishes must be one its own readers accept."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import ec, ed25519

from adcp.signing import (
    REVOCATION_LIST_TYP,
    AsyncCachingRevocationChecker,
    CachingRevocationChecker,
    FetchResult,
    InMemorySigningProvider,
    StaticJwksResolver,
    async_sign_revocation_list,
    build_revocation_list,
    sign_revocation_list,
)
from adcp.signing.crypto import ALG_ED25519, ALG_ES256, b64url_decode, b64url_encode

ISSUER = "https://seller.example.com"
URI = f"{ISSUER}/.well-known/governance-revocations.json"
NOW = datetime(2027, 1, 2, 12, 7, 31, tzinfo=timezone.utc)


def _key(alg: str) -> tuple[Any, dict[str, Any]]:
    common = {"use": "sig", "key_ops": ["verify"], "kid": "current"}
    if alg == ALG_ED25519:
        private: Any = ed25519.Ed25519PrivateKey.generate()
        x = b64url_encode(private.public_key().public_bytes_raw())
        return private, {"kty": "OKP", "crv": "Ed25519", "alg": "EdDSA", "x": x, **common}
    private = ec.generate_private_key(ec.SECP256R1())
    numbers = private.public_key().public_numbers()
    return private, {
        "kty": "EC",
        "crv": "P-256",
        "alg": "ES256",
        "x": b64url_encode(numbers.x.to_bytes(32, "big")),
        "y": b64url_encode(numbers.y.to_bytes(32, "big")),
        **common,
    }


def _flattened(token: str) -> dict[str, Any]:
    protected, payload, signature = token.split(".")
    return {"protected": protected, "payload": payload, "signature": signature}


def _checker(body: str | dict[str, Any], jwk: dict[str, Any]) -> CachingRevocationChecker:
    return CachingRevocationChecker(
        issuer=ISSUER,
        revocation_uri=URI,
        jwks_resolver=StaticJwksResolver({"keys": [jwk]}),
        fetcher=lambda uri, **_: FetchResult(body=body, etag=None),
        clock=lambda: 0.0,
        wall_clock=lambda: NOW,
    )


@pytest.mark.parametrize("alg", [ALG_ED25519, ALG_ES256])
@pytest.mark.parametrize("shape", ["compact", "flattened"])
def test_published_list_is_read_by_the_checker(alg: str, shape: str) -> None:
    private, jwk = _key(alg)
    token = sign_revocation_list(
        build_revocation_list(ISSUER, revoked_kids=["old"], now=NOW),
        private_key=private,
        key_id="current",
        alg=alg,
    )
    checker = _checker(token if shape == "compact" else _flattened(token), jwk)
    assert checker("old") is True
    assert checker("current") is False


async def test_provider_held_key_signs_a_list_the_async_checker_reads() -> None:
    private, jwk = _key(ALG_ES256)
    provider = InMemorySigningProvider(private_key=private, key_id="current", algorithm=ALG_ES256)
    token = await async_sign_revocation_list(
        build_revocation_list(ISSUER, revoked_kids=["old"], now=NOW), provider=provider
    )

    async def resolve(kid: str) -> dict[str, Any] | None:
        return jwk if kid == "current" else None

    async def fetch(uri: str, **_: Any) -> FetchResult:
        return FetchResult(body=_flattened(token), etag=None)

    checker = AsyncCachingRevocationChecker(
        issuer=ISSUER,
        revocation_uri=URI,
        jwks_resolver=resolve,
        fetcher=fetch,
        clock=lambda: 0.0,
        wall_clock=lambda: NOW,
    )
    assert await checker("old") is True
    assert await checker("current") is False


def test_payload_and_header_shape() -> None:
    private, _ = _key(ALG_ED25519)
    payload = build_revocation_list(
        "https://Seller.example.com/", revoked_kids=["b", "a", "b"], now=NOW
    )
    assert payload == {
        "version": int(datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc).timestamp()),
        "issuer": ISSUER,
        "updated": "2027-01-02T12:00:00Z",
        "next_update": "2027-01-02T12:15:00Z",
        "revoked_kids": ["a", "b"],
    }
    token = sign_revocation_list(payload, private_key=private, key_id="current", alg=ALG_ED25519)
    header, body, _ = token.split(".")
    assert json.loads(b64url_decode(header)) == {
        "alg": "EdDSA",
        "kid": "current",
        "typ": REVOCATION_LIST_TYP,
    }
    assert json.loads(b64url_decode(body)) == payload


def test_timestamps_hold_still_within_an_interval_and_then_advance() -> None:
    def build(at: datetime) -> dict[str, Any]:
        return build_revocation_list(ISSUER, revoked_kids=["old"], now=at, interval_seconds=600)

    start = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)
    other_zone = timezone(timedelta(hours=5, minutes=30))
    first = build(start)
    assert build(start + timedelta(seconds=599)) == first
    assert build(start.astimezone(other_zone)) == first
    assert build(start + timedelta(seconds=600))["version"] > first["version"]


def test_key_revoked_mid_interval_reaches_readers_at_their_next_poll() -> None:
    private, jwk = _key(ALG_ED25519)
    revoked: list[str] = []
    elapsed = 0.0

    def now() -> datetime:
        return NOW + timedelta(seconds=elapsed)

    def fetch(uri: str, **_: Any) -> FetchResult:
        payload = build_revocation_list(ISSUER, revoked_kids=revoked, now=now())
        token = sign_revocation_list(
            payload, private_key=private, key_id="current", alg=ALG_ED25519
        )
        return FetchResult(body=token, etag=None)

    checker = CachingRevocationChecker(
        issuer=ISSUER,
        revocation_uri=URI,
        jwks_resolver=StaticJwksResolver({"keys": [jwk]}),
        fetcher=fetch,
        clock=lambda: elapsed,
        wall_clock=now,
    )
    assert checker("old") is False
    revoked.append("old")
    elapsed = 15 * 60
    assert checker("old") is True


def test_revoked_jtis_are_published_only_when_given() -> None:
    assert "revoked_jtis" not in build_revocation_list(ISSUER, revoked_kids=[], now=NOW)
    payload = build_revocation_list(ISSUER, revoked_kids=[], revoked_jtis=["j"], now=NOW)
    assert payload["revoked_jtis"] == ["j"]


def test_revoked_key_cannot_sign_the_list() -> None:
    private, _ = _key(ALG_ED25519)
    payload = build_revocation_list(ISSUER, revoked_kids=["current"], now=NOW)
    with pytest.raises(ValueError, match="is revoked"):
        sign_revocation_list(payload, private_key=private, key_id="current", alg=ALG_ED25519)


@pytest.mark.parametrize("interval", [0, 59, 1801])
def test_interval_outside_the_specified_bounds_is_refused(interval: int) -> None:
    with pytest.raises(ValueError, match="interval_seconds"):
        build_revocation_list(ISSUER, revoked_kids=[], now=NOW, interval_seconds=interval)


@pytest.mark.parametrize(
    "issuer",
    [
        "http://seller.example.com",
        "https://seller.example.com/mcp",
        "https://seller.example.com?x=1",
        "https://user:pass@seller.example.com",
        "seller.example.com",
    ],
)
def test_issuer_must_be_an_https_origin(issuer: str) -> None:
    with pytest.raises(ValueError):
        build_revocation_list(issuer, revoked_kids=[], now=NOW)


def test_bad_arguments_are_refused() -> None:
    private, _ = _key(ALG_ED25519)
    with pytest.raises(TypeError, match="single string"):
        build_revocation_list(ISSUER, revoked_kids="old", now=NOW)
    with pytest.raises(ValueError, match="non-empty"):
        build_revocation_list(ISSUER, revoked_kids=[""], now=NOW)
    with pytest.raises(ValueError, match="timezone-aware"):
        build_revocation_list(ISSUER, revoked_kids=[], now=datetime(2027, 1, 2))
    payload = build_revocation_list(ISSUER, revoked_kids=[], now=NOW)
    with pytest.raises(ValueError, match="alg must be"):
        sign_revocation_list(payload, private_key=private, key_id="current", alg="EdDSA")
    with pytest.raises(ValueError, match="key_id"):
        sign_revocation_list(payload, private_key=private, key_id="", alg=ALG_ED25519)
