"""Wildcard and callable Host policy, plus the loopback-only startup warning (#2010)."""

from __future__ import annotations

import importlib
import logging
from typing import Any
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from adcp.server import ADCPHandler, ServeConfig, create_a2a_server, create_mcp_server, http_policy
from adcp.server.http_policy import (
    HostMatcher,
    check_host_policy_once,
    normalize_request_host,
    only_dev_hosts,
    transport_security_settings,
    warn_if_host_policy_admits_only_dev_hosts,
)
from adcp.server.serve import _build_a2a_app, _build_mcp_and_a2a_app

_serve_mod = importlib.import_module("adcp.server.serve")
POLICY_LOGGER = "adcp.server.http_policy"


def matcher(*hosts: str, validator: Any = None) -> HostMatcher:
    """Build the matcher exactly as the transports do (loopback + bare-host expansion)."""
    settings = transport_security_settings(list(hosts), host_validator=validator)
    return HostMatcher(settings.allowed_hosts, settings.host_validator)


# ---------------------------------------------------------------------------
# Wildcard matching
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "host,allowed",
    [
        ("acme.agents.example.com", True),
        ("acme.agents.example.com:8443", True),
        ("ACME.Agents.Example.COM", True),
        ("Acme.AGENTS.example.com:443", True),
        ("xn--bcher-kva.agents.example.com", True),  # punycode label
        ("t-1.agents.example.com", True),
        # The apex is never implied by the wildcard.
        ("agents.example.com", False),
        ("agents.example.com:8443", False),
        # '*' covers exactly one label.
        ("a.b.agents.example.com", False),
        # Suffix confusion.
        ("evilagents.example.com", False),
        ("acme.agents.example.com.evil.com", False),
        ("acme.agents.example.co", False),
        ("agents.example.com.acme", False),
        # One trailing dot (the absolute FQDN form) names the same host.
        ("acme.agents.example.com.", True),
        ("acme.agents.example.com.:8443", True),
        ("acme.agents.example.com..", False),
        ("agents.example.com.", False),
        # Empty and malformed labels.
        (".agents.example.com", False),
        ("..agents.example.com", False),
        ("-acme.agents.example.com", False),
        ("acme-.agents.example.com", False),
        ("a" * 64 + ".agents.example.com", False),
        # Userinfo, paths and other smuggling.
        ("user@acme.agents.example.com", False),
        ("acme.agents.example.com@evil.com", False),
        ("evil.com@acme.agents.example.com", False),
        ("acme.agents.example.com/evil", False),
        ("evil.com/.agents.example.com", False),
        ("evil.com?.agents.example.com", False),
        ("evil.com#.agents.example.com", False),
        ("evil.com\\.agents.example.com", False),
        ("acme.agents.example.com evil", False),
        ("acme.agents.example.com%2f", False),
        ("*.agents.example.com", False),
        # Raw (non-punycode) IDN never reaches the pattern.
        ("bücher.agents.example.com", False),
        # Ports must be a valid decimal port.
        ("acme.agents.example.com:", False),
        ("acme.agents.example.com:abc", False),
        ("acme.agents.example.com:0", False),
        ("acme.agents.example.com:65536", False),
        ("acme.agents.example.com:80:80", False),
        ("", False),
    ],
)
def test_single_label_wildcard(host: str, allowed: bool) -> None:
    assert matcher("*.agents.example.com")(host) is allowed


def test_apex_matches_only_when_listed() -> None:
    m = matcher("*.agents.example.com", "agents.example.com")
    assert m("agents.example.com")
    assert m("agents.example.com:443")
    assert m("acme.agents.example.com")


@pytest.mark.parametrize(
    "host,allowed",
    [
        ("acme.agents.example.com", True),
        ("a.b.agents.example.com", True),
        ("A.B.C.agents.example.com:8443", True),
        ("agents.example.com", False),
        ("a..b.agents.example.com", False),
        ("a.b.agents.example.com.", True),
        ("a.b.agents.example.com..", False),
        ("x.evilagents.example.com", False),
    ],
)
def test_multi_label_wildcard(host: str, allowed: bool) -> None:
    assert matcher("**.agents.example.com")(host) is allowed


