"""AdCP 3.3 Agent URL matching for ``authorized_agents[].url`` (issue #1908).

The rule is the adagents.json "Agent URL matching" section (DR-0023,
adcontextprotocol/adcp#8862) as the AdCP server (adcontextprotocol/adcp#9011)
and the TypeScript SDK (adcontextprotocol/adcp-client#3710) implement it:

- An origin-only entry (root path, no query) authorizes every agent at its
  canonical origin, whatever the agent's path.
- Any other entry authorizes its canonical URL only.
- Both sides use the AdCP URL canonicalization rules; userinfo, a host ending
  in two or more dots and an unparseable URL match nothing.
- Several matching entries each authorize the agent: its scope is the union.
- The rule applies at AdCP 3.3 or later. 3.2 and earlier keep exact matching.
"""

from __future__ import annotations

from typing import Any

import pytest

from adcp.adagents import (
    agent_url_matches_authorized_entry,
    fetch_agent_authorizations,
    find_authorized_agent_entries,
    get_properties_by_agent,
    resolve_properties_for_agent,
    uses_origin_only_agent_matching,
    verify_agent_authorization,
)

AUTHORIZED: list[tuple[str, str]] = [
    # Origin-only entries match any path at the same canonical origin.
    ("https://agent.example.com", "https://agent.example.com/mcp"),
    ("https://agent.example.com/", "https://agent.example.com/a2a"),
    ("https://agent.example.com", "https://agent.example.com"),
    ("https://agent.example.com/", "https://agent.example.com/"),
    ("https://agent.example.com", "https://agent.example.com/tenants/acme/mcp?x=1"),
    # Scheme and host case, default ports and fragments never matter.
    ("HTTPS://AGENT.Example.COM", "https://agent.example.com/mcp"),
    ("https://agent.example.com:443", "https://agent.example.com/mcp"),
    ("https://agent.example.com", "https://agent.example.com:443/mcp"),
    ("http://agent.example.com:80", "http://agent.example.com/mcp"),
    ("https://agent.example.com#section", "https://agent.example.com/mcp"),
    # One trailing root dot on a DNS host is removed on both sides.
    ("https://agent.example.com.", "https://agent.example.com/mcp"),
    ("https://agent.example.com", "https://agent.example.com./mcp"),
    # A non-default port is part of the origin and must match.
    ("https://agent.example.com:8443", "https://agent.example.com:8443/mcp"),
    ("https://[2001:db8::1]", "https://[2001:db8::1]/mcp"),
    # Entries with a path match their canonical URL.
    ("https://agent.example.com/mcp", "https://agent.example.com/mcp"),
    ("https://agent.example.com/a/../mcp", "https://agent.example.com/mcp"),
    ("https://agent.example.com/%6Dcp", "https://agent.example.com/mcp"),
    ("https://agent.example.com/mcp#frag", "https://agent.example.com/mcp"),
    ("https://agent.example.com/mcp?tenant=acme", "https://agent.example.com/mcp?tenant=acme"),
    # Surrounding whitespace on a listed URL does not hide the agent (#1624).
    (" https://agent.example.com/mcp\n", "https://agent.example.com/mcp"),
]

