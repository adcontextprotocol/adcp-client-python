"""Tests for backward compatibility aliases.

Validates that deprecated type names still import and resolve to the correct
new types. This is the core safety net for the schema sync — consumers using
old names must not get ImportError or silently wrong types.
"""

from __future__ import annotations


class TestPricingTypeRenames:
    """Upstream merged auction/fixed variants into single types."""

    def test_cpm_auction_imports_from_adcp(self):
        from adcp import CpmAuctionPricingOption, CpmPricingOption

        assert CpmAuctionPricingOption is CpmPricingOption

    def test_cpm_fixed_rate_imports_from_adcp(self):
        from adcp import CpmFixedRatePricingOption, CpmPricingOption

        assert CpmFixedRatePricingOption is CpmPricingOption

    def test_vcpm_auction_imports_from_adcp(self):
        from adcp import VcpmAuctionPricingOption, VcpmPricingOption

        assert VcpmAuctionPricingOption is VcpmPricingOption

    def test_vcpm_fixed_rate_imports_from_adcp(self):
        from adcp import VcpmFixedRatePricingOption, VcpmPricingOption

        assert VcpmFixedRatePricingOption is VcpmPricingOption

    def test_cpm_auction_imports_from_types(self):
        from adcp.types import CpmAuctionPricingOption, CpmPricingOption

        assert CpmAuctionPricingOption is CpmPricingOption

    def test_vcpm_auction_imports_from_types(self):
        from adcp.types import VcpmAuctionPricingOption, VcpmPricingOption

        assert VcpmAuctionPricingOption is VcpmPricingOption


class TestActivationKeyRenames:
    """Upstream renamed property_id/property_tag to segment_id/key_value."""

    def test_property_id_activation_key_imports(self):
        from adcp import PropertyIdActivationKey, SegmentIdActivationKey

        assert PropertyIdActivationKey is SegmentIdActivationKey

    def test_property_tag_activation_key_imports(self):
        from adcp import KeyValueActivationKey, PropertyTagActivationKey

        assert PropertyTagActivationKey is KeyValueActivationKey

    def test_property_id_imports_from_types(self):
        from adcp.types import PropertyIdActivationKey, SegmentIdActivationKey

        assert PropertyIdActivationKey is SegmentIdActivationKey

    def test_property_tag_imports_from_types(self):
        from adcp.types import KeyValueActivationKey, PropertyTagActivationKey

        assert PropertyTagActivationKey is KeyValueActivationKey


class TestPreviewAliasRenames:
    """PreviewCreativeRequest collapsed into a single class with a request_type
    enum; the per-mode Request aliases (Format/Manifest/Static/Interactive, Single/
    Batch/Variant) are no longer distinct types and their aliases were removed.
    The remaining response aliases are exposed only through the explicit
    legacy surface."""

    def test_preview_creative_static_response(self):
        from adcp import LegacyPreviewCreativeResponse1, LegacyPreviewCreativeSingleResponse

        assert LegacyPreviewCreativeSingleResponse is LegacyPreviewCreativeResponse1

    def test_preview_creative_interactive_response(self):
        from adcp import LegacyPreviewCreativeBatchResponse, LegacyPreviewCreativeResponse2

        assert LegacyPreviewCreativeBatchResponse is LegacyPreviewCreativeResponse2


