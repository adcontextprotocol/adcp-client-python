"""Tests for type coercion ergonomics.

These tests verify that request types accept flexible input (strings for enums,
dicts for models) while maintaining type safety. This addresses GitHub issue #102.

Reference: https://github.com/adcontextprotocol/adcp-client-python/issues/102
"""

from __future__ import annotations

import pytest
from adcp.types.domains.creative.list_creative_formats_request import (
    ListCreativeFormatsRequestCreativeAgent,
)
from adcp.types.domains.creative.list_creatives_request import Field1 as FieldModel
from adcp.types.domains.creative.list_creatives_request import Sort
from adcp.types.domains.enums.creative_sort_field import CreativeSortField
from adcp.types.domains.enums.sort_direction import SortDirection
from pydantic import ValidationError

from adcp.types import (
    AssetContentType,
    Format,
    GetProductsRequest,
    ListCreativesRequest,
    PackageRequest,
)
from adcp.types.legacy import LegacyListCreativeFormatsRequest as ListCreativeFormatsRequest
from tests.conftest import validate_union


class TestEnumListCoercion:
    """Test that list[Enum] fields accept lists of strings."""

    def test_asset_types_accepts_string_list(self):
        """ListCreativeFormatsRequest.asset_types accepts ['image', 'video']."""
        req = ListCreativeFormatsRequest(asset_types=["image", "video", "html"])
        assert len(req.asset_types) == 3
        assert req.asset_types[0] == AssetContentType.image
        assert req.asset_types[1] == AssetContentType.video
        assert req.asset_types[2] == AssetContentType.html
        assert all(isinstance(x, AssetContentType) for x in req.asset_types)

    def test_asset_types_accepts_enum_list(self):
        """ListCreativeFormatsRequest.asset_types still accepts enum list."""
        req = ListCreativeFormatsRequest(
            asset_types=[AssetContentType.image, AssetContentType.audio]
        )
        assert req.asset_types == [AssetContentType.image, AssetContentType.audio]

    def test_asset_types_accepts_mixed_list(self):
        """ListCreativeFormatsRequest.asset_types accepts mixed string/enum list."""
        req = ListCreativeFormatsRequest(asset_types=["image", AssetContentType.video, "html"])
        assert req.asset_types == [
            AssetContentType.image,
            AssetContentType.video,
            AssetContentType.html,
        ]

    def test_asset_types_accepts_none(self):
        """ListCreativeFormatsRequest.asset_types accepts None."""
        req = ListCreativeFormatsRequest(asset_types=None)
        assert req.asset_types is None

    @pytest.mark.parametrize(
        "request_type",
        [ListCreativeFormatsRequest, ListCreativeFormatsRequestCreativeAgent],
    )
    @pytest.mark.parametrize(
        ("field", "values"),
        [
            ("disclosure_positions", ["footer", "prominent"]),
            ("disclosure_persistence", ["initial", "continuous"]),
        ],
    )
    def test_unique_disclosure_filters_keep_their_order(self, request_type, field, values):
        """Both role-specific models preserve the order a distinct list was given in."""
        req = request_type(**{field: values})
        assert [item.value for item in getattr(req, field)] == values

    @pytest.mark.parametrize(
        "request_type",
        [ListCreativeFormatsRequest, ListCreativeFormatsRequestCreativeAgent],
    )
    @pytest.mark.parametrize(
        ("field", "values"),
        [
            ("disclosure_positions", ["footer", "prominent", "footer"]),
            ("disclosure_persistence", ["initial", "continuous", "initial"]),
        ],
    )
    def test_repeated_disclosure_filters_are_refused(self, request_type, field, values):
        """Both documents state `uniqueItems: true`, which refuses a repeat.

        What stood here asserted a silent de-duplication to
        `['footer', 'prominent']`. `uniqueItems` makes a repeating instance
        INVALID; it does not ask the consumer to drop the repeat, and dropping
        it would return a filter the caller did not send.
        """
        with pytest.raises(ValidationError) as excinfo:
            request_type(**{field: values})
        assert excinfo.value.errors()[0]["type"] == "uniqueItems"