REFUSED: list[tuple[str, str]] = [
    # A different host, subdomain, scheme or port never matches.
    ("https://agent.example.com", "https://other.example.com/mcp"),
    ("https://example.com", "https://agent.example.com/mcp"),
    ("https://agent.example.com", "https://agent.example.com.evil.test/mcp"),
    ("http://agent.example.com", "https://agent.example.com/mcp"),
    ("https://agent.example.com", "http://agent.example.com/mcp"),
    ("https://agent.example.com:8443", "https://agent.example.com/mcp"),
    ("https://agent.example.com", "https://agent.example.com:8443/mcp"),
    # An entry with a path matches that canonical URL only.
    ("https://agent.example.com/mcp", "https://agent.example.com/a2a"),
    ("https://agent.example.com/mcp", "https://agent.example.com"),
    ("https://agent.example.com/mcp", "https://agent.example.com/MCP"),
    ("https://agent.example.com/mcp/", "https://agent.example.com/mcp"),
    ("https://agent.example.com/mcp", "https://agent.example.com/mcp/"),
    ("https://agent.example.com/mcp?tenant=acme", "https://agent.example.com/mcp"),
    ("https://platform.example/tenants/acme/mcp", "https://platform.example/tenants/beta/mcp"),
    # An entry with a query, even an empty one, is not origin-only.
    ("https://agent.example.com/?tenant=acme", "https://agent.example.com/mcp"),
    ("https://agent.example.com/?", "https://agent.example.com/mcp"),
    ("https://agent.example.com?", "https://agent.example.com/mcp"),
    # Userinfo on either side matches nothing.
    ("https://user:pass@agent.example.com", "https://agent.example.com/mcp"),
    ("https://agent.example.com", "https://user:pass@agent.example.com/mcp"),
    ("https://user@agent.example.com/mcp", "https://user@agent.example.com/mcp"),
    # A host with two or more trailing dots matches nothing.
    ("https://agent.example.com..", "https://agent.example.com/mcp"),
    ("https://agent.example.com", "https://agent.example.com../mcp"),
    # Non-HTTP(S) and unparseable URLs match nothing.
    ("ftp://agent.example.com", "ftp://agent.example.com/mcp"),
    ("agent.example.com", "https://agent.example.com/mcp"),
    ("https://agent.example.com:bad", "https://agent.example.com/mcp"),
    ("https://[bad", "https://agent.example.com/mcp"),
    ("", "https://agent.example.com/mcp"),
]


def _document(*urls: str) -> dict[str, Any]:
    return {
        "authorized_agents": [
            {"url": url, "authorized_for": "Display", "authorization_type": "property_tags"}
            for url in urls
        ]
    }


@pytest.mark.parametrize(("entry", "agent"), AUTHORIZED)
def test_authorized_at_33(entry: str, agent: str) -> None:
    assert agent_url_matches_authorized_entry(entry, agent, adcp_version="3.3")
    doc = _document(entry)
    assert find_authorized_agent_entries(doc, agent, adcp_version="3.3") == doc["authorized_agents"]
    assert verify_agent_authorization(doc, agent, adcp_version="3.3")


@pytest.mark.parametrize(("entry", "agent"), REFUSED)
def test_refused_at_33(entry: str, agent: str) -> None:
    assert not agent_url_matches_authorized_entry(entry, agent, adcp_version="3.3")
    doc = _document(entry)
    assert find_authorized_agent_entries(doc, agent, adcp_version="3.3") == []
    assert not verify_agent_authorization(doc, agent, adcp_version="3.3")


@pytest.mark.parametrize(("entry", "agent"), AUTHORIZED[:4])
def test_the_sdk_pin_applies_the_33_rule_by_default(entry: str, agent: str) -> None:
    assert uses_origin_only_agent_matching()
    assert verify_agent_authorization(_document(entry), agent)


@pytest.mark.parametrize("version", ["3.2", "3.1", "3.0", "3.2-rc.7", "3.2.0", " 3.2 "])
def test_origin_only_entries_stay_exact_below_33(version: str) -> None:
    assert not uses_origin_only_agent_matching(version)
    doc = _document("https://agent.example.com")
    assert (
        find_authorized_agent_entries(doc, "https://agent.example.com/mcp", adcp_version=version)
        == []
    )
    assert not verify_agent_authorization(
        doc, "https://agent.example.com/mcp", adcp_version=version
    )
    # The origin still matches an agent served at its root, as before 3.3.
    assert verify_agent_authorization(doc, "https://agent.example.com/", adcp_version=version)


@pytest.mark.parametrize(
    "version", ["3.3", "3.3.0", "3.3-beta.6", "3.3.0-beta.0", "3.3-rc.3", "4.0"]
)
def test_origin_only_matching_applies_from_33(version: str) -> None:
    assert uses_origin_only_agent_matching(version)
    doc = _document("https://agent.example.com")
    assert verify_agent_authorization(doc, "https://agent.example.com/mcp", adcp_version=version)


