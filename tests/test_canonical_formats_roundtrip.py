"""Round-trip projection tests against the upstream reference fixtures.

Vendored from ``adcontextprotocol/adcp`` at
``static/examples/products/canonical/`` (14 fixtures) and
``server/src/creative-agent/reference-formats.json`` (50 v1 catalog
entries).

Two round-trip shapes are exercised:

1. **v2 → v1 → declaration-by-id** — Each v2 product fixture's
   ``format_options[]`` carries seller-asserted ``v1_format_ref[]``.
   Walking the product through :func:`project_product_to_v1` produces
   ``format_ids[]``. Each emitted id MUST round-trip back to the
   originating declaration via :func:`find_declaration_by_v1_format_id`.

2. **v1 catalog → v2 declarations** — The vendored
   ``v1-reference-formats.json`` has all 50 entries carrying explicit
   ``canonical:`` annotations. :func:`project_v1_catalog_to_v2` MUST
   project every entry with zero advisories (seller-asserted path).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter

from adcp.canonical_formats import (
    find_declaration_by_v1_format_id,
    project_product_to_v1,
    project_v1_catalog_to_v2,
)
from adcp.types import (
    CanonicalFormatKind,
    Format,
)
from adcp.types.legacy import LegacyFormatId as FormatId

_FIXTURES = Path(__file__).parent / "fixtures" / "canonical"

# The 14 v2 product fixtures vendored from
# adcontextprotocol/adcp@main/static/examples/products/canonical/.
_PRODUCT_FIXTURES: tuple[str, ...] = (
    "amazon_sponsored_products.json",
    "chatgpt_brand_mention.json",
    "gam_3p_display_tag.json",
    "google_performance_max.json",
    "meta_carousel.json",
    "meta_reels_us.json",
    "nytimes_homepage_html5.json",
    "nytimes_homepage_mrec.json",
    "nytimes_homepage_takeover_custom.json",
    "taboola_content_recommendation.json",
    "the_daily_30s_host_read.json",
    "triton_daast_audio_30s.json",
    "veo_generative_video_15s.json",
    "youtube_vast_preroll.json",
)


def _load_product(name: str) -> dict[str, Any]:
    """Load a vendored v2 product fixture as a raw dict.

    Kept as a dict (rather than ``Product.model_validate``) because the
    fixtures occasionally carry fields the generated Pydantic ``Product``
    rejects strictly (the fixtures are demo data, not always
    schema-conformant on every optional field). The projection helpers
    duck-type on ``format_options`` + ``product_id`` so the round-trip
    works directly on dicts.
    """
    return json.loads((_FIXTURES / name).read_text())


#: The key upstream's own ``core/product-format-declaration.json`` forbids, and the
#: vendored example products that state it anyway.
#:
#: ``allOf[4]`` of that document is ``{"not": {"required": ["capability_id"]}}``, with its
#: own ``$comment``: *"Canonical-format product declarations use format_option_id;
#: capability_id belongs only to creative-agent build capabilities."* Measured against the
#: BUNDLED validator, 5 declarations across these 3 files are refused by it, and the
#: prohibition is in 3.2, every 3.3 release candidate and 3.3.0 alike -- so these
#: documents have never been admitted by the schema they are published as examples of.
#:
#: They are not edited, because ``tests/fixtures/canonical/VENDOR.md`` pins them to an
#: upstream commit and says not to. The key is dropped HERE, at load, so the projection
#: round-trip below still grades all 14 products rather than 11; what the declarations
#: carry that this test is about -- ``format_kind``, ``params`` and the seller-asserted
#: ``v1_format_ref`` -- is untouched by the removal.
#:
#: :func:`test_the_vendored_fixtures_upstream_refuses_are_still_refused` holds the list to
#: its reason, so a re-vendor that fixes the examples turns it red and this allowance goes.
_UPSTREAM_FORBIDDEN_KEY = "capability_id"
_FIXTURES_UPSTREAM_REFUSES = (
    "meta_reels_us.json",
    "nytimes_homepage_mrec.json",
    "nytimes_homepage_takeover_custom.json",
)


def _load_declarations(raw_product: dict[str, Any]) -> list[Format]:
    """Pull the typed ``format_options[]`` out of a raw-dict product.

    ``capability_id`` is dropped where present, for the reason
    :data:`_FIXTURES_UPSTREAM_REFUSES` gives: the document forbids the key outright, so a
    declaration carrying it has no valid form and the compiler emits that prohibition as a
    rule the constructor enforces.
    """
    return [
        TypeAdapter(Format).validate_python(
            {key: value for key, value in opt.items() if key != _UPSTREAM_FORBIDDEN_KEY}
        )
        for opt in raw_product.get("format_options", [])
    ]


def test_the_vendored_fixtures_upstream_refuses_are_still_refused() -> None:
    """The allowance above is held to its reason, and only shrinks.

    Two facts, both read from artifacts rather than asserted: the vendored example states
    the key, and the BUNDLED document refuses the declaration for stating it. A re-vendor
    that drops ``capability_id``, or a bundle that stops forbidding it, fails here --
    which is the signal to delete the allowance and the loader's filter with it.
    """
    from adcp.validation.schema_loader import get_named_validator

    validator = get_named_validator("core/product-format-declaration.json")
    assert validator is not None, "no bundled validator for the declaration document"

    refused = 0
    for name in _FIXTURES_UPSTREAM_REFUSES:
        options = _load_product(name).get("format_options", [])
        stating = [one for one in options if _UPSTREAM_FORBIDDEN_KEY in one]
        assert stating, (name, "no longer states the key -- drop it from the allowance")
        for declaration in stating:
            messages = [error.message for error in validator.iter_errors(declaration)]
            assert any(_UPSTREAM_FORBIDDEN_KEY in message for message in messages), (
                name,
                "the document no longer refuses the key -- drop the allowance",
            )
            refused += 1
    assert refused == 5, refused


class _DuckProduct:
    """Duck-typed product wrapper for :func:`project_product_to_v1`."""

    def __init__(self, raw: dict[str, Any], declarations: list[Format]) -> None:
        self.product_id = raw.get("product_id")
        self.format_options = declarations


# ---------------------------------------------------------------------------
# v2 product fixtures — round-trip via v1 inbound lookup
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fixture_name", _PRODUCT_FIXTURES)
def test_v2_product_v1_outbound_round_trip(fixture_name: str) -> None:
    """For each v2 product fixture:

    * Run :func:`project_product_to_v1` to emit the v1 ``format_ids[]``.
    * The emitted list MUST be the union of every declaration's
      ``v1_format_ref[]`` (preserving order).
    * Every emitted ``format_id`` MUST resolve back to a declaration via
      :func:`find_declaration_by_v1_format_id`.
    * Any advisories emitted MUST be advisories the resolution order
      legitimately produces (``LOSSY_MULTI_SIZE`` /
      ``DECLARATION_V1_AMBIGUOUS``) — no ``FORMAT_PROJECTION_FAILED``
      and no codes outside the canonical set.
    """
    raw = _load_product(fixture_name)
    declarations = _load_declarations(raw)
    if not declarations:
        pytest.skip("fixture has empty format_options")
    product = _DuckProduct(raw, declarations)

    result = project_product_to_v1(product, product_index=0)

    # Outbound refs = union of seller-asserted refs across declarations.
    expected_refs: list[FormatId] = []
    for d in declarations:
        if d.canonical_formats_only:
            continue
        if d.v1_format_ref:
            expected_refs.extend(d.v1_format_ref)
    assert result.format_ids == expected_refs, (
        f"{fixture_name}: outbound format_ids didn't equal the union of "
        f"declaration v1_format_ref[]"
    )

    # Every emitted ref MUST round-trip back to a declaration.
    for ref in result.format_ids:
        found = find_declaration_by_v1_format_id(ref, declarations)
        assert found is not None, (
            f"{fixture_name}: emitted format_id {ref.id!r} did not "
            f"resolve back to any declaration via find_declaration_by_v1_format_id"
        )

    # Advisories MUST be from the canonical set.
    allowed_codes = {
        "FORMAT_DECLARATION_V1_LOSSY_MULTI_SIZE",
        "FORMAT_DECLARATION_V1_AMBIGUOUS",
    }
    for a in result.advisories:
        assert a.code in allowed_codes, f"{fixture_name}: unexpected advisory code {a.code!r}"


@pytest.mark.parametrize("fixture_name", _PRODUCT_FIXTURES)
def test_v2_product_declarations_are_constructable(fixture_name: str) -> None:
    """Every v2 product fixture's ``format_options[]`` MUST be parseable as
    typed :class:`Format` instances.

    A regression on the hand-rolled declaration model (e.g., a new
    required field, a tightening of the credential-shaped key guard)
    would show up here against real-world seller catalogs.
    """
    raw = _load_product(fixture_name)
    declarations = _load_declarations(raw)
    # At least one declaration per product (otherwise the fixture is degenerate).
    assert declarations
    # Every declaration carries a valid kind from the canonical enum.
    # `is_canonical_format_kind` is declared NO-DOCUMENT-NO-SUBJECT: no document
    # states a predicate over a value, it states the enum. Membership in that
    # enum is the same claim and is asked of the enum itself.
    for d in declarations:
        assert CanonicalFormatKind(d.format_kind) in CanonicalFormatKind


# ---------------------------------------------------------------------------
# v1 reference catalog — projection round-trip
# ---------------------------------------------------------------------------


def test_v1_reference_catalog_projects_cleanly() -> None:
    """Every v1 catalog entry MUST project via the seller-asserted
    ``canonical:`` annotation path (resolution-order step 1), with
    zero advisories — the catalog is the canonical reference and a
    drift here means upstream changed the contract."""
    v1 = json.loads((_FIXTURES / "v1-reference-formats.json").read_text())
    result = project_v1_catalog_to_v2(v1)
    assert len(result.declarations) == len(v1)
    assert result.advisories == []


def test_v1_reference_catalog_projection_round_trips_format_ids() -> None:
    """For each projected v1 catalog entry, the resulting v2 declaration's
    ``v1_format_ref[0]`` MUST equal the source v1 ``format_id`` (the
    projection threads the source ref back into the declaration so
    v2→v1 lookup on the produced declaration finds the source format)."""
    v1 = json.loads((_FIXTURES / "v1-reference-formats.json").read_text())
    result = project_v1_catalog_to_v2(v1)
    for source, declaration in zip(v1, result.declarations):
        assert len(declaration.v1_format_ref) == 1
        ref = declaration.v1_format_ref[0]
        # Compare on (agent_url, id) — Pydantic AnyUrl may add a trailing
        # slash so compare the path-stripped + id form.
        assert ref.id == source["format_id"]["id"]


def test_v1_reference_catalog_covers_eight_canonical_kinds() -> None:
    """Pin the catalog's canonical-kind coverage so a regression that drops
    a kind from the reference catalog (or upstream's tagging mistake)
    surfaces immediately."""
    v1 = json.loads((_FIXTURES / "v1-reference-formats.json").read_text())
    result = project_v1_catalog_to_v2(v1)
    kinds = {d.format_kind for d in result.declarations}
    expected = {
        CanonicalFormatKind.image,
        CanonicalFormatKind.html5,
        CanonicalFormatKind.display_tag,
        CanonicalFormatKind.video_hosted,
        CanonicalFormatKind.video_vast,
        CanonicalFormatKind.audio_hosted,
        CanonicalFormatKind.sponsored_placement,
        CanonicalFormatKind.agent_placement,
    }
    assert kinds == expected