class TestDictToModelCoercion:
    """Test that mapping fields accept dict values.

    `core/context.json` and `core/ext.json` are objects stating NO `properties`
    and `additionalProperties: true`, so section 4's row gives each a
    `dict[str, Any]`: `ContextObject` and `ExtensionObject` are annotated
    mapping aliases, not classes. A dict is therefore the value type rather
    than something coerced into a model -- there is no attribute to read and no
    class to `isinstance` against, and identity is not preserved because
    pydantic copies a validated mapping.
    """

    def test_context_accepts_dict(self):
        """ListCreativeFormatsRequest.context accepts dict."""
        req = ListCreativeFormatsRequest(context={"user_id": "123", "session": "abc"})
        assert req.context == {"user_id": "123", "session": "abc"}

    def test_context_accepts_model(self):
        """ListCreativeFormatsRequest.context keeps the mapping it was given."""
        ctx = {"user_id": "456"}
        req = ListCreativeFormatsRequest(context=ctx)
        assert req.context == ctx

    def test_context_accepts_none(self):
        """ListCreativeFormatsRequest.context accepts None."""
        req = ListCreativeFormatsRequest(context=None)
        assert req.context is None

    def test_ext_accepts_dict(self):
        """ListCreativeFormatsRequest.ext accepts dict."""
        req = ListCreativeFormatsRequest(ext={"custom_field": "value"})
        assert req.ext == {"custom_field": "value"}

    def test_get_products_request_context_accepts_dict(self):
        """GetProductsRequest.context accepts dict."""
        req = validate_union(
            GetProductsRequest, {"buying_mode": "wholesale", "context": {"key": "value"}}
        )
        assert req.context == {"key": "value"}


class TestFieldModelStringCoercion:
    """Test that FieldModel lists accept string lists.

    A member's canonical spelling is `UPPER_SNAKE` and the lower-case second
    spelling beside it is a `MemberAlias` descriptor. `'name'` is the one value
    in the bundle that gets NO alias, under the compiler's counted
    `TAKEN_BY_THE_BASE` reason ("a name the enumeration already resolves"):
    `name = MemberAlias('NAME')` in the class body would shadow
    `enum.Enum.name` and make `Member.name` return the member instead of
    `'NAME'`. So `FieldModel.NAME` is the attribute, and the wire value is
    `'name'` either way.
    """

    def test_fields_accepts_string_list(self):
        """ListCreativesRequest.fields accepts ['creative_id', 'name']."""
        req = ListCreativesRequest(fields=["creative_id", "name", "status"])
        assert len(req.fields) == 3
        assert req.fields[0] == FieldModel.creative_id
        assert req.fields[1] == FieldModel.NAME
        assert req.fields[2] == FieldModel.status
        assert all(isinstance(x, FieldModel) for x in req.fields)

    def test_fields_accepts_enum_list(self):
        """ListCreativesRequest.fields still accepts FieldModel list."""
        req = ListCreativesRequest(fields=[FieldModel.creative_id, FieldModel.status])
        assert req.fields == [FieldModel.creative_id, FieldModel.status]

    def test_fields_accepts_mixed_list(self):
        """ListCreativesRequest.fields accepts mixed string/enum list."""
        req = ListCreativesRequest(fields=["creative_id", FieldModel.NAME])
        assert req.fields == [FieldModel.creative_id, FieldModel.NAME]

    def test_all_field_models_coerce(self):
        """All canonical-safe FieldModel values coerce from strings."""
        canonical_fields = [f for f in FieldModel if f is not FieldModel.format_id]
        req = ListCreativesRequest(fields=[field.value for field in canonical_fields])
        assert len(req.fields) == len(canonical_fields)
        for expected, actual in zip(canonical_fields, req.fields):
            assert actual == expected