def test_below_33_keeps_the_legacy_exact_key() -> None:
    """3.2 keeps normalize_url equality: protocol, trailing slash and query are ignored."""
    for entry in (
        "http://agent.example.com/mcp/",
        "https://AGENT.example.com:443/mcp?x=1",
        "https://agent.example.com/mcp",
    ):
        assert agent_url_matches_authorized_entry(
            entry, "https://agent.example.com/mcp", adcp_version="3.2"
        )
    assert not agent_url_matches_authorized_entry(
        "https://agent.example.com/MCP", "https://agent.example.com/mcp", adcp_version="3.2"
    )


@pytest.mark.parametrize(
    ("entry", "agent"),
    [
        ("https://user:pass@agent.example.com/mcp", "https://user:pass@agent.example.com/mcp"),
        ("https://user:pass@agent.example.com/mcp", "https://agent.example.com/mcp"),
        ("https://agent.example.com/mcp", "https://user@agent.example.com/mcp"),
    ],
)
def test_userinfo_matches_nothing_below_33(entry: str, agent: str) -> None:
    assert not agent_url_matches_authorized_entry(entry, agent, adcp_version="3.2")


AGENT = "https://sales.example.com/mcp"


def _scoped_document() -> dict[str, Any]:
    return {
        "authorized_agents": [
            {
                "url": "https://sales.example.com",
                "authorized_for": "Everything on the origin",
                "authorization_type": "property_ids",
                "property_ids": ["news"],
            },
            {
                "url": AGENT,
                "authorized_for": "The MCP endpoint",
                "authorization_type": "property_ids",
                "property_ids": ["sports"],
            },
        ],
        "properties": [
            {
                "property_id": property_id,
                "property_type": "website",
                "name": property_id,
                "identifiers": [{"type": "domain", "value": f"{property_id}.example.com"}],
            }
            for property_id in ("news", "sports", "weather")
        ],
    }


def test_matching_entries_union_their_scope_at_33() -> None:
    """adcontextprotocol/adcp#9011: a narrower entry never removes scope."""
    doc = _scoped_document()
    assert find_authorized_agent_entries(doc, AGENT) == doc["authorized_agents"]
    resolved = [p["property_id"] for p in get_properties_by_agent(doc, AGENT)]
    assert resolved == ["news", "sports"]
    assert [
        p["property_id"]
        for p in resolve_properties_for_agent(doc, AGENT, mode="strict", adcp_version="3.3")
    ] == ["news", "sports"]


def test_only_the_exact_entry_counts_below_33() -> None:
    doc = _scoped_document()
    assert find_authorized_agent_entries(doc, AGENT, adcp_version="3.2") == [
        doc["authorized_agents"][1]
    ]
    assert [p["property_id"] for p in get_properties_by_agent(doc, AGENT, adcp_version="3.2")] == [
        "sports"
    ]


def _inline(url: str, domain: str) -> dict[str, Any]:
    return {
        "url": url,
        "authorized_for": domain,
        "properties": [
            {
                "property_type": "website",
                "name": domain,
                "identifiers": [{"type": "domain", "value": domain}],
            }
        ],
    }


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_verify_agent_authorization_takes_the_union(order: tuple[int, int]) -> None:
    entries = [
        _inline("https://sales.example.com", "news.example.com"),
        _inline(AGENT, "sports.example.com"),
    ]
    doc = {"authorized_agents": [entries[i] for i in order]}
    for domain in ("news.example.com", "sports.example.com"):
        assert verify_agent_authorization(
            doc, AGENT, "website", [{"type": "domain", "value": domain}]
        )
    assert not verify_agent_authorization(
        doc, AGENT, "website", [{"type": "domain", "value": "weather.example.com"}]
    )
    # Below 3.3 only the exact entry authorizes the agent.
    assert not verify_agent_authorization(
        doc,
        AGENT,
        "website",
        [{"type": "domain", "value": "news.example.com"}],
        adcp_version="3.2",
    )
    assert verify_agent_authorization(
        doc,
        AGENT,
        "website",
        [{"type": "domain", "value": "sports.example.com"}],
        adcp_version="3.2",
    )


