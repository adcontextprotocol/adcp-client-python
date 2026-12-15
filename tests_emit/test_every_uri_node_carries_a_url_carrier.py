"""**EVERY ``format: uri`` NODE OF THE BUNDLE CARRIES ONE OF THE THREE URL TYPES, AND
NEVER A BARE STRING.**

The three, stated once in ``adcp.types.constraints``'s docstring and indexed in
``docs/plan/rebuild-plan.md`` §2 ("The URL types are ``AdCPUrl``, ``HostedUrl`` and the
bare ``WireAnyUrl`` they refine"):

* ``AdCPUrl`` -- an AdCP protocol address: ``https`` only, host required, the ACCEPTED
  2,083-character cap.  Selected where the node's own ``pattern`` pins ``^https://``.
* ``HostedUrl`` -- the ordinary web link: ``http`` or ``https``, host required.  Selected
  at every other ``format: uri`` node.
* ``WireAnyUrl`` -- any scheme, the base the other two refine, which keeps the wire text
  it was parsed from (#1610).  Selected where the node's own ``pattern`` OPENS the scheme
  space (``constraints.ANY_SCHEME`` -- one node in this bundle,
  ``core/app-item.json``'s deep-link branch).

**WHAT WENT WRONG THAT THIS GATE WOULD HAVE CAUGHT.**  The hierarchy was once displaced
by ``WireUrl`` -- ``Annotated[str, AfterValidator(...)]``, a string with a function
attached, no scheme rule, no host requirement -- so a consumer held a parsed URL at one
position and a bare ``str`` at the next for one concept.  The owner's ruling of
2026-12-05 restored the carriers ("for the developer experience it is important to have
all of them expressed as the pydantic type.  Every place we do not do this is a
mistake"), and ``codegen.lower.scalars.selects_a_url_type`` now answers True at every
URL format.  This file is the measurement that the ruling HOLDS over the whole bundle:

* the SELECTOR half: every ``format: uri`` node selects a carrier (never the
  constrained-``str`` fallback), and the carrier is one of exactly the three;
* the CARRIER half: the three names resolve on the emitted module, each validates to a
  ``WireAnyUrl`` instance and never to a ``str``, and each refuses and admits the
  witnesses its own row states.

Site-by-site import of the selected carrier into each emitted module is
``test_emit.py::test_a_format_selects_a_type_where_the_schema_half_asserts_it``'s
obligation and is not restated here; this file grades the RULE over the bundle's whole
population, which is what makes a regression impossible to ship silently -- a fourth
name, a dropped arm, or a node reaching a bare string all redden it.

The census is written to ``test-results/url-carriers/census.json`` before anything is
asserted, so the figures this file's assertions quote have an artifact.
"""

from __future__ import annotations

import json
from pathlib import Path

import fresh
import pytest
from pydantic import TypeAdapter, ValidationError

from codegen import bundle, ir
from codegen import constraints as constraints_module
from codegen.lower import scalars

BUNDLE = fresh.BUNDLE

#: The one statement of which spelling each arm of the selector answers with.
THE_THREE = frozenset(
    {
        "adcp.types.constraints.AdCPUrl",
        "adcp.types.constraints.HostedUrl",
        "adcp.types.constraints.WireAnyUrl",
    }
)

ARTIFACT = Path("test-results/url-carriers/census.json")


def _uri_nodes() -> list[tuple[str, str, dict]]:
    """Every ``(document, pointer, node)`` stating ``format: uri``, at a schema position.

    ``bundle.nodes_at`` and not a naive walk, so an ``examples`` member spelling a URI
    never enters the population -- the measured defect CLAUDE.md records against ad-hoc
    walks.
    """
    sites: list[tuple[str, str, dict]] = []
    for document in sorted(bundle.portable(BUNDLE)):
        doc = bundle.read(BUNDLE, document)
        for pointer, node, _position in bundle.nodes_at(doc):
            if node.get("format") == "uri":
                sites.append((document, pointer, node))
    return sites