@pytest.mark.parametrize(
    "pattern,host,allowed",
    [
        ("*.agents.example.com:8443", "acme.agents.example.com:8443", True),
        ("*.agents.example.com:8443", "acme.agents.example.com:9443", False),
        ("*.agents.example.com:8443", "acme.agents.example.com", False),
        ("*.agents.example.com:*", "acme.agents.example.com:1", True),
        # ':*' requires a port; the bare form is only added for bare entries.
        ("*.agents.example.com:*", "acme.agents.example.com", False),
    ],
)
def test_wildcard_ports(pattern: str, host: str, allowed: bool) -> None:
    assert matcher(pattern)(host) is allowed


def test_punycode_pattern_matches_and_unicode_entries_are_refused() -> None:
    m = matcher("*.xn--bcher-kva.example")
    assert m("shop.xn--bcher-kva.example")
    assert not m("shop.bücher.example")
    # IDNA 2003 would map "faß" to "fass", a different domain: refuse instead.
    for entry in ("*.bücher.example", "faß.example.de", "*.faß.example.de"):
        with pytest.raises(ValueError, match="punycode"):
            transport_security_settings([entry])


@pytest.mark.parametrize("pattern", ["*.com", "**.com", "*.co.uk", "**.github.io", "*.fly.dev"])
def test_wildcards_over_a_public_suffix_are_refused(pattern: str) -> None:
    with pytest.raises(ValueError, match="public suffix"):
        transport_security_settings([pattern])


@pytest.mark.parametrize(
    "pattern,host",
    [
        ("*.localhost", "acme.localhost:3000"),
        ("*.test", "acme.test"),
        ("*.example", "acme.example"),
        ("*.example.co.uk", "acme.example.co.uk"),
        ("*.acme.github.io", "eu.acme.github.io"),
    ],
)
def test_wildcards_under_a_registrable_or_dev_domain_compile(pattern: str, host: str) -> None:
    assert matcher(pattern)(host)


def test_exact_hosts_are_case_insensitive_and_strict() -> None:
    m = matcher("Seller.Example")
    assert m("seller.example")
    assert m("SELLER.EXAMPLE:443")
    assert m("seller.example.")
    assert m("seller.example.:8443")
    assert not m("seller.example..")
    assert not m("www.seller.example")
    assert not m("seller.example:443@evil.example")


@pytest.mark.parametrize("entry", ["example.com.", "example.com"])
@pytest.mark.parametrize(
    "host", ["example.com", "example.com.", "example.com:8080", "example.com.:8080"]
)
def test_trailing_dot_is_stripped_from_entries_and_hosts(entry: str, host: str) -> None:
    # MCP's literal matcher accepted "example.com.:8080" for an "example.com." entry.
    assert matcher(entry)(host)


def test_trailing_dot_wildcard_entry() -> None:
    m = matcher("*.agents.example.com.")
    assert m("acme.agents.example.com")
    assert m("acme.agents.example.com.:443")
    assert not m("agents.example.com.")


def test_loopback_defaults_remain() -> None:
    m = matcher()
    for host in ("localhost:3001", "127.0.0.1:8000", "[::1]:8000", "LOCALHOST:1"):
        assert m(host), host
    # Unchanged from MCP's defaults: the loopback entries are ':*' patterns.
    assert not m("localhost")
    assert not m("evil.example")
    assert not m("localhost.evil.example")
    assert not m("[::2]:8000")


@pytest.mark.parametrize(
    "pattern",
    [
        "*",
        "**",
        "*.",
        "*:*",
        "foo*.example.com",
        "*foo.example.com",
        "a.*.example.com",
        "*.*.example.com",
        "***.example.com",
        "*.example.com:abc",
        "*.-bad.example.com",
        "*.example..com",
    ],
)
def test_malformed_wildcards_fail_at_configuration(pattern: str) -> None:
    with pytest.raises(ValueError):
        transport_security_settings([pattern])
    with pytest.raises(ValueError):
        create_mcp_server(Seller(), allowed_hosts=[pattern])