@pytest.mark.asyncio
async def test_fetch_agent_authorizations_follows_the_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp import adagents

    doc = _scoped_document()

    async def fetch(domain: str, **_: Any) -> dict[str, Any]:
        return doc

    monkeypatch.setattr(adagents, "fetch_adagents", fetch)
    at_33 = await fetch_agent_authorizations(AGENT, ["publisher.example"])
    assert at_33["publisher.example"].property_ids == ["news", "sports"]
    at_32 = await fetch_agent_authorizations(AGENT, ["publisher.example"], adcp_version="3.2")
    assert at_32["publisher.example"].property_ids == ["sports"]
    other = await fetch_agent_authorizations(
        "https://sales.example.com:8443/mcp", ["publisher.example"]
    )
    assert other == {}


# --- Server fixture parity ---------------------------------------------------
# Verbatim from adcontextprotocol/adcp server/tests/fixtures/
# authorized-agent-url-matching.ts (adcontextprotocol/adcp#9011), the table the
# server's validator and registry are both checked against.

SERVER_AUTHORIZED: list[tuple[str, str, str]] = [
    # Origin-only entry, agent at a deeper path.
    (
        "https://agent.example.com",
        "https://agent.example.com/mcp",
        "origin-only entry, agent at a path",
    ),  # noqa: E501
    (
        "https://agent.example.com/",
        "https://agent.example.com/mcp",
        "origin-only entry with root slash, agent at a path",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://agent.example.com/a2a/v1",
        "origin-only entry, agent at a nested path",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://agent.example.com/mcp/",
        "origin-only entry, agent path with trailing slash",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://agent.example.com/mcp?tenant=acme",
        "origin-only entry, agent URL with a query",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://agent.example.com",
        "origin-only entry, agent at the origin",
    ),  # noqa: E501
    # Trailing-slash normalization of the root path.
    (
        "https://agent.example.com",
        "https://agent.example.com/",
        "root trailing slash does not matter",
    ),  # noqa: E501
    (
        "https://agent.example.com/",
        "https://agent.example.com",
        "root trailing slash does not matter (reverse)",
    ),  # noqa: E501
    # Default-port and case normalization of the origin.
    (
        "https://agent.example.com:443",
        "https://agent.example.com/mcp",
        "default https port on the entry is dropped",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://agent.example.com:443/mcp",
        "default https port on the agent is dropped",
    ),  # noqa: E501
    (
        "http://agent.example.com:80/",
        "http://agent.example.com/mcp",
        "default http port is dropped",
    ),  # noqa: E501
    (
        "https://agent.example.com:8443",
        "https://agent.example.com:8443/mcp",
        "same non-default port",
    ),  # noqa: E501
    (
        "HTTPS://Agent.Example.COM",
        "https://agent.example.com/mcp",
        "scheme and host case do not matter",
    ),  # noqa: E501
    (
        "https://agent.example.com/x/..",
        "https://agent.example.com/mcp",
        "dot segments resolving to the root are origin-only",
    ),  # noqa: E501
    (
        "https://agent.example.com#frag",
        "https://agent.example.com/mcp",
        "fragment is ignored",
    ),  # noqa: E501
    # A single trailing root-label dot on the host is removed (spec step 2).
    (
        "https://agent.example.com.",
        "https://agent.example.com/mcp",
        "trailing root dot on an origin-only entry",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://agent.example.com./mcp",
        "trailing root dot on the agent host",
    ),  # noqa: E501
    (
        "https://agent.example.com.:8443/mcp",
        "https://agent.example.com:8443/mcp",
        "trailing root dot before a port",
    ),  # noqa: E501
    # An agent URL the registry cannot key raw, but the canonicalizer accepts.
    (
        "https://agent.example.com/mcp",
        "https:agent.example.com/mcp",
        "agent URL without // after the scheme",
    ),  # noqa: E501
    (
        "https://agent.example.com/mcp",
        "https://agent.example.com\\mcp",
        "agent URL with a backslash for a slash",
    ),  # noqa: E501
    # An entry with a path still matches its canonical URL.
    ("https://agent.example.com/mcp", "https://agent.example.com/mcp", "path entry, same URL"),
    (
        "https://agent.example.com/mcp",
        "HTTPS://Agent.Example.COM:443/mcp",
        "path entry, canonically equal URL",
    ),  # noqa: E501
    (
        "https://agent.example.com/~mcp",
        "https://agent.example.com/%7Emcp",
        "path entry, unreserved percent-encoding decoded",
    ),  # noqa: E501
]