def _census() -> dict[str, object]:
    arms: dict[str, int] = {}
    offenders: list[dict[str, str]] = []
    sites = _uri_nodes()
    for document, pointer, node in sites:
        facts = {k: node[k] for k in ir.FACTS if k in node}
        if not scalars.selects_a_url_type("uri", facts):
            offenders.append(
                {"document": document, "pointer": pointer, "took": "the str fallback"}
            )
            continue
        selected = constraints_module.url_type(node)
        arms[selected] = arms.get(selected, 0) + 1
        if selected not in THE_THREE:
            offenders.append({"document": document, "pointer": pointer, "took": selected})
    return {"sites": len(sites), "arms": arms, "offenders": offenders}


@pytest.fixture(scope="module")
def census() -> dict[str, object]:
    report = _census()
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    return report


def test_every_uri_node_selects_one_of_the_three(census: dict[str, object]) -> None:
    """No ``format: uri`` node reaches a bare string or a fourth spelling."""
    assert census["sites"], "no format: uri node found -- the population walked nothing"
    assert census["offenders"] == [], census["offenders"]
    assert set(census["arms"]) <= THE_THREE, census["arms"]


def test_all_three_arms_are_stated_by_this_bundle(census: dict[str, object]) -> None:
    """Each arm is reached, so none of the three is graded by an empty loop."""
    assert set(census["arms"]) == THE_THREE, census["arms"]


def test_the_three_resolve_and_are_urls_not_strings() -> None:
    """Each published name validates to a ``WireAnyUrl`` instance -- never a ``str``."""
    import adcp.types.constraints as emitted
    from adcp.types._wire import WireAnyUrl

    for name in sorted(spelling.rsplit(".", 1)[1] for spelling in THE_THREE):
        value = TypeAdapter(getattr(emitted, name)).validate_python("https://x.example/a")
        assert isinstance(value, WireAnyUrl), (name, type(value))
        assert not isinstance(value, str), (name, type(value))


@pytest.mark.parametrize(
    ("name", "value", "admitted"),
    [
        # AdCPUrl: https only, host required, the ACCEPTED 2,083 cap.
        ("AdCPUrl", "https://x.example/a", True),
        ("AdCPUrl", "http://x.example/a", False),
        ("AdCPUrl", "myapp://deep/link", False),
        ("AdCPUrl", "https://x.example/" + "a" * 2100, False),
        # HostedUrl: http or https, host required, nothing else.
        ("HostedUrl", "https://x.example/a", True),
        ("HostedUrl", "http://x.example/a", True),
        ("HostedUrl", "myapp://deep/link", False),
        ("HostedUrl", "data:text/plain,hi", False),
        ("HostedUrl", "urn:ietf:rfc:3986", False),
        # WireAnyUrl: any scheme -- the deep-link case the bundle supplies itself.
        ("WireAnyUrl", "https://x.example/a", True),
        ("WireAnyUrl", "http://x.example/a", True),
        ("WireAnyUrl", "myapp://deep/link", True),
    ],
)
def test_each_carrier_admits_and_refuses_its_own_row(
    name: str, value: str, admitted: bool
) -> None:
    """The constraint table of ``adcp.types.constraints``'s docstring, as behaviour."""
    import adcp.types.constraints as emitted

    adapter = TypeAdapter(getattr(emitted, name))
    if admitted:
        adapter.validate_python(value)
    else:
        with pytest.raises(ValidationError):
            adapter.validate_python(value)


def test_the_old_spellings_are_retired_not_redirected() -> None:
    """``AdCPWireUrl`` and ``HostedWireUrl`` are gone from the live module.

    They were in-repo spellings only -- measured at the retirement, nothing outside this
    repository binds them -- so they get no compatibility assignment in a live module.
    A spelling that resolves while every document names another type is how a reader
    imports the wrong word silently; gone-and-raising is the correct end state.
    """
    import adcp.types.constraints as emitted

    assert not hasattr(emitted, "AdCPWireUrl")
    assert not hasattr(emitted, "HostedWireUrl")
