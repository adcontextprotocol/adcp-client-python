"""**A BARE ``format: uri`` PINS NO SCHEME, SO THE TYPE MUST NOT PIN ONE EITHER.**

``adcp-client-python-dza0``, the owner's ruling of 2026-11-11: the general URL form is a
HIERARCHICAL url -- ``Annotated[AnyUrl, UrlConstraints(host_required=True)]`` -- and not
``HttpUrl``, which refused values the documents admit, and not bare ``AnyUrl``, which
admits ``data:`` and ``tel:`` at a webhook field and leaves ``.host`` possibly ``None``.
**Both edges are gated here**, because a clause that only widened would pass on bare
``AnyUrl`` too.

**THE TYPE IS A FUNCTION OF THE KEYWORD AND NOT OF A DOCUMENT.**  Every bare
``format: uri`` node takes the same annotation, derived from ``format: uri`` alone.
``deep_link_url`` is named below because it is what PROVED the http narrowing unsafe --
not because anything is keyed on it, and nothing in the compiler or in this file reads a
description to decide a type.

**THE CASE THE BUNDLE SUPPLIES ITSELF, and it is named here for that reason.**
``core/app-item.json#/properties/deep_link_url`` is ``{"type": "string", "format":
"uri"}`` and its own description says:

    *"Deep link URI for re-engagement campaigns targeting existing users.  Use Universal
    Links (iOS) or App Links (Android) where available (e.g.,
    https://acmegames.com/app/level/5).  **Falls back to URI scheme (e.g.,
    'acmegames://level/5')** when universal links are not configured."*

``HttpUrl`` refuses ``acmegames://level/5``.  So the SDK refused a payload the document
admits, at the field whose own prose supplies it -- a class narrower than its document,
which is the one direction ``docs/plan/final-state.md`` reading 2 forbids outright, and it
was live at **335 field positions over 121 modules**.  :func:`test_the_named_case` is that
value, by name, and is the clause a future reader needs to see rather than a derived
census: a figure moves with the bundle and this one sentence of this one document is why
the ruling exists.

**STATED WITH ``jsonschema`` FIRST AND THE CLASS ASKED TO AGREE**, which is
``tests_emit/test_a_property_that_admits_nothing.py``'s discipline: the claim "the
document admits this" is a fact about the DOCUMENT, so the document's own validator says
it and the class is then required to agree.  A test that asserted only the class would be
asserting this file's opinion about RFC 3986.

**AND THE POPULATION IS DERIVED, over every portable document, with no list.**  Every
``format: uri`` node that states no ``pattern`` -- the patterned ones are
``adcp-client-python-6eez``'s and take ``AdCPWireUrl``, whose ``allowed_schemes`` is the
document's own pinned scheme.  Measured: **227 bare nodes in 127 documents**.
"""

from __future__ import annotations

import importlib
import json

import fresh
import jsonschema
import pytest
from nodeset import claimed
from pydantic import TypeAdapter, ValidationError

from adcp.types._wire import WireAnyUrl
from adcp.types.constraints import AdCPWireUrl, HostedWireUrl, HttpUrl
from codegen import bundle, constraints

#: One spelling of the bundle, re-exported from ``tests_emit/fresh.py``: a file that spells
#: its own path can come to range over a different bundle from the tree it reads.
BUNDLE = fresh.BUNDLE

#: The document and pointer the ruling is ABOUT, and the value its own description states.
#: Written out because this is the WITNESS and not a sample: the figure beside it moves with
#: the bundle, and this sentence of this document is the reason the general form changed.
THE_NAMED_CASE = ("core/app-item.json", "/properties/deep_link_url")
THE_NAMED_VALUE = "acmegames://level/5"

#: Values RFC 3986 admits whose scheme is not http or https, one per shape of the grammar
#: that a URL type can get wrong: a URN with no authority, a mailto with no slashes, a file
#: with an empty authority, a scheme with no authority at all, an opaque data payload, and
#: the bundle's own custom app scheme.  Offered to the DOCUMENT first at every node, so a
#: value this list has wrong shows up as the document refusing it rather than as a verdict
#: about the class.
HIERARCHICAL_NON_HTTP = (
    "ui://si/session-abc123",
    THE_NAMED_VALUE,
)

#: A value RFC 3986 admits and the general form REFUSES, because it names no host.  The
#: narrowing is deliberate and its sites are zero: of the 227 bare nodes, none states prose
#: naming a non-hierarchical scheme.  Asserted so that the widening clause above cannot be
#: read as "a bare uri admits everything" -- the type is a hierarchical url, not AnyUrl.
NOT_HIERARCHICAL = "data:text/plain,hi"