SERVER_UNAUTHORIZED: list[tuple[str, str, str]] = [
    # Origin-only entry, agent at a different origin.
    (
        "https://agent.example.com",
        "https://other.example.com/mcp",
        "origin-only entry, different host",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://sub.agent.example.com/mcp",
        "origin-only entry, subdomain is a different origin",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "http://agent.example.com/mcp",
        "origin-only entry, different scheme",
    ),  # noqa: E501
    (
        "https://agent.example.com",
        "https://agent.example.com:8443/mcp",
        "origin-only entry, different port",
    ),  # noqa: E501
    (
        "https://agent.example.com:8443",
        "https://agent.example.com/mcp",
        "non-default port entry, default-port agent",
    ),  # noqa: E501
    # Path entry, different path.
    (
        "https://agent.example.com/mcp",
        "https://agent.example.com/a2a",
        "path entry, different path",
    ),  # noqa: E501
    (
        "https://platform.example/tenants/acme/mcp",
        "https://platform.example/tenants/zenith/mcp",
        "path entry, another tenant on the same host",
    ),  # noqa: E501
    (
        "https://agent.example.com/mcp",
        "https://agent.example.com/mcp/",
        "path entry, non-root trailing slash is significant",
    ),  # noqa: E501
    (
        "https://agent.example.com/mcp/",
        "https://agent.example.com/mcp",
        "path entry with trailing slash, slashless agent",
    ),  # noqa: E501
    (
        "https://agent.example.com/mcp",
        "https://agent.example.com/MCP",
        "path entry, path case is significant",
    ),  # noqa: E501
    (
        "https://agent.example.com/mcp",
        "https://agent.example.com/mcp/v2",
        "path entry does not cover deeper paths",
    ),  # noqa: E501
    # Directional: a path entry never authorizes the bare origin.
    (
        "https://agent.example.com/mcp",
        "https://agent.example.com",
        "path entry, agent at the origin",
    ),  # noqa: E501
    # A query makes an entry not origin-only.
    (
        "https://agent.example.com/?tenant=acme",
        "https://agent.example.com/mcp",
        "root path with a query is not origin-only",
    ),  # noqa: E501
    (
        "https://agent.example.com/?",
        "https://agent.example.com/mcp",
        "root path with an empty query is not origin-only",
    ),  # noqa: E501
]


def test_server_fixture_has_every_case() -> None:
    assert (len(SERVER_AUTHORIZED), len(SERVER_UNAUTHORIZED)) == (23, 14)


@pytest.mark.parametrize(("entry", "agent", "why"), SERVER_AUTHORIZED)
def test_server_fixture_authorized(entry: str, agent: str, why: str) -> None:
    assert agent_url_matches_authorized_entry(entry, agent, adcp_version="3.3"), why
    assert verify_agent_authorization(_document(entry), agent, adcp_version="3.3"), why


@pytest.mark.parametrize(("entry", "agent", "why"), SERVER_UNAUTHORIZED)
def test_server_fixture_unauthorized(entry: str, agent: str, why: str) -> None:
    assert not agent_url_matches_authorized_entry(entry, agent, adcp_version="3.3"), why
    assert not verify_agent_authorization(_document(entry), agent, adcp_version="3.3"), why


# --- WHATWG reading of HTTP(S) URLs and other spellings ----------------------


