from __future__ import annotations

"""
Utilities for fetching, parsing, and validating adagents.json files per the AdCP specification.

Publishers declare authorized sales agents via adagents.json files hosted at
https://{publisher_domain}/.well-known/adagents.json. This module provides utilities
for sales agents to verify they are authorized for specific properties.
"""

import asyncio
import ipaddress
import json
import logging
import re
import socket
from collections.abc import Awaitable, Callable, Iterable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, TypeAlias
from urllib.parse import quote, urljoin, urlparse, urlsplit

import httpx
import idna
from pydantic import Field
from pydantic import ValidationError as PydanticValidationError

from adcp.exceptions import (
    AdagentsAccessBlockedError,
    AdagentsHTTPError,
    AdagentsNotFoundError,
    AdagentsTimeoutError,
    AdagentsValidationError,
)
from adcp.signing._strict_json import parse_strict_json
from adcp.signing.etld import registrable_domain, same_registrable_domain
from adcp.types.base import AdCPBaseModel
from adcp.validation import ValidationError, validate_adagents

logger = logging.getLogger(__name__)


async def fetch_publisher_signing_pins(
    publisher_domains: list[str] | tuple[str, ...],
    agent_url: str,
) -> dict[str, list[dict[str, Any]] | None]:
    """Fetch current pins for inventory selected from a verifier's own records.

    Calls the uncached fetch path so a second call force-refreshes adagents.json.
    Every ``authorized_agents[]`` entry that matches the agent counts: one with
    the agent's URL, and an origin-only entry for its origin (AdCP 3.3,
    adcontextprotocol/adcp#8943, #9016). The agent is pinned only if every
    matching entry carries ``signing_keys``. One without them (absent or empty)
    leaves it unpinned (``None``). Otherwise the pin is the union of their keys,
    and copies of one key keep the earliest ``revoked_at``. A malformed
    ``signing_keys`` value contributes no key. A publisher that authorizes no
    matching entry fails closed. Pins are per publisher domain: a message's
    narrower scope (property, window, country, collection, placement) is not
    evaluated here, so every matching entry of the domain counts.
    """
    from adcp.signing.canonical import canonicalize_target_uri

    # An agent URL that names no agent (malformed, not HTTP(S), or carrying
    # userinfo) fails the lookup; so does a malformed entry URL below.
    if _canonical_agent_url(agent_url) is None:
        raise ValueError("agent_url must be an HTTP(S) URL without userinfo")
    # The 3.3 Agent URL matching rule: an origin-only entry authorizes the
    # agent at that origin, whatever its path (adcontextprotocol/adcp#8862).
    # An entry with a query, even an empty ``?``, is not origin-only, and a
    # URL carrying userinfo matches nothing (adcontextprotocol/adcp#9011).
    matches_agent = _agent_matcher(agent_url, ORIGIN_ONLY_AGENT_MATCHING_SINCE)
    pins: dict[str, list[dict[str, Any]] | None] = {}
    for domain in publisher_domains:
        record = await fetch_adagents(domain)
        matches = []
        for entry in record.get("authorized_agents", []):
            if not isinstance(entry, dict) or not isinstance(entry.get("url"), str):
                continue
            canonicalize_target_uri(_whatwg_special_url(entry["url"]) or entry["url"])
            if matches_agent(entry["url"]):
                matches.append(entry)
        if not matches:
            raise ValueError("publisher must authorize a matching agent")
        if any(entry.get("signing_keys") in (None, []) for entry in matches):
            pins[domain] = None
            continue
        pins[domain] = _merge_signing_pins(
            key
            for entry in matches
            if isinstance(entry["signing_keys"], list)
            for key in entry["signing_keys"]
            if isinstance(key, dict)
        )
    return pins