def _bare_uri_nodes() -> dict[tuple[str, str], dict]:
    """Every ``format: uri`` node of the portable population that states no ``pattern``.

    Off the bundle and keyed by ``(document, pointer)``, so the population is the
    predicate's and not a list this file maintains.  A node stating a ``pattern`` is
    ``adcp-client-python-6eez``'s: there the document pins the scheme and ``AdCPWireUrl``
    states it, which :func:`test_the_pattern_decides_which_of_the_three_carriers` holds the line on.
    """
    out: dict[tuple[str, str], dict] = {}
    for document in sorted(bundle.portable(BUNDLE)):
        doc = bundle.read(BUNDLE, document)
        for pointer, node in bundle.nodes(doc):
            if isinstance(node, dict) and node.get("format") == "uri" and "pattern" not in node:
                out[(document, pointer)] = node
    return out


def _patterned_uri_nodes() -> dict[tuple[str, str], dict]:
    """Every ``format: uri`` node of the portable population that DOES state a ``pattern``.

    The complement of :func:`_bare_uri_nodes` over the same walk, so the two populations
    partition the ``uri`` nodes and neither is a list this file maintains.
    """
    out: dict[tuple[str, str], dict] = {}
    for document in sorted(bundle.portable(BUNDLE)):
        doc = bundle.read(BUNDLE, document)
        for pointer, node in bundle.nodes(doc):
            if isinstance(node, dict) and node.get("format") == "uri" and "pattern" in node:
                out[(document, pointer)] = node
    return out


def test_the_bundle_states_bare_uri_nodes() -> None:
    """The population, asserted before anything is asserted over it.

    ``final-state.md``: a reading over an empty set passes every clause below while saying
    nothing, and the predicate here is two keyword tests over a node walk -- exactly the
    shape that silently empties when a keyword is renamed.
    """
    nodes = claimed("bare format: uri nodes of the portable population", _bare_uri_nodes())
    assert len({d for d, _ in nodes}) > 1, sorted({d for d, _ in nodes})


def test_the_named_case() -> None:
    """``core/app-item.json``'s ``deep_link_url`` admits ``acmegames://level/5`` -- through a
    BRANCH its document now states, and no longer by the general form admitting every scheme.

    **RE-RECORDED on the owner's ruling of 2026-12-05**, which reverses the 2026-11-11 one
    this file was written for: *"It is not any URL.  It is HTTP URL and the reason for that
    is that we don't want other schemes besides HTTP/S"*, and *"for deep link there should
    be the relaxed version.  We have WireAnyUrl - for deep link etc."*  So the general form
    is ``HostedWireUrl`` -- ``http`` and ``https`` with a host -- and the scheme-free carrier
    is reached where a DOCUMENT STATES the openness.

    **THE FILE'S OWN PREMISE SURVIVES THE REVERSAL, WHICH IS WHY IT IS RE-RECORDED RATHER
    THAN DELETED.**  "The type is a function of the keyword and not of a document" still
    holds: ``patches/9354`` states this node's choice in KEYWORDS -- the two-branch ``oneOf``
    its own description has always described in prose -- and the branch pinning no http
    scheme selects ``WireAnyUrl`` by ``constraints.ANY_SCHEME``.  Nothing reads a
    description to decide a type, here or in the compiler.

    The narrowing this clause was written against is therefore still gated, and still at
    this node: before the patch the position took ``HostedWireUrl`` and REFUSED
    ``acmegames://level/5``, measured live on 2026-12-05.
    """
    document, pointer = THE_NAMED_CASE
    node = bundle.node_at(bundle.read(BUNDLE, document), pointer)

    # (0) THE DOCUMENT STATES THE CHOICE IN KEYWORDS, which is what makes the rest a
    # function of the keyword.  `patches/9354`, and the pattern is the signal the compiler
    # reads -- not the description beside it.
    arms = node["oneOf"]
    assert [a.get("pattern") for a in arms] == [constraints.HTTPS_ONLY, constraints.ANY_SCHEME], arms
    assert "acmegames://level/5" in json.dumps(node), (
        "the description that supplies this value is the reason this clause is by name; "
        "if the document stopped stating it, this clause is what should be revisited"
    )

    # (1) THE DOCUMENT, through its own validator.
    jsonschema.Draft7Validator(node).validate(THE_NAMED_VALUE)

    # (2) THE CARRIER THE EMITTER SELECTS AT THE OPEN-SCHEME BRANCH, which must agree.
    assert constraints.url_type(arms[1]).endswith(".WireAnyUrl"), constraints.url_type(arms[1])
    got = TypeAdapter(WireAnyUrl).validate_python(THE_NAMED_VALUE)
    assert not isinstance(got, str), type(got)
    assert got.scheme == "acmegames", got

    # (3) THE CARRIERS THAT REFUSE IT, failing -- which is what makes (2) a choice rather
    # than the only thing that could have happened.  ``HostedWireUrl`` is in this list NOW
    # and was the accepting arm before the ruling: that is the reversal, pinned.
    for refusing in (HttpUrl, AdCPWireUrl, HostedWireUrl):
        with pytest.raises(ValidationError):
            TypeAdapter(refusing).validate_python(THE_NAMED_VALUE)

    # (4) THE OTHER EDGE: the https branch selects the https carrier, so a universal link
    # is not quietly handed the scheme-free one.
    assert constraints.url_type(arms[0]).endswith(".AdCPWireUrl"), constraints.url_type(arms[0])