def test_normalize_request_host() -> None:
    assert normalize_request_host("Acme.Example:8443") == ("acme.example", "8443")
    assert normalize_request_host("[::1]:80") == ("[::1]", "80")
    assert normalize_request_host("[::1]") == ("[::1]", None)
    assert normalize_request_host("[not-ipv6]:80") is None
    assert normalize_request_host("::1") is None
    assert normalize_request_host(None) is None


# ---------------------------------------------------------------------------
# host_validator callable
# ---------------------------------------------------------------------------


def test_validator_receives_normalized_hostname_and_is_fallback_only() -> None:
    seen: list[str] = []

    def validator(host: str) -> bool:
        seen.append(host)
        return host.endswith(".tenants.example.net")

    m = matcher("seller.example", validator=validator)
    assert m("seller.example")  # list match, validator not consulted
    assert seen == []
    assert m("Acme.Tenants.Example.NET:8443")
    assert seen == ["acme.tenants.example.net"]
    assert not m("acme.other.example")
    # Malformed values never reach the callable.
    seen.clear()
    for bad in ("u@acme.tenants.example.net", "acme.tenants.example.net..", "a/b", ""):
        assert not m(bad)
    assert seen == []
    assert m("acme.tenants.example.net.")
    assert seen == ["acme.tenants.example.net"]


def test_validator_exception_rejects(caplog: pytest.LogCaptureFixture) -> None:
    def validator(host: str) -> bool:
        raise RuntimeError("tenant lookup down")

    with caplog.at_level(logging.ERROR, logger=POLICY_LOGGER):
        assert not matcher(validator=validator)("acme.example")
    assert "host_validator raised" in caplog.text


def test_validator_must_be_callable() -> None:
    with pytest.raises(TypeError):
        transport_security_settings(host_validator="acme.example")  # type: ignore[arg-type]


def test_async_validators_are_refused_at_configuration() -> None:
    async def lookup(host: str) -> bool:
        return True

    class AsyncLookup:
        async def __call__(self, host: str) -> bool:
            return True

    for validator in (lookup, AsyncLookup()):
        with pytest.raises(TypeError, match="synchronous"):
            transport_security_settings(host_validator=validator)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="synchronous"):
            create_mcp_server(Seller(), host_validator=validator)  # type: ignore[arg-type]


@pytest.mark.parametrize("result", ["yes", 1, ["acme"], object(), None, False])
def test_only_true_admits(result: Any) -> None:
    assert not matcher(validator=lambda host: result)("acme.example")


def test_awaitable_result_is_rejected_and_closed(caplog: pytest.LogCaptureFixture) -> None:
    async def lookup() -> bool:
        return True

    created: list[Any] = []

    def sneaky(host: str) -> Any:
        coro = lookup()
        created.append(coro)
        return coro

    with caplog.at_level(logging.ERROR, logger=POLICY_LOGGER):
        assert not matcher(validator=sneaky)("acme.example")
    assert "must be synchronous" in caplog.text
    assert created[0].cr_frame is None  # closed, so no "never awaited" warning


# ---------------------------------------------------------------------------
# End-to-end through every transport
# ---------------------------------------------------------------------------


class Seller(ADCPHandler):
    advertised_tools = {"get_products"}

    async def get_products(self, params, context=None):
        return {"products": []}


HEADERS = {"accept": "application/json, text/event-stream"}
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "policy-test", "version": "1"},
    },
}


def build(transport: str, **policy: Any) -> Any:
    seller = Seller()
    if transport == "mcp":
        return create_mcp_server(seller, validation=None, **policy).streamable_http_app()
    if transport == "direct-a2a":
        return create_a2a_server(seller, validation=None, **policy)
    if transport == "a2a":
        return _build_a2a_app(
            seller, name="test", port=3001, test_controller=None, validation=None, **policy
        )
    return _build_mcp_and_a2a_app(
        seller,
        name="test",
        port=3001,
        host="127.0.0.1",
        instructions=None,
        test_controller=None,
        validation=None,
        **policy,
    )


