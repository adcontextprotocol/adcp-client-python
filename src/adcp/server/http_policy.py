"""Host validation and Origin policy for the SDK's HTTP paths."""

from __future__ import annotations

import inspect
import ipaddress
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from mcp.server.transport_security import TransportSecurityMiddleware, TransportSecuritySettings
from pydantic import Field
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

HostValidator = Callable[[str], bool]
"""Callable Host policy: receives the normalized request hostname, returns allow.

The argument is the lowercased hostname without the port, after the SDK has
rejected malformed values (userinfo, paths, whitespace, non-ASCII, empty
labels). Bracketed IPv6 literals keep their brackets (``"[::1]"``). The
callable runs synchronously on the event loop for every request whose Host
matched no ``allowed_hosts`` entry, so it must be fast and must not block;
``async def`` validators are refused at configuration. Only a return value of
``True`` admits the Host; anything else, or raising, rejects it.
"""

_PUBLIC_DISCOVERY_PATHS = frozenset(
    {
        "/.well-known/agent-card.json",
        "/.well-known/agent.json",
        "/.well-known/adcp-agents.json",
    }
)

LOOPBACK_ALLOWED_HOSTS: tuple[str, ...] = ("127.0.0.1:*", "localhost:*", "[::1]:*")

# One DNS label in LDH form (RFC 1123), which also covers A-labels (``xn--``).
_LABEL = re.compile(r"^(?!-)[a-z0-9_-]{1,63}(?<!-)$")
_PORT = re.compile(r"^[0-9]{1,5}$")
# Characters that never belong in a Host value. ``@`` (userinfo), path,
# query and fragment delimiters, backslash and whitespace are refused before
# any matching so a pattern cannot be satisfied by a smuggled suffix.
_FORBIDDEN_HOST_CHARS = frozenset("@/\\?#%,;\"'<>{}|^` \t\r\n\x00")


class HTTPTransportSecuritySettings(TransportSecuritySettings):
    """Retain explicit Origin enforcement when Host validation is disabled."""

    explicit_origins: bool = False
    host_validator: HostValidator | None = Field(default=None, exclude=True)


def _split_host_port(value: str) -> tuple[str, str | None] | None:
    """Split ``host[:port]`` honouring bracketed IPv6; ``None`` when malformed."""
    if value.startswith("["):
        end = value.find("]")
        if end == -1:
            return None
        host, rest = value[: end + 1], value[end + 1 :]
        if not rest:
            return host, None
        if not rest.startswith(":"):
            return None
        return host, rest[1:]
    if value.count(":") > 1:
        return None
    host, sep, port = value.partition(":")
    return host, (port if sep else None)


def _strip_root_dot(hostname: str) -> str:
    """Drop one trailing dot: ``example.com.`` and ``example.com`` name one host."""
    return hostname[:-1] if hostname.endswith(".") else hostname


def _valid_labels(labels: Sequence[str]) -> bool:
    return bool(labels) and all(_LABEL.match(label) for label in labels)


def normalize_request_host(raw: str | None) -> tuple[str, str | None] | None:
    """Parse a request ``Host`` header into ``(hostname, port)``.

    Returns ``None`` for anything that is not a plain ``host[:port]`` value:
    userinfo, path or query characters, whitespace, non-ASCII bytes (raw IDN
    must arrive as punycode), empty labels, an empty or non-numeric port, or
    unbracketed IPv6. The hostname is lowercased and one trailing dot (the
    absolute FQDN form, ``example.com.``) is removed, as it is from entries.
    """
    if not raw or not raw.isascii() or any(ch in _FORBIDDEN_HOST_CHARS for ch in raw):
        return None
    parts = _split_host_port(raw.lower())
    if parts is None:
        return None
    hostname, port = parts
    if port is not None and not (_PORT.match(port) and 0 < int(port) <= 65535):
        return None
    if hostname.startswith("["):
        try:
            ipaddress.IPv6Address(hostname[1:-1])
        except ValueError:
            return None
        return hostname, port
    hostname = _strip_root_dot(hostname)
    if not _valid_labels(hostname.split(".")):
        return None
    return hostname, port