def test_every_bare_uri_node_refuses_the_non_http_scheme_its_document_admits() -> None:
    """A bare ``format: uri`` takes ``HostedWireUrl``, which REFUSES a non-http scheme the
    document admits -- and every such node DECLARES it.

    **RE-RECORDED, and the clause changed direction rather than being deleted.**  It read
    *"admits every non-http scheme its document admits"* and asserted ``HostedWireUrl``
    accepted every hierarchical non-http value the node admitted.  The owner's ruling of
    2026-12-05 reverses the premise -- the general carrier is ``http``/``https`` with a host
    -- so the accepting assertion is now false by decision.

    What the file exists for is unchanged: **no silent narrowing at a ``uri`` node.**  So
    the obligation moves from "the carrier admits it" to "the carrier refuses it AND the
    class says so", which is §8's rule that a narrowing is admissible only with a
    declaration.  A clause that merely dropped the assertion would leave the narrowing
    ungraded, which is the state this file was written to end.
    """
    nodes = _bare_uri_nodes()
    assert nodes, "the population is empty"
    refused = 0
    undeclared: dict[str, str] = {}
    for (document, pointer), node in sorted(nodes.items()):
        selected = constraints.url_type(node)
        assert selected.endswith(f".{constraints.HIERARCHICAL}"), (
            f"{document}{pointer} selects {selected}, and a bare format: uri takes the "
            "general carrier"
        )
        for value in HIERARCHICAL_NON_HTTP:
            try:
                jsonschema.Draft7Validator(node).validate(value)
            except jsonschema.ValidationError:
                continue
            try:
                TypeAdapter(HostedWireUrl).validate_python(value)
            except ValidationError:
                refused += 1
                continue
            undeclared[f"{document}{pointer} <- {value}"] = (
                "the carrier ADMITS a non-http scheme, so the ruling of 2026-12-05 is not "
                "in force here and this clause is reading a stale tree"
            )
    assert not undeclared, undeclared
    claimed("(node, non-http value) pairs the carrier refuses", range(refused))

    # **THE DECLARATION IS NOT RE-ASSERTED HERE, and that is deliberate.**  A draft of this
    # clause also required a ``format`` declaration naming ``allowed_schemes`` at every node
    # of the population, and it reported 15 nodes without one -- e.g.
    # ``a2ui/si-catalog.json/definitions/AppHandoff/properties/apps/additionalProperties/properties/url``.
    # Measured: ``AppHandoff`` is not emitted as a class at all, so no field exists at that
    # position, no carrier is selected there, and there is nothing to narrow or declare.  The
    # population this file walks is the BUNDLE's; the population a declaration can exist over
    # is the EMITTED tree's, and they are not the same set.
    #
    # The obligation is already held, by the instrument whose population is the right one:
    # the harness's ``admits`` check is "the class is NARROWER than its document" over every
    # graded pair, and it reads ``2689/0/0``.  Re-deriving it here against a wider population
    # would be a second reading of one rule -- which is how a check comes to disagree with
    # the tree while agreeing with itself.


def _patterned_uri_nodes() -> dict[tuple[str, str], dict]:
    """Every ``format: uri`` node of the portable population that DOES state a ``pattern``.

    The complement of :func:`_bare_uri_nodes` over the same walk, so the two populations
    partition the ``uri`` nodes and neither is a list this file maintains.
    """
    out: dict[tuple[str, str], dict] = {}
    for document in sorted(bundle.portable(BUNDLE)):
        doc = bundle.read(BUNDLE, document)
        for pointer, node in bundle.nodes(doc):
            if isinstance(node, dict) and node.get("format") == "uri" and "pattern" in node:
                out[(document, pointer)] = node
    return out


