"""Regression tests for security-sensitive URL constraints in AdCP 3.2 beta.3."""

import pytest
from adcp.types.domains.core.placement_presentation import ImageRef
from pydantic import ValidationError

from adcp import PackageRequest, PlacementPresentationReference, PublisherDesignatedPreviewProvider
from adcp.types import ReferenceRendererProvenance

_DIGEST = "sha256:" + "a" * 64


def assert_refused(excinfo: pytest.ExceptionInfo[ValidationError], field: str, kind: str) -> None:
    """The refusal is asserted by its (location, TYPE), not by a sentence.

    These assertions used to match upstream's hand-written validator prose
    (``"agent_url must use https"``).  The constraint is still enforced -- measured, every
    one of these payloads is refused -- but it is enforced by the DOCUMENT's own keyword
    through pydantic, which reports ``url_scheme`` at ``agent_url`` rather than upstream's
    sentence.  Matching the prose graded the message; matching the pair grades the
    behaviour, and a type is categorisable where a sentence is not.

    Naming the field AND the type is what keeps this honest: two of these fixtures are also
    incomplete (``authority``, and ``media_type``/``schema_version``, are required and
    absent), so a bare ``pytest.raises(ValidationError)`` would pass even if the URL rule
    were deleted.  Asserting the specific error cannot.
    """
    found = [(e["loc"], e["type"]) for e in excinfo.value.errors()]
    assert ((field,), kind) in found, found


@pytest.mark.parametrize(
    "agent_url",
    [
        "http://127.0.0.1/preview",
        "http://169.254.169.254/latest/meta-data",
    ],
)
def test_preview_provider_requires_https(agent_url: str) -> None:
    with pytest.raises(ValidationError) as refused:
        PublisherDesignatedPreviewProvider(
            agent_url=agent_url,
            routes=[{"format_option_id": "display", "capability_id": "preview"}],
        )
    assert_refused(refused, "agent_url", "url_scheme")


def test_presentation_reference_requires_https() -> None:
    with pytest.raises(ValidationError) as refused:
        PlacementPresentationReference(
            uri="http://169.254.169.254/presentation.json",
            digest=_DIGEST,
        )
    assert_refused(refused, "uri", "url_scheme")


def test_presentation_image_requires_https() -> None:
    with pytest.raises(ValidationError) as refused:
        ImageRef(uri="http://127.0.0.1/frame.png", digest=_DIGEST)
    assert_refused(refused, "uri", "url_scheme")


@pytest.mark.parametrize(
    "source_repository",
    [
        "http://evil.example/repo",
        "https://github.com.evil.example/repo",
        "https://user@github.com/repo",
        "https://github.com:444/repo",
    ],
)
def test_reference_renderer_provenance_requires_github_origin(
    source_repository: str,
) -> None:
    # **ASKED OF ``strict_validate`` AND NOT OF THE CONSTRUCTOR, because the document's
    # ``pattern`` is no longer on the class** (the owner's ruling of 2026-12-05: every URL
    # position carries a pydantic URL type, and a keyword no carrier can state is declared
    # away -- ``Reason.THE_CARRIER_CANNOT_STATE_THE_KEYWORD``).  ``pattern`` is the one
    # keyword pydantic refuses to attach to a URL type at all, so keeping it meant keeping a
    # ``str`` here, and the field a consumer holds is now an ``AdCPWireUrl``.
    #
    # This is CLAUDE.md §2's own instruction rather than a concession: *"A test that grades
    # wire behaviour must go through ``strict_validate``.  It is the new surface.  A test
    # asserting a validation rule against a bare constructor or a bare ``model_dump`` is
    # asking the wrong object."*  The ACCEPTED SET OVER DOCUMENTS has not moved -- every
    # origin below is still refused -- and this clause is what proves it.
    with pytest.raises(ValidationError):
        ReferenceRendererProvenance.strict_validate(
            {
                "source_repository": source_repository,
                "workflow_path": ".github/workflows/release.yml",
            }
        )