@pytest.mark.parametrize(
    ("entry", "agent", "expected"),
    [
        # As Node and browsers read special-scheme URLs: a backslash before
        # the query is "/", and the slashes after "https:" do not matter.
        ("https://a.example\\mcp", "https://a.example/mcp", True),
        ("https://a.example\\", "https://a.example/mcp", True),
        ("https:a.example", "https://a.example/mcp", True),
        ("https:///a.example", "https://a.example/mcp", True),
        ("https://a.example", "https://a.example\\@evil.example/", True),
        ("https://a.example/mcp?x=\\y", "https://a.example/mcp?x=\\y", True),
        ("https://a.example/mcp?x=\\y", "https://a.example/mcp?x=/y", False),
        # The host never comes from after a backslash, "#" or an encoded "@".
        ("https://a.example", "https://evil.example\\.a.example/", False),
        ("https://a.example", "https://evil.example#@a.example/", False),
        ("https://a.example", "https://a.example%40evil.example/", False),
        ("https://a.example", "https:", False),
        ("https://a.example", "https:///", False),
        # Encoded dot segments are not dot segments here, so the entry has a path.
        ("https://a.example/x/%2e%2e", "https://a.example/mcp", False),
        ("https://a.example/x/%2e%2e/", "https://a.example/mcp", False),
        # IPv6: hex case does not matter; the spec keeps the literal as
        # written, so a compressed and an uncompressed spelling differ.
        ("https://[2001:DB8::1]", "https://[2001:db8::1]/mcp", True),
        ("https://[::1]", "https://[::1]:443/mcp", True),
        ("https://[::1]", "https://[0:0:0:0:0:0:0:1]/mcp", False),
        ("https://[::1]", "https://[::1%25eth0]/mcp", False),
        # A default port written with a leading zero, and an empty port.
        ("https://a.example", "https://a.example:0443/mcp", True),
        ("https://a.example", "https://a.example:/mcp", True),
        # Port 443 does not make an http URL https.
        ("http://a.example:443", "https://a.example/mcp", False),
        ("https://a.example:80", "http://a.example/mcp", False),
        # Any "?" makes the entry carry a query, so it is not origin-only.
        ("https://a.example/?#", "https://a.example/mcp", False),
        ("https://a.example?", "https://a.example/mcp", False),
        ("https://a.example/?", "https://a.example/mcp", False),
        ("https://a.example/?", "https://a.example/?", True),
        ("https://a.example?", "https://a.example/?", True),
        ("https://a.example/?", "https://a.example/", False),
    ],
)
def test_url_spellings_at_33(entry: str, agent: str, expected: bool) -> None:
    assert agent_url_matches_authorized_entry(entry, agent, adcp_version="3.3") is expected


# --- An explicit adcp_version must parse --------------------------------------


@pytest.mark.parametrize("version", ["v3.3", "3.3.0rc1", "", "  ", "3", "latest", 3.3, 3])
def test_an_unparseable_explicit_version_raises(version: Any) -> None:
    """An explicit version never falls back to 3.2, whose rule ignores the scheme."""
    doc = _document("https://agent.example.com")
    with pytest.raises(ValueError, match="not an AdCP version"):
        uses_origin_only_agent_matching(version)
    with pytest.raises(ValueError, match="not an AdCP version"):
        agent_url_matches_authorized_entry(
            "https://agent.example.com", "http://agent.example.com", adcp_version=version
        )
    with pytest.raises(ValueError, match="not an AdCP version"):
        find_authorized_agent_entries(doc, "https://agent.example.com/mcp", adcp_version=version)
    with pytest.raises(ValueError, match="not an AdCP version"):
        verify_agent_authorization(doc, "https://agent.example.com/mcp", adcp_version=version)
    with pytest.raises(ValueError, match="not an AdCP version"):
        get_properties_by_agent(doc, "https://agent.example.com/mcp", adcp_version=version)