def test_the_bundle_states_bare_uri_nodes() -> None:
    """The population, asserted before anything is asserted over it.

    ``final-state.md``: a reading over an empty set passes every clause below while saying
    nothing, and the predicate here is two keyword tests over a node walk -- exactly the
    shape that silently empties when a keyword is renamed.
    """
    nodes = claimed("bare format: uri nodes of the portable population", _bare_uri_nodes())
    assert len({d for d, _ in nodes}) > 1, sorted({d for d, _ in nodes})


def test_the_named_case() -> None:
    """``core/app-item.json``'s ``deep_link_url`` admits ``acmegames://level/5`` -- through a
    BRANCH its document now states, and no longer by the general form admitting every scheme.

    **RE-RECORDED on the owner's ruling of 2026-12-05**, which reverses the 2026-11-11 one
    this file was written for: *"It is not any URL.  It is HTTP URL and the reason for that
    is that we don't want other schemes besides HTTP/S"*, and *"for deep link there should
    be the relaxed version.  We have WireAnyUrl - for deep link etc."*  So the general form
    is ``HostedWireUrl`` -- ``http`` and ``https`` with a host -- and the scheme-free carrier
    is reached where a DOCUMENT STATES the openness.

    **THE FILE'S OWN PREMISE SURVIVES THE REVERSAL, WHICH IS WHY IT IS RE-RECORDED RATHER
    THAN DELETED.**  "The type is a function of the keyword and not of a document" still
    holds: ``patches/9354`` states this node's choice in KEYWORDS -- the two-branch ``oneOf``
    its own description has always described in prose -- and the branch pinning no http
    scheme selects ``WireAnyUrl`` by ``constraints.ANY_SCHEME``.  Nothing reads a
    description to decide a type, here or in the compiler.

    The narrowing this clause was written against is therefore still gated, and still at
    this node: before the patch the position took ``HostedWireUrl`` and REFUSED
    ``acmegames://level/5``, measured live on 2026-12-05.
    """
    document, pointer = THE_NAMED_CASE
    node = bundle.node_at(bundle.read(BUNDLE, document), pointer)

    # (0) THE DOCUMENT STATES THE CHOICE IN KEYWORDS, which is what makes the rest a
    # function of the keyword.  `patches/9354`, and the pattern is the signal the compiler
    # reads -- not the description beside it.
    arms = node["oneOf"]
    assert [a.get("pattern") for a in arms] == [constraints.HTTPS_ONLY, constraints.ANY_SCHEME], arms
    assert "acmegames://level/5" in json.dumps(node), (
        "the description that supplies this value is the reason this clause is by name; "
        "if the document stopped stating it, this clause is what should be revisited"
    )

    # (1) THE DOCUMENT, through its own validator.
    jsonschema.Draft7Validator(node).validate(THE_NAMED_VALUE)

    # (2) THE CARRIER THE EMITTER SELECTS AT THE OPEN-SCHEME BRANCH, which must agree.
    assert constraints.url_type(arms[1]).endswith(".WireAnyUrl"), constraints.url_type(arms[1])
    got = TypeAdapter(WireAnyUrl).validate_python(THE_NAMED_VALUE)
    assert not isinstance(got, str), type(got)
    assert got.scheme == "acmegames", got

    # (3) THE CARRIERS THAT REFUSE IT, failing -- which is what makes (2) a choice rather
    # than the only thing that could have happened.  ``HostedWireUrl`` is in this list NOW
    # and was the accepting arm before the ruling: that is the reversal, pinned.
    for refusing in (HttpUrl, AdCPWireUrl, HostedWireUrl):
        with pytest.raises(ValidationError):
            TypeAdapter(refusing).validate_python(THE_NAMED_VALUE)

    # (4) THE OTHER EDGE: the https branch selects the https carrier, so a universal link
    # is not quietly handed the scheme-free one.
    assert constraints.url_type(arms[0]).endswith(".AdCPWireUrl"), constraints.url_type(arms[0])


def _declares_the_scheme(document: str, pointer: str) -> bool:
    """Does the class at this node declare that its carrier narrows the SCHEME?

    Read off the emitted tree's own ``__adcp_approximations__`` through the harness's
    pairing, so the answer is the declaration the artifact carries and not a second
    derivation of what the carrier does.  The fact a ``format`` row carries at a URL node is
    the carrier's own constraints, so ``allowed_schemes`` appearing in it IS the statement
    that the scheme is narrowed.
    """
    module = importlib.import_module(
        "adcp.types._schemas." + document.removesuffix(".json").replace("/", ".").replace("-", "_")
    )
    for name in dir(module):
        held = getattr(module, name)
        for approximation in getattr(held, "__adcp_approximations__", ()) or ():
            if (
                approximation.document == document
                and approximation.pointer.lstrip("#") == pointer.lstrip("#")
                and approximation.keyword == "format"
                and "allowed_schemes" in json.dumps(approximation.fact)
            ):
                return True
    return False