def probe(client: TestClient, transport: str, host: str) -> int:
    if transport == "mcp":
        return client.post("/mcp", json=INIT, headers={**HEADERS, "host": host}).status_code
    return client.get("/.well-known/agent-card.json", headers={"host": host}).status_code


@pytest.mark.parametrize("transport", ["mcp", "a2a", "both", "direct-a2a"])
def test_wildcard_and_validator_through_transports(transport: str) -> None:
    app = build(
        transport,
        allowed_hosts=["*.agents.example.com"],
        host_validator=lambda host: host == "partner.example.net",
    )
    with TestClient(app, base_url="http://localhost:3001") as client:
        assert probe(client, transport, "acme.agents.example.com") == 200
        assert probe(client, transport, "ACME.agents.example.com:8443") == 200
        assert probe(client, transport, "partner.example.net") == 200
        assert probe(client, transport, "agents.example.com") == 421
        assert probe(client, transport, "a.b.agents.example.com") == 421
        assert probe(client, transport, "acme.agents.example.com.") == 200
        assert probe(client, transport, "acme.agents.example.com..") == 421
        assert probe(client, transport, "evil.example") == 421


def test_validator_is_inert_when_protection_disabled() -> None:
    calls: list[str] = []
    app = build(
        "both",
        enable_dns_rebinding_protection=False,
        host_validator=lambda host: calls.append(host) or False,
    )
    with TestClient(app, base_url="http://localhost:3001") as client:
        assert probe(client, "both", "anything.example") == 200
    assert calls == []


def test_serve_config_carries_host_validator() -> None:
    def validator(host: str) -> bool:
        return True

    cfg = ServeConfig(transport="streamable-http", host_validator=validator)
    with patch.object(_serve_mod, "_serve_mcp") as mock_mcp:
        _serve_mod.serve(Seller(), config=cfg)
    assert mock_mcp.call_args.kwargs["host_validator"] is validator


# ---------------------------------------------------------------------------
# Startup warning
# ---------------------------------------------------------------------------

WARNING_TEXT = "admits only loopback/dev hosts"


@pytest.fixture(autouse=True)
def _fresh_policy_decisions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(http_policy, "_HOST_POLICY_DECISIONS", {})
    monkeypatch.delenv("ADCP_HOST", raising=False)


@pytest.mark.parametrize(
    "hosts,expected",
    [
        ([], True),
        (["127.0.0.1:*", "localhost:*", "[::1]:*"], True),
        (["acme.localhost", "*.localhost", "0.0.0.0", "127.0.0.2:8000", "x.localhost."], True),
        (["seller.test", "seller.example", "x.invalid"], True),
        (["seller.example.com"], False),
        (["*.agents.example.com"], False),
        (["localhost", "seller.example.com"], False),
    ],
)
def test_only_dev_hosts(hosts: list[str], expected: bool) -> None:
    assert only_dev_hosts(hosts) is expected


