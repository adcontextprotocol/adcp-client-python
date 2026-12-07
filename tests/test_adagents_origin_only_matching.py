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


@pytest.mark.parametrize("version", ["3.2", "3.1", "3.0", "3.2-rc.7", "3.2.0", "not-a-version", ""])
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