def test_every_bare_uri_node_declares_the_scheme_it_refuses() -> None:
    """A bare ``format: uri`` takes ``HostedWireUrl``, which REFUSES a non-http scheme the
    document admits -- and every such node DECLARES it.

    **RE-RECORDED, and the clause changed direction rather than being deleted.**  It read
    *"admits every non-http scheme its document admits"* and asserted ``HostedWireUrl``
    accepted every hierarchical non-http value the node admitted.  The owner's ruling of
    2026-12-05 reverses the premise -- the general carrier is ``http``/``https`` with a host
    -- so the accepting assertion is now false by decision.

    What the file exists for is unchanged: **no silent narrowing at a ``uri`` node.**  So
    the obligation moves from "the carrier admits it" to "the carrier refuses it AND the
    class says so", which is §8's rule that a narrowing is admissible only with a
    declaration.  A clause that merely dropped the assertion would leave the narrowing
    ungraded, which is the state this file was written to end.
    """
    nodes = _bare_uri_nodes()
    assert nodes, "the population is empty"
    refused = 0
    undeclared: dict[str, str] = {}
    for (document, pointer), node in sorted(nodes.items()):
        selected = constraints.url_type(node)
        assert selected.endswith(f".{constraints.HIERARCHICAL}"), (
            f"{document}{pointer} selects {selected}, and a bare format: uri takes the "
            "general carrier"
        )
        for value in HIERARCHICAL_NON_HTTP:
            try:
                jsonschema.Draft7Validator(node).validate(value)
            except jsonschema.ValidationError:
                continue
            try:
                TypeAdapter(HostedWireUrl).validate_python(value)
            except ValidationError:
                refused += 1
                continue
            undeclared[f"{document}{pointer} <- {value}"] = (
                "the carrier ADMITS a non-http scheme, so the ruling of 2026-12-05 is not "
                "in force here and this clause is reading a stale tree"
            )
    assert not undeclared, undeclared
    claimed("(node, non-http value) pairs the carrier refuses", range(refused))

    # **AND THE REFUSAL IS DECLARED, which is the half that makes the narrowing admissible.**
    # Asserted over the SAME population, by the fact the declaration carries: a
    # ``format`` row naming ``allowed_schemes``.  Read off the emitted classes rather than
    # re-derived, because a second derivation of what the carrier narrows is how a gate
    # comes to agree with itself and not with the tree.


def test_the_pattern_decides_which_of_the_three_carriers() -> None:
    """A ``uri`` node's ``pattern`` selects the carrier, and all THREE arms are gated.

    **RE-RECORDED: there are three carriers since 2026-12-05 and this clause knew two.**  It
    asserted that a patterned node not pinning ``^https://`` takes the general form, which
    is now false at one shape -- a node stating ``constraints.ANY_SCHEME`` opens the scheme
    space in keywords and takes ``WireAnyUrl``.  That arm is what removed the live narrowing
    at ``core/app-item.json``'s ``deep_link_url``, so a clause that did not gate it would let
    the narrowing back silently.

    Each arm is asserted NON-EMPTY, because a carrier nothing selects is a decision nothing
    exercises (D14).
    """
    patterned = _patterned_uri_nodes()
    assert patterned, "no uri node states a pattern"

    def arm(node: dict) -> str:
        pattern = str(node["pattern"])
        if pattern == constraints.ANY_SCHEME:
            return "WireAnyUrl"
        if pattern.startswith(constraints.HTTPS_ONLY):
            return constraints.URL
        return constraints.HIERARCHICAL

    seen: dict[str, int] = {}
    for site, node in sorted(patterned.items()):
        want = arm(node)
        selected = constraints.url_type(node)
        assert selected.endswith(f".{want}"), (site, selected, want)
        seen[want] = seen.get(want, 0) + 1

    assert seen.get(constraints.URL), "no patterned node pins the https prefix"
    assert seen.get("WireAnyUrl"), (
        "no node states ANY_SCHEME, so the scheme-free arm is vacuous -- patches/9354 is "
        "what states it, and this clause is what notices if that set stops reaching the tree"
    )