@pytest.mark.parametrize(
    "kwargs,bind,warns",
    [
        ({}, "0.0.0.0", True),
        ({}, "::", True),
        ({}, "[::]", True),
        ({}, "10.0.0.5", True),
        ({}, None, True),  # unknown listener: an app the adopter serves itself
        ({"allowed_hosts": ["acme.localhost"]}, "0.0.0.0", True),
        ({}, "127.0.0.1", False),
        ({}, "::1", False),
        # A hostname is the operator's explicit interface choice.
        ({}, "localhost", False),
        ({}, "my-laptop", False),
        ({}, "seller.internal", False),
        ({"allowed_hosts": ["seller.example.com"]}, "0.0.0.0", False),
        ({"allowed_hosts": ["*.agents.example.com"]}, None, False),
        ({"host_validator": lambda host: True}, "0.0.0.0", False),
        ({"enable_dns_rebinding_protection": False}, "0.0.0.0", False),
    ],
)
def test_loopback_only_warning(
    kwargs: dict[str, Any], bind: str | None, warns: bool, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        result = warn_if_host_policy_admits_only_dev_hosts(
            transport_security_settings(**kwargs), bind_host=bind
        )
    assert result is warns
    assert ("421 Misdirected Request" in caplog.text) is warns


def test_warning_fires_once_per_policy(caplog: pytest.LogCaptureFixture) -> None:
    settings = transport_security_settings()
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        assert check_host_policy_once(settings, bind_host="0.0.0.0")
        assert not check_host_policy_once(settings, bind_host="0.0.0.0")
        assert not check_host_policy_once(transport_security_settings(), bind_host=None)
    assert caplog.text.count(WARNING_TEXT) == 1


def _warned(caplog: pytest.LogCaptureFixture) -> bool:
    return WARNING_TEXT in caplog.text


def test_create_mcp_server_warns_for_a_public_bind(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        create_mcp_server(Seller(), validation=None)
    assert _warned(caplog)
    assert "listens on 0.0.0.0" in caplog.text


def test_create_mcp_server_quiet_for_loopback_or_hostname_bind(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        create_mcp_server(Seller(), validation=None, host="127.0.0.1")
        create_mcp_server(Seller(), validation=None, host="my-laptop", allowed_hosts=["x.test"])
        create_mcp_server(Seller(), validation=None, allowed_hosts=["seller.example.com"])
    assert not _warned(caplog)


def test_create_a2a_server_warns(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        create_a2a_server(Seller(), validation=None)
    assert _warned(caplog)
    assert "may be served on a public interface" in caplog.text


@pytest.mark.parametrize("transport", ["mcp", "a2a", "both"])
def test_build_asgi_app_warns(transport: str, caplog: pytest.LogCaptureFixture) -> None:
    from adcp.testing import build_asgi_app
    from tests.test_testing_decisioning import _SalesPlatformWithMethods

    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        build_asgi_app(_SalesPlatformWithMethods(), transport=transport)  # type: ignore[arg-type]
    assert _warned(caplog)


@pytest.mark.parametrize(
    "transport,target",
    [
        ("streamable-http", "_serve_mcp"),
        ("sse", "_serve_mcp"),
        ("a2a", "_serve_a2a"),
        ("both", "_serve_mcp_and_a2a"),
    ],
)
def test_serve_logs_startup_warning(
    transport: str, target: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        with patch.object(_serve_mod, target):
            _serve_mod.serve(Seller(), transport=transport)
    assert "listens on 0.0.0.0" in caplog.text


def test_serve_decides_before_its_factories(caplog: pytest.LogCaptureFixture) -> None:
    """A loopback serve() is not contradicted by the A2A factory's unknown listener."""
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        with patch.object(_serve_mod, "_serve_mcp_and_a2a"):
            _serve_mod.serve(Seller(), transport="both", host="127.0.0.1")
        build("both")
    assert not _warned(caplog)


def test_serve_skips_warning_for_loopback_bind_and_stdio(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        with patch.object(_serve_mod, "_serve_mcp"):
            _serve_mod.serve(Seller(), transport="stdio")
        # stdio judged the policy: its own MCP factory stays quiet.
        create_mcp_server(Seller(), validation=None)
    assert not _warned(caplog)
    http_policy._HOST_POLICY_DECISIONS.clear()
    with caplog.at_level(logging.WARNING, logger=POLICY_LOGGER):
        with patch.object(_serve_mod, "_serve_mcp"):
            _serve_mod.serve(Seller(), transport="streamable-http", host="127.0.0.1")
    assert not _warned(caplog)


def test_serve_warns_validator_ignored_without_protection(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="adcp.server"):
        with patch.object(_serve_mod, "_serve_mcp"):
            _serve_mod.serve(
                Seller(),
                transport="streamable-http",
                enable_dns_rebinding_protection=False,
                host_validator=lambda host: True,
            )
    assert "host_validator is ignored" in caplog.text