class TestStatusTypeBackwardCompat:
    """`Status` is DECLINED as a flat word; the delivery statuses keep their path."""

    def test_the_bare_word_status_is_declined_and_says_so(self):
        """Three documents state a `Status`, so the flat namespace binds none of them.

        `adcp.types._surface._flat` states the rule in its own docstring: "A word
        more than one domain publishes is DECLINED rather than resolved to a
        winner ... picking one would hand a consumer a class whose document they
        did not name." The decline is recorded with its candidates, so the answer
        to `from adcp.types import Status` is the candidate list and not a guess.

        **AND IT IS THE DERIVED SURFACE THAT DECLINES, NOT THE COMPATIBILITY ONE --
        WHICH IS WHAT STOOD HERE WRONG.** This clause used to end
        `with pytest.raises(ImportError): from adcp.types import Status`, and it
        also said that `Status is MediaBuyDeliveryStatus` was "the previous
        generator's resolution of exactly this collision". Both readings are
        refuted by the adapter table, `survey/adapter-surface-9.6.1.tsv` row 907:

            adcp.types  Status  BOUND  word+identity  enum
              media_buy.get_media_buy_delivery_response
              -> adcp.types._schemas.media_buy.media_buy_delivery_webhook_result.Status

        **Upstream 9.6.1 publishes `adcp.types.Status` itself**, meaning the
        delivery status, and row 621 publishes `MediaBuyDeliveryStatus` for the same
        target -- so `Status is MediaBuyDeliveryStatus` is upstream's own pair
        reaching one class of ours, which is §4's "One class per SUBJECT, not per
        position" working, and the owner's mapping ruling requires the row: *"if we
        do not need twenty-one classes to represent the same thing and our emission
        right now is correct, then we just map the old classes to whatever is
        equivalent today."*

        So the two surfaces are DIFFERENT subjects and both are right. The DERIVED
        flat surface declines the word, because three documents state a `Status` and
        picking one would hand a consumer a document they did not name --
        `_flat.Status` does not exist. The COMPATIBILITY layer binds upstream's
        `Status` to the subject upstream meant. A clause asserting `ImportError` was
        grading the compatibility layer against the derived surface's rule.

        **AND THIS WAS HIDDEN BEHIND A STALE SPELLING.** The clause died at the
        candidate tuple below before it ever reached the import, so fixing the pin
        is what exposed it -- the one case where a re-pin is not bookkeeping.

        **THE SECOND CANDIDATE'S SPELLING IS NOT THE SUBJECT, which is why this
        clause pins both.** It read
        `media_buy.get_products_response.RefinementAppliedItemRequestStatus` and the
        table now says `media_buy.get_products_response.RequestStatus`: §4's
        collision rule lengthens a leaf word only where two claimants want it, and
        nothing else in that module claims `RequestStatus` any more, so the prefix
        came off. The owner ruled on 2026-11-25 that leaf-scoped spelling is
        **"correct as emitted"**, so the shortening is the decision working and the
        pin was the stale side.

        A clause that pins only a spelling goes stale on every correct rename, so
        the DOCUMENT and the enum's own members are asserted beside it. Those are
        the subject, and they do not move when §4 re-spells the word.
        """
        import adcp.types._surface._flat as flat
        from adcp.types.media_buy import RequestStatus

        assert flat.__adcp_alias_declined__["Status"] == (
            "governance.sync_plans_response.PlansItemStatus",
            "media_buy.get_products_response.RequestStatus",
            "sponsored_intelligence.si_sponsored_context_receipt.HostReceiptStatus",
        )
        # The SUBJECT behind the re-spelled candidate, so a later rename reddens the
        # pin above without this clause losing what the word was ever about.
        assert RequestStatus.__module__ == (
            "adcp.types._schemas.media_buy.get_products_response"
        )
        assert [member.name for member in RequestStatus] == ["APPLIED", "PARTIAL", "UNABLE"]

        # The DERIVED surface declines it: the word resolves to nothing there.
        assert not hasattr(flat, "Status")
        # The COMPATIBILITY layer binds upstream's own `Status`, to the subject
        # upstream meant -- and to the same class as upstream's second spelling for
        # it, which is what "one class per subject" means on the consumer side.
        from adcp.types import MediaBuyDeliveryStatus, Status

        assert Status is MediaBuyDeliveryStatus
        assert Status.__module__ == (
            "adcp.types._schemas.media_buy.media_buy_delivery_webhook_result"
        )
        # And it is NONE of the three declined candidates -- a fourth class, which is
        # why the decline above says nothing about this binding either way.
        assert Status is not RequestStatus

    def test_the_delivery_status_enum_accepts_its_delivery_values(self):
        """The subject the old flat word meant, reached at its own domain path."""
        from adcp.types.media_buy import (
            MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItemStatus as DeliveryStatus,
        )

        for value in ["pending", "active", "paused", "completed", "failed"]:
            assert DeliveryStatus(value).value == value