@dataclass(frozen=True)
class _HostPattern:
    hostname: str
    """Exact hostname, or the suffix (``agents.example.com``) for a wildcard."""
    wildcard: str | None
    """``None`` (exact), ``"*"`` (exactly one label) or ``"**"`` (one or more)."""
    port: str | None
    """``None`` (no port), ``"*"`` (any port present) or a literal port."""

    def matches(self, hostname: str, port: str | None) -> bool:
        if self.port is None:
            port_ok = port is None
        elif self.port == "*":
            port_ok = port is not None
        else:
            port_ok = port == self.port
        if not port_ok:
            return False
        if self.wildcard is None:
            return hostname == self.hostname
        suffix = "." + self.hostname
        if not hostname.endswith(suffix):
            return False
        prefix = hostname[: -len(suffix)]
        labels = prefix.split(".")
        if not _valid_labels(labels):
            return False
        return self.wildcard == "**" or len(labels) == 1


def _compile_host_pattern(entry: str) -> _HostPattern | None:
    """Compile one ``allowed_hosts`` entry.

    Raises ``ValueError`` for a malformed wildcard so a typo fails at startup
    instead of silently admitting nothing (or too much). Malformed entries
    without ``*`` in the host part return ``None``; they keep matching only
    their literal value, as before wildcard support.
    """
    parts = _split_host_port(entry.strip())
    if parts is None:
        if "*" in entry.rpartition(":")[0]:
            raise ValueError(f"Invalid allowed_hosts wildcard pattern: {entry!r}")
        return None
    hostname, port = parts
    if port is not None and port != "*" and not _PORT.match(port):
        if "*" in hostname:
            raise ValueError(f"Invalid port in allowed_hosts pattern: {entry!r}")
        return None
    if hostname.startswith("["):
        return _HostPattern(hostname.lower(), None, port)
    wildcard: str | None = None
    for marker in ("**.", "*."):
        if hostname.startswith(marker):
            wildcard, hostname = marker[:-1], hostname[len(marker) :]
            break
    if "*" in hostname:
        raise ValueError(
            f"Invalid allowed_hosts wildcard pattern: {entry!r}. Only a whole leftmost "
            "label is supported: '*.example.com' (exactly one label) or "
            "'**.example.com' (one or more labels)."
        )
    if not hostname.isascii():
        raise ValueError(
            f"allowed_hosts entry {entry!r} is not ASCII. Clients send internationalized "
            "names as punycode; list the A-label form (xn--...) instead."
        )
    hostname = _strip_root_dot(hostname.lower())
    if not _valid_labels(hostname.split(".")):
        if wildcard is not None:
            raise ValueError(f"Invalid allowed_hosts wildcard pattern: {entry!r}")
        return None
    if wildcard is not None and not _is_dev_hostname(hostname):
        from adcp.signing.etld import registrable_domain

        if registrable_domain(hostname) is None:
            raise ValueError(
                f"allowed_hosts wildcard {entry!r} covers a public suffix ({hostname!r}), "
                "so it would admit domains other parties register. Put the wildcard under "
                "a domain you control, such as '*.agents.example.com'."
            )
    return _HostPattern(hostname, wildcard, port)


class HostMatcher:
    """Case-insensitive Host policy: exact, ``:*`` port, wildcard and callable.

    ``*.agents.example.com`` matches exactly one additional label
    (``acme.agents.example.com``, like a TLS wildcard certificate);
    ``**.agents.example.com`` matches one or more. Neither matches the apex
    ``agents.example.com``, which must be listed on its own. A pattern without
    a port matches only a Host without a port; ``serve`` and the factories
    add a ``:*`` sibling for every port-less entry, so configured entries
    accept any port unless they name one.
    """

    def __init__(
        self, allowed_hosts: Sequence[str], validator: HostValidator | None = None
    ) -> None:
        patterns: list[_HostPattern] = []
        literals: set[str] = set()
        for entry in allowed_hosts:
            pattern = _compile_host_pattern(entry)
            if pattern is None:
                literals.add(entry.lower())
            else:
                patterns.append(pattern)
        self._patterns = tuple(patterns)
        # Entries the parser cannot structure (e.g. a raw "::1") keep their
        # pre-wildcard behaviour: an exact, now case-insensitive, match.
        self._literal = frozenset(literals)
        self._validator = validator

    def __call__(self, raw: str | None) -> bool:
        parsed = normalize_request_host(raw)
        if parsed is None:
            return raw is not None and raw.lower() in self._literal
        hostname, port = parsed
        if any(pattern.matches(hostname, port) for pattern in self._patterns):
            return True
        if self._validator is None:
            return False
        try:
            # Typed ``object``: adopters can return anything, including a coroutine.
            result: object = self._validator(hostname)
        except Exception:
            logger.exception("host_validator raised for Host %r; rejecting", hostname)
            return False
        if inspect.isawaitable(result):
            close = getattr(result, "close", None)
            if callable(close):
                close()
            logger.error("host_validator returned an awaitable; it must be synchronous. Rejecting.")
            return False
        return result is True