class TestSortEnumCoercion:
    """Test that Sort nested model accepts string enums."""

    def test_sort_field_accepts_string(self):
        """Sort.field accepts string value."""
        sort = Sort(field="name", direction=SortDirection.asc)
        assert sort.field == CreativeSortField.NAME
        assert isinstance(sort.field, CreativeSortField)

    def test_sort_direction_accepts_string(self):
        """Sort.direction accepts string value."""
        sort = Sort(field=CreativeSortField.created_date, direction="desc")
        assert sort.direction == SortDirection.desc
        assert isinstance(sort.direction, SortDirection)

    def test_sort_accepts_all_strings(self):
        """Sort accepts all fields as strings."""
        sort = Sort(field="updated_date", direction="asc")
        assert sort.field == CreativeSortField.updated_date
        assert sort.direction == SortDirection.asc

    def test_list_creatives_with_string_sort(self):
        """ListCreativesRequest works with string sort parameters."""
        req = ListCreativesRequest(
            sort=Sort(field="name", direction="asc"),
            fields=["creative_id"],
        )
        assert req.sort.field == CreativeSortField.NAME
        assert req.sort.direction == SortDirection.asc


class TestPackageRequestCoercion:
    """Test PackageRequest field coercion."""

    def test_ext_accepts_dict(self):
        """PackageRequest.ext accepts dict."""
        req = PackageRequest(
            budget=1000.0,
            buyer_ref="ref123",
            pricing_option_id="opt1",
            product_id="prod1",
            ext={"custom": "data"},
        )
        assert req.ext == {"custom": "data"}


class TestBackwardCompatibility:
    """Test that existing code using explicit types still works."""

    def test_explicit_enum_values_work(self):
        """Existing code using enum values still works."""
        req = ListCreativeFormatsRequest(
            asset_types=[AssetContentType.image, AssetContentType.video],
        )
        assert req.asset_types == [AssetContentType.image, AssetContentType.video]

    def test_explicit_model_values_work(self):
        """Mappings built ahead of the request still reach it by value."""
        ctx = {"user_id": "123"}
        ext = {"custom": "value"}
        req = ListCreativeFormatsRequest(context=ctx, ext=ext)
        assert req.context == ctx
        assert req.ext == ext

    def test_explicit_field_model_values_work(self):
        """Existing code using FieldModel enums still works."""
        req = ListCreativesRequest(
            fields=[FieldModel.creative_id, FieldModel.NAME],
        )
        assert req.fields == [FieldModel.creative_id, FieldModel.NAME]