class TestCatalogGroupBinding:
    """CatalogFieldBinding1 should have a semantic alias."""

    def test_catalog_group_binding_imports(self):
        from adcp.types import CatalogGroupBinding

        assert CatalogGroupBinding is not None

    def test_catalog_group_binding_is_correct_type(self):
        from adcp.types import CatalogGroupBinding
        from adcp.types._generated import CatalogFieldBinding1

        assert CatalogGroupBinding is CatalogFieldBinding1

    def test_catalog_group_binding_has_correct_kind(self):
        from adcp.types import CatalogGroupBinding

        assert "kind" in CatalogGroupBinding.__annotations__


class TestBrandIdentity:
    """Private generated Brand imports have a collision-safe public target."""

    def test_brand_identity_is_one_object_at_its_one_domain_path(self):
        """`brand.json#/definitions/brand` has ONE public path, and two alias words.

        §1: "There is one import path per class, and never a second way to reach
        the same class. ... The one path is the domain surface's." That path is
        `adcp.types.brand.BrandDiscoveryBrand`. `BrandIdentity` is reading 10's
        alias word for it and resolves at the flat compatibility namespace only;
        `adcp.types.buyer` publishes no such name, because the class's declaring
        position is not in that domain.

        **THIS CLAUSE IS CORRECTLY RED AND MUST NOT BE RE-PINNED.** Measured
        2026-11-26: `adcp.types.buyer.__all__` names `BrandIdentity`, it is the same
        object as `adcp.types.brand.BrandDiscoveryBrand`, and the three control
        words `CatalogGroupBinding`, `PlansItemStatus` and `HostReceiptStatus` are
        absent from that module -- so the domain facade is not falling through to
        the flat namespace and `buyer` is deliberately publishing the alias word.

        §1 forbids exactly this, in bold capitals: *"**"ONCE" MEANS ONE NAME ON THE
        WHOLE SURFACE, NOT ONE PER DOMAIN.** An object reachable at two domain paths
        violates this rule even though both names are legitimate derivations: the
        two spellings sit in different domains, and a reader comparing them has no
        way to know they are one object."* And `docs/plan/alias-layer.md` §4 states
        the carve-out the alias layer gets and its condition -- CONFINEMENT: *"the
        compat module exports the second spelling, and the domain surface does
        not."* A domain `__all__` carrying the alias word is the one shape the
        carve-out excludes.

        **IT IS ONE OF 66, AND THE 66 ARE UNDECLARED.** Over the fourteen domain
        modules, **66 objects are reachable at more than one domain path across 263
        bindings** -- `_schemas.core.account` at `core.Account`, `seller.Account`
        AND `seller.CoreAccount`; `_schemas.brand.acquire_rights_request` at
        `brand.AcquireRightsRequest` and `buyer.AcquireRightsRequest`. Neither
        `docs/plan/unimplemented.md` nor §2's decision index carries a row for it,
        so this is a gap and not a decision: A-3 is the EXPORT half of the one-path
        rule and A-4 is the 56 names four modules bind to two classes each, and the
        cross-domain duplication is neither.

        So the repair is in the SURFACE, not here. Re-pinning this to
        `assert hasattr(buyer, "BrandIdentity")` would convert the only gate that
        sees the 66 into a record of them.

        **THE REPAIR ARRIVED** (u1vy, 2026-12-01): the writer confines at write time
        (``survey/adapter_surface.py``'s ``COMPAT_ROOTS``), so a second spelling is served
        at a reserved compat root and nowhere a reader could take for a domain.  Upstream's
        ``buyer`` and ``seller`` modules were upstream's own hand-written curated partial
        surfaces -- every name a cross-domain convenience -- so the writer RETIRED them
        rather than rewrite them as modules exporting nothing, and the owner's ruling
        (thread 95, 2026-12-01) settled the shape: gone is gone -- no emission, no tests,
        no imports, and not a test that they do not exist.  The general rule is gated by
        ``tests/test_one_name_one_path.py``, which walks every domain-shaped seat the
        tree itself states and reddens on any object at two of them, so a module that
        came back joins the population by existing rather than by being named here.
        """
        from adcp import BrandIdentity as RootBrandIdentity
        from adcp.types import BrandIdentity
        from adcp.types.brand import BrandDiscoveryBrand
        from adcp.types.domains.brand import Brand

        assert RootBrandIdentity is BrandIdentity is BrandDiscoveryBrand is Brand

    def test_brand_identity_preserves_brand_json_shape(self):
        from adcp.types import BrandIdentity

        brand = BrandIdentity(id="acme", names=[{"en": "Acme"}])
        # A scalar root and a mapping root are their own Python values here --
        # §4 compiles both to an alias, so neither carries a `.root` wrapper.
        # Upstream asserted `brand.id.root` and `brand.names[0].root`; measured
        # here, `hasattr(brand.id, "root")` is False and the value IS the `str`.
        assert brand.id == "acme"
        assert brand.names[0] == {"en": "Acme"}
        # 30 is the DOCUMENT's count at the pinned bundle, which is upstream's
        # figure and not ours: `brand.json#/definitions/brand` states 30
        # properties at 3.3 and 29 at 3.2, the one added being `prohibited_terms`
        # (0 occurrences in `schemas/cache/3.2/brand.json`, 2 in 3.3). The count
        # is kept at the document's because the clause below enumerates all 30 by
        # name, so the two would otherwise contradict each other in one file.
        assert len(BrandIdentity.model_fields) == 30

    def test_brand_identity_field_contract_and_collision_separation(self):
        from adcp.types import BrandIdentity
        from adcp.types.domains.protocol.get_adcp_capabilities_response import (
            Brand as CapabilitiesBrand,
        )

        assert BrandIdentity is not CapabilitiesBrand
        assert tuple(BrandIdentity.model_fields) == (
            "id",
            "url",
            "identity_relying_parties",
            "names",
            "keller_type",
            "parent_brand",
            "description",
            "industries",
            "target_audience",
            "logos",
            "colors",
            "fonts",
            "tone",
            "prohibited_terms",
            "tagline",
            "assets",
            "properties",
            "product_catalog",
            "privacy_policy_url",
            "data_subject_contestation",
            "disclaimers",
            "trademarks",
            "voice_synthesis",
            "avatar",
            "visual_guidelines",
            "agents",
            "brand_agent",
            "rights_agent",
            "contact",
            "collections",
        )


class TestAllBackwardCompatInAll:
    """All backward-compat aliases must appear in __all__."""

    def test_all_compat_aliases_in_types_all(self):
        import adcp.types

        compat_aliases = [
            "CpmAuctionPricingOption",
            "CpmFixedRatePricingOption",
            "VcpmAuctionPricingOption",
            "VcpmFixedRatePricingOption",
            "PropertyIdActivationKey",
            "PropertyTagActivationKey",
        ]
        for alias in compat_aliases:
            assert alias in adcp.types.__all__, f"{alias} missing from types.__all__"

    def test_all_compat_aliases_in_adcp_all(self):
        import adcp

        compat_aliases = [
            "CpmAuctionPricingOption",
            "CpmFixedRatePricingOption",
            "VcpmAuctionPricingOption",
            "VcpmFixedRatePricingOption",
            "PropertyIdActivationKey",
            "PropertyTagActivationKey",
        ]
        for alias in compat_aliases:
            assert alias in adcp.__all__, f"{alias} missing from adcp.__all__"