def _is_dev_hostname(hostname: str) -> bool:
    if hostname in {"localhost", "0.0.0.0"} or hostname.endswith(".localhost"):  # nosec B104
        return True
    if hostname.rsplit(".", 1)[-1] in {"test", "example", "invalid"}:
        return True
    try:
        address = ipaddress.ip_address(hostname.strip("[]"))
    except ValueError:
        return False
    return address.is_loopback or address.is_unspecified


def only_dev_hosts(allowed_hosts: Sequence[str]) -> bool:
    """True when every ``allowed_hosts`` entry names a loopback or dev host.

    Dev hosts are ``localhost`` and ``*.localhost``, loopback and unspecified
    IP literals, and the RFC 2606 reserved ``.test``, ``.example`` and
    ``.invalid`` names.
    """
    for entry in allowed_hosts:
        parts = _split_host_port(entry.strip().lower())
        hostname = parts[0] if parts is not None else entry.strip().lower()
        hostname = _strip_root_dot(hostname.removeprefix("**.").removeprefix("*."))
        if not _is_dev_hostname(hostname):
            return False
    return True


def _listener_may_be_public(bind_host: str | None) -> bool:
    """Whether a listener on ``bind_host`` can receive non-loopback traffic.

    ``None`` means the address is unknown (an app the adopter serves itself),
    which may be public. A non-loopback IP literal, including ``0.0.0.0`` and
    ``::``, is public. A hostname is the operator's explicit choice of
    interface, so it is not second-guessed.
    """
    if bind_host is None:
        return True
    try:
        return not ipaddress.ip_address(bind_host.strip().strip("[]")).is_loopback
    except ValueError:
        return False


def warn_if_host_policy_admits_only_dev_hosts(
    settings: TransportSecuritySettings | None, *, bind_host: str | None
) -> bool:
    """Log a WARNING when a possibly public listener will 421 every public Host.

    Fires when DNS-rebinding protection is on, no ``host_validator`` is set,
    every ``allowed_hosts`` entry is a loopback/dev host, and ``bind_host`` is
    unknown (``None``) or a non-loopback IP literal. Returns whether it warned.
    """
    if settings is None or not settings.enable_dns_rebinding_protection:
        return False
    if getattr(settings, "host_validator", None) is not None:
        return False
    if not only_dev_hosts(settings.allowed_hosts):
        return False
    if not _listener_may_be_public(bind_host):
        return False
    where = (
        f"the server listens on {bind_host}"
        if bind_host is not None
        else "this app may be served on a public interface"
    )
    logger.warning(
        "DNS-rebinding protection is on and allowed_hosts admits only loopback/dev "
        "hosts (%s), but %s. Requests addressed to any public hostname will get 421 "
        "Misdirected Request on MCP, A2A and agent-card discovery. Pass "
        "allowed_hosts=[...] (wildcards such as '*.agents.example.com' are supported) "
        "or host_validator=..., or set enable_dns_rebinding_protection=False when "
        "another layer validates Host.",
        ", ".join(settings.allowed_hosts),
        where,
    )
    return True


#: Policies already judged in this process. The first judgement wins, so
#: ``serve()`` (which knows the listener) decides before the factories it
#: calls, and one policy warns at most once.
_HOST_POLICY_DECISIONS: dict[tuple[Any, ...], bool] = {}


def check_host_policy_once(
    settings: TransportSecuritySettings | None, *, bind_host: str | None, http: bool = True
) -> bool:
    """Apply :func:`warn_if_host_policy_admits_only_dev_hosts` once per policy.

    ``http=False`` (stdio) records the policy as judged without warning.
    """
    if settings is None:
        return False
    validator = getattr(settings, "host_validator", None)
    key = (
        settings.enable_dns_rebinding_protection,
        tuple(settings.allowed_hosts),
        None if validator is None else id(validator),
    )
    if key in _HOST_POLICY_DECISIONS:
        return False
    warned = http and warn_if_host_policy_admits_only_dev_hosts(settings, bind_host=bind_host)
    _HOST_POLICY_DECISIONS[key] = warned
    return warned