def _merge_signing_pins(keys: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Union pinned keys, one per RFC 7638 thumbprint with the earliest ``revoked_at``.

    A copy whose ``revoked_at`` cannot be read counts as the earliest, so the
    key stays refused rather than accepted through another copy.
    """
    from adcp.signing.publisher_pins import jwk_thumbprint

    def revoked(key: dict[str, Any]) -> float:
        value = key.get("revoked_at")
        if value is None:
            return float("inf")
        if not isinstance(value, str):
            return float("-inf")
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return float("-inf")
        return moment.timestamp() if moment.tzinfo is not None else float("-inf")

    merged: dict[str, dict[str, Any]] = {}
    for key in keys:
        thumbprint = jwk_thumbprint(key)
        if thumbprint is None:
            continue
        kept = merged.get(thumbprint)
        if kept is None or revoked(key) < revoked(kept):
            merged[thumbprint] = key
    return list(merged.values())


DiscoveryMethod = Literal["direct", "authoritative_location", "ads_txt_managerdomain"]
PropertyResolutionMode = Literal["strict", "permissive"]
AdagentsTransportFactory: TypeAlias = Callable[
    [str, float], AbstractAsyncContextManager[httpx.AsyncClient]
]
"""Create a fresh SDK-owned client context for a URL and timeout in seconds.

The SDK still applies URL/DNS gates, size caps and explicit redirect policies.
A custom factory owns transport-level DNS pinning, proxy and credential policy;
use the default factory for SDK-provided DNS-rebinding protection.
"""
_BARE_AUTHORIZED_AGENT_KEYS = {"url", "authorized_for"}
_CATALOG_CONTENT_FIELDS = ("formats", "properties", "placements", "collections", "signals")
_COMMUNITY_FORMAT_REGISTRY_ORIGIN = ("https", "creative.adcontextprotocol.org", 443)


# authorization_type discriminator -> required selector field, per the AdCP
# adagents.json JSON Schema (every authorized_agents entry must satisfy one
# of the oneOf variants with the matching selector array).
_AUTHORIZATION_TYPE_TO_SELECTOR: dict[str, str] = {
    "property_ids": "property_ids",
    "property_tags": "property_tags",
    "inline_properties": "properties",
    "publisher_properties": "publisher_properties",
    "signal_ids": "signal_ids",
    "signal_tags": "signal_tags",
}

EntryErrorKind = Literal[
    "missing_authorized_agents",
    "missing_url",
    "missing_authorized_for",
    "missing_authorization_type",
    "unknown_authorization_type",
    "missing_selector_for_type",
    "not_an_object",
    "empty_authorized_agents",
    "reference_renderer_missing_catalog_metadata",
    "invalid_reference_renderer",
    "reference_renderer_revision_mismatch",
    "reference_renderer_untrusted_origin",
]


@dataclass(frozen=True)
class AdagentsEntryError:
    """A single schema violation found in an adagents.json file.

    ``kind`` is a stable string literal callers can branch on (e.g.,
    distinguish a publisher who shipped bare entries from one who picked
    an unknown authorization_type). ``message`` is developer-facing and
    its wording may change between releases — pattern-match on ``kind``
    when surfacing publisher-facing diagnostics.

    For file-level errors (e.g., an empty authorization and catalog file)
    ``index`` is ``-1`` and ``url`` is ``None``.
    """

    index: int
    kind: EntryErrorKind
    message: str
    url: str | None = None


@dataclass(frozen=True)
class AdagentsValidationReport:
    """Result of structurally validating a parsed adagents.json.

    Distinguishes the two failure modes that
    :func:`get_properties_by_agent` collapses into an empty list:
    a schema-invalid file (``schema_valid`` is False, ``errors`` populated)
    versus a valid file that simply doesn't list the caller's agent.

    ``authorized_agents_count`` and ``properties_count`` reflect the
    array lengths as observed in the input — they are reported regardless
    of ``schema_valid`` so callers can show "0 agents listed" diagnostics
    on partially-broken files.

    ``is_reference`` is True for the URL-reference variant of the schema
    (an ``authoritative_location`` pointer with no inline
    ``authorized_agents`` array). Callers that received a report with
    ``is_reference=True`` should follow the redirect (e.g., via
    :func:`fetch_adagents`) and validate the resolved file. This flag
    lets callers distinguish a legitimate URL-reference file from an inline
    catalog-only file. AdCP 3.2 permits ``authorized_agents: []`` when at least
    one of ``formats``, ``properties``, ``placements``, ``collections``, or
    ``signals`` is non-empty; that catalog content grants no sales authority.
    """

    schema_valid: bool
    errors: list[AdagentsEntryError]
    authorized_agents_count: int
    properties_count: int
    is_reference: bool = False


@dataclass
class AdAgentsValidationResult:
    """Result of discovering and validating a publisher's adagents.json.

    ``discovery_method`` records which path produced ``data``:
    ``direct`` for ``/.well-known/adagents.json`` on the publisher,
    ``authoritative_location`` for a URL-reference redirect, and
    ``ads_txt_managerdomain`` for the one-hop ads.txt MANAGERDOMAIN
    fallback (RFC 4175). ``manager_domain`` is set only on the
    managerdomain path.
    """

    domain: str
    url: str
    discovery_method: DiscoveryMethod = "direct"
    manager_domain: str | None = None
    data: dict[str, Any] | None = None
    valid: bool = False
    errors: list[str] = field(default_factory=list)


_MANAGERDOMAIN_RE = re.compile(
    r"^\s*managerdomain\s*=\s*([A-Za-z0-9.\-]+)\s*(?:#.*)?$",
    re.IGNORECASE,
)


def parse_managerdomains(ads_txt_content: str) -> list[str]:
    """Extract MANAGERDOMAIN= directives from ads.txt content.

    Per IAB ads.txt: only directive-form lines
    (``MANAGERDOMAIN=value``) count — pure comment lines beginning with
    ``#`` are rejected. Order in source is preserved so callers can
    apply last-wins.
    """
    managers: list[str] = []
    for line in ads_txt_content.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            continue
        match = _MANAGERDOMAIN_RE.match(line)
        if match:
            managers.append(match.group(1).lower())
    return managers


# Preserve the former private spelling for existing integrations.
_parse_managerdomains = parse_managerdomains


def _normalize_domain(domain: str) -> str:
    """Normalize domain for comparison - strip, lowercase, remove trailing dots/slashes.

    Args:
        domain: Domain to normalize

    Returns:
        Normalized domain string

    Raises:
        AdagentsValidationError: If domain contains invalid patterns
    """
    domain = domain.strip().lower()
    # Remove both trailing slashes and dots iteratively
    while domain.endswith("/") or domain.endswith("."):
        domain = domain.rstrip("/").rstrip(".")

    # Check for invalid patterns
    if not domain or ".." in domain:
        raise AdagentsValidationError(f"Invalid domain format: {domain!r}")

    return domain


# Hostnames that resolve to cloud metadata services or local-only namespaces.
# `.internal` is the GCP convention; `.local` is RFC 6762 mDNS.
_INTERNAL_HOSTNAMES: frozenset[str] = frozenset(
    {"localhost", "localhost.localdomain", "metadata.google.internal"}
)


def _check_safe_host(hostname: str, context: str) -> None:
    """Reject hostnames that target loopback, link-local, private, or metadata services.

    Used for every outbound HTTP target derived from publisher-controlled
    input (publisher_domain, authoritative_location, MANAGERDOMAIN). This
    is a string-level gate — it catches IP literals and well-known
    private hostnames, but does not pin DNS resolution. A hostile DNS
    server that returns a public IP on first lookup and a private IP on
    connect (DNS rebinding) is out of scope; see security follow-up.
    """
    if not hostname:
        raise AdagentsValidationError(f"{context} must have a hostname")
    if hostname in _INTERNAL_HOSTNAMES or hostname.endswith(".local"):
        raise AdagentsValidationError(f"{context} must not target localhost or internal hostnames")
    if hostname.endswith(".internal"):
        raise AdagentsValidationError(f"{context} must not target an .internal hostname")
    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        return
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
        raise AdagentsValidationError(f"{context} must not target a private/reserved address")


# Reserved TLDs (RFC 6761) and second-level domains (RFC 2606) that never
# resolve in the public DNS. Tests use these consistently; skipping the
# resolve gate on them saves every test from having to mock
# socket.getaddrinfo while still applying the gate to real-world hostnames.
_NON_RESOLVING_SUFFIXES: tuple[str, ...] = (
    ".example",
    ".test",
    ".invalid",
    ".localhost",
    ".example.com",
    ".example.net",
    ".example.org",
)
_NON_RESOLVING_HOSTS: frozenset[str] = frozenset({"example.com", "example.net", "example.org"})


async def _dns_validate_host(host: str, port: int) -> None:
    """Resolve a hostname once and gate every returned address.

    Closes the common SSRF path where a public-looking hostname's DNS
    points at a private address (e.g. ``metadata.example.com`` →
    ``169.254.169.254``). ``_check_safe_host`` only sees the string;
    this helper sees what the resolver returns.

    SDK-owned default clients additionally resolve/validate and pin the connect
    IP via _owned_pinned_client. For injected clients/custom factories, this
    pre-check cannot control a later resolution by the caller's transport.
    """
    if not host:
        return
    try:
        ipaddress.ip_address(host)
        return  # IP literal — already gated by _check_safe_host
    except ValueError:
        pass
    if host in _NON_RESOLVING_HOSTS or host.endswith(_NON_RESOLVING_SUFFIXES):
        return
    loop = asyncio.get_running_loop()
    try:
        # Run via executor (not loop.getaddrinfo) so tests can mock
        # socket.getaddrinfo at the C-level entry point — patching the
        # concrete event loop's bound method doesn't intercept reliably.
        infos = await loop.run_in_executor(
            None, lambda: socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        )
    except socket.gaierror as e:
        raise AdagentsValidationError(f"DNS resolution failed for {host!r}: {e}") from e
    for info in infos:
        addr = info[4][0]
        if isinstance(addr, str):
            _check_safe_host(addr, "resolved address")


def _owned_pinned_client(url: str, timeout: float) -> httpx.AsyncClient:
    """Build an SDK-owned ``AsyncClient`` pinned to ``url``'s validated IP.

    Resolves the host once via :func:`resolve_and_validate_host` and wires
    the resulting IP into an :class:`AsyncIpPinnedTransport`, so httpx
    connects to the address the SSRF gate approved instead of re-resolving
    at connect time. This is what closes the DNS-rebinding TOCTOU that the
    :func:`_dns_validate_host` pre-check alone leaves open: the pre-check
    and the connect now observe the *same* resolution.

    ``trust_env=False`` so an ``HTTPS_PROXY`` / ``HTTP_PROXY`` in the
    environment can't route the request through a proxy pool that ignores
    the pinned backend — that would reopen the same TOCTOU.

    Only call this from branches where the SDK owns transport construction.
    When a caller injects their own client the SDK does not control the
    transport, so the pre-check remains the only available guard there.

    Raises:
        AdagentsValidationError: If the host doesn't resolve or every
            resolved address is in a blocked/reserved range. Maps the
            transport layer's :class:`SSRFValidationError` onto the
            adagents error type so callers see one exception family.
    """
    # Lazy import: keeps httpcore (a transport-only dependency) off the
    # adagents module-load path and avoids a load-time cycle, matching
    # adcp.signing.jwks.default_jwks_fetcher.
    from adcp.signing.ip_pinned_transport import build_async_ip_pinned_transport
    from adcp.signing.jwks import SSRFValidationError

    try:
        transport = build_async_ip_pinned_transport(url)
    except SSRFValidationError as e:
        raise AdagentsValidationError(f"SSRF validation failed for {url!r}: {e}") from e
    return httpx.AsyncClient(transport=transport, timeout=timeout, trust_env=False)


def _validate_publisher_domain(domain: str) -> str:
    """Validate and sanitize publisher domain for security.

    Args:
        domain: Publisher domain to validate

    Returns:
        Validated and normalized domain

    Raises:
        AdagentsValidationError: If domain is invalid or contains suspicious characters
    """
    # Check for suspicious characters BEFORE stripping (to catch injection attempts)
    suspicious_chars = ["\\", "@", "\n", "\r", "\t"]
    for char in suspicious_chars:
        if char in domain:
            raise AdagentsValidationError(f"Invalid character in publisher domain: {char!r}")

    domain = domain.strip()

    # Check basic constraints
    if not domain:
        raise AdagentsValidationError("Publisher domain cannot be empty")
    if len(domain) > 253:  # DNS maximum length
        raise AdagentsValidationError(f"Publisher domain too long: {len(domain)} chars (max 253)")

    # Check for spaces after stripping leading/trailing whitespace
    if " " in domain:
        raise AdagentsValidationError("Invalid character in publisher domain: ' '")

    # Remove protocol if present (common user error) - do this BEFORE checking for slashes
    if "://" in domain:
        domain = domain.split("://", 1)[1]

    # Remove path if present (should only be domain) - do this BEFORE checking for slashes
    if "/" in domain:
        domain = domain.split("/", 1)[0]

    # Normalize
    domain = _normalize_domain(domain)

    # Final validation - must look like a domain
    if "." not in domain:
        raise AdagentsValidationError(f"Publisher domain must contain at least one dot: {domain!r}")

    # SSRF gate: reject IP literals and internal hostnames.
    _check_safe_host(domain, "publisher_domain")

    return domain


def _validate_redirect_url(url: str) -> None:
    """Validate an authoritative_location URL is safe to follow.

    Rejects private/reserved IP addresses and localhost to prevent SSRF attacks
    where a malicious publisher redirects the SDK to internal services.

    Args:
        url: The HTTPS URL to validate

    Raises:
        AdagentsValidationError: If the URL targets a private/reserved address
    """
    parsed = urlparse(url)
    _check_safe_host(parsed.hostname or "", "authoritative_location")


def _idna_ascii_host(hostname: str, context: str) -> str:
    """Normalize a hostname to IDNA ASCII for eTLD+1 comparisons."""
    try:
        return idna.encode(hostname.rstrip("."), uts46=True).decode("ascii").lower()
    except idna.IDNAError as e:
        raise AdagentsValidationError(f"{context} has invalid IDNA hostname: {hostname!r}") from e


def _resolve_well_known_redirect_url(
    *,
    current_url: str,
    location: str | None,
    original_hostname: str,
) -> str:
    if not location:
        raise AdagentsValidationError("adagents.json redirect missing Location header")

    next_url = urljoin(current_url, location)
    parsed = urlparse(next_url)
    if parsed.scheme != "https":
        raise AdagentsValidationError(f"adagents.json redirect must be an HTTPS URL: {next_url!r}")
    next_hostname = parsed.hostname or ""
    _check_safe_host(next_hostname, "adagents.json redirect")

    original = _idna_ascii_host(original_hostname, "publisher_domain")
    target = _idna_ascii_host(next_hostname, "adagents.json redirect")
    if not same_registrable_domain(original, target):
        raise AdagentsValidationError(
            "adagents.json redirect must stay within the original registrable domain"
        )

    return next_url


def normalize_url(url: str) -> str:
    """Return a protocol-agnostic URL key with host case/default ports normalized.

    Paths remain case-sensitive. Query strings and fragments are ignored, and
    trailing path slashes are removed, preserving the existing matching rules.
    Only the default port for the supplied scheme is removed (80 for HTTP,
    443 for HTTPS); non-default ports remain significant. Surrounding
    whitespace is stripped, so a padded adagents.json ``url`` still matches.
    """
    parsed = urlparse(url.strip())
    authority = parsed.netloc
    if parsed.hostname is not None:
        host = parsed.hostname.lower()
        if ":" in host:
            host = f"[{host}]"
        port = parsed.port
        if port is not None and (parsed.scheme.lower(), port) not in {("http", 80), ("https", 443)}:
            host += f":{port}"
        userinfo = authority.rsplit("@", 1)[0] + "@" if "@" in authority else ""
        authority = userinfo + host
    return (authority + parsed.path).rstrip("/")


ORIGIN_ONLY_AGENT_MATCHING_SINCE = "3.3.0-beta.0"
"""First AdCP release whose origin-only ``authorized_agents[].url`` rule applies.

DR-0023 / adcontextprotocol/adcp#8862. Every 3.3 prerelease counts, as for the
SDK's other 3.3 gates.
"""


def uses_origin_only_agent_matching(adcp_version: str | None = None) -> bool:
    """Whether ``adcp_version`` matches ``authorized_agents[].url`` under the 3.3 rules.

    ``adcp_version`` is the negotiated or targeted AdCP release, as a release
    (``"3.2"``, ``"3.3-rc.3"``) or a full bundle version (``"3.3.0"``).
    ``None`` uses the release this SDK is pinned to. Pass the release your
    side negotiated or targets, never one the agent being checked asserted,
    so the counterparty cannot choose its own matching rule.

    Raises:
        ValueError: ``adcp_version`` is given but is not a parseable AdCP
            version string. It is never treated as some other release,
            since the pre-3.3 rule ignores the scheme.
    """
    from adcp._version import (
        is_adcp_version_at_least,
        resolve_adcp_version,
        resolve_adcp_version_alias,
    )

    if adcp_version is None:
        version = resolve_adcp_version(None)
    elif isinstance(adcp_version, str) and adcp_version.strip():
        version = resolve_adcp_version_alias(adcp_version.strip())
    else:
        raise ValueError(f"adcp_version {adcp_version!r} is not an AdCP version string")
    try:
        return is_adcp_version_at_least(version, ORIGIN_ONLY_AGENT_MATCHING_SINCE)
    except ValueError as exc:
        raise ValueError(f"adcp_version {adcp_version!r} is not an AdCP version string") from exc


_SCHEME_PREFIX = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
# WHATWG URL: leading and trailing C0 controls and spaces are stripped.
_C0_OR_SPACE = "".join(chr(c) for c in range(0x21))


def _whatwg_special_url(url: object) -> str | None:
    """Spell an HTTP(S) URL as the WHATWG URL parser reads it, or ``None``.

    For the special schemes ``http`` and ``https`` the WHATWG parser, which
    Node and browsers use, reads a backslash before the query or fragment as
    ``/``, and ignores how many slashes follow ``scheme:``, so
    ``https:host/p`` and ``https:\\\\host\\p`` both name ``https://host/p``.
    The AdCP server canonicalizes agent URLs through Node, so it matches them
    that way (adcontextprotocol/adcp#9011). Python's ``urlsplit`` instead
    reads ``host\\p`` as the host and ``https:host/p`` as having no host.

    Returns ``None`` for a non-string, a URL whose scheme is not ``http`` or
    ``https``, and one with nothing after the slashes. Surrounding C0
    controls and spaces are stripped, as WHATWG does.
    """
    if not isinstance(url, str):
        return None
    raw = url.strip(_C0_OR_SPACE)
    scheme_match = _SCHEME_PREFIX.match(raw)
    if scheme_match is None:
        return None
    scheme = scheme_match.group(1).lower()
    if scheme not in ("http", "https"):
        return None
    rest = raw[scheme_match.end() :]
    split_at = min((i for i in (rest.find("?"), rest.find("#")) if i >= 0), default=len(rest))
    rest = rest[:split_at].replace("\\", "/") + rest[split_at:]
    rest = rest.lstrip("/")
    if not rest or rest[0] in "?#":
        return None
    return f"{scheme}://{rest}"


@dataclass(frozen=True)
class _CanonicalAgentUrl:
    url: str
    origin: str
    origin_only: bool


def _canonical_agent_url(url: object) -> _CanonicalAgentUrl | None:
    """Canonicalize an agent URL under the AdCP URL canonicalization rules, or ``None``.

    Scheme and host are lowercased, default ports dropped, dot segments,
    fragments and unreserved percent-encoding normalized away, and one
    trailing root dot removed from a DNS host. ``None`` (matches nothing) for
    a non-HTTP(S) or unparseable URL, a host ending in more than one dot, and
    a URL carrying userinfo: credentials are rejected, never stripped, as the
    AdCP server and the TypeScript SDK do (adcontextprotocol/adcp#9011).

    The URL is first read as the WHATWG URL parser reads an HTTP(S) URL, as
    Node and browsers do (see :func:`_whatwg_special_url`), so
    ``https:agent.example.com/mcp`` and ``https://agent.example.com\\mcp``
    name the agent at ``https://agent.example.com/mcp``.
    """
    from adcp.signing.canonical import canonicalize_target_uri

    raw = _whatwg_special_url(url)
    if raw is None:
        return None
    try:
        parts = urlsplit(raw)
    except ValueError:
        return None
    if not parts.netloc or "@" in parts.netloc:
        return None
    try:
        canonical = canonicalize_target_uri(raw)
    except ValueError:
        return None
    canonical_parts = urlsplit(canonical)
    origin = f"{canonical_parts.scheme}://{canonical_parts.netloc}"
    # canonicalize_target_uri keeps an empty query as a trailing ``?``, so a
    # ``?`` anywhere means the entry carries a query and is not origin-only.
    return _CanonicalAgentUrl(
        url=canonical,
        origin=origin,
        origin_only=canonical_parts.path == "/" and "?" not in canonical,
    )


def _legacy_agent_url_key(url: object) -> str | None:
    """The pre-3.3 matching key: :func:`normalize_url`, refusing userinfo."""
    if not isinstance(url, str) or not url.strip():
        return None
    try:
        parsed = urlparse(url.strip())
        if "@" in parsed.netloc:
            return None
        return normalize_url(url)
    except ValueError:
        return None


def _agent_matcher(agent_url: str, adcp_version: str | None) -> Callable[[object], bool]:
    """Build the ``authorized_agents[].url`` predicate for one agent URL."""
    if not uses_origin_only_agent_matching(adcp_version):
        agent_key = _legacy_agent_url_key(agent_url)

        def legacy(entry_url: object) -> bool:
            return agent_key is not None and _legacy_agent_url_key(entry_url) == agent_key

        return legacy

    agent = _canonical_agent_url(agent_url)

    def spec(entry_url: object) -> bool:
        if agent is None:
            return False
        entry = _canonical_agent_url(entry_url)
        if entry is None:
            return False
        return entry.url == agent.url or (entry.origin_only and entry.origin == agent.origin)

    return spec


def agent_url_matches_authorized_entry(
    entry_url: str, agent_url: str, *, adcp_version: str | None = None
) -> bool:
    """Whether ``agent_url`` matches one ``authorized_agents[].url`` entry.

    At AdCP 3.3 or later (``adcp_version``, default the SDK's pinned release),
    the adagents.json "Agent URL matching" rules apply (DR-0023,
    adcontextprotocol/adcp#8862, #9011). Both URLs are canonicalized with the
    AdCP URL canonicalization rules, so scheme and host case, default ports,
    dot segments, unreserved percent-encoding, fragments and one trailing root
    dot on the host never matter, while the scheme, host and port always do.

    - An origin-only entry, whose canonical form has the root path and no
      query (``https://agent.example.com`` or ``https://agent.example.com/``),
      matches every agent URL at the same canonical origin, including
      ``https://agent.example.com/mcp``.
    - Any other entry, including one with a query (even an empty ``?``),
      matches only the same canonical URL: path case, a trailing slash
      (``/mcp`` vs ``/mcp/``) and the query stay significant.
    - A URL carrying userinfo, a host ending in more than one dot, a
      non-HTTP(S) URL and an unparseable URL match nothing.

    Below AdCP 3.3 the pre-3.3 rule is kept: :func:`normalize_url` equality,
    so an origin-only entry matches only an agent served at that origin's
    root. A URL carrying userinfo matches nothing there either.

    Supply-path verification is not affected; it keeps exact matching until
    a new supply-path semantics version (AdCP 4.0).

    Pass the release your side negotiated or targets as ``adcp_version``.
    Never pass a version the agent being checked asserted: it would choose
    its own matching rule. An ``adcp_version`` that does not parse raises
    ``ValueError``.
    """
    return _agent_matcher(agent_url, adcp_version)(entry_url)


def find_authorized_agent_entries(
    adagents_data: dict[str, Any],
    agent_url: str,
    *,
    adcp_version: str | None = None,
) -> list[dict[str, Any]]:
    """Return all entries listing an agent, independently of property binding.

    A non-empty result distinguishes a listed agent whose selectors resolve to
    no properties from an unlisted agent. Entries are returned in document order
    without copying or modifying them. Malformed sibling entries and URL values
    are skipped. Each entry is matched with
    :func:`agent_url_matches_authorized_entry` under ``adcp_version`` (default
    the SDK's pinned release): at AdCP 3.3 or later an origin-only entry lists
    every agent at its origin, whatever the agent's path, and every matching
    entry is returned, so callers take the union of their scopes
    (adcontextprotocol/adcp#9011). Never pass a version the agent being
    checked asserted: it would choose its own matching rule.

    Raises AdagentsValidationError if the document is not an object with an
    ``authorized_agents`` array, and ValueError if ``adcp_version`` is given
    but does not parse.
    """
    if not isinstance(adagents_data, dict):
        raise AdagentsValidationError("adagents_data must be a dictionary")
    authorized_agents = adagents_data.get("authorized_agents")
    if not isinstance(authorized_agents, list):
        raise AdagentsValidationError("adagents.json must have 'authorized_agents' array")
    matches_agent = _agent_matcher(agent_url, adcp_version)
    return [
        agent
        for agent in authorized_agents
        if isinstance(agent, dict) and matches_agent(agent.get("url"))
    ]


def domain_matches(property_domain: str, agent_domain_pattern: str) -> bool:
    """Check if domains match per AdCP rules.

    Rules:
    - Exact match always succeeds
    - 'example.com' matches www.example.com, m.example.com (common subdomains)
    - 'subdomain.example.com' matches that specific subdomain only
    - '*.example.com' matches all subdomains

    Args:
        property_domain: Domain from property
        agent_domain_pattern: Domain pattern from adagents.json

    Returns:
        True if domains match per AdCP rules
    """
    # Normalize both domains for comparison
    try:
        property_domain = _normalize_domain(property_domain)
        agent_domain_pattern = _normalize_domain(agent_domain_pattern)
    except AdagentsValidationError:
        # Invalid domain format - no match
        return False

    # Exact match
    if property_domain == agent_domain_pattern:
        return True

    # Wildcard pattern (*.example.com)
    if agent_domain_pattern.startswith("*."):
        base_domain = agent_domain_pattern[2:]
        return property_domain.endswith(f".{base_domain}")

    # Bare domain matches common subdomains (www, m)
    # If agent pattern is a bare domain (no subdomain), match www/m subdomains
    if "." in agent_domain_pattern and not agent_domain_pattern.startswith("www."):
        # Check if this looks like a bare domain (e.g., example.com)
        parts = agent_domain_pattern.split(".")
        if len(parts) == 2:  # Looks like bare domain
            common_subdomains = ["www", "m"]
            for subdomain in common_subdomains:
                if property_domain == f"{subdomain}.{agent_domain_pattern}":
                    return True

    return False


def identifiers_match(
    property_identifiers: list[dict[str, str]],
    agent_identifiers: list[dict[str, str]],
) -> bool:
    """Check if any property identifier matches agent's authorized identifiers.

    Args:
        property_identifiers: Identifiers from property
            (e.g., [{"type": "domain", "value": "cnn.com"}])
        agent_identifiers: Identifiers from adagents.json

    Returns:
        True if any identifier matches

    Notes:
        - Domain identifiers use AdCP domain matching rules
        - Other identifiers (bundle_id, roku_store_id, etc.) require exact match
    """
    for prop_id in property_identifiers:
        prop_type = prop_id.get("type", "")
        prop_value = prop_id.get("value", "")

        for agent_id in agent_identifiers:
            agent_type = agent_id.get("type", "")
            agent_value = agent_id.get("value", "")

            # Type must match
            if prop_type != agent_type:
                continue

            # Domain identifiers use special matching rules
            if prop_type == "domain":
                if domain_matches(prop_value, agent_value):
                    return True
            else:
                # Other identifier types require exact match
                if prop_value == agent_value:
                    return True

    return False


def verify_agent_authorization(
    adagents_data: dict[str, Any],
    agent_url: str,
    property_type: str | None = None,
    property_identifiers: list[dict[str, str]] | None = None,
    *,
    adcp_version: str | None = None,
) -> bool:
    """Check if agent is authorized for a property.

    Args:
        adagents_data: Parsed adagents.json data
        agent_url: URL of the sales agent to verify
        property_type: Type of property (website, app, etc.) - optional
        property_identifiers: List of identifiers to match - optional
        adcp_version: The negotiated or targeted AdCP release. ``None`` uses
            the release this SDK is pinned to. Never pass a version the agent
            being checked asserted: it would choose its own matching rule.

    Returns:
        True if agent is authorized, False otherwise

    Raises:
        AdagentsValidationError: If adagents_data is malformed
        ValueError: If ``adcp_version`` is given but does not parse

    Notes:
        - If property_type/identifiers are None, checks if agent is authorized
          for ANY property on this domain
        - With a property filter, each matching entry's selectors
          (``property_ids``, ``property_tags``, ``publisher_properties``,
          inline ``properties``) are resolved against the file, as
          :func:`get_properties_by_agent` does, and the filter is checked
          against the resolved properties. A legacy entry without
          ``authorization_type`` and without a non-empty ``properties`` array
          still authorizes every property.
        - Implements AdCP domain matching rules
        - Agent URLs are matched with :func:`agent_url_matches_authorized_entry`.
          At AdCP 3.3 or later an origin-only entry authorizes every agent at
          its origin, the URLs are compared in canonical form (the scheme,
          host, port, path and query are significant), and the agent is
          authorized when any matching entry authorizes it, so its scope is
          the union of theirs. Below 3.3 an entry matches only the same URL,
          ignoring protocol, trailing slash and query.
    """
    matches = find_authorized_agent_entries(adagents_data, agent_url, adcp_version=adcp_version)
    if matches and property_type is None and property_identifiers is None:
        # No property filter: a listed agent is authorized for some property.
        return True
    resolution_inputs: tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]] | None = None
    for agent in matches:
        if not agent.get("authorization_type"):
            # Legacy entry without authorization_type: a missing or empty
            # ``properties`` array authorizes every property, as before.
            legacy_properties = agent.get("properties")
            if legacy_properties is None or legacy_properties == []:
                return True
        # Resolve the entry's selectors (property_ids, property_tags,
        # publisher_properties, inline properties) to the properties it
        # authorizes. A selector entry carries no ``properties`` key, so
        # reading that key alone authorized it for every property.
        if resolution_inputs is None:
            resolution_inputs = _property_resolution_inputs(adagents_data)
        for prop in _resolve_agent_properties(agent, *resolution_inputs):
            # Check property type if specified
            if property_type is not None and prop.get("property_type", "") != property_type:
                continue

            # Check identifiers if specified
            if property_identifiers is None:
                # Property type matched and no identifier check needed
                return True
            prop_identifiers = prop.get("identifiers", [])
            if isinstance(prop_identifiers, list) and identifiers_match(
                property_identifiers, prop_identifiers
            ):
                return True

    return False


# Maximum number of authoritative_location redirects to follow
MAX_REDIRECT_DEPTH = 5

# Maximum number of HTTP redirects to follow for the initial
# /.well-known/adagents.json fetch. These redirects are not delegation; they
# only cover same-site hosting normalization such as apex -> www.
MAX_WELL_KNOWN_REDIRECT_HOPS = 3

# Maximum size of a publisher's ads.txt file. IAB practice caps real
# ads.txt files in the low MB range; this gives plenty of headroom while
# preventing a hostile publisher from forcing the SDK to buffer an
# arbitrarily large body during the MANAGERDOMAIN fallback.
MAX_ADS_TXT_BYTES = 1_048_576  # 1 MiB
MAX_ADS_TXT_REDIRECT_HOPS = 5  # At most six requests, including the initial URL.

# Two-tier size caps for adagents.json fetches (adcp#4504). The pointer
# file served at /.well-known/adagents.json is small (URL reference or
# small inline file); the dereferenced authoritative file behind
# ``authoritative_location`` can be much larger for managed networks
# enumerating thousands of publishers, so a higher cap applies on the
# second hop.
MAX_POINTER_BYTES = 5 * 1024 * 1024  # 5 MiB — first hop SSRF cap
MAX_AUTHORITATIVE_BYTES = 20 * 1024 * 1024  # 20 MiB — second hop


@dataclass(frozen=True)
class AdagentsCacheEntry:
    """Conditional-refresh cache state for an adagents.json URL.

    Pass an entry into :func:`fetch_adagents_with_cache` to send
    ``If-None-Match`` (preferred) and ``If-Modified-Since`` validators
    on the next fetch. A 304 from the publisher is treated as a
    successful cache-lifetime refresh — the ``body`` is returned
    unchanged with refreshed timing, per the adcp#4504 fetch contract.
    """

    body: dict[str, Any]
    etag: str | None = None
    last_modified: str | None = None


@dataclass(frozen=True)
class AdagentsFetchResult:
    """Result of a fetch, including refreshed cache validators.

    ``not_modified`` is True when the server returned 304 and ``data``
    came from the supplied cache entry. ``etag`` / ``last_modified`` are
    the validators to persist for the next fetch — on 304 they come
    from the 304 response headers if present, falling back to the
    supplied entry's values.
    """

    data: dict[str, Any]
    discovery_method: DiscoveryMethod
    etag: str | None = None
    last_modified: str | None = None
    not_modified: bool = False


async def _resolve_direct(
    publisher_domain: str,
    timeout: float,
    user_agent: str,
    client: httpx.AsyncClient | None,
    cache_entry: AdagentsCacheEntry | None = None,
    *,
    validate_structure: bool = True,
    transport_factory: AdagentsTransportFactory | None = None,
) -> tuple[dict[str, Any], DiscoveryMethod, str | None, str | None, bool]:
    """Direct fetch with authoritative_location redirect following.

    Returns ``(data, discovery_method, etag, last_modified, not_modified)``.
    ``discovery_method`` is ``'direct'`` if no redirect was followed,
    ``'authoritative_location'`` otherwise. The cache validators come
    from the hop that produced ``data`` (the authoritative file when
    redirected, the publisher otherwise). Raises
    :class:`AdagentsNotFoundError` on 404 so callers can attempt the
    ads.txt MANAGERDOMAIN fallback.

    The first hop uses :data:`MAX_POINTER_BYTES` (5 MiB) and any
    dereferenced ``authoritative_location`` hop uses
    :data:`MAX_AUTHORITATIVE_BYTES` (20 MiB) per adcp#4504.
    """
    url = f"https://{publisher_domain}/.well-known/adagents.json"
    visited_urls: set[str] = set()
    is_redirect = False

    for depth in range(MAX_REDIRECT_DEPTH + 1):
        if url in visited_urls:
            raise AdagentsValidationError(
                "Circular redirect detected in authoritative_location chain"
            )
        visited_urls.add(url)

        # Caller's client is only used on the initial publisher fetch; redirect
        # targets are third-party origins, so use a fresh client per hop.
        fetch_client = None if is_redirect else client
        max_bytes = MAX_AUTHORITATIVE_BYTES if is_redirect else MAX_POINTER_BYTES
        # Conditional refresh only applies to the hop that actually produced
        # the cached body. For an SDK-level cache, that's whichever hop the
        # caller fetched last. The simplest correct behavior is to apply the
        # validators on the first hop only — a 304 there short-circuits the
        # redirect chain. Pointer files rarely change anyway.
        hop_cache = cache_entry if not is_redirect else None

        try:
            if is_redirect:
                data, etag, last_modified, not_modified = await _fetch_adagents_url(
                    url,
                    timeout,
                    user_agent,
                    fetch_client,
                    max_bytes=max_bytes,
                    cache_entry=hop_cache,
                    validate_structure=validate_structure,
                    transport_factory=transport_factory,
                )
            else:
                data, etag, last_modified, not_modified = await _fetch_well_known_adagents_url(
                    url,
                    timeout,
                    user_agent,
                    fetch_client,
                    original_hostname=publisher_domain,
                    max_bytes=max_bytes,
                    cache_entry=hop_cache,
                    validate_structure=validate_structure,
                    transport_factory=transport_factory,
                )
        except AdagentsNotFoundError:
            # A 404 on a followed authoritative_location target is a broken
            # redirect chain, not a missing publisher manifest. Surface it as
            # a validation error so the MANAGERDOMAIN fallback (which keys off
            # the publisher's own 404) is not falsely triggered for what is
            # really an upstream pointer failure.
            if is_redirect:
                raise AdagentsValidationError(
                    f"authoritative_location target returned 404: {url}"
                ) from None
            raise

        if not_modified:
            # 304 is only ever returned on the first hop: hop_cache is None
            # on the redirected hop (see above), and _fetch_adagents_url
            # raises if a server returns 304 without a cache_entry. So the
            # discovery method here is always "direct".
            return data, "direct", etag, last_modified, True

        if "authoritative_location" in data and "authorized_agents" not in data:
            authoritative_url = data["authoritative_location"]

            if not isinstance(authoritative_url, str) or not authoritative_url.startswith(
                "https://"
            ):
                raise AdagentsValidationError(
                    f"authoritative_location must be an HTTPS URL, got: {authoritative_url!r}"
                )

            _validate_redirect_url(authoritative_url)

            if depth >= MAX_REDIRECT_DEPTH:
                raise AdagentsValidationError(
                    f"Maximum redirect depth ({MAX_REDIRECT_DEPTH}) exceeded"
                )

            url = authoritative_url
            is_redirect = True
            continue

        return (
            data,
            ("authoritative_location" if is_redirect else "direct"),
            etag,
            last_modified,
            False,
        )

    raise AssertionError("Unreachable")  # pragma: no cover


def _validated_ads_txt_url(url: str) -> str:
    """Validate and canonicalize one ads.txt hop, retaining its path and query."""
    if any(ord(char) < 32 or ord(char) == 127 or char == "\\" for char in url):
        raise AdagentsValidationError("ads.txt redirect URL contains invalid characters")
    try:
        parsed = urlparse(url)
        if parsed.scheme.lower() != "https":
            raise AdagentsValidationError("ads.txt redirect must be an HTTPS URL")
        if parsed.username is not None or parsed.password is not None:
            raise AdagentsValidationError("ads.txt redirect must not contain credentials")
        # Validate port syntax even for caller-injected transports.
        _ = parsed.port
        _validate_redirect_url(url)
        _idna_ascii_host(parsed.hostname or "", "ads.txt redirect")
        # httpx normalizes host case, default ports and dot segments; fragments
        # do not travel on the wire and must not let a loop evade detection.
        return str(httpx.URL(url).copy_with(fragment=None))
    except (ValueError, httpx.InvalidURL) as exc:
        raise AdagentsValidationError(f"Invalid ads.txt redirect URL: {url!r}") from exc


def _ads_txt_remaining(deadline: float) -> float:
    remaining = deadline - asyncio.get_running_loop().time()
    if remaining <= 0:
        raise asyncio.TimeoutError("ads.txt redirect deadline exceeded")
    return remaining


async def _follow_ads_txt_redirects(
    publisher_domain: str,
    timeout: float,
    user_agent: str,
    client: httpx.AsyncClient | None,
    transport_factory: AdagentsTransportFactory | None,
) -> list[str]:
    """Follow bounded HTTPS hops; an off-root destination must be terminal."""
    current_url = _validated_ads_txt_url(f"https://{publisher_domain}/ads.txt")
    root = registrable_domain(publisher_domain)
    deadline = asyncio.get_running_loop().time() + timeout
    headers = {"User-Agent": user_agent, "Accept": "text/plain"}
    visited: set[str] = set()
    off_domain = False
    current_client = client

    for hop in range(MAX_ADS_TXT_REDIRECT_HOPS + 1):
        if current_url in visited:
            raise AdagentsValidationError("Circular redirect detected in ads.txt fetch")
        visited.add(current_url)
        parsed = urlparse(current_url)
        await _dns_validate_host(parsed.hostname or "", parsed.port or 443)
        remaining = _ads_txt_remaining(deadline)
        if current_client is not None:
            body, status, response_headers = await _stream_capped(
                current_client,
                current_url,
                headers,
                remaining,
                MAX_ADS_TXT_BYTES,
                read_success_only=True,
            )
        else:
            # Fresh default transport re-resolves and validates before pinning
            # each hop, closing the gap between DNS pre-check and connect.
            factory = transport_factory or _owned_pinned_client
            async with factory(current_url, remaining) as owned_client:
                body, status, response_headers = await _stream_capped(
                    owned_client,
                    current_url,
                    headers,
                    _ads_txt_remaining(deadline),
                    MAX_ADS_TXT_BYTES,
                    read_success_only=True,
                )
        _ads_txt_remaining(deadline)
        if 200 <= status < 300:
            # Match httpx's historical text behavior for non-UTF8 ads.txt.
            # aiter_bytes() already decoded Content-Encoding. Retain only the
            # charset header so reconstruction cannot decompress the body twice.
            text = httpx.Response(
                status,
                content=body,
                headers={"content-type": response_headers.get("content-type", "")},
            ).text
            return parse_managerdomains(text)
        if status not in {301, 302, 303, 307, 308}:
            return []
        if off_domain:
            raise AdagentsValidationError("Off-domain ads.txt destination must not redirect")
        if hop >= MAX_ADS_TXT_REDIRECT_HOPS:
            raise AdagentsValidationError("Maximum ads.txt redirect hops exceeded")
        location = response_headers.get("location")
        if not location or not location.strip():
            raise AdagentsValidationError("ads.txt redirect missing Location header")
        # Validate Location before urljoin can silently discard control chars.
        if any(ord(char) < 32 or ord(char) == 127 or char == "\\" for char in location):
            raise AdagentsValidationError("ads.txt Location contains invalid characters")
        try:
            next_url = _validated_ads_txt_url(urljoin(current_url, location.strip()))
        except ValueError as exc:
            raise AdagentsValidationError("Invalid ads.txt Location URL") from exc
        if root is None:
            raise AdagentsValidationError("ads.txt publisher has no registrable root domain")
        off_domain = registrable_domain(next_url) != root
        current_url = next_url
        # Never forward caller client credentials/cookies or reuse a pin on
        # a redirected host, even for same-root redirects.
        current_client = None

    raise AssertionError("Unreachable")  # pragma: no cover


async def _fetch_ads_txt_managerdomains(
    publisher_domain: str,
    timeout: float,
    user_agent: str,
    client: httpx.AsyncClient | None,
    *,
    transport_factory: AdagentsTransportFactory | None = None,
) -> list[str]:
    """Best-effort MANAGERDOMAIN discovery through a manual ads.txt redirect loop.

    At most five redirects are followed within one total ``timeout`` budget.
    Same-root hops use the bundled ICANN+PRIVATE PSL; at most one destination
    may be outside that root, and it must not redirect again. Every hop is
    HTTPS-only and DNS-validated, with a fresh pinned default client for each
    SDK-owned hop. Relative Location values are resolved against the current URL.

    Redirect/error bodies are never read. Terminal 2xx bodies are streamed with
    a 1 MiB cap; other terminal statuses produce no directives. Missing Location,
    repeated canonical URLs, downgrade, unsafe DNS, network errors and expired
    deadlines likewise return no directives, preserving the publisher's 404.

    A caller-injected client is used only for the initial ads.txt URL; its
    transport-level DNS/proxy policy is outside SDK control. A custom factory
    likewise owns its pinning policy. URL/DNS gates still apply on these paths.
    """
    try:
        return await asyncio.wait_for(
            _follow_ads_txt_redirects(
                publisher_domain, timeout, user_agent, client, transport_factory
            ),
            timeout=timeout,
        )
    except (asyncio.TimeoutError, httpx.RequestError, AdagentsValidationError) as exc:
        logger.debug("ads.txt MANAGERDOMAIN discovery failed for %s: %s", publisher_domain, exc)
        return []


def _ensure_safe_manager_domain(manager_domain: str) -> str | None:
    """Validate that a manager domain from publisher-controlled ads.txt is safe to fetch.

    Returns the normalized domain on success, ``None`` if the input is
    malformed or targets a private/reserved address. The ads.txt body is
    publisher-controlled, so this gate matters: without it a malicious
    publisher could declare ``MANAGERDOMAIN=169.254.169.254`` (AWS IMDS)
    or other internal addresses and force the SDK into an SSRF.
    """
    try:
        normalized = _validate_publisher_domain(manager_domain)
    except AdagentsValidationError:
        return None
    try:
        _validate_redirect_url(f"https://{normalized}/.well-known/adagents.json")
    except AdagentsValidationError:
        return None
    return normalized


async def fetch_adagents(
    publisher_domain: str,
    timeout: float = 10.0,
    user_agent: str = "AdCP-Client/1.0",
    client: httpx.AsyncClient | None = None,
    *,
    validate_structure: bool = True,
    transport_factory: AdagentsTransportFactory | None = None,
) -> dict[str, Any]:
    """Fetch and parse adagents.json from publisher domain.

    Discovery order:

    1. ``https://{publisher}/.well-known/adagents.json`` (direct).
    2. ``authoritative_location`` redirect, if the direct response is a
       URL reference.
    3. IAB ads.txt MANAGERDOMAIN fallback, on direct 404 only:
       fetches ``https://{publisher}/ads.txt`` for a
       ``MANAGERDOMAIN=`` directive and, if present, tries
       ``https://{manager}/.well-known/adagents.json``.

    The ads.txt fetch follows up to five HTTPS redirects within a single timeout,
    permitting same-root redirects followed by one terminal off-root hop. Manager
    delegation remains one-hop only. If the manager domain also 404s,
    this raises :class:`AdagentsNotFoundError` for the original
    publisher — not a silent pass.

    Args:
        publisher_domain: Domain hosting the adagents.json file.
        timeout: Request timeout in seconds.
        user_agent: User-Agent header for HTTP request.
        client: Optional caller-owned client for the initial publisher request.
            The caller controls its transport and lifecycle. Redirect targets
            and manager manifests use fresh SDK-owned client contexts.
        validate_structure: Validate authorization entry structure (default True).
            False permits bare entries without relaxing fetch security checks.
        transport_factory: Optional factory for SDK-owned hops, receiving the URL
            and timeout. Defaults to an IP-pinned, proxy-disabled client. Custom
            factories must supply their own transport-level rebinding protection.

    Returns:
        Parsed adagents.json data (resolved via authoritative_location
        or ads.txt MANAGERDOMAIN if applicable).

    Raises:
        AdagentsNotFoundError: If adagents.json was not found via any
            discovery path.
        AdagentsAccessBlockedError: If the publisher's CDN returns HTTP
            403 with ``cf-mitigated: challenge`` (Cloudflare bot-management
            block). Subclass of ``AdagentsValidationError``.
        AdagentsHTTPError: On other unsuccessful HTTP statuses; carries
            ``status_code`` and ``url`` and subclasses AdagentsValidationError.
        AdagentsValidationError: If JSON is invalid, malformed, or
            redirects exceed maximum depth or form a loop.
        AdagentsTimeoutError: If request times out.

    Notes:
        For production use with multiple requests, pass a shared
        httpx.AsyncClient to enable connection pooling.

        Callers who need to know which discovery path produced the
        data (direct, authoritative_location, or ads_txt_managerdomain)
        should call :func:`validate_adagents_domain` instead.

        Strict authorization structure validation is enabled by default.
        Pass ``validate_structure=False`` to fetch bare-entry documents, then
        inspect :func:`validate_adagents_structure` and explicitly choose a
        :func:`resolve_properties_for_agent` mode. This opt-out preserves JSON,
        endpoint, renderer-origin, SSRF and body-size checks.
    """
    publisher_domain = _validate_publisher_domain(publisher_domain)

    try:
        data, *_ = await _resolve_direct(
            publisher_domain,
            timeout,
            user_agent,
            client,
            validate_structure=validate_structure,
            transport_factory=transport_factory,
        )
        return data
    except AdagentsNotFoundError:
        manager_data = await _try_managerdomain_fallback(
            publisher_domain,
            timeout,
            user_agent,
            client,
            validate_structure=validate_structure,
            transport_factory=transport_factory,
        )
        if manager_data is not None:
            return manager_data
        raise


async def fetch_adagents_with_cache(
    publisher_domain: str,
    cache_entry: AdagentsCacheEntry | None = None,
    timeout: float = 10.0,
    user_agent: str = "AdCP-Client/1.0",
    client: httpx.AsyncClient | None = None,
    *,
    validate_structure: bool = True,
    transport_factory: AdagentsTransportFactory | None = None,
) -> AdagentsFetchResult:
    """Fetch with conditional refresh — returns body plus refreshed validators.

    Pass the previous fetch's :class:`AdagentsCacheEntry` to send
    ``If-None-Match`` / ``If-Modified-Since`` on the next fetch. A 304
    from the publisher is treated as a successful refresh: the cached
    ``body`` is returned with ``not_modified=True``, satisfying the
    7-day cache window described in adcp#4504.

    Cached bodies undergo the same document and renderer checks as a fresh
    response, including the current ``validate_structure`` policy. Switching
    from an opt-out fetch to a strict refresh therefore validates the cached
    document before returning it; a successful refresh preserves body identity.

    The first hop (``/.well-known/adagents.json``) is capped at 5 MiB;
    a dereferenced ``authoritative_location`` file is capped at 20 MiB.
    Both caps fail closed — oversized responses raise
    :class:`AdagentsValidationError` rather than truncate.

    Does NOT perform the ads.txt ``managerdomain`` fallback; the
    fallback is best-effort discovery, not cache-aware refresh, and
    bypassing it on 304 keeps the path simple. Callers that need both
    behaviors should compose this helper with
    :func:`validate_adagents_domain`.
    """
    publisher_domain = _validate_publisher_domain(publisher_domain)
    data, discovery, etag, last_modified, not_modified = await _resolve_direct(
        publisher_domain,
        timeout,
        user_agent,
        client,
        cache_entry=cache_entry,
        validate_structure=validate_structure,
        transport_factory=transport_factory,
    )
    return AdagentsFetchResult(
        data=data,
        discovery_method=discovery,
        etag=etag,
        last_modified=last_modified,
        not_modified=not_modified,
    )


async def _try_managerdomain_fallback(
    publisher_domain: str,
    timeout: float,
    user_agent: str,
    client: httpx.AsyncClient | None,
    *,
    validate_structure: bool = True,
    transport_factory: AdagentsTransportFactory | None = None,
) -> dict[str, Any] | None:
    """One-hop ads.txt MANAGERDOMAIN fallback. Returns data on success.

    Returns None when no MANAGERDOMAIN is published, when the directive
    points back at the source publisher (cycle), or when the manager
    domain's adagents.json cannot be fetched. Callers translate ``None``
    into the publisher's original 404.
    """
    managers = await _fetch_ads_txt_managerdomains(
        publisher_domain, timeout, user_agent, client, transport_factory=transport_factory
    )
    if not managers:
        return None

    # Last-wins per IAB resolution (adcp#4173): later directive
    # overrides earlier ones in the same file.
    manager_domain = managers[-1]

    if manager_domain == publisher_domain:
        return None

    manager_domain_normalized = _ensure_safe_manager_domain(manager_domain)
    if manager_domain_normalized is None:
        return None

    try:
        # Manager domain is a different origin from the publisher; use a fresh
        # client rather than the caller's so credentials don't leak across origins.
        data, *_ = await _resolve_direct(
            manager_domain_normalized,
            timeout,
            user_agent,
            client=None,
            validate_structure=validate_structure,
            transport_factory=transport_factory,
        )
        return data
    except (AdagentsNotFoundError, AdagentsValidationError, AdagentsTimeoutError):
        # AdagentsAccessBlockedError (a AdagentsValidationError subclass) is
        # intentionally swallowed here: a bot-blocked manager domain is treated
        # as "not available", and fetch_adagents re-raises the original
        # AdagentsNotFoundError for the primary domain.
        return None


async def validate_adagents_domain(
    publisher_domain: str,
    timeout: float = 10.0,
    user_agent: str = "AdCP-Client/1.0",
    client: httpx.AsyncClient | None = None,
    *,
    validate_structure: bool = True,
    transport_factory: AdagentsTransportFactory | None = None,
) -> AdAgentsValidationResult:
    """Discover and validate a publisher's adagents.json with provenance.

    Mirrors :func:`fetch_adagents` discovery semantics but returns a
    typed :class:`AdAgentsValidationResult` exposing which path
    produced the data (``discovery_method``) and the manager domain
    used for the ads.txt fallback (``manager_domain``), if any.

    Errors are reported on the result rather than raised. A manager
    domain 404 is a terminal failure: ``valid`` is False and
    ``manager_domain`` is recorded for diagnostics.

    .. warning::

        When ``discovery_method == 'ads_txt_managerdomain'`` the data
        came from the manager, not the publisher. Callers wiring this
        into authorization decisions must verify that the source
        publisher is explicitly named in the manager's adagents.json
        (e.g., via ``publisher_properties.publisher_domain`` on the
        relevant authorized_agents entry) before trusting an agent
        claim — otherwise a manager that lists agent A unconditionally
        implicitly authorizes A for every publisher pointing
        MANAGERDOMAIN at the manager.
    """
    try:
        normalized = _validate_publisher_domain(publisher_domain)
    except AdagentsValidationError as e:
        return AdAgentsValidationResult(
            domain=publisher_domain,
            url="",
            errors=[str(e)],
        )

    url = f"https://{normalized}/.well-known/adagents.json"

    try:
        data, discovery, *_ = await _resolve_direct(
            normalized,
            timeout,
            user_agent,
            client,
            validate_structure=validate_structure,
            transport_factory=transport_factory,
        )
        return AdAgentsValidationResult(
            domain=normalized,
            url=url,
            discovery_method=discovery,
            data=data,
            valid=True,
        )
    except AdagentsNotFoundError as direct_error:
        direct_error_msg = str(direct_error)
    except (AdagentsValidationError, AdagentsTimeoutError) as e:
        return AdAgentsValidationResult(
            domain=normalized,
            url=url,
            errors=[str(e)],
        )

    managers = await _fetch_ads_txt_managerdomains(
        normalized, timeout, user_agent, client, transport_factory=transport_factory
    )
    if not managers:
        return AdAgentsValidationResult(
            domain=normalized,
            url=url,
            errors=[direct_error_msg],
        )

    manager_domain = managers[-1]

    if manager_domain == normalized:
        return AdAgentsValidationResult(
            domain=normalized,
            url=url,
            errors=[
                direct_error_msg,
                f"ads.txt managerdomain {manager_domain} points back to source publisher",
            ],
        )

    manager_normalized = _ensure_safe_manager_domain(manager_domain)
    if manager_normalized is None:
        return AdAgentsValidationResult(
            domain=normalized,
            url=url,
            errors=[
                direct_error_msg,
                f"ads.txt managerdomain {manager_domain!r} is malformed or "
                "targets a private/reserved address",
            ],
        )

    try:
        manager_data, *_ = await _resolve_direct(
            manager_normalized,
            timeout,
            user_agent,
            client=None,
            validate_structure=validate_structure,
            transport_factory=transport_factory,
        )
    except AdagentsNotFoundError:
        return AdAgentsValidationResult(
            domain=normalized,
            url=url,
            discovery_method="ads_txt_managerdomain",
            manager_domain=manager_normalized,
            errors=[
                direct_error_msg,
                f"manager domain {manager_normalized} did not serve adagents.json",
            ],
        )
    except (AdagentsValidationError, AdagentsTimeoutError) as e:
        return AdAgentsValidationResult(
            domain=normalized,
            url=url,
            discovery_method="ads_txt_managerdomain",
            manager_domain=manager_normalized,
            errors=[direct_error_msg, str(e)],
        )

    return AdAgentsValidationResult(
        domain=normalized,
        url=url,
        discovery_method="ads_txt_managerdomain",
        manager_domain=manager_normalized,
        data=manager_data,
        valid=True,
    )


async def _fetch_adagents_url(
    url: str,
    timeout: float,
    user_agent: str,
    client: httpx.AsyncClient | None,
    max_bytes: int = MAX_POINTER_BYTES,
    cache_entry: AdagentsCacheEntry | None = None,
    *,
    validate_structure: bool = True,
    transport_factory: AdagentsTransportFactory | None = None,
) -> tuple[dict[str, Any], str | None, str | None, bool]:
    """Fetch and parse adagents.json from a specific URL.

    Returns a 4-tuple ``(data, etag, last_modified, not_modified)``.
    ``not_modified`` is True only when ``cache_entry`` was supplied and
    the origin responded with 304 — in that case ``data`` is the cached
    body. Response bodies larger than ``max_bytes`` are rejected (use
    :data:`MAX_POINTER_BYTES` for the first hop and
    :data:`MAX_AUTHORITATIVE_BYTES` for dereferenced authoritative files
    per adcp#4504).
    """
    headers = _adagents_headers(user_agent, cache_entry)
    body, status_code, response_headers = await _fetch_adagents_response(
        url, timeout, headers, client, max_bytes, transport_factory=transport_factory
    )
    return _parse_adagents_response(
        url, body, status_code, response_headers, cache_entry, validate_structure=validate_structure
    )


async def _fetch_well_known_adagents_url(
    url: str,
    timeout: float,
    user_agent: str,
    client: httpx.AsyncClient | None,
    *,
    original_hostname: str,
    max_bytes: int = MAX_POINTER_BYTES,
    cache_entry: AdagentsCacheEntry | None = None,
    validate_structure: bool = True,
    transport_factory: AdagentsTransportFactory | None = None,
) -> tuple[dict[str, Any], str | None, str | None, bool]:
    """Fetch the initial well-known URL, following safe same-site HTTP redirects."""
    headers = _adagents_headers(user_agent, cache_entry)
    current_url = url
    current_client = client
    current_cache = cache_entry
    visited_urls: set[str] = set()

    for hop in range(MAX_WELL_KNOWN_REDIRECT_HOPS + 1):
        if current_url in visited_urls:
            raise AdagentsValidationError("Circular redirect detected in adagents.json fetch")
        visited_urls.add(current_url)

        body, status_code, response_headers = await _fetch_adagents_response(
            current_url,
            timeout,
            headers,
            current_client,
            max_bytes,
            transport_factory=transport_factory,
        )
        if status_code not in {301, 302, 303, 307, 308}:
            return _parse_adagents_response(
                current_url,
                body,
                status_code,
                response_headers,
                current_cache,
                validate_structure=validate_structure,
            )

        if hop >= MAX_WELL_KNOWN_REDIRECT_HOPS:
            raise AdagentsValidationError(
                f"Maximum well-known redirect hops ({MAX_WELL_KNOWN_REDIRECT_HOPS}) exceeded"
            )

        current_url = _resolve_well_known_redirect_url(
            current_url=current_url,
            location=response_headers.get("location"),
            original_hostname=original_hostname,
        )
        # Only the publisher's first URL may use the caller's client and
        # conditional validators. Every HTTP redirect hop gets a fresh
        # SDK-owned pinned client inside _fetch_adagents_response.
        current_client = None
        current_cache = None
        headers = _adagents_headers(user_agent, None)

    raise AssertionError("Unreachable")  # pragma: no cover


def _adagents_headers(user_agent: str, cache_entry: AdagentsCacheEntry | None) -> dict[str, str]:
    headers: dict[str, str] = {"User-Agent": user_agent}
    if cache_entry is not None:
        if cache_entry.etag:
            headers["If-None-Match"] = cache_entry.etag
        if cache_entry.last_modified:
            headers["If-Modified-Since"] = cache_entry.last_modified
    return headers


async def _fetch_adagents_response(
    url: str,
    timeout: float,
    headers: dict[str, str],
    client: httpx.AsyncClient | None,
    max_bytes: int,
    *,
    transport_factory: AdagentsTransportFactory | None = None,
) -> tuple[bytes, int, httpx.Headers]:
    parsed = urlparse(url)
    await _dns_validate_host(
        parsed.hostname or "", parsed.port or (443 if parsed.scheme == "https" else 80)
    )

    # When the SDK owns the client, pin it to the validated IP so httpx
    # connects to the address the SSRF gate approved rather than re-resolving
    # at connect time. A failed resolve/SSRF check surfaces from
    # _owned_pinned_client as AdagentsValidationError — not an httpx error, so
    # it propagates past the handlers below, which is the correct fail-closed
    # outcome for the primary fetch path (unlike the best-effort ads.txt
    # fallback, we do NOT swallow it).
    try:
        if client is not None:
            body, status_code, response_headers = await _stream_capped(
                client, url, headers, timeout, max_bytes
            )
        else:
            async with (transport_factory or _owned_pinned_client)(url, timeout) as new_client:
                body, status_code, response_headers = await _stream_capped(
                    new_client, url, headers, timeout, max_bytes
                )
    except httpx.TimeoutException as e:
        parsed = urlparse(url)
        raise AdagentsTimeoutError(parsed.netloc, timeout) from e
    except httpx.RequestError as e:
        raise AdagentsValidationError(f"Failed to fetch adagents.json: {e}") from e
    return body, status_code, response_headers


def _parse_adagents_response(
    url: str,
    body: bytes,
    status_code: int,
    response_headers: httpx.Headers,
    cache_entry: AdagentsCacheEntry | None,
    *,
    validate_structure: bool = True,
) -> tuple[dict[str, Any], str | None, str | None, bool]:
    if status_code == 304:
        if cache_entry is None:
            # The server should not return 304 without a conditional
            # request; treat as an error rather than silently returning
            # nothing.
            raise AdagentsValidationError(
                "Received 304 Not Modified without a cache entry to serve"
            )
        _validate_adagents_response_data(
            cache_entry.body, url, validate_structure=validate_structure
        )
        return (
            cache_entry.body,
            _safe_validator(response_headers.get("etag")) or cache_entry.etag,
            _safe_validator(response_headers.get("last-modified")) or cache_entry.last_modified,
            True,
        )

    if status_code == 404:
        parsed = urlparse(url)
        raise AdagentsNotFoundError(parsed.netloc)

    if status_code == 403 and (
        response_headers.get("cf-mitigated", "").strip().lower() == "challenge"
    ):
        parsed = urlparse(url)
        raise AdagentsAccessBlockedError(parsed.netloc)

    if status_code != 200:
        raise AdagentsHTTPError(status_code=status_code, url=url)

    try:
        data = parse_strict_json(body)
    except ValueError as e:
        # Truncate the upstream-derived error to bound log volume — a
        # malicious server can otherwise force unbounded `str(e)` content
        # into caller logs by sending a large unparsable body.
        raise AdagentsValidationError(f"Invalid JSON in adagents.json: {str(e)[:200]}") from e

    _validate_adagents_response_data(data, url, validate_structure=validate_structure)

    return (
        data,
        _safe_validator(response_headers.get("etag")),
        _safe_validator(response_headers.get("last-modified")),
        False,
    )


def _validate_adagents_response_data(data: Any, url: str, *, validate_structure: bool) -> None:
    """Apply the same document checks to fresh and conditionally cached data."""
    if not isinstance(data, dict):
        raise AdagentsValidationError("adagents.json must be a JSON object")

    renderer_errors = _reference_renderer_catalog_errors(data, source_url=url)
    if renderer_errors:
        raise AdagentsValidationError(
            f"Invalid adagents.json renderer catalog: {renderer_errors[0].message}"
        )

    if "authorized_agents" in data:
        if not isinstance(data["authorized_agents"], list):
            raise AdagentsValidationError("'authorized_agents' must be an array")

        if validate_structure:
            try:
                validate_adagents(data)
            except ValidationError as e:
                raise AdagentsValidationError(f"Invalid adagents.json structure: {e}") from e
    elif "authoritative_location" not in data:
        raise AdagentsValidationError(
            "adagents.json must have either 'authorized_agents' or 'authoritative_location'"
        )


# Cache validators (ETag / Last-Modified) are replayed on the next fetch, so
# an unbounded value sent back by a hostile server would balloon every future
# request. RFC 9110 doesn't cap either header; this is purely defensive.
_MAX_VALIDATOR_LEN = 256


def _safe_validator(value: str | None) -> str | None:
    if value is None or len(value) > _MAX_VALIDATOR_LEN:
        return None
    return value


async def _stream_capped(
    client: httpx.AsyncClient,
    url: str,
    headers: dict[str, str],
    timeout: float,
    max_bytes: int,
    *,
    read_success_only: bool = False,
) -> tuple[bytes, int, httpx.Headers]:
    """Stream a GET and abort if the body exceeds ``max_bytes``.

    Reading the body via ``iter_bytes`` lets us bail before buffering an
    oversized response. A ``Content-Length`` larger than the cap is
    rejected up-front; servers that omit the header (or lie) are still
    caught by the running total inside the loop.
    """
    # Always disable httpx's transparent redirect handling. Callers that opt
    # into a redirect policy must inspect Location and re-enter this primitive
    # after applying scheme, eTLD+1, DNS, and SSRF gates for the next hop.
    async with client.stream(
        "GET", url, headers=headers, timeout=timeout, follow_redirects=False
    ) as response:
        if response.status_code == 304 or (
            read_success_only and not 200 <= response.status_code < 300
        ):
            return b"", response.status_code, response.headers

        content_length = response.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > max_bytes:
                    raise AdagentsValidationError(
                        f"adagents.json body Content-Length {content_length} exceeds "
                        f"size cap of {max_bytes} bytes"
                    )
            except ValueError:
                # malformed Content-Length — fall through to streaming cap
                pass

        chunks: list[bytes] = []
        total = 0
        async for chunk in response.aiter_bytes():
            total += len(chunk)
            if total > max_bytes:
                raise AdagentsValidationError(
                    f"adagents.json body exceeds size cap of {max_bytes} bytes"
                )
            chunks.append(chunk)
        return b"".join(chunks), response.status_code, response.headers


async def verify_agent_for_property(
    publisher_domain: str,
    agent_url: str,
    property_identifiers: list[dict[str, str]],
    property_type: str | None = None,
    timeout: float = 10.0,
    client: httpx.AsyncClient | None = None,
    *,
    adcp_version: str | None = None,
) -> bool:
    """Convenience wrapper to fetch adagents.json and verify authorization in one call.

    Args:
        publisher_domain: Domain hosting the adagents.json file
        agent_url: URL of the sales agent to verify
        property_identifiers: List of identifiers to match
        property_type: Type of property (website, app, etc.) - optional
        timeout: Request timeout in seconds
        client: Optional httpx.AsyncClient for connection pooling
        adcp_version: The negotiated or targeted AdCP release, passed to
            :func:`verify_agent_authorization`. Never pass a version the
            agent being checked asserted: it would choose its own matching
            rule.

    Returns:
        True if agent is authorized, False otherwise

    Raises:
        AdagentsNotFoundError: If adagents.json not found (404)
        AdagentsValidationError: If JSON is invalid or malformed
        AdagentsTimeoutError: If request times out
    """
    adagents_data = await fetch_adagents(publisher_domain, timeout=timeout, client=client)
    return verify_agent_authorization(
        adagents_data=adagents_data,
        agent_url=agent_url,
        property_type=property_type,
        property_identifiers=property_identifiers,
        adcp_version=adcp_version,
    )


def _resolve_agent_properties(
    agent: dict[str, Any],
    top_level_properties: list[dict[str, Any]],
    domain_index: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Resolve properties for a single agent entry based on its authorization_type.

    Args:
        agent: An authorized_agents entry
        top_level_properties: The top-level properties array from adagents.json
        domain_index: Pre-built ``publisher_domain → [property, ...]`` index
            over ``top_level_properties`` (built once per file by the caller
            via :func:`_build_domain_index`).

    Returns:
        List of resolved property dicts for this agent
    """
    authorization_type = agent.get("authorization_type", "")

    # Handle inline_properties, or legacy entries with properties array but no authorization_type
    if authorization_type == "inline_properties" or (
        not authorization_type and "properties" in agent
    ):
        properties = agent.get("properties", [])
        if not isinstance(properties, list):
            return []
        return [p for p in properties if isinstance(p, dict)]

    # Handle property_ids (filter top-level properties by property_id)
    if authorization_type == "property_ids":
        raw_ids = agent.get("property_ids")
        if not isinstance(raw_ids, list):
            return []
        authorized_ids = {i for i in raw_ids if isinstance(i, str)}
        return [
            p
            for p in top_level_properties
            if isinstance(p, dict) and p.get("property_id") in authorized_ids
        ]

    # Handle property_tags (filter top-level properties by tags)
    if authorization_type == "property_tags":
        raw_tags = agent.get("property_tags")
        if not isinstance(raw_tags, list):
            return []
        authorized_tags = {t for t in raw_tags if isinstance(t, str)}
        return [
            p
            for p in top_level_properties
            if isinstance(p, dict)
            and {t for t in p.get("tags", []) if isinstance(t, str)} & authorized_tags
        ]

    # Handle publisher_properties (cross-domain references).
    # Each entry with publisher_domains[a,b,c] fans out to one selector per
    # listed domain — the compact form is exactly equivalent to repeating
    # the entry once per publisher per adcp#4504. Selectors are then
    # resolved inline against the parent file's top-level properties[]
    # array, indexed by publisher_domain, per adcp#4827.
    if authorization_type == "publisher_properties":
        publisher_props = agent.get("publisher_properties", [])
        if not isinstance(publisher_props, list):
            return []
        selectors = _fanout_publisher_properties(
            [p for p in publisher_props if isinstance(p, dict)]
        )
        return _resolve_publisher_property_selectors(selectors, domain_index)

    return []


def _is_bare_authorized_agent_entry(agent: dict[str, Any]) -> bool:
    """Return True only for the exact legacy bare-entry shape."""
    return (
        set(agent).issubset(_BARE_AUTHORIZED_AGENT_KEYS)
        and isinstance(agent.get("url"), str)
        and bool(agent["url"])
        and isinstance(agent.get("authorized_for"), str)
        and bool(agent["authorized_for"])
    )


def _build_domain_index(
    properties: list[Any],
) -> dict[str, list[dict[str, Any]]]:
    """Build a ``publisher_domain → [property, ...]`` index.

    O(N) up-front cost; reused across every selector for that file so the
    per-selector resolution cost drops from O(properties) to O(1) lookup
    plus O(matches) filtering. Malformed entries (non-dict, missing or
    non-string ``publisher_domain``) are skipped.
    """
    domain_index: dict[str, list[dict[str, Any]]] = {}
    for prop in properties:
        if not isinstance(prop, dict):
            continue
        domain = prop.get("publisher_domain")
        if not isinstance(domain, str) or not domain:
            continue
        domain_index.setdefault(domain, []).append(prop)
    return domain_index


def _resolve_publisher_property_selectors(
    selectors: list[dict[str, Any]],
    domain_index: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Resolve fanned-out publisher_properties selectors against inline data.

    Resolves selectors per adcp#4827 §Resolution-paths (inline path
    against the parent file's top-level properties[] indexed by
    publisher_domain).

    For each selector (one per publisher_domain), look up the matching
    properties in ``domain_index`` by ``publisher_domain`` and apply the
    selector's ``selection_type``:

    - ``"all"``: every property under that domain
    - ``"by_tag"``: properties whose ``tags`` intersect ``property_tags``
      (empty ``property_tags`` resolves to ``[]`` — fail-closed, no
      "tag list omitted means everything")
    - ``"by_id"``: properties whose ``property_id`` is in ``property_ids``
      (empty ``property_ids`` resolves to ``[]`` — same fail-closed rule)
    - Anything else: ``[]`` (fail-closed; unknown selection_type does
      not authorize anything — see CLAUDE.md "no fallbacks" on
      authorization decisions)

    Selectors whose domain has no entries in the index are skipped —
    federated fallback (fetching the publisher's own adagents.json) is
    out of scope for this resolver and lives in companion helpers.

    ``domain_index`` is built once per file by :func:`_build_domain_index`
    and reused across every agent's selectors in that file.

    Results are deduplicated by ``(publisher_domain, property_id)``.
    Raises :class:`AdagentsValidationError` if any matching property is
    missing the required ``property_id`` field (fail-fast per CLAUDE.md).
    """
    if not selectors:
        return []

    resolved: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for selector in selectors:
        domain = selector.get("publisher_domain")
        if not isinstance(domain, str) or not domain:
            continue
        candidates = domain_index.get(domain)
        if not candidates:
            continue

        selection_type = selector.get("selection_type")
        matched: list[dict[str, Any]]
        if selection_type == "all":
            matched = list(candidates)
        elif selection_type == "by_tag":
            raw_tags = selector.get("property_tags")
            if not isinstance(raw_tags, list):
                continue
            wanted_tags = {t for t in raw_tags if isinstance(t, str)}
            if not wanted_tags:
                continue
            matched = [
                p
                for p in candidates
                if {t for t in p.get("tags", []) or [] if isinstance(t, str)} & wanted_tags
            ]
        elif selection_type == "by_id":
            raw_ids = selector.get("property_ids")
            if not isinstance(raw_ids, list):
                continue
            wanted_ids = {i for i in raw_ids if isinstance(i, str)}
            if not wanted_ids:
                continue
            matched = [p for p in candidates if p.get("property_id") in wanted_ids]
        else:
            continue

        for prop in matched:
            prop_id = prop.get("property_id")
            if not isinstance(prop_id, str) or not prop_id:
                raise AdagentsValidationError(
                    f"property under domain={domain!r} missing required 'property_id'"
                )
            key = (domain, prop_id)
            if key in seen:
                continue
            seen.add(key)
            resolved.append(prop)
    return resolved


def _fanout_publisher_properties(
    publisher_props: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Expand ``publisher_domains[]`` compact entries into one selector per domain.

    For each entry that uses the compact form, emits one selector per
    listed domain with ``publisher_domain`` set and ``publisher_domains``
    stripped — preserving every other key (``selection_type``,
    ``property_tags``, custom extensions). Entries that already use the
    singular ``publisher_domain`` form pass through unchanged.

    Malformed entries (compact form with non-list / empty
    ``publisher_domains``) are dropped silently: structural validation
    happens at :func:`validate_publisher_properties_item`, which is the
    right layer to raise. The resolver is best-effort and stays useful
    on partially-broken files.
    """
    out: list[dict[str, Any]] = []
    for entry in publisher_props:
        domains = entry.get("publisher_domains")
        if domains is None:
            out.append(entry)
            continue

        if not isinstance(domains, list) or not domains:
            continue

        for domain in domains:
            if not isinstance(domain, str) or not domain:
                continue
            expanded = {k: v for k, v in entry.items() if k != "publisher_domains"}
            expanded["publisher_domain"] = domain
            out.append(expanded)
    return out


def _get_revoked_publisher_domains(adagents_data: dict[str, Any]) -> set[str]:
    """Return the set of publisher domains revoked by this file.

    Validators MUST treat any publisher domain listed in
    ``revoked_publisher_domains[]`` as no-longer-authorized regardless of
    where else it appears (per adcp#4504). Malformed entries are skipped
    — structural validation is the validator's job, not the index's.
    """
    revoked_raw = adagents_data.get("revoked_publisher_domains")
    if not isinstance(revoked_raw, list):
        return set()
    revoked: set[str] = set()
    for entry in revoked_raw:
        if not isinstance(entry, dict):
            continue
        publisher_domain = entry.get("publisher_domain")
        if isinstance(publisher_domain, str) and publisher_domain:
            revoked.add(publisher_domain)
    return revoked


def filter_revoked_selectors(
    selectors: list[dict[str, Any]],
    revoked_domains: set[str],
) -> list[dict[str, Any]]:
    """Strip selectors whose ``publisher_domain`` is revoked.

    Apply this AFTER the compact-form fan-out so each remaining selector
    addresses exactly one publisher, then drop any whose domain is in
    ``revoked_domains``. Revocation takes precedence over every other
    listing of that domain in the file (selectors, top-level properties,
    etc.) per adcp#4504.
    """
    if not revoked_domains:
        return selectors
    return [s for s in selectors if s.get("publisher_domain") not in revoked_domains]


def get_all_properties(adagents_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract all properties from adagents.json data.

    Handles all authorization types: inline_properties, property_ids,
    property_tags, and publisher_properties.

    For ``publisher_properties`` selectors whose target ``publisher_domain``
    is NOT present inline in this file's top-level ``properties[]`` array,
    this function returns no properties for that selector. Federated
    fallback (fetching the child publisher's own adagents.json to resolve
    the selector remotely) is out of scope here and lives in
    :func:`fetch_agent_authorizations_from_directory` and
    :func:`detect_publisher_properties_divergence` from companion PR #752.
    Wire-only authorization checks that assume federated resolution will
    under-authorize against managed-network parent files that only inline
    a subset of their child domains.

    Args:
        adagents_data: Parsed adagents.json data

    Returns:
        List of all properties across all authorized agents, with agent_url added

    Raises:
        AdagentsValidationError: If adagents_data is malformed
    """
    if not isinstance(adagents_data, dict):
        raise AdagentsValidationError("adagents_data must be a dictionary")

    authorized_agents = adagents_data.get("authorized_agents")
    if not isinstance(authorized_agents, list):
        raise AdagentsValidationError("adagents.json must have 'authorized_agents' array")

    top_level_properties = adagents_data.get("properties", [])
    if not isinstance(top_level_properties, list):
        top_level_properties = []

    revoked = _get_revoked_publisher_domains(adagents_data)
    revoked_top_level = [
        p
        for p in top_level_properties
        if not (
            isinstance(p, dict)
            and isinstance(p.get("publisher_domain"), str)
            and p["publisher_domain"] in revoked
        )
    ]

    # Build the domain index once per file — _resolve_agent_properties is
    # called per-agent, and at cafemedia scale (thousands of properties ×
    # multiple agents) rebuilding it inside each call is O(agents × N).
    domain_index = _build_domain_index(revoked_top_level)

    properties = []
    for agent in authorized_agents:
        if not isinstance(agent, dict):
            continue

        agent_url = agent.get("url", "")
        if not agent_url:
            continue

        # revoked_top_level pre-filters revoked domains from the per-domain
        # index, so inline resolution honors revocation transparently.
        agent_properties = _resolve_agent_properties(agent, revoked_top_level, domain_index)

        for prop in agent_properties:
            prop_with_agent = {**prop, "agent_url": agent_url}
            properties.append(prop_with_agent)

    return properties


def get_all_tags(adagents_data: dict[str, Any]) -> set[str]:
    """Extract all unique tags from properties in adagents.json data.

    Args:
        adagents_data: Parsed adagents.json data

    Returns:
        Set of all unique tags across all properties

    Raises:
        AdagentsValidationError: If adagents_data is malformed
    """
    properties = get_all_properties(adagents_data)
    tags = set()

    for prop in properties:
        prop_tags = prop.get("tags", [])
        if isinstance(prop_tags, list):
            for tag in prop_tags:
                if isinstance(tag, str):
                    tags.add(tag)

    return tags


def get_properties_by_agent(
    adagents_data: dict[str, Any],
    agent_url: str,
    *,
    adcp_version: str | None = None,
) -> list[dict[str, Any]]:
    """Get all properties authorized for a specific agent.

    Handles all authorization types per the AdCP specification:
    - inline_properties: Properties defined directly in the agent's properties array
    - property_ids: Filter top-level properties by property_id
    - property_tags: Filter top-level properties by tags
    - publisher_properties: Inline-resolved properties from cross-publisher
      selectors (resolved from the parent file's top-level properties[]
      array per adcp#4827)

    For ``publisher_properties`` selectors whose target ``publisher_domain``
    is NOT present inline in this file's top-level ``properties[]`` array,
    this function returns no properties for that selector. Federated
    fallback (fetching the child publisher's own adagents.json to resolve
    the selector remotely) is out of scope here and lives in
    :func:`fetch_agent_authorizations_from_directory` and
    :func:`detect_publisher_properties_divergence` from companion PR #752.
    Wire-only authorization checks that assume federated resolution will
    under-authorize against managed-network parent files that only inline
    a subset of their child domains.

    Every ``authorized_agents`` entry that matches the agent counts (see
    :func:`find_authorized_agent_entries`), so at AdCP 3.3 or later the result
    is the union of their properties.

    Args:
        adagents_data: Parsed adagents.json data
        agent_url: URL of the agent to filter by
        adcp_version: The negotiated or targeted AdCP release. ``None`` uses
            the release this SDK is pinned to. Never pass a version the agent
            being checked asserted: it would choose its own matching rule.

    Returns:
        List of properties for the specified agent (empty if agent not found)

    Raises:
        AdagentsValidationError: If adagents_data is malformed
    """
    return _resolve_properties_for_agent(
        adagents_data,
        agent_url,
        permissive_bare_top_level=False,
        adcp_version=adcp_version,
    )


def resolve_properties_for_agent(
    adagents_data: dict[str, Any],
    agent_url: str,
    *,
    mode: PropertyResolutionMode = "strict",
    publisher_domain: str | None = None,
    allow_any_domain: bool = False,
    adcp_version: str | None = None,
) -> list[dict[str, Any]]:
    """Resolve properties for an agent with an explicit strict/permissive mode.

    ``mode="strict"`` is identical to :func:`get_properties_by_agent` and
    only honors schema-conformant authorization selectors plus the historical
    inline ``properties`` legacy shape.

    ``mode="permissive"`` keeps every strict selector behavior unchanged, but
    treats one exact matching bare ``authorized_agents`` entry
    (``{"url": ..., "authorized_for": ...}``) as authorizing the file's
    top-level ``properties[]``. This is for operational binding of
    non-conformant publisher files that list an agent URL without an
    ``authorization_type`` or selector. If the agent is not listed, has any
    explicit or unknown selector field, or has multiple same-URL entries, the
    resolver still returns the strict result.

    A bare entry carries no typed binding, so nothing in the file stops a
    document served at ``attacker.example`` from bare-listing an agent and
    claiming another publisher's site, app or venue. Permissive mode
    therefore requires ``publisher_domain``, the domain the document was
    fetched for: the bare-entry fallback keeps only properties whose
    identifiers are all ``type: "domain"`` and name that domain or one of
    its subdomains (``www.D`` is treated as ``D``). A property whose own
    ``publisher_domain`` names another domain is dropped; the claim is not
    trusted, since the file is not attested. Properties identified by a
    bundle ID, store ID or venue are dropped, because a domain cannot vouch
    for them. ``allow_any_domain=True`` instead keeps the SDK 9 behavior of
    returning every top-level property, none of them checked against the
    fetched domain. To see what the gate excludes (for example, to mark
    unconfirmed inventory instead of dropping it), resolve both ways and
    take the difference. The excluded properties are not authorized: a
    property identified only by domains can be passed to
    :func:`verify_cross_domain_properties` to learn whether the publishers
    it names vouch for it, but a bundle, store or venue identifier stays
    unconfirmed whatever that check returns, because it vouches for domain
    claims only.

    Args:
        adagents_data: Parsed adagents.json data
        agent_url: URL of the agent to filter by
        mode: ``"strict"`` for spec-conformant resolution, ``"permissive"``
            to opt into bare-entry top-level property fallback.
        publisher_domain: Permissive mode only: the publisher domain the
            document was fetched for, gating the bare-entry fallback.
        allow_any_domain: Permissive mode only: skip the domain gate.
        adcp_version: The negotiated or targeted AdCP release, which selects
            the ``authorized_agents[].url`` matching rule (see
            :func:`find_authorized_agent_entries`). ``None`` uses the release
            this SDK is pinned to. Never pass a version the agent being
            checked asserted: it would choose its own matching rule.

    Returns:
        List of properties for the specified agent.

    Raises:
        AdagentsValidationError: If adagents_data is malformed, or
            ``publisher_domain`` is not a registrable hostname
        ValueError: If mode is not ``"strict"`` or ``"permissive"``, or the
            domain gate options do not fit the mode
    """
    if mode == "strict":
        if publisher_domain is not None or allow_any_domain:
            raise ValueError("publisher_domain and allow_any_domain apply to mode='permissive'")
        return _resolve_properties_for_agent(
            adagents_data,
            agent_url,
            permissive_bare_top_level=False,
            adcp_version=adcp_version,
        )
    if mode == "permissive":
        if publisher_domain is None and not allow_any_domain:
            raise ValueError(
                "mode='permissive' requires publisher_domain= (the domain the document "
                "was fetched for), or allow_any_domain=True to skip the domain gate"
            )
        if publisher_domain is not None and allow_any_domain:
            raise ValueError("pass publisher_domain or allow_any_domain=True, not both")
        return _resolve_properties_for_agent(
            adagents_data,
            agent_url,
            permissive_bare_top_level=True,
            bare_entry_domain=(
                None if publisher_domain is None else _publisher_domain_host(publisher_domain)
            ),
            adcp_version=adcp_version,
        )
    raise ValueError("mode must be 'strict' or 'permissive'")


def _property_resolution_inputs(
    adagents_data: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """The unrevoked top-level properties and their publisher-domain index."""
    top_level_properties = adagents_data.get("properties", [])
    if not isinstance(top_level_properties, list):
        top_level_properties = []

    revoked = _get_revoked_publisher_domains(adagents_data)
    revoked_top_level = [
        p
        for p in top_level_properties
        if not (
            isinstance(p, dict)
            and isinstance(p.get("publisher_domain"), str)
            and p["publisher_domain"] in revoked
        )
    ]
    return revoked_top_level, _build_domain_index(revoked_top_level)


def _resolve_properties_for_agent(
    adagents_data: dict[str, Any],
    agent_url: str,
    *,
    permissive_bare_top_level: bool,
    bare_entry_domain: str | None = None,
    adcp_version: str | None = None,
) -> list[dict[str, Any]]:
    """Implementation shared by strict and opt-in permissive property resolution."""
    matches = find_authorized_agent_entries(adagents_data, agent_url, adcp_version=adcp_version)
    revoked_top_level, domain_index = _property_resolution_inputs(adagents_data)

    resolved: list[dict[str, Any]] = []
    for agent in matches:
        # revoked_top_level pre-filters revoked domains from the per-domain
        # index, so inline resolution honors revocation transparently.
        for prop in _resolve_agent_properties(agent, revoked_top_level, domain_index):
            if prop not in resolved:
                resolved.append(prop)

    if resolved:
        return resolved

    if (
        permissive_bare_top_level
        and len(matches) == 1
        and _is_bare_authorized_agent_entry(matches[0])
    ):
        return [
            p
            for p in revoked_top_level
            if isinstance(p, dict)
            and (bare_entry_domain is None or _only_names_domain(p, bare_entry_domain))
        ]

    return []


# ---------------------------------------------------------------------------
# Publisher-domain attribution and cross-domain verification (#1697)
# ---------------------------------------------------------------------------

_HOSTNAME_RE = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+"
)


def _domain_host(value: object, *, wildcard: bool = False) -> str | None:
    """Canonical lowercase A-label hostname of ``value``, or None if it is not one.

    ``wildcard=True`` accepts a leading ``*.`` (a property identifier
    pattern) and returns the host it ranges over. IP literals, single-label
    names, URLs and anything else that is not a hostname return None.
    """
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    if wildcard and candidate.startswith("*."):
        candidate = candidate[2:]
    if candidate.endswith("."):
        candidate = candidate[:-1]
    try:
        host = idna.encode(candidate, uts46=True).decode("ascii").lower()
    except (idna.IDNAError, UnicodeError):
        return None
    if len(host) > 253 or _HOSTNAME_RE.fullmatch(host) is None:
        return None
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return host
    return None


def _publisher_host(value: object, *, wildcard: bool = False) -> str | None:
    """:func:`_domain_host` with a leading ``www.`` removed (``www.D`` names ``D``).

    ``www.com`` is a domain in its own right, so the label is removed only
    when a dotted name remains.
    """
    host = _domain_host(value, wildcard=wildcard)
    if host is not None and host.startswith("www.") and "." in host[4:]:
        return host[4:]
    return host


def _publisher_domain_host(publisher_domain: str) -> str:
    """Validate a caller-supplied publisher domain for attribution and gating.

    A public suffix (``co.uk``, ``github.io``) is refused: every tenant
    under it would count as one of its subdomains.
    """
    host = _publisher_host(publisher_domain)
    if host is None or registrable_domain(host) is None:
        raise AdagentsValidationError(
            f"publisher_domain must be a registrable hostname, got {publisher_domain!r}"
        )
    return host


def _names_domain(host: str, domain: str) -> bool:
    """``host`` is ``domain`` or one of its subdomains."""
    return host == domain or host.endswith(f".{domain}")


def _domain_identifiers(prop: dict[str, Any]) -> list[Any]:
    identifiers = prop.get("identifiers")
    if not isinstance(identifiers, list):
        return []
    return [
        i.get("value") for i in identifiers if isinstance(i, dict) and i.get("type") == "domain"
    ]


def _only_names_domain(prop: dict[str, Any], domain: str) -> bool:
    """Permissive-mode gate: every identifier is a domain under ``domain``."""
    if "publisher_domain" in prop and _publisher_host(prop["publisher_domain"]) != domain:
        return False
    identifiers = prop.get("identifiers")
    if not isinstance(identifiers, list) or not identifiers:
        return False
    for identifier in identifiers:
        if not isinstance(identifier, dict) or identifier.get("type") != "domain":
            return False
        host = _domain_host(identifier.get("value"), wildcard=True)
        if host is None or not _names_domain(host, domain):
            return False
    return True


def properties_for_publisher_domain(
    properties: list[dict[str, Any]],
    publisher_domain: str,
    *,
    include_domainless: bool = False,
) -> list[dict[str, Any]]:
    """Return the properties that belong to ``publisher_domain``.

    One adagents.json is often served at several publisher domains (a
    media group's shared file) or names a network's publishers. When
    syncing it for publisher domain ``D``, this answers "which of these
    properties are ``D``'s", using the AdCP domain rules:

    - A property that declares ``publisher_domain`` belongs to ``D`` when
      that value names ``D``. Its identifiers are not consulted.
    - Otherwise it belongs to ``D`` when a ``type: "domain"`` identifier
      names ``D`` or any subdomain of it (``www.D``, ``m.D``, ``shop.D``,
      or the pattern ``*.D``).
    - A property with neither (an app known only by bundle ID, a DOOH
      venue) cannot be attributed. It is excluded unless
      ``include_domainless=True``; call twice to report those separately.

    A ``publisher_domain`` given as ``www.D`` is treated as ``D``. Hosts
    are compared case-insensitively in A-label form. This attributes
    properties; it does not authorize them. Pass the output of
    :func:`get_properties_by_agent` or :func:`resolve_properties_for_agent`,
    and see :func:`verify_cross_domain_properties` for claims about
    another publisher's domain.

    Raises:
        AdagentsValidationError: ``publisher_domain`` is not a registrable
            hostname (an IP literal, a single label, a public suffix).
    """
    domain = _publisher_domain_host(publisher_domain)
    attributed: list[dict[str, Any]] = []
    for prop in (p for p in properties if isinstance(p, dict)):
        if "publisher_domain" in prop:
            if _publisher_host(prop["publisher_domain"]) == domain:
                attributed.append(prop)
            continue
        values = _domain_identifiers(prop)
        if not values:
            if include_domainless:
                attributed.append(prop)
            continue
        if any(
            (host := _domain_host(value, wildcard=True)) is not None and _names_domain(host, domain)
            for value in values
        ):
            attributed.append(prop)
    return attributed


CrossDomainFailureReason = Literal["not_vouched", "fetch_failed", "invalid_domain", "domain_limit"]
AdagentsFetcher: TypeAlias = Callable[[str], Awaitable[dict[str, Any]]]
"""Fetch the adagents.json document governing a publisher domain."""


@dataclass(frozen=True)
class UnverifiedProperty:
    """A cross-domain claim that was not verified, and why.

    ``domain`` is the publisher domain the verdict is about, or the raw
    value that is not a usable hostname (``invalid_domain``). ``reason`` is
    ``not_vouched`` or ``invalid_domain`` in
    :attr:`CrossDomainVerification.unverified` (the named publisher's file
    loaded and did not authorize the claim, or the claim names no usable
    hostname), and ``fetch_failed`` or ``domain_limit`` in
    :attr:`CrossDomainVerification.undetermined` (the file could not be
    checked).
    """

    prop: dict[str, Any]
    domain: str
    reason: CrossDomainFailureReason


@dataclass(frozen=True)
class CrossDomainVerification:
    """Result of :func:`verify_cross_domain_properties`.

    Every input property lands in exactly one list, each in input order.
    What to do with each list is the caller's decision.

    ``verified``: properties on the source domain (or its subdomains) and
    cross-domain claims every named publisher vouched for.
    ``unverified``: cross-domain claims a named publisher did not vouch for
    (its file loaded and does not authorize the claim: ``not_vouched``), or
    that name a value that is not a usable hostname (``invalid_domain``).
    Checking again does not change the answer until a file changes.
    ``undetermined``: cross-domain claims that could not be checked: a
    named publisher's file did not load (``fetch_failed``), or the call's
    ``max_domains`` budget ran out first (``domain_limit``). No publisher
    refused them; pass them to a later call to check them.
    ``domainless``: properties naming no domain at all, which no publisher
    domain can vouch for.
    """

    verified: list[dict[str, Any]] = field(default_factory=list)
    unverified: list[UnverifiedProperty] = field(default_factory=list)
    domainless: list[dict[str, Any]] = field(default_factory=list)
    undetermined: list[UnverifiedProperty] = field(default_factory=list)


def _vouching_domains(prop: dict[str, Any], source: str) -> list[str] | str | None:
    """Publisher domains that must vouch for ``prop``, read from its claims.

    Returns the list of other publishers' domains (empty when every claim is
    on ``source``), None when the property names no domain at all, or the
    offending raw value (as ``str``) when a claim is not a usable hostname.
    A declared ``publisher_domain`` is where the spec says to check, so it
    vouches as written. A domain identifier is vouched for by its
    registrable domain (eTLD+1), which controls every host beneath it.
    """
    domains: list[str] = []
    named = False
    if "publisher_domain" in prop:
        named = True
        declared = _publisher_host(prop["publisher_domain"])
        if declared is None:
            return str(prop["publisher_domain"])
        if not _names_domain(declared, source):
            domains.append(declared)
    for value in _domain_identifiers(prop):
        named = True
        host = _domain_host(value, wildcard=True)
        if host is None:
            return str(value)
        if _names_domain(host, source):
            continue
        registrable = registrable_domain(host)
        if registrable is None:
            return str(value)
        if registrable not in domains:
            domains.append(registrable)
    return domains if named else None


def _identifier_covered(claimed: dict[str, Any], authorized: list[dict[str, Any]]) -> bool:
    """One claimed identifier is authorized by some identifier the voucher lists."""
    claimed_type = claimed.get("type")
    claimed_value = claimed.get("value")
    if not isinstance(claimed_type, str) or not isinstance(claimed_value, str):
        return False
    for prop in authorized:
        identifiers = prop.get("identifiers")
        if not isinstance(identifiers, list):
            continue
        for identifier in identifiers:
            if not isinstance(identifier, dict) or identifier.get("type") != claimed_type:
                continue
            value = identifier.get("value")
            if not isinstance(value, str):
                continue
            if claimed_type == "domain":
                if domain_matches(claimed_value, value):
                    return True
            elif value == claimed_value:
                return True
    return False


async def verify_cross_domain_properties(
    properties: list[dict[str, Any]],
    *,
    source_domain: str,
    agent_url: str,
    fetcher: AdagentsFetcher | None = None,
    timeout: float = 10.0,
    client: httpx.AsyncClient | None = None,
    max_domains: int = 50,
    max_concurrency: int = 10,
) -> CrossDomainVerification:
    """Sort cross-domain claims by whether the named publishers vouch for them.

    ``properties`` were resolved for ``agent_url`` from the adagents.json
    fetched for ``source_domain`` (``A``). A property on ``A`` or one of
    its subdomains is ``A``'s own claim and is verified. A property that
    names another publisher's domain ``B`` (a declared ``publisher_domain``,
    or a ``type: "domain"`` identifier outside ``A``) is verified only when
    ``B`` vouches for it: the document governing ``B``, fetched with
    :func:`fetch_adagents`, authorizes ``agent_url`` (strict resolution,
    honoring ``B``'s revocations) for every identifier of the property.
    That covers ``B`` authorizing the agent itself and ``B`` delegating to
    ``A``, since :func:`fetch_adagents` follows ``B``'s
    ``authoritative_location`` and, when ``B`` publishes no file, its
    ads.txt ``MANAGERDOMAIN``. A domain identifier is vouched for by its
    registrable domain (``shop.b.example`` by ``b.example``).

    Only ``verified`` is vouched for. A property naming several other
    publishers needs each of them to vouch for the whole property; a bare
    entry in ``B``'s file vouches for nothing. A publisher whose file loaded
    and does not authorize the claim, or a value that is not a hostname,
    puts the property in ``unverified``. A fetch that fails for any reason,
    or a domain beyond the ``max_domains`` budget, puts it in
    ``undetermined`` instead: nobody refused it, so it can be checked
    again. A property with both kinds of failure is ``unverified``.
    Properties that name no domain are returned in ``domainless``.

    Only domain claims are checked. A bundle, store or venue identifier on
    a ``verified`` property is as trustworthy as the resolution that
    produced the property, no more.

    At most ``max_domains`` distinct publisher domains are fetched per call
    (a hostile file cannot fan the check out to arbitrary hosts): the first
    ones named, in input order, counted whether or not ``fetcher`` serves
    them from a cache. Calling again with the same claims fetches the same
    domains again. A network's file can name thousands of publishers, so for
    large files: run the check outside the request or sync path, pass a
    ``fetcher`` that caches documents by domain, and treat ``domain_limit``
    as "not checked yet". To get through such a file, call with slices whose
    claims name at most ``max_domains`` distinct publishers between them; a
    single property naming more than ``max_domains`` publishers needs a
    larger budget. Retry ``fetch_failed`` claims on their own schedule, so a
    publisher whose file keeps failing does not use up every call's budget.

    Args:
        properties: Properties resolved for ``agent_url`` from ``A``'s document.
        source_domain: The publisher domain the document was fetched for.
        agent_url: The agent the properties were resolved for.
        fetcher: Async callable returning the document governing a domain.
            Defaults to :func:`fetch_adagents` with ``timeout`` and ``client``.
        timeout: Per-fetch timeout for the default fetcher.
        client: Optional shared client for the default fetcher.
        max_domains: Upper bound on distinct publisher domains fetched.
        max_concurrency: Concurrent fetches.

    Raises:
        AdagentsValidationError: ``source_domain`` is not a registrable hostname.
        ValueError: ``max_domains`` or ``max_concurrency`` is not positive.
    """
    if max_domains < 1 or max_concurrency < 1:
        raise ValueError("max_domains and max_concurrency must be positive")
    source = _publisher_domain_host(source_domain)
    fetch = fetcher or (lambda domain: fetch_adagents(domain, timeout=timeout, client=client))

    # One verdict per input position: a property object, the reason it
    # failed, or the publisher domains still to vouch for it.
    verdicts: list[tuple[dict[str, Any], UnverifiedProperty | list[str] | None]] = []
    for prop in (p for p in properties if isinstance(p, dict)):
        domains = _vouching_domains(prop, source)
        if isinstance(domains, str):
            verdicts.append((prop, UnverifiedProperty(prop, domains, "invalid_domain")))
        else:
            verdicts.append((prop, domains))

    wanted = (d for _, v in verdicts if isinstance(v, list) for d in v)
    to_fetch = list(dict.fromkeys(wanted))[:max_domains]
    semaphore = asyncio.Semaphore(max_concurrency)

    async def _authorized(domain: str) -> list[dict[str, Any]] | None:
        async with semaphore:
            try:
                document = await fetch(domain)
                return get_properties_by_agent(document, agent_url)
            except Exception as exc:  # every failure vouches for nothing
                logger.info("adagents.json for %s did not load for vouching: %s", domain, exc)
                return None

    fetched = dict(zip(to_fetch, await asyncio.gather(*(_authorized(d) for d in to_fetch))))

    result = CrossDomainVerification()
    for prop, verdict in verdicts:
        if verdict is None:
            result.domainless.append(prop)
            continue
        if isinstance(verdict, list):
            verdict = _failure(prop, verdict, fetched)
        if verdict is None:
            result.verified.append(prop)
        elif verdict.reason in _UNDETERMINED_REASONS:
            result.undetermined.append(verdict)
        else:
            result.unverified.append(verdict)
    return result


#: Reasons that mean the claim was not checked, rather than refused.
_UNDETERMINED_REASONS: frozenset[str] = frozenset({"fetch_failed", "domain_limit"})


def _failure(
    prop: dict[str, Any],
    domains: list[str],
    fetched: dict[str, list[dict[str, Any]] | None],
) -> UnverifiedProperty | None:
    """Why ``prop`` is not vouched for, or None when every domain vouches.

    A publisher that refuses the claim decides it, whatever the others
    say; otherwise the first domain that could not be checked is reported.
    """
    undetermined: UnverifiedProperty | None = None
    for domain in domains:
        if domain not in fetched:
            undetermined = undetermined or UnverifiedProperty(prop, domain, "domain_limit")
            continue
        authorized = fetched[domain]
        if authorized is None:
            undetermined = undetermined or UnverifiedProperty(prop, domain, "fetch_failed")
        elif not _claim_covered(prop, authorized):
            return UnverifiedProperty(prop, domain, "not_vouched")
    return undetermined


def _claim_covered(prop: dict[str, Any], authorized: list[dict[str, Any]]) -> bool:
    identifiers = prop.get("identifiers")
    if not isinstance(identifiers, list) or not identifiers:
        return False
    return all(
        isinstance(identifier, dict) and _identifier_covered(identifier, authorized)
        for identifier in identifiers
    )


def _reference_renderer_catalog_errors(
    adagents_data: dict[str, Any], *, source_url: str | None
) -> list[AdagentsEntryError]:
    """Validate executable renderer declarations and their catalog trust boundary."""
    formats = adagents_data.get("formats")
    renderer_formats = (
        [
            entry
            for entry in formats
            if isinstance(entry, dict) and entry.get("reference_renderer") is not None
        ]
        if isinstance(formats, list)
        else []
    )
    if not renderer_formats:
        return []

    errors: list[AdagentsEntryError] = []
    catalog_etag = adagents_data.get("catalog_etag")
    if (
        not isinstance(catalog_etag, str)
        or not catalog_etag.strip()
        or adagents_data.get("catalog_role") != "community_format_registry"
    ):
        errors.append(
            AdagentsEntryError(
                index=-1,
                kind="reference_renderer_missing_catalog_metadata",
                message=(
                    "formats with reference_renderer require a non-empty catalog_etag "
                    "and catalog_role='community_format_registry'"
                ),
            )
        )

    parsed_source = urlparse(source_url) if source_url is not None else None
    try:
        source_origin = (
            (
                parsed_source.scheme.lower(),
                (parsed_source.hostname or "").lower(),
                parsed_source.port or (443 if parsed_source.scheme.lower() == "https" else None),
            )
            if parsed_source is not None
            else None
        )
    except ValueError:
        source_origin = None
    if (
        source_origin != _COMMUNITY_FORMAT_REGISTRY_ORIGIN
        or (parsed_source is not None and parsed_source.username is not None)
        or (parsed_source is not None and parsed_source.password is not None)
    ):
        errors.append(
            AdagentsEntryError(
                index=-1,
                kind="reference_renderer_untrusted_origin",
                message=(
                    "reference_renderer is accepted only from the configured community "
                    "format registry origin https://creative.adcontextprotocol.org"
                ),
            )
        )

    from adcp.types import ReferenceRenderer

    for entry in renderer_formats:
        renderer = entry.get("reference_renderer")
        try:
            renderer_model = ReferenceRenderer.model_validate(renderer)
        except PydanticValidationError as exc:
            errors.append(
                AdagentsEntryError(
                    index=-1,
                    kind="invalid_reference_renderer",
                    message=f"reference_renderer is invalid: {exc.errors()[0]['msg']}",
                )
            )
            continue
        if entry.get("format_revision") != renderer_model.format_revision:
            errors.append(
                AdagentsEntryError(
                    index=-1,
                    kind="reference_renderer_revision_mismatch",
                    message=(
                        "format_revision is required and must equal "
                        "reference_renderer.format_revision"
                    ),
                )
            )
    return errors


def validate_adagents_structure(
    adagents_data: dict[str, Any], *, source_url: str | None = None
) -> AdagentsValidationReport:
    """Structurally validate a parsed adagents.json against the AdCP schema.

    Use this to distinguish a schema-invalid file from a valid file that
    doesn't list a particular agent. :func:`get_properties_by_agent`
    returns ``[]`` for both cases, which makes "publisher hasn't
    authorized us yet" indistinguishable from "publisher's file is
    structurally broken." This helper reports per-entry violations
    against the authoritative ``authorized_agents`` oneOf in the AdCP
    adagents.json schema.

    The two real-world failure modes this catches in production
    publisher files are:

    * **Bare entries** — ``{url, authorized_for}`` with no
      ``authorization_type``. The agent looks listed, but matches no
      schema variant, so the SDK treats the entry as authorizing
      nothing.
    * **Wrong selector for type** — e.g.,
      ``{authorization_type: "property_ids", property_tags: [...]}``,
      where the discriminator and selector array disagree.

    Args:
        adagents_data: Parsed adagents.json (the dict returned by
            :func:`fetch_adagents` or loaded directly from JSON).
        source_url: Final URL that supplied the document. Required when
            validating a catalog containing ``reference_renderer`` because
            ``catalog_role`` is self-declared and does not establish trust.

    Returns:
        :class:`AdagentsValidationReport`. ``schema_valid`` is True only
        when every entry in ``authorized_agents`` satisfies the schema.

    Raises:
        AdagentsValidationError: If ``adagents_data`` is not a dict, or
            ``authorized_agents`` is not a list. These are
            input-shape errors, not per-entry schema violations.

    Notes:
        * URL-reference variants (``authoritative_location`` form) have
          no inline ``authorized_agents`` array. They're reported with
          ``is_reference=True``, ``authorized_agents_count == 0``, and
          ``schema_valid=True``. Callers should follow the redirect
          (e.g., via :func:`fetch_adagents`, which resolves it
          automatically) and re-validate the resolved file.
        * The schema targets AdCP 3.2. Files written against 2.5 (no
          signal_ids / signal_tags variants) will flag those entries as
          ``unknown_authorization_type`` — correct for the 3.2 target,
          but worth knowing if you're validating mixed-version traffic.
        * Selector-array *item* patterns (e.g., the
          ``^[a-zA-Z0-9_-]+$`` constraint on each signal_id) are out of
          scope. This helper validates the discriminator + required
          selector array; it does not deep-validate selector contents.
    """
    if not isinstance(adagents_data, dict):
        raise AdagentsValidationError("adagents_data must be a dictionary")

    authorized_agents = adagents_data.get("authorized_agents")
    if authorized_agents is None:
        # URL-reference variant: file points at an authoritative_location
        # rather than carrying an inline authorized_agents array.
        properties = adagents_data.get("properties", [])
        is_reference = isinstance(adagents_data.get("authoritative_location"), str)
        missing_errors: list[AdagentsEntryError] = []
        if not is_reference:
            missing_errors.append(
                AdagentsEntryError(
                    index=-1,
                    kind="missing_authorized_agents",
                    message="inline adagents.json requires an authorized_agents array",
                )
            )
        return AdagentsValidationReport(
            schema_valid=not missing_errors,
            errors=missing_errors,
            authorized_agents_count=0,
            properties_count=len(properties) if isinstance(properties, list) else 0,
            is_reference=is_reference,
        )

    if not isinstance(authorized_agents, list):
        raise AdagentsValidationError("'authorized_agents' must be an array")

    properties = adagents_data.get("properties", [])
    properties_count = len(properties) if isinstance(properties, list) else 0

    errors: list[AdagentsEntryError] = []

    has_catalog_content = any(
        isinstance(adagents_data.get(field_name), list) and adagents_data[field_name]
        for field_name in _CATALOG_CONTENT_FIELDS
    )
    if len(authorized_agents) == 0 and not has_catalog_content:
        # Beta.3 permits an empty authorization list for catalog-only files,
        # but a file with neither authorization nor catalog content is invalid.
        errors.append(
            AdagentsEntryError(
                index=-1,
                kind="empty_authorized_agents",
                message=(
                    "adagents.json requires at least one authorized agent or a non-empty "
                    "formats, properties, placements, collections, or signals catalog"
                ),
            )
        )

    errors.extend(_reference_renderer_catalog_errors(adagents_data, source_url=source_url))

    for index, entry in enumerate(authorized_agents):
        if not isinstance(entry, dict):
            errors.append(
                AdagentsEntryError(
                    index=index,
                    kind="not_an_object",
                    message=f"authorized_agents[{index}] is not a JSON object",
                )
            )
            continue

        raw_url = entry.get("url")
        url = raw_url if isinstance(raw_url, str) and raw_url else None

        if url is None:
            errors.append(
                AdagentsEntryError(
                    index=index,
                    kind="missing_url",
                    message=f"authorized_agents[{index}] is missing required 'url'",
                )
            )

        authorized_for = entry.get("authorized_for")
        if not isinstance(authorized_for, str) or not authorized_for:
            errors.append(
                AdagentsEntryError(
                    index=index,
                    kind="missing_authorized_for",
                    message=(
                        f"authorized_agents[{index}] is missing required "
                        "'authorized_for' description (string, minLength 1)"
                    ),
                    url=url,
                )
            )

        authorization_type = entry.get("authorization_type")
        if authorization_type is None:
            errors.append(
                AdagentsEntryError(
                    index=index,
                    kind="missing_authorization_type",
                    message=(
                        f"authorized_agents[{index}] is missing required "
                        "'authorization_type' discriminator (expected one of: "
                        f"{', '.join(sorted(_AUTHORIZATION_TYPE_TO_SELECTOR))})"
                    ),
                    url=url,
                )
            )
            continue

        if authorization_type not in _AUTHORIZATION_TYPE_TO_SELECTOR:
            errors.append(
                AdagentsEntryError(
                    index=index,
                    kind="unknown_authorization_type",
                    message=(
                        f"authorized_agents[{index}] has unknown "
                        f"authorization_type={authorization_type!r} "
                        f"(expected one of: "
                        f"{', '.join(sorted(_AUTHORIZATION_TYPE_TO_SELECTOR))})"
                    ),
                    url=url,
                )
            )
            continue

        required_selector = _AUTHORIZATION_TYPE_TO_SELECTOR[authorization_type]
        selector_value = entry.get(required_selector)
        if not isinstance(selector_value, list) or len(selector_value) == 0:
            errors.append(
                AdagentsEntryError(
                    index=index,
                    kind="missing_selector_for_type",
                    message=(
                        f"authorized_agents[{index}] has "
                        f"authorization_type={authorization_type!r} but is "
                        f"missing required non-empty {required_selector!r} array"
                    ),
                    url=url,
                )
            )

    return AdagentsValidationReport(
        schema_valid=not errors,
        errors=errors,
        authorized_agents_count=len(authorized_agents),
        properties_count=properties_count,
    )


class AuthorizationContext:
    """Authorization context for a publisher domain.

    Attributes:
        property_ids: List of property IDs the agent is authorized for
        property_tags: List of property tags the agent is authorized for
        raw_properties: Raw property data from adagents.json
    """

    def __init__(self, properties: list[Any]):
        """Initialize from list of properties.

        Args:
            properties: List of property dictionaries from adagents.json
        """
        self.property_ids: list[str] = []
        self.property_tags: list[str] = []
        self.raw_properties = properties

        # Extract property IDs and tags
        for prop in properties:
            if not isinstance(prop, dict):
                continue

            # Extract property ID (per AdCP v2 schema, the field is "property_id")
            prop_id = prop.get("property_id")
            if prop_id and isinstance(prop_id, str):
                self.property_ids.append(prop_id)

            # Extract tags
            tags = prop.get("tags", [])
            if isinstance(tags, list):
                for tag in tags:
                    if isinstance(tag, str) and tag not in self.property_tags:
                        self.property_tags.append(tag)

    def __repr__(self) -> str:
        return (
            f"AuthorizationContext("
            f"property_ids={self.property_ids}, "
            f"property_tags={self.property_tags})"
        )


async def fetch_agent_authorizations(
    agent_url: str,
    publisher_domains: list[str],
    timeout: float = 10.0,
    client: httpx.AsyncClient | None = None,
    *,
    adcp_version: str | None = None,
) -> dict[str, AuthorizationContext]:
    """Fetch authorization contexts by checking publisher adagents.json files.

    This function discovers what publishers have authorized your agent by fetching
    their adagents.json files from the .well-known directory and extracting the
    properties your agent can access.

    This is the "pull" approach - you query publishers to see if they've authorized you.

    Args:
        agent_url: URL of your sales agent
        publisher_domains: List of publisher domains to check (e.g., ["nytimes.com", "wsj.com"])
        timeout: Request timeout in seconds for each fetch
        client: Optional httpx.AsyncClient for connection pooling
        adcp_version: The negotiated or targeted AdCP release, which selects
            the ``authorized_agents[].url`` matching rule (see
            :func:`verify_agent_authorization`). ``None`` uses the release
            this SDK is pinned to. Never pass a version the agent being
            checked asserted: it would choose its own matching rule. One
            that does not parse raises ``ValueError`` before any fetch.

    Returns:
        Dictionary mapping publisher domain to AuthorizationContext.
        Only includes domains where the agent is authorized.

    Example:
        >>> # "Pull" approach - check what publishers have authorized you
        >>> contexts = await fetch_agent_authorizations(
        ...     "https://our-sales-agent.com",
        ...     ["nytimes.com", "wsj.com", "cnn.com"]
        ... )
        >>> for domain, ctx in contexts.items():
        ...     print(f"{domain}:")
        ...     print(f"  Property IDs: {ctx.property_ids}")
        ...     print(f"  Tags: {ctx.property_tags}")

    Notes:
        - Silently skips domains where adagents.json is not found or invalid
        - Only returns domains where the agent is explicitly authorized
        - For production use with many domains, pass a shared httpx.AsyncClient
          to enable connection pooling
    """
    import asyncio

    uses_origin_only_agent_matching(adcp_version)  # an unparseable version raises here

    # Create tasks to fetch all adagents.json files in parallel
    async def fetch_authorization_for_domain(
        domain: str,
    ) -> tuple[str, AuthorizationContext | None]:
        """Fetch authorization context for a single domain."""
        try:
            adagents_data = await fetch_adagents(domain, timeout=timeout, client=client)

            # Check if agent is authorized
            if not verify_agent_authorization(adagents_data, agent_url, adcp_version=adcp_version):
                return (domain, None)

            # Get properties for this agent
            properties = get_properties_by_agent(
                adagents_data, agent_url, adcp_version=adcp_version
            )

            # Create authorization context
            return (domain, AuthorizationContext(properties))

        except (AdagentsNotFoundError, AdagentsValidationError, AdagentsTimeoutError):
            # Silently skip domains with missing or invalid adagents.json.
            # AdagentsAccessBlockedError (AdagentsValidationError subclass) is
            # intentionally swallowed: a bot-blocked domain is treated as
            # authorization-unavailable, same as a missing file.
            return (domain, None)

    # Fetch all domains in parallel
    tasks = [fetch_authorization_for_domain(domain) for domain in publisher_domains]
    results = await asyncio.gather(*tasks)

    # Build result dictionary, filtering out None values
    return {domain: ctx for domain, ctx in results if ctx is not None}


# Wire schema for the AAO agent → publishers inverse-lookup endpoint
# (`schemas/aao/agent-publishers.json`, adcp#4828). The publisher's own
# adagents.json remains the trust root — these models describe a *discovery*
# response, and callers SHOULD verify each `publisher_domain` against its
# adagents.json via :func:`fetch_adagents` before trusting an authorization.
DirectoryDiscoveryMethod = Literal[
    "direct",
    "authoritative_location",
    "adagents_authoritative",
    "ads_txt_managerdomain",
]

DirectoryEdgeStatus = Literal["authorized", "revoked"]


class DirectoryPublisherEntry(AdCPBaseModel):
    """One publisher row in an AAO directory inverse-lookup response."""

    publisher_domain: str
    discovery_method: DirectoryDiscoveryMethod
    manager_domain: str | None = None
    properties_authorized: int = Field(ge=0)
    properties_total: int = Field(ge=0)
    signing_keys_pinned: bool | None = None
    status: DirectoryEdgeStatus
    last_verified_at: datetime
    property_ids: list[str] | None = Field(
        default=None,
        description=(
            "Canonical property IDs the agent's selectors resolve to under "
            "this publisher. Present iff the request was made with "
            "include=['properties'] AND the directory server supports it "
            "(per adcp#4894). None signals count-only mode for downstream "
            "consumers."
        ),
    )


class AgentAuthorizationsDirectoryResult(AdCPBaseModel):
    """Response envelope for ``GET /v1/agents/{agent_url}/publishers``.

    Maps directly to ``schemas/aao/agent-publishers.json`` in the AdCP
    bundle (adcp#4828). The directory is a discovery accelerator — each
    ``publisher_domain`` row tells callers where to look; they SHOULD
    verify the publisher's adagents.json directly before treating an
    authorization as trusted.
    """

    agent_url: str
    directory_indexed_at: datetime | None
    publishers: list[DirectoryPublisherEntry] = Field(default_factory=list)
    next_cursor: str | None = None


# Per-page response cap. Matches MAX_POINTER_BYTES (5 MiB) — a directory
# page is a small envelope; pagination handles bulk responses.
MAX_DIRECTORY_PAGE_BYTES = 5 * 1024 * 1024

# Hard cap on directory pagination iterations. A misbehaving directory that
# never returns an empty next_cursor would otherwise hang the sweep
# indefinitely; this cap fail-closes the loop.
MAX_DIRECTORY_PAGES = 1000


async def fetch_agent_authorizations_from_directory(
    agent_url: str,
    *,
    directory_url: str,
    since: str | None = None,
    cursor: str | None = None,
    include: list[str] | None = None,
    timeout: float = 10.0,
    client: httpx.AsyncClient | None = None,
) -> AgentAuthorizationsDirectoryResult:
    """Query an AAO directory for publishers that authorize ``agent_url``.

    Calls ``GET {directory_url}/v1/agents/{agent_url}/publishers`` per the
    AAO inverse-lookup contract (adcp#4823 / #4828) and returns the parsed
    response. The directory's answer is *discovery*, not authorization:
    callers should still verify each returned ``publisher_domain`` via
    :func:`fetch_adagents` before treating an edge as trusted.

    Args:
        agent_url: The agent whose publisher authorizations are being
            queried. Passed verbatim in the path; the directory echoes
            back a canonicalized form on the response.
        directory_url: HTTPS base URL of the AAO directory
            (e.g. ``"https://aao.example.com"``). The ``/v1/agents/...``
            path is appended; pass the directory's root, not a
            request-specific path.
        since: Optional RFC 3339 timestamp from a prior
            ``directory_indexed_at`` — passed through as ``?since=...``
            to limit the result to edges that changed since that point.
        cursor: Optional opaque pagination cursor from a prior response's
            ``next_cursor`` — passed through as ``?cursor=...`` to fetch
            the next page.
        include: Optional list of expansion keys per the AAO directory
            API spec (adcp#4894). Each value is emitted as a separate
            ``?include=<value>`` query parameter (repeated-key form, not
            comma-joined). Pass ``["properties"]`` against directories
            that support it to receive per-publisher ``property_ids[]``
            on each row, enabling full set-diff against the publisher's
            own adagents.json. Directories that don't support a given
            expansion key simply omit the corresponding fields from the
            response; callers should treat absence as count-only mode.
        timeout: Request timeout in seconds.
        client: Optional shared ``httpx.AsyncClient`` for connection
            pooling. Caller owns the client lifecycle.

    Returns:
        :class:`AgentAuthorizationsDirectoryResult`. On 404 from the
        directory the function returns a result with ``publishers=[]``
        and ``directory_indexed_at=None`` — directories MUST be allowed
        to answer "I do not index this agent" without callers needing
        to branch on exception type.

    Raises:
        AdagentsValidationError: If ``directory_url`` is malformed, the
            response status is non-200/non-404, the body is not valid
            JSON, or the body does not match the directory result schema.
        AdagentsTimeoutError: If the request times out.

    Notes:
        - ``directory_url`` is gated through the same SSRF protection
          (HTTPS only, DNS pre-check, private/reserved address ban) as
          publisher-side fetches.
        - Response bodies are capped at 5 MiB. Bulk responses paginate
          via ``next_cursor``; pass that value as ``cursor`` on the next
          call.
    """
    if not isinstance(agent_url, str) or not agent_url:
        raise AdagentsValidationError("agent_url must be a non-empty string")
    if not isinstance(directory_url, str) or not directory_url:
        raise AdagentsValidationError("directory_url must be a non-empty string")

    base = directory_url.rstrip("/")
    if not base.startswith("https://"):
        raise AdagentsValidationError(f"directory_url must be an HTTPS URL, got: {directory_url!r}")
    _validate_redirect_url(f"{base}/v1/agents/_/publishers")

    request_url = f"{base}/v1/agents/{quote(agent_url, safe='')}/publishers"
    query_pairs: list[tuple[str, str]] = []
    if since is not None:
        query_pairs.append(("since", since))
    if cursor is not None:
        query_pairs.append(("cursor", cursor))
    if include:
        # Repeated-key form per docs/aao/directory-api.mdx (style: form,
        # explode: true). Comma-joined NOT accepted by spec-conformant
        # directories.
        for value in include:
            query_pairs.append(("include", value))
    if query_pairs:
        query_string = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in query_pairs)
        request_url = f"{request_url}?{query_string}"

    parsed = urlparse(request_url)
    await _dns_validate_host(
        parsed.hostname or "", parsed.port or (443 if parsed.scheme == "https" else 80)
    )

    headers = {"User-Agent": "AdCP-Client/1.0", "Accept": "application/json"}

    # SDK-owned client is pinned to the validated IP (see _fetch_adagents_url).
    # A failed resolve/SSRF check raises AdagentsValidationError, which
    # propagates past the httpx handlers below — the correct fail-closed
    # outcome (we do not convert it into an empty result).
    try:
        if client is not None:
            body, status_code, _ = await _stream_capped(
                client, request_url, headers, timeout, MAX_DIRECTORY_PAGE_BYTES
            )
        else:
            async with _owned_pinned_client(request_url, timeout) as new_client:
                body, status_code, _ = await _stream_capped(
                    new_client, request_url, headers, timeout, MAX_DIRECTORY_PAGE_BYTES
                )
    except httpx.TimeoutException as e:
        raise AdagentsTimeoutError(parsed.netloc, timeout) from e
    except httpx.RequestError as e:
        raise AdagentsValidationError(f"Failed to fetch agent-publishers directory: {e}") from e

    if status_code == 404:
        # Per adcp#4828, a directory that has not indexed this agent
        # answers 404. Surface as an empty result so callers don't need
        # to special-case the exception path for "no edges" — the
        # protocol is intentionally permissive here.
        return AgentAuthorizationsDirectoryResult(
            agent_url=agent_url,
            directory_indexed_at=None,
            publishers=[],
            next_cursor=None,
        )

    if status_code != 200:
        raise AdagentsValidationError(f"Agent-publishers directory returned HTTP {status_code}")

    try:
        data = json.loads(body)
    except json.JSONDecodeError as e:
        raise AdagentsValidationError(
            f"Invalid JSON in agent-publishers directory response: {str(e)[:200]}"
        ) from e

    try:
        return AgentAuthorizationsDirectoryResult.model_validate(data)
    except Exception as e:  # pydantic.ValidationError + any coercion failure
        raise AdagentsValidationError(
            f"Agent-publishers directory response failed schema validation: {e}"
        ) from e


class PublisherDivergence(AdCPBaseModel):
    """Divergence record for a single publisher domain.

    ``missing_in_inline``: property IDs the federated fetch found in the
    publisher's own adagents.json that the directory did not surface
    (publisher has properties the directory doesn't know about yet).

    ``missing_in_federated``: property IDs the directory claims the agent
    is authorized for but the publisher's own adagents.json does not
    include (stale directory entry or publisher revocation).

    Both fields are None in count-only fallback mode (directory did
    not return ``property_ids[]``). In count-only mode, count-equality
    does NOT guarantee set-equality — same-count substitutions are
    undetectable. Use ``?include=properties`` (adcp#4894) on directories
    that support it for full set-diff precision.

    ``child_fetch_error`` is non-None when the publisher's adagents.json
    could not be fetched or parsed; other fields carry no meaning.
    """

    publisher_domain: str
    directory_properties_authorized: int = Field(ge=0)
    federated_properties_found: int = Field(ge=0)
    missing_in_inline: list[str] | None = None
    missing_in_federated: list[str] | None = None
    child_fetch_error: str | None = None


DivergenceReport = list[PublisherDivergence]


async def detect_publisher_properties_divergence(
    agent_url: str,
    *,
    directory_url: str,
    sample_size: int | None = 200,
    max_concurrency: int = 20,
    timeout: float = 30.0,
    client: httpx.AsyncClient | None = None,
) -> DivergenceReport:
    """Compare directory's inline resolution against per-publisher federated fetches.

    For each publisher the directory lists under ``agent_url``, fetches
    that publisher's own ``adagents.json`` and compares the property set
    against the directory's claim. Returns only publishers where the two
    paths disagree (or where the child fetch failed).

    Always requests ``include=["properties"]`` from the directory so the
    full ``(publisher_domain, property_id)`` set-diff lights up on
    directories that support adcp#4894. Against older directories that
    return only ``properties_authorized`` counts, falls back to count-
    comparison; ``missing_in_inline`` / ``missing_in_federated`` are
    None in that fallback path.

    Per adcp#4827 §Resolution-paths, the federated result is
    authoritative when the two paths disagree.

    Args:
        agent_url: agent to check.
        directory_url: AAO directory base URL (HTTPS only — same SSRF
            gate as :func:`fetch_agent_authorizations_from_directory`).
        sample_size: cap the sweep at N publishers (drawn from the first
            page of directory results). None opts into a full sweep
            across all pages — only do this for small networks. Default
            200 keeps the divergence sweep bounded by default.
        max_concurrency: semaphore-capped concurrent federated fetches.
            Default 20 — caps the burst against publisher origins.
        timeout: per-request timeout (directory + child fetches).
        client: optional shared ``httpx.AsyncClient``.

    Returns:
        :data:`DivergenceReport` (``list[PublisherDivergence]``). Empty
        list = no divergence detected. Note in count-only fallback mode,
        an empty list means counts agree but set-equality is not
        guaranteed.
    """
    http = client
    collected: list[DirectoryPublisherEntry] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()
    page_count = 0
    while True:
        page = await fetch_agent_authorizations_from_directory(
            agent_url,
            directory_url=directory_url,
            cursor=cursor,
            include=["properties"],
            timeout=timeout,
            client=http,
        )
        page_count += 1
        collected.extend(page.publishers)
        if sample_size is not None and len(collected) >= sample_size:
            collected = collected[:sample_size]
            break
        cursor = page.next_cursor
        if not cursor:
            break
        if cursor in seen_cursors:
            raise AdagentsValidationError(
                f"Directory page cursor {cursor!r} repeated — refusing to loop forever."
            )
        seen_cursors.add(cursor)
        if page_count >= MAX_DIRECTORY_PAGES:
            raise AdagentsValidationError(
                f"Directory pagination exceeded {MAX_DIRECTORY_PAGES} pages — aborting sweep."
            )

    # Dedupe by publisher_domain before fan-out: a hostile directory
    # returning N rows for the same publisher would otherwise amplify
    # into N concurrent fetches against a single victim host. First
    # occurrence wins (deterministic) — conflicting property_ids /
    # properties_authorized across duplicates are dropped here; the
    # directory's behavior is itself a divergence signal for ops.
    seen_domains: set[str] = set()
    deduped: list[DirectoryPublisherEntry] = []
    for entry in collected:
        if entry.publisher_domain in seen_domains:
            continue
        seen_domains.add(entry.publisher_domain)
        deduped.append(entry)
    collected = deduped

    # Emit a one-shot warning when the entire sample comes back without
    # property_ids[]. In count-only mode, same-count substitutions are
    # undetectable — adopters should pin include=["properties"] support
    # on directories that offer it.
    if collected and all(e.property_ids is None for e in collected):
        logger.warning(
            "AAO directory %s did not return property_ids[] on any publisher "
            "entry — falling back to count-only divergence detection. Same-count "
            "substitutions are undetectable in this mode. Upgrade the directory "
            "or pin include=['properties'] support.",
            directory_url,
        )

    sem = asyncio.Semaphore(max_concurrency)

    async def _probe(entry: DirectoryPublisherEntry) -> PublisherDivergence | None:
        async with sem:
            try:
                data = await fetch_adagents(entry.publisher_domain, timeout=timeout, client=http)
                federated_props = get_properties_by_agent(data, agent_url)
                # Falsy/empty property_id is silently dropped: upstream
                # schema requires a non-empty string, so an empty value
                # is a structural violation that belongs in
                # validate_adagents, not a divergence signal. Federated
                # properties with valid IDs only.
                federated_ids = {
                    str(p.get("property_id")) for p in federated_props if p.get("property_id")
                }
            except (
                AdagentsNotFoundError,
                AdagentsValidationError,
                AdagentsTimeoutError,
                httpx.HTTPError,
                OSError,
                ValueError,
            ) as exc:
                return PublisherDivergence(
                    publisher_domain=entry.publisher_domain,
                    directory_properties_authorized=entry.properties_authorized,
                    federated_properties_found=0,
                    missing_in_inline=None,
                    missing_in_federated=None,
                    child_fetch_error=str(exc),
                )

        if entry.property_ids is not None:
            # Full set-diff path (adcp#4894).
            dir_ids = set(entry.property_ids)
            missing_in_inline = sorted(federated_ids - dir_ids)
            missing_in_federated = sorted(dir_ids - federated_ids)
            if not missing_in_inline and not missing_in_federated:
                return None
            return PublisherDivergence(
                publisher_domain=entry.publisher_domain,
                directory_properties_authorized=entry.properties_authorized,
                federated_properties_found=len(federated_ids),
                missing_in_inline=missing_in_inline,
                missing_in_federated=missing_in_federated,
            )

        # Count-only fallback (older directories).
        if len(federated_ids) == entry.properties_authorized:
            return None
        return PublisherDivergence(
            publisher_domain=entry.publisher_domain,
            directory_properties_authorized=entry.properties_authorized,
            federated_properties_found=len(federated_ids),
            missing_in_inline=None,
            missing_in_federated=None,
        )

    probes = await asyncio.gather(*[_probe(e) for e in collected])

    return [p for p in probes if p is not None]