class TestListVariance:
    """Test that subclass instances work without cast() due to coercion.

    `core/creative-asset.json#` states the v1/v2 addressing choice, so section 4
    emits `CreativeAsset` as a BASE plus one class per branch --
    `V1CreativeNamedFormatReference` and `V2CreativeCanonicalFormatKind` -- and
    the base is the dispatch point rather than a payload shape of its own. An
    extension therefore derives from the BRANCH it means, and `isinstance`
    against `CreativeAsset` still holds; a subclass of the base alone satisfies
    neither branch and no field accepts it. The same reading applies to
    `create-media-buy-request.json#/anyOf/0/properties/packages/items`, whose
    own class is `Item` in that document's module and which composes
    `media-buy/package-request.json`. `Item` was spelled `PackagesItem` before
    the leaf-scoped naming; `tests/test_lazy_types.py`'s PRE_LEAF_SCOPED row
    records and gates the mapping, and the flat spelling is
    `ExplicitPackagesWithFixedAllocationPackagesItem`.
    """

    def test_subclass_creatives_work_without_cast(self):
        """PackageRequest accepts CreativeAsset branch subclass instances without cast().

        Due to the coerce_subclass_list validator, users no longer need to use
        cast() when passing lists of extended types. The validator accepts Any
        as input, which satisfies the type checker for subclass lists.
        """
        from pydantic import Field

        from adcp.types import CreativeAsset, PackageRequest, V2CreativeCanonicalFormatKind

        # Create an extended creative type, on the canonical `format_kind` branch
        class ExtendedCreative(V2CreativeCanonicalFormatKind):
            """Extended with internal tracking fields."""

            internal_id: str | None = Field(None, exclude=True)

        # Create a subclass instance
        creative = ExtendedCreative(
            creative_id="c1",
            name="Test Creative",
            format_kind="image",
            assets={},
            internal_id="internal-123",
        )

        # No cast() needed! The coercion validator accepts Any input
        package = PackageRequest(
            budget=1000.0,
            buyer_ref="ref123",
            pricing_option_id="opt1",
            product_id="prod1",
            creatives=[creative],  # type: ignore[list-item]
        )

        assert isinstance(creative, CreativeAsset)
        assert len(package.creatives) == 1
        assert package.creatives[0].creative_id == "c1"
        # Internal field is preserved at runtime
        assert package.creatives[0].internal_id == "internal-123"  # type: ignore[attr-defined]

    def test_subclass_serialization_excludes_internal_fields(self):
        """Extended fields marked exclude=True are not serialized."""
        from pydantic import Field

        from adcp.types import CreativeAsset

        class ExtendedCreative(CreativeAsset):
            internal_id: str | None = Field(None, exclude=True)

        creative = ExtendedCreative(
            creative_id="c1",
            name="Test Creative",
            format_kind="image",
            assets={},
            internal_id="should-not-appear",
        )

        data = creative.model_dump(mode="json")
        assert "internal_id" not in data
        assert data["creative_id"] == "c1"

    def test_create_media_buy_accepts_extended_packages(self):
        """CreateMediaBuyRequest.packages accepts packages-item subclass instances."""
        from adcp.types.domains.media_buy.create_media_buy_request import Item
        from pydantic import Field

        from adcp.types import CreateMediaBuyRequest, PackageRequest

        # Create an extended package type, on the position's own class -- `Item`
        # at `#/anyOf/0/properties/packages/items` composes
        # `media-buy/package-request.json` and is a subclass of `PackageRequest`.
        # Only `anyOf/0` states `packages.items`: arms 1 and 2 do not, so this
        # node has ONE class and not one per request branch.
        class ExtendedPackage(Item):
            """Extended with internal tracking fields."""

            campaign_id: str | None = Field(None, exclude=True)

        package = ExtendedPackage(
            budget=1000.0,
            buyer_ref="ref123",
            pricing_option_id="opt1",
            product_id="prod1",
            campaign_id="internal-campaign-456",
        )
        assert isinstance(package, PackageRequest)

        # No cast() needed! The times are the document's own `format: date-time`
        # strings: the base selects its branch by applying the document, which
        # states `type: string` there and so refuses a `datetime` object.
        request = CreateMediaBuyRequest(
            idempotency_key="test-idempotency-key",
            account={"account_id": "acct-1"},
            brand={"domain": "example.com"},
            buyer_ref="buyer-ref",
            start_time="2026-05-01T00:00:00Z",
            end_time="2026-12-31T00:00:00Z",
            packages=[package],  # type: ignore[list-item]
        )

        assert len(request.packages) == 1
        assert request.packages[0].buyer_ref == "ref123"
        # Internal field is preserved at runtime
        assert request.packages[0].campaign_id == "internal-campaign-456"  # type: ignore[attr-defined]

    def test_update_packages_accepts_extended_creatives(self):
        """UpdateMediaBuyRequest PackageUpdate types accept extended CreativeAsset."""
        from pydantic import Field

        from adcp.types import PackageUpdate, V2CreativeCanonicalFormatKind

        class ExtendedCreative(V2CreativeCanonicalFormatKind):
            internal_id: str | None = Field(None, exclude=True)

        creative = ExtendedCreative(
            creative_id="c1",
            name="Test Creative",
            format_kind="image",
            assets={},
            internal_id="internal-123",
        )

        # No cast() needed!
        package_update = PackageUpdate(
            package_id="pkg1",
            creatives=[creative],  # type: ignore[list-item]
        )

        assert len(package_update.creatives) == 1
        assert package_update.creatives[0].creative_id == "c1"