def transport_security_settings(
    allowed_hosts: Sequence[str] | None = None,
    allowed_origins: Sequence[str] | None = None,
    enable_dns_rebinding_protection: bool | None = None,
    host_validator: HostValidator | None = None,
) -> HTTPTransportSecuritySettings:
    # Preserve the SDK's additive loopback defaults and bare-host expansion.
    from adcp.server.serve import _expand_allowed_hosts

    if host_validator is not None:
        if not callable(host_validator):
            raise TypeError(f"host_validator must be callable, got {type(host_validator).__name__}")
        if inspect.iscoroutinefunction(host_validator) or inspect.iscoroutinefunction(
            getattr(host_validator, "__call__", None)
        ):
            raise TypeError(
                "host_validator must be a synchronous callable returning bool; it runs on "
                "every request before routing. Look tenants up from an in-memory cache."
            )
    hosts = [*LOOPBACK_ALLOWED_HOSTS, *_expand_allowed_hosts(allowed_hosts or ())]
    # Compile now so a malformed wildcard fails at configuration time.
    HostMatcher(hosts)
    return HTTPTransportSecuritySettings(
        enable_dns_rebinding_protection=(
            True if enable_dns_rebinding_protection is None else enable_dns_rebinding_protection
        ),
        allowed_hosts=hosts,
        allowed_origins=[
            "http://127.0.0.1:*",
            "http://localhost:*",
            "http://[::1]:*",
            *(allowed_origins or ()),
        ],
        explicit_origins=allowed_origins is not None,
        host_validator=host_validator,
    )


class HostOriginMiddleware:
    """Validate HTTP Host and supplied Origin before routing/auth.

    Missing Origin is valid for native clients, including AgentCard discovery.
    Public discovery GET/HEAD requests bypass Origin checks; Host checks still
    apply. Protocol requests and operational endpoints retain Origin checks.
    Host matching is case-insensitive and follows :class:`HostMatcher`: exact
    values, trailing ``:*`` port patterns, leftmost-label wildcards
    (``*.example.com`` / ``**.example.com``) and an optional
    ``host_validator`` callable. A bare configured Host also accepts any port.
    Origins keep MCP's exact-value and ``:*`` port semantics.
    Inner instances skip a policy already checked by the assembled outer app.
    MCP's own Host/Origin check is disabled, retaining its content-type check.
    """

    def __init__(self, app: ASGIApp, *, settings: TransportSecuritySettings | None) -> None:
        self.app = app
        self.settings = settings or TransportSecuritySettings(enable_dns_rebinding_protection=False)
        self.validator = TransportSecurityMiddleware(self.settings)
        self.host_validator: HostValidator | None = getattr(self.settings, "host_validator", None)
        self.host_matcher = HostMatcher(self.settings.allowed_hosts, self.host_validator)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        check_host = self.settings.enable_dns_rebinding_protection
        check_origin = check_host or getattr(
            self.settings, "explicit_origins", bool(self.settings.allowed_origins)
        )
        if scope.get("method") in {"GET", "HEAD"} and scope.get("path") in _PUBLIC_DISCOVERY_PATHS:
            check_origin = False
        policy: tuple[Any, ...] = (
            check_host,
            check_origin,
            tuple(self.settings.allowed_hosts),
            tuple(self.settings.allowed_origins),
            self.host_validator,
        )
        if scope.get("adcp.http_policy") != policy:
            request = Request(scope)
            # Reject repeated headers rather than allowing intermediaries and
            # protocol handlers to choose different effective values.
            hosts = request.headers.getlist("host")
            origins = request.headers.getlist("origin")
            if check_host and (len(hosts) != 1 or not self.host_matcher(hosts[0])):
                logger.warning("Rejected Host header %r with 421", hosts[:2])
                await Response("Invalid Host header", status_code=421)(scope, receive, send)
                return
            if check_origin and (
                len(origins) > 1
                or not self.validator._validate_origin(origins[0] if origins else None)
            ):
                await Response("Invalid Origin header", status_code=403)(scope, receive, send)
                return
            scope = dict(scope)
            scope["adcp.http_policy"] = policy
        await self.app(scope, receive, send)