def test_beta3_secure_urls_accept_valid_https_origins() -> None:
    # `authority` is required by core/preview-provider.json. Upstream's generator dropped declared
    #   and allOf-composed `required`, so their fixtures omit it.
    # authority="publisher_designated" -- `const` in the document: 'publisher_designated'.
    provider = PublisherDesignatedPreviewProvider(
        authority="publisher_designated",
        agent_url="https://creative.example/preview",
        routes=[{"format_option_id": "display", "capability_id": "preview"}],
    )
    # `media_type`, `schema_version` are required by core/presentation-ref.json. Upstream's
    #   generator dropped declared and allOf-composed `required`, so their fixtures omit them.
    # media_type="application/vnd.adcp.placement-presentation+json" -- `const` in the document:
    #   'application/vnd.adcp.placement-presentation+json'.
    # schema_version="1.0" -- `const` in the document: '1.0'.
    presentation = PlacementPresentationReference(
        media_type="application/vnd.adcp.placement-presentation+json",
        schema_version="1.0",
        uri="https://publisher.example/presentation.json",
        digest=_DIGEST,
    )
    image = ImageRef(uri="https://cdn.example/frame.png", digest=_DIGEST)
    provenance = ReferenceRendererProvenance(
        source_repository="https://github.com/adcontextprotocol/adcp",
        workflow_path=".github/workflows/release.yml",
    )

    assert provider.agent_url.scheme == "https"
    assert presentation.uri.scheme == "https"
    assert image.uri.scheme == "https"
    # **`source_repository` IS A URL OBJECT NOW, like the three fields above.**  What stood
    # here read "`source_repository` is a pattern-constrained STRING and not a URL object ...
    # So there is no `.host` to read", and that was the old rule: the document states
    # `pattern: '^https://github\.com/'` beside `format: uri`, pydantic cannot put a
    # `pattern` on a URL type, and the carrier used to lose.  It wins now and the pattern is
    # a declared widening the document still enforces through `strict_validate` -- graded by
    # `test_reference_renderer_provenance_requires_github_origin` above.
    #
    # So the assertion reads the parsed object, which is the whole point of the ruling: a
    # consumer never converts or compares strings.
    assert provenance.source_repository.scheme == "https"
    assert provenance.source_repository.host == "github.com"


@pytest.mark.parametrize("params", [{"width": 300}, {"height": 250}])
def test_image_package_dimensions_must_cooccur(params: dict[str, int]) -> None:
    """The co-occurrence is stated under a conditional's `properties`, so the SCHEMA half holds it.

    **AND THE OWNER HAS RULED THAT THIS PARTICULAR DECLARATION IS A MISTAKE** (2026-12-08):
    *"This particular case is a fucking mistake.  I am telling the sequence: collect types,
    define each, compose more complex types out of the simpler ones.  Done."*

    The `if` below PINS `format_kind` to `image`, which makes it the `image` BRANCH of a
    discriminated union and not a rule at all -- `core/product-format-declaration.json` states
    sixteen such branches, each with its own `params` shape.  So the `WIDENED` this test treats
    as the right answer is the compiler declining to build a union it has the pieces for, and
    `params: dict[str, Any] | None` is the cost: a developer holding this class gets an untyped
    object where the bundle declares a model.  Measured, `if` is 458 of the 496 WIDENED
    approximations over 147 documents.

    **This test is kept as-is deliberately, and it is a PIN ON TODAY'S BEHAVIOUR rather than an
    endorsement of it.**  It asserts what the emission does now, so the day the union is built
    it goes red and must be rewritten to construct the `image` branch and read `params.width` --
    which is the point.  Do not quote the paragraph below as the decided answer.

    `media-buy/package-request.json#/allOf/2`::

        {"if": {"properties": {"format_kind": {"const": "image"}},
                "required": ["format_kind", "params"]},
         "then": {"properties": {"params": {"dependencies": {"width": ["height"],
                                                             "height": ["width"]}}}}}

    §5's `then` row: a conditional's `properties` compile to nothing on the model
    and the schema half narrows the value.  The class declares exactly that --
    ``Approximation(pointer='#/allOf/2', keyword='if', kind='WIDENED',
    rung='KEYWORD')`` -- and its own `params` field is ``dict[str, Any] | None``,
    because the document types it ``{"type": "object", "additionalProperties":
    true}`` and never `$ref`s the canonical image parameters here.

    So construction admits a half-dimensioned selector and ``strict_validate``,
    which resolves the conjunction the way the document does, refuses it.  What
    stood here expected the refusal at construction under upstream's sentence.
    """
    with pytest.raises(ValidationError) as refused:
        PackageRequest.strict_validate(
            {
                "product_id": "product-1",
                "pricing_option_id": "price-1",
                "format_kind": "image",
                "params": params,
            }
        )
    assert_refused(refused, "params", "dependencies")
    assert PackageRequest(
        product_id="product-1",
        pricing_option_id="price-1",
        format_kind="image",
        params=params,
    ).params == params


def test_package_params_require_format_kind() -> None:
    with pytest.raises(ValidationError) as refused:
        PackageRequest(
            product_id="product-1",
            pricing_option_id="price-1",
            params={"width": 300, "height": 250},
        )
    # The document's own `dependencies` keyword, reported as such.  The prose match this
    # replaces failed on QUOTING alone: our message is `'params' requires 'format_kind'`.
    assert_refused(refused, "params", "dependencies")


def test_image_package_accepts_complete_dimensions() -> None:
    package = PackageRequest(
        product_id="product-1",
        pricing_option_id="price-1",
        format_kind="image",
        params={"width": 300, "height": 250},
    )

    assert package.params == {"width": 300, "height": 250}