class TestSerializationRoundtrip:
    """Test that coerced values serialize correctly."""

    def test_enum_list_serializes_as_strings(self):
        """Coerced enum list values serialize as string list in JSON."""
        req = ListCreativeFormatsRequest(asset_types=["image", "video"])
        data = req.model_dump(mode="json")
        assert data["asset_types"] == ["image", "video"]

    def test_context_serializes_correctly(self):
        """Coerced context dict serializes correctly."""
        req = ListCreativeFormatsRequest(context={"user_id": "123"})
        data = req.model_dump()
        assert data["context"] == {"user_id": "123"}

    def test_full_request_roundtrip(self):
        """Full request with coerced values can roundtrip through JSON."""
        req = ListCreativeFormatsRequest(
            asset_types=["image", "html"],
            context={"key": "value"},
            name_search="test",
        )
        json_str = req.model_dump_json()
        restored = ListCreativeFormatsRequest.model_validate_json(json_str)
        assert restored.asset_types == [AssetContentType.image, AssetContentType.html]
        assert restored.context == {"key": "value"}
        assert restored.name_search == "test"


class TestResponseTypeCoercion:
    """Test that response types accept flexible input types.

    These tests verify the ergonomics improvements from GitHub issue #105,
    which extends type coercion from request types to response types.
    """

    def test_list_creative_formats_response_accepts_dict_context(self):
        """ListCreativeFormatsResponse.context accepts dict."""
        # `core/format.json` is the v1 named-format DEFINITION and is
        # `deprecated: true` as a whole; the class the compiler derives from its
        # own description ("Legacy named-format definition") lives on the
        # document's module, `adcp.types.core`. `adcp.types.legacy` carries the
        # legacy REQUEST and RESPONSE roots, not this definition.
        from adcp.types.core import LegacyFormat as Format
        from adcp.types.legacy import (
            LegacyListCreativeFormatsResponse as ListCreativeFormatsResponse,
        )

        format_obj = Format(
            format_id={"agent_url": "https://example.com", "id": "banner-300x250"},
            name="Banner 300x250",
        )

        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = ListCreativeFormatsResponse(
            status="completed",
            formats=[format_obj],
            context={"request_id": "456"},
        )
        assert response.context == {"request_id": "456"}

    def test_list_creative_formats_response_accepts_format_subclass(self):
        """ListCreativeFormatsResponse.formats accepts Format subclass instances."""
        from pydantic import Field

        # `core/format.json` is the v1 named-format DEFINITION and is
        # `deprecated: true` as a whole; the class the compiler derives from its
        # own description ("Legacy named-format definition") lives on the
        # document's module, `adcp.types.core`. `adcp.types.legacy` carries the
        # legacy REQUEST and RESPONSE roots, not this definition.
        from adcp.types.core import LegacyFormat as Format
        from adcp.types.legacy import (
            LegacyListCreativeFormatsResponse as ListCreativeFormatsResponse,
        )

        class ExtendedFormat(Format):
            """Extended with internal tracking fields."""

            internal_id: str | None = Field(None, exclude=True)

        format_obj = ExtendedFormat(
            format_id={"agent_url": "https://example.com", "id": "banner-300x250"},
            name="Banner 300x250",
            internal_id="format-internal-123",
        )

        # No cast() needed!
        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = ListCreativeFormatsResponse(
            status="completed",
            formats=[format_obj],  # type: ignore[list-item]  # Ignoring due to Python list covariance limitation
        )

        assert len(response.formats) == 1
        assert response.formats[0].name == "Banner 300x250"
        # Internal field is preserved at runtime
        assert response.formats[0].internal_id == "format-internal-123"  # type: ignore[attr-defined]

    def test_create_media_buy_response_accepts_package_subclass(self):
        """CreateMediaBuySuccessResponse.packages accepts Package subclass instances."""
        from pydantic import Field

        from adcp.types import CreateMediaBuySuccessResponse, Package

        class ExtendedPackage(Package):
            """Extended with internal tracking fields."""

            campaign_id: str | None = Field(None, exclude=True)

        package = ExtendedPackage(
            package_id="pkg1",
            campaign_id="campaign-456",
        )

        # No cast() needed!
        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = CreateMediaBuySuccessResponse(
            status="completed",
            media_buy_id="mb1",
            buyer_ref="buyer-ref",
            packages=[package],  # type: ignore[list-item]  # Ignoring due to Python list covariance limitation
            confirmed_at="2026-05-27T12:00:00Z",
            revision=1,
        )

        assert len(response.packages) == 1
        assert response.packages[0].package_id == "pkg1"
        # Internal field is preserved at runtime
        assert response.packages[0].campaign_id == "campaign-456"  # type: ignore[attr-defined]

    def test_update_media_buy_response_accepts_package_subclasses(self):
        """UpdateMediaBuySuccessResponse package fields accept Package subclasses."""
        from pydantic import Field

        from adcp.types import Package, UpdateMediaBuySuccessResponse

        class ExtendedPackage(Package):
            """Extended with internal tracking fields."""

            campaign_id: str | None = Field(None, exclude=True)

        package = ExtendedPackage(
            package_id="pkg1",
            campaign_id="campaign-456",
        )

        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = UpdateMediaBuySuccessResponse(
            status="completed",
            media_buy_id="mb1",
            buyer_ref="buyer-ref",
            packages=[package],  # type: ignore[list-item]  # Ignoring due to Python list covariance limitation
            affected_packages=[package],
            revision=2,
        )

        assert response.packages is not None
        assert response.affected_packages is not None
        assert response.packages[0].package_id == "pkg1"
        assert response.affected_packages[0].package_id == "pkg1"
        assert response.packages[0].campaign_id == "campaign-456"  # type: ignore[attr-defined]
        assert (
            response.affected_packages[0].campaign_id == "campaign-456"  # type: ignore[attr-defined]
        )

    def test_update_media_buy_response_accepts_media_buy_status_string(self):
        """UpdateMediaBuySuccessResponse.media_buy_status accepts strings."""
        from adcp.types import MediaBuyStatus, UpdateMediaBuySuccessResponse

        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = UpdateMediaBuySuccessResponse(
            status="completed",
            media_buy_id="mb1",
            media_buy_status="active",
            revision=2,
        )

        assert response.media_buy_status == MediaBuyStatus.active

    def test_get_media_buy_delivery_response_accepts_dict_context(self):
        """GetMediaBuyDeliveryResponse.context accepts dict."""
        from datetime import datetime, timezone

        from adcp.types.domains.media_buy.get_media_buy_delivery_response import (
            MediaBuyDeliveriesItem,
        )

        from adcp.types import GetMediaBuyDeliveryResponse

        # Section 4's nested rule names an array element `<Property>Item`, so
        # the element of `media_buy_deliveries` is `MediaBuyDeliveriesItem`.
        delivery = MediaBuyDeliveriesItem(
            media_buy_id="mb1",
            status="active",
            by_package=[
                {
                    "package_id": "pkg1",
                    "currency": "USD",
                    "pricing_model": "cpm",
                    "rate": 10.0,
                    "impressions": 1000,
                    "spend": 10.0,
                }
            ],
            totals={"impressions": 1000, "spend": 10.0},
        )

        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = GetMediaBuyDeliveryResponse(
            status="completed",
            currency="USD",
            reporting_period={
                "start": datetime(2024, 1, 1, tzinfo=timezone.utc),
                "end": datetime(2024, 1, 31, tzinfo=timezone.utc),
            },
            media_buy_deliveries=[delivery],
            context={"request_id": "789"},
        )
        assert response.context == {"request_id": "789"}

    def test_response_serialization_roundtrip(self):
        """Response types with coerced values can roundtrip through JSON."""
        import json

        # `core/format.json` is the v1 named-format DEFINITION and is
        # `deprecated: true` as a whole; the class the compiler derives from its
        # own description ("Legacy named-format definition") lives on the
        # document's module, `adcp.types.core`. `adcp.types.legacy` carries the
        # legacy REQUEST and RESPONSE roots, not this definition.
        from adcp.types.core import LegacyFormat as Format
        from adcp.types.legacy import (
            LegacyListCreativeFormatsResponse as ListCreativeFormatsResponse,
        )

        format_obj = Format(
            format_id={"agent_url": "https://example.com", "id": "banner-300x250"},
            name="Banner 300x250",
        )

        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = ListCreativeFormatsResponse(
            status="completed",
            formats=[format_obj],
            context={"key": "value"},
        )

        json_str = json.dumps(response.model_dump(mode="json"))
        restored = ListCreativeFormatsResponse.model_validate_json(json_str)

        assert len(restored.formats) == 1
        assert restored.formats[0].name == "Banner 300x250"
        assert restored.context == {"key": "value"}

    def test_get_products_response_accepts_product_subclass(self):
        """GetProductsResponse.products accepts Product subclass instances."""
        from adcp.types.domains.core.product import DeliveryMeasurement
        from pydantic import Field

        # `product.pricing_options` items are `core/pricing-option.json`, whose
        # `oneOf/0` is a bare `$ref` to `pricing-options/cpm-option.json`, so
        # section 4 names that branch for its target's distinguishing
        # remainder: `PricingOptionCpm`, with `CPMPricingOption` as its second
        # base. `CpmPricingOption` names the TARGET document's own root, which
        # is a different class and satisfies no branch of the union.
        from adcp.types import DeliveryType, GetProductsResponse, PricingOptionCpm, Product

        class ExtendedProduct(Product):
            """Extended with internal tracking fields."""

            internal_sku: str | None = Field(None, exclude=True)

        product = ExtendedProduct(
            product_id="prod-123",
            name="Premium Display",
            description="A premium display product",
            delivery_type=DeliveryType.guaranteed,
            delivery_measurement=DeliveryMeasurement(provider="Test Provider"),
            format_options=[Format(format_kind="image", params={})],
            reporting_capabilities={
                "available_metrics": [],
                "available_reporting_frequencies": ["daily"],
                "date_range_support": "date_range",
                "expected_delay_minutes": 60,
                "supports_webhooks": False,
                "timezone": "UTC",
            },
            pricing_options=[
                PricingOptionCpm(
                    currency="USD",
                    pricing_option_id="opt-1",
                    fixed_price=5.0,
                    pricing_model="cpm",
                )
            ],
            publisher_properties=[{"publisher_domain": "example.com", "selection_type": "all"}],
            internal_sku="SKU-12345",
        )

        # No cast() needed!
        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        response = GetProductsResponse(
            status="completed",
            cache_scope="public",
            products=[product],  # type: ignore[list-item]  # Ignoring due to Python list covariance limitation
        )

        assert len(response.products) == 1
        assert response.products[0].product_id == "prod-123"
        # Internal field is preserved at runtime
        assert response.products[0].internal_sku == "SKU-12345"  # type: ignore[attr-defined]

    def test_response_errors_accepts_error_subclass(self):
        """Response types with errors field accept Error subclass instances."""
        # Import Error from core.error - the type used in ergonomic coercion
        # (adcp.types.Error exports a different Error from content_standards)
        from adcp.types.domains.core.error import Error as CoreError
        from pydantic import Field

        from adcp.types import GetProductsResponse

        class ExtendedError(CoreError):
            """Extended with internal tracking fields."""

            internal_trace_id: str | None = Field(None, exclude=True)

        error = ExtendedError(
            code="INVALID_REQUEST",
            message="Product ID is required",
            internal_trace_id="trace-abc-123",
        )

        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        # This construction passes a non-empty `errors[]`, which is the
        # envelope's own 'Failed task response with error details'.
        response = GetProductsResponse(
            status="failed",
            products=[],
            errors=[error],  # type: ignore[list-item]  # Ignoring due to Python list covariance limitation
        )

        assert len(response.errors) == 1
        assert response.errors[0].code == "INVALID_REQUEST"
        # Internal field is preserved at runtime
        assert response.errors[0].internal_trace_id == "trace-abc-123"  # type: ignore[attr-defined]