async def test_fetch_agent_authorizations_rejects_a_bad_version_before_fetching(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp import adagents

    fetched: list[str] = []

    async def fetch(domain: str, **_: Any) -> dict[str, Any]:
        fetched.append(domain)
        return _scoped_document()

    monkeypatch.setattr(adagents, "fetch_adagents", fetch)
    with pytest.raises(ValueError, match="not an AdCP version"):
        await fetch_agent_authorizations(AGENT, ["publisher.example"], adcp_version="v3.3")
    assert fetched == []


def test_helpers_are_exported_from_the_package() -> None:
    import adcp

    assert adcp.agent_url_matches_authorized_entry is agent_url_matches_authorized_entry
    assert adcp.uses_origin_only_agent_matching is uses_origin_only_agent_matching


# --- Property-filtered checks resolve selector entries ------------------------

PLATFORM_PROPERTIES = [
    {
        "property_id": "sports",
        "property_type": "website",
        "name": "Sports",
        "identifiers": [{"type": "domain", "value": "sports.pub.example"}],
        "tags": ["premium"],
        "publisher_domain": "sports.pub.example",
    },
    {
        "property_id": "news",
        "property_type": "website",
        "name": "News",
        "identifiers": [{"type": "domain", "value": "news.pub.example"}],
        "tags": ["standard"],
        "publisher_domain": "news.pub.example",
    },
]


def _selector_document(entry: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "authorized_agents": [
            {"url": "https://platform.example", "authorized_for": "Sports", **entry}
        ],
        "properties": PLATFORM_PROPERTIES,
        **extra,
    }


SELECTOR_ENTRIES = [
    {"authorization_type": "property_ids", "property_ids": ["sports"]},
    {"authorization_type": "property_tags", "property_tags": ["premium"]},
    {
        "authorization_type": "publisher_properties",
        "publisher_properties": [
            {
                "publisher_domain": "sports.pub.example",
                "selection_type": "by_id",
                "property_ids": ["sports"],
            }
        ],
    },
    {"authorization_type": "inline_properties", "properties": PLATFORM_PROPERTIES[:1]},
]


def _domain(value: str) -> list[dict[str, str]]:
    return [{"type": "domain", "value": value}]


@pytest.mark.parametrize("version", ["3.3", "3.2"])
@pytest.mark.parametrize("entry", SELECTOR_ENTRIES)
def test_a_selector_entry_authorizes_only_the_properties_it_selects(
    entry: dict[str, Any], version: str
) -> None:
    """A selector entry has no ``properties`` key; it never meant every property."""
    agent = (
        "https://platform.example/tenants/mallory/mcp"
        if version == "3.3"
        else ("https://platform.example")
    )
    doc = _selector_document(entry)
    assert verify_agent_authorization(
        doc, agent, "website", _domain("sports.pub.example"), adcp_version=version
    )
    assert not verify_agent_authorization(
        doc, agent, "website", _domain("news.pub.example"), adcp_version=version
    )
    assert not verify_agent_authorization(
        doc, agent, "mobile_app", _domain("sports.pub.example"), adcp_version=version
    )
    assert verify_agent_authorization(doc, agent, "website", None, adcp_version=version)
    assert verify_agent_authorization(doc, agent, adcp_version=version)


def test_reviewer_repro_selector_over_grant_is_closed() -> None:
    doc = {
        "authorized_agents": [
            {
                "url": "https://platform.example",
                "authorization_type": "property_ids",
                "property_ids": ["sports"],
            }
        ]
    }
    assert not verify_agent_authorization(
        doc,
        "https://platform.example/tenants/mallory/mcp",
        "website",
        _domain("news.pub.example"),
        adcp_version="3.3",
    )


def test_a_selector_entry_honors_revoked_publisher_domains() -> None:
    doc = _selector_document(
        {"authorization_type": "property_tags", "property_tags": ["premium", "standard"]},
        revoked_publisher_domains=[
            {"publisher_domain": "news.pub.example", "revoked_at": "2026-11-01T00:00:00Z"}
        ],
    )
    agent = "https://platform.example/mcp"
    assert verify_agent_authorization(doc, agent, "website", _domain("sports.pub.example"))
    assert not verify_agent_authorization(doc, agent, "website", _domain("news.pub.example"))


@pytest.mark.parametrize("entry", [{"authorization_type": "signal_ids", "signal_ids": ["s1"]}])
def test_a_signals_entry_authorizes_no_property(entry: dict[str, Any]) -> None:
    doc = _selector_document(entry)
    assert not verify_agent_authorization(
        doc, "https://platform.example/mcp", "website", _domain("sports.pub.example")
    )


@pytest.mark.parametrize("legacy", [{}, {"properties": []}])
def test_a_legacy_entry_without_a_selector_still_authorizes_every_property(
    legacy: dict[str, Any],
) -> None:
    doc = {"authorized_agents": [{"url": "https://platform.example", **legacy}]}
    assert verify_agent_authorization(
        doc, "https://platform.example/mcp", "website", _domain("news.pub.example")
    )


def test_selector_and_legacy_scopes_union_across_matching_entries() -> None:
    doc = _selector_document({"authorization_type": "property_ids", "property_ids": ["sports"]})
    doc["authorized_agents"].append(
        {
            "url": "https://platform.example/mcp",
            "authorized_for": "News",
            "authorization_type": "property_ids",
            "property_ids": ["news"],
        }
    )
    agent = "https://platform.example/mcp"
    for domain in ("sports.pub.example", "news.pub.example"):
        assert verify_agent_authorization(doc, agent, "website", _domain(domain))
    assert verify_agent_authorization(
        doc, agent, "website", _domain("news.pub.example"), adcp_version="3.2"
    )
    assert not verify_agent_authorization(
        doc, agent, "website", _domain("sports.pub.example"), adcp_version="3.2"
    )


# --- Signing pins and the callers that take no version ------------------------


@pytest.mark.parametrize(
    "agent",
    [
        "https://user:pass@sales.example.com/mcp",
        "https://user@sales.example.com/mcp",
        "ftp://sales.example.com/mcp",
        "sales.example.com/mcp",
    ],
)
async def test_signing_pins_refuse_an_agent_url_that_names_no_agent(
    agent: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from adcp import adagents

    fetched: list[str] = []

    async def fetch(domain: str) -> dict[str, Any]:
        fetched.append(domain)
        return {"authorized_agents": [{"url": "https://sales.example.com"}]}

    monkeypatch.setattr(adagents, "fetch_adagents", fetch)
    with pytest.raises(ValueError, match="without userinfo"):
        await adagents.fetch_publisher_signing_pins(["publisher.example"], agent)
    assert fetched == []


async def test_cross_domain_vouching_follows_the_sdk_pin() -> None:
    """verify_cross_domain_properties takes no version: the voucher's origin-only
    entry lists the agent at its path, as the 3.3 SDK pin says."""
    from adcp.adagents import verify_cross_domain_properties

    claim = {
        "property_id": "b",
        "property_type": "website",
        "name": "b",
        "identifiers": [{"type": "domain", "value": "b.com"}],
        "publisher_domain": "b.com",
    }
    voucher = {
        "authorized_agents": [
            {
                "url": "https://sales.example.com",
                "authorized_for": "Display",
                "authorization_type": "inline_properties",
                "properties": [{**claim, "property_id": "b-own"}],
            }
        ]
    }

    async def fetcher(domain: str) -> dict[str, Any]:
        return voucher

    assert uses_origin_only_agent_matching()
    result = await verify_cross_domain_properties(
        [claim], source_domain="network.com", agent_url=AGENT, fetcher=fetcher
    )
    assert result.verified == [claim]


async def test_divergence_detection_follows_the_sdk_pin(monkeypatch: pytest.MonkeyPatch) -> None:
    """detect_publisher_properties_divergence takes no version either."""
    from adcp import adagents
    from adcp.adagents import (
        AgentAuthorizationsDirectoryResult,
        DirectoryPublisherEntry,
        detect_publisher_properties_divergence,
    )

    async def fake_directory(*args: Any, **kwargs: Any) -> AgentAuthorizationsDirectoryResult:
        return AgentAuthorizationsDirectoryResult(
            agent_url=AGENT,
            directory_indexed_at="2026-12-01T00:00:00Z",
            publishers=[
                DirectoryPublisherEntry(
                    publisher_domain="publisher.example",
                    discovery_method="direct",
                    properties_authorized=2,
                    properties_total=2,
                    status="authorized",
                    last_verified_at="2026-12-01T00:00:00Z",
                    property_ids=["news", "sports"],
                )
            ],
        )

    async def fake_fetch(domain: str, **_: Any) -> dict[str, Any]:
        return _scoped_document()

    monkeypatch.setattr(adagents, "fetch_agent_authorizations_from_directory", fake_directory)
    monkeypatch.setattr(adagents, "fetch_adagents", fake_fetch)
    report = await detect_publisher_properties_divergence(
        AGENT, directory_url="https://aao.example.com"
    )
    # Under the 3.3 pin both entries list the agent, so nothing diverges;
    # exact matching alone would have found only "sports".
    assert report == []
