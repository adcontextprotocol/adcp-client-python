"""Tests for semantic type aliases.

Validates that:
1. All aliases import successfully
2. Aliases point to the correct generated types
3. Aliases can be used for type checking
"""

from __future__ import annotations

# Test that all aliases can be imported from the main package
from adcp import (
    ActivateSignalErrorResponse,
    ActivateSignalSuccessResponse,
    BothPreviewRender,
    CreateMediaBuyErrorResponse,
    CreateMediaBuySuccessResponse,
    HtmlPreviewRender,
    InlineDaastAsset,
    InlineVastAsset,
    LegacyBuildCreativeErrorResponse,
    LegacyBuildCreativeSubmittedResponse,
    LegacyBuildCreativeSuccessResponse,
    SyncAudiencesSubmittedResponse,
    SyncCatalogsSubmittedResponse,
    SyncCreativesSubmittedResponse,
    UrlDaastAsset,
    UrlPreviewRender,
    UrlVastAsset,
)

# Test that generated types still exist
from adcp.types._generated import (
    ActivateSignalResponse1,
    ActivateSignalResponse2,
    BuildCreativeResponse1,
    BuildCreativeResponse2,
    BuildCreativeResponse6,
    CreateMediaBuyResponse1,
    CreateMediaBuyResponse2,
    SyncAudiencesResponse3,
    SyncCatalogsResponse3,
    SyncCreativesResponse3,
)

# Test that aliases can also be imported from the aliases module
from adcp.types.aliases import (
    ActivateSignalErrorResponse as AliasActivateSignalErrorResponse,
)
from adcp.types.aliases import (
    ActivateSignalSuccessResponse as AliasActivateSignalSuccessResponse,
)
from adcp.types.aliases import (
    CreateMediaBuyErrorResponse as AliasCreateMediaBuyErrorResponse,
)
from adcp.types.aliases import (
    CreateMediaBuySuccessResponse as AliasCreateMediaBuySuccessResponse,
)


def test_aliases_import():
    """Test that all aliases can be imported without errors."""
    # If we got here, the imports succeeded
    assert True


def test_aliases_point_to_correct_types():
    """Test that aliases point to the correct generated types."""
    # Response aliases
    assert ActivateSignalSuccessResponse is ActivateSignalResponse1
    assert ActivateSignalErrorResponse is ActivateSignalResponse2
    assert LegacyBuildCreativeSuccessResponse is BuildCreativeResponse1
    assert LegacyBuildCreativeErrorResponse is BuildCreativeResponse2
    assert LegacyBuildCreativeSubmittedResponse is BuildCreativeResponse6
    assert CreateMediaBuySuccessResponse is CreateMediaBuyResponse1
    assert CreateMediaBuyErrorResponse is CreateMediaBuyResponse2
    assert SyncAudiencesSubmittedResponse is SyncAudiencesResponse3
    assert SyncCatalogsSubmittedResponse is SyncCatalogsResponse3
    assert SyncCreativesSubmittedResponse is SyncCreativesResponse3


def test_aliases_from_main_module_match_aliases_module():
    """Test that aliases from main module match those from aliases module."""
    assert ActivateSignalSuccessResponse is AliasActivateSignalSuccessResponse
    assert ActivateSignalErrorResponse is AliasActivateSignalErrorResponse
    assert CreateMediaBuySuccessResponse is AliasCreateMediaBuySuccessResponse
    assert CreateMediaBuyErrorResponse is AliasCreateMediaBuyErrorResponse


def test_aliases_have_docstrings():
    """Test that aliases module has helpful docstrings.

    Note: Type aliases don't preserve docstrings in Python, so we check
    that the module itself has documentation explaining the aliases.
    """
    import adcp.types.aliases as aliases_module

    # Module should have documentation, and it should say what an alias IS --
    # the module is generated and its own docstring states the rule rather than
    # using the word "semantic", which nothing in this surface is named for.
    assert aliases_module.__doc__ is not None
    assert "alias" in aliases_module.__doc__.lower()
    assert "an alias is a name and never a second type" in aliases_module.__doc__.lower()


def test_semantic_names_are_meaningful():
    """Test that semantic names convey more meaning than generated names."""
    # The semantic name should be more descriptive
    semantic_name = "CreateMediaBuySuccessResponse"
    generated_name = "CreateMediaBuyResponse1"

    # Semantic names include "Success" or "Error" to indicate the outcome
    assert "Success" in semantic_name or "Error" in semantic_name
    # Generated names just have numbers
    assert generated_name.endswith("1") or generated_name.endswith("2")


def test_all_response_aliases_exported():
    """Test that all expected response type aliases are exported."""
    expected_aliases = [
        # Activate signal
        "ActivateSignalSuccessResponse",
        "ActivateSignalErrorResponse",
        # Create media buy
        "CreateMediaBuySuccessResponse",
        "CreateMediaBuyErrorResponse",
        # Performance feedback
        "ProvidePerformanceFeedbackSuccessResponse",
        "ProvidePerformanceFeedbackErrorResponse",
        # Sync creatives
        "SyncCreativesSuccessResponse",
        "SyncCreativesErrorResponse",
        "SyncCreativesSubmittedResponse",
        # Sync catalogs
        "SyncCatalogsSubmittedResponse",
        # Sync audiences
        "SyncAudiencesSubmittedResponse",
    ]

    # Upstream's own published spellings live in `adcp.types.legacy_names`,
    # which binds one of their words per POSITION to the one class the compiler
    # emits per SUBJECT. `adcp.types.legacy` is a different module -- upstream's
    # `adcp.types.legacy` re-served -- and carries the legacy request and
    # response roots rather than these per-branch words.
    expected_upstream_names = [
        # Build creative
        "LegacyBuildCreativeSuccessResponse",
        "LegacyBuildCreativeErrorResponse",
        "LegacyBuildCreativeSubmittedResponse",
        # Update media buy
        "UpdateMediaBuySuccessResponse",
        "UpdateMediaBuyErrorResponse",
    ]

    import adcp.types.aliases as aliases_module
    import adcp.types.legacy_names as legacy_names_module

    for alias in expected_aliases:
        assert hasattr(aliases_module, alias), f"Missing alias: {alias}"
        assert alias in aliases_module.__all__, f"Alias not in __all__: {alias}"

    for name in expected_upstream_names:
        assert hasattr(legacy_names_module, name), f"Missing alias: {name}"
        assert name in legacy_names_module.__all__, f"Alias not in __all__: {name}"


def test_all_request_aliases_exported():
    """Test that all expected request type aliases are exported.

    PreviewCreativeRequest collapsed to a single class with a request_type
    enum in ADCP 3.0 — the per-mode Request aliases were removed.
    """
    expected_aliases = [
        "UpdateMediaBuyPackagesRequest",
        "UpdateMediaBuyPropertiesRequest",
    ]

    import adcp.types.aliases as aliases_module

    for alias in expected_aliases:
        assert hasattr(aliases_module, alias), f"Missing alias: {alias}"
        assert alias in aliases_module.__all__, f"Alias not in __all__: {alias}"


def test_all_activation_key_aliases_exported():
    """Test that activation key aliases are exported from the public API."""
    import adcp.types.aliases as aliases_module

    expected_aliases = [
        "SegmentIdActivationKey",
        "KeyValueActivationKey",
    ]
    for alias in expected_aliases:
        assert hasattr(aliases_module, alias), f"Missing alias: {alias}"
        assert alias in aliases_module.__all__, f"Alias not in __all__: {alias}"


def test_all_preview_render_aliases_exported():
    """Test that all preview render aliases are exported."""
    # Semantic aliases based on the output_format discriminator
    expected_aliases = [
        "UrlPreviewRender",
        "HtmlPreviewRender",
        "BothPreviewRender",
    ]

    # Upstream's own published spellings, in `adcp.types.legacy_names`;
    # `adcp.types.legacy` is the re-served upstream module and carries the
    # response ROOT rather than these per-branch words.
    expected_upstream_names = [
        "LegacyPreviewCreativeSingleResponse",
        "LegacyPreviewCreativeBatchResponse",
        "LegacyPreviewCreativeVariantResponse",
    ]

    import adcp.types.aliases as aliases_module
    import adcp.types.legacy_names as legacy_names_module

    for alias in expected_aliases:
        assert hasattr(aliases_module, alias), f"Missing alias: {alias}"
        assert alias in aliases_module.__all__, f"Alias not in __all__: {alias}"

    for name in expected_upstream_names:
        assert hasattr(legacy_names_module, name), f"Missing alias: {name}"
        assert name in legacy_names_module.__all__, f"Alias not in __all__: {name}"


def test_all_asset_type_aliases_exported():
    """Test that all asset type aliases are exported."""
    expected_aliases = [
        # VAST assets
        "UrlVastAsset",
        "InlineVastAsset",
        # DAAST assets
        "UrlDaastAsset",
        "InlineDaastAsset",
    ]

    import adcp.types.aliases as aliases_module

    for alias in expected_aliases:
        assert hasattr(aliases_module, alias), f"Missing alias: {alias}"
        assert alias in aliases_module.__all__, f"Alias not in __all__: {alias}"


def test_discriminated_union_aliases_point_to_correct_types():
    """Test that discriminated union aliases point to the correct generated types.

    Section 4 emits no positional name, so `VastAsset1`, `DaastAsset1` and
    `PreviewRender1` have no node behind them -- a caller had to count a
    document's branches to learn which was which. Each branch is now named for
    the `const` it pins, on its OWN document's module: `core/assets/vast-asset.json`
    and `core/assets/daast-asset.json` rather than `core/assets/asset-union.json`,
    which only references them.
    """
    from adcp.types.domains.core.assets.daast_asset import DAASTAssetInline, DAASTAssetUrl
    from adcp.types.domains.core.assets.vast_asset import VASTAssetInline, VASTAssetUrl
    # LEAF-SCOPED, so the branch words are the `const` each one pins and nothing more:
    # `creative/preview-render.json`'s three branches are `Url`, `Html` and `Both` on that
    # document's own module.  None of the three collides -- `Both` is declared only there --
    # so section 4 had no reason to lengthen any of them, and the aliases below are what
    # carry the longer public spelling.
    from adcp.types.domains.creative.preview_render import Both, Html, Url

    # Preview renders - point to specific branches discriminated by output_format
    assert UrlPreviewRender is Url  # output_format='url'
    assert HtmlPreviewRender is Html  # output_format='html'
    assert BothPreviewRender is Both  # output_format='both'

    # VAST assets
    assert UrlVastAsset is VASTAssetUrl
    assert InlineVastAsset is VASTAssetInline

    # DAAST assets
    assert UrlDaastAsset is DAASTAssetUrl
    assert InlineDaastAsset is DAASTAssetInline


def test_semantic_aliases_can_be_imported_from_main_package():
    """Test that new semantic aliases can be imported from the main adcp package."""
    from adcp import (
        BothPreviewRender as MainBothPreviewRender,
    )
    from adcp import (
        HtmlPreviewRender as MainHtmlPreviewRender,
    )
    from adcp import (
        InlineDaastAsset as MainInlineDaastAsset,
    )
    from adcp import (
        InlineVastAsset as MainInlineVastAsset,
    )
    from adcp import (
        UrlDaastAsset as MainUrlDaastAsset,
    )
    from adcp import (
        UrlPreviewRender as MainUrlPreviewRender,
    )
    from adcp import (
        UrlVastAsset as MainUrlVastAsset,
    )

    # Verify they match the aliases module exports
    assert MainUrlPreviewRender is UrlPreviewRender
    assert MainHtmlPreviewRender is HtmlPreviewRender
    assert MainBothPreviewRender is BothPreviewRender
    assert MainUrlVastAsset is UrlVastAsset
    assert MainInlineVastAsset is InlineVastAsset
    assert MainUrlDaastAsset is UrlDaastAsset
    assert MainInlineDaastAsset is InlineDaastAsset


def test_stable_package_export_is_full_package():
    """Test that types/__init__.py exports the Package as Package."""
    from adcp.types import Package as StablePackage

    # Stable Package should be the full package. Read ``model_fields``, not
    # ``__annotations__``: a class's ``__annotations__`` holds only its OWN
    # annotations, so it answered this question only while the canonical
    # Package was a copy that re-declared every inherited field. It is a real
    # subclass of the generated wire model now, declares nothing of its own,
    # and ``model_fields`` is the pydantic truth that includes what it inherits.
    stable_fields = set(StablePackage.model_fields)
    assert (
        len(stable_fields) >= 13
    ), f"Stable Package should have at least 13 fields, got {len(stable_fields)}"
    assert "budget" in stable_fields
    assert "pricing_option_id" in stable_fields
    assert "product_id" in stable_fields


def test_publisher_properties_aliases_imports():
    """Test that PublisherProperties aliases can be imported."""
    from adcp import (
        PropertyId,
        PropertyTag,
        PublisherPropertiesAll,
        PublisherPropertiesById,
        PublisherPropertiesByTag,
    )
    from adcp.types.aliases import (
        PropertyId as AliasPropertyId,
    )
    from adcp.types.aliases import (
        PropertyTag as AliasPropertyTag,
    )
    from adcp.types.aliases import (
        PublisherPropertiesAll as AliasPublisherPropertiesAll,
    )
    from adcp.types.aliases import (
        PublisherPropertiesById as AliasPublisherPropertiesById,
    )
    from adcp.types.aliases import (
        PublisherPropertiesByTag as AliasPublisherPropertiesByTag,
    )

    # Verify all import paths work
    assert PropertyId is AliasPropertyId
    assert PropertyTag is AliasPropertyTag
    assert PublisherPropertiesAll is AliasPublisherPropertiesAll
    assert PublisherPropertiesById is AliasPublisherPropertiesById
    assert PublisherPropertiesByTag is AliasPublisherPropertiesByTag


def test_publisher_properties_aliases_point_to_correct_types():
    """Test that PublisherProperties aliases point to the correct generated types."""
    from adcp import PublisherPropertiesAll, PublisherPropertiesById, PublisherPropertiesByTag
    from adcp.types._generated import (
        PublisherPropertySelector1,
        PublisherPropertySelector2,
        PublisherPropertySelector3,
    )

    # Verify aliases point to correct types (from shared publisher_property_selector module)
    assert PublisherPropertiesAll is PublisherPropertySelector1
    assert PublisherPropertiesById is PublisherPropertySelector2
    assert PublisherPropertiesByTag is PublisherPropertySelector3

    # Verify they're different types
    assert PublisherPropertiesAll is not PublisherPropertiesById
    assert PublisherPropertiesAll is not PublisherPropertiesByTag
    assert PublisherPropertiesById is not PublisherPropertiesByTag


def test_publisher_properties_aliases_have_correct_discriminators():
    """Test that PublisherProperties aliases have the correct discriminator values."""
    from adcp import PublisherPropertiesAll, PublisherPropertiesById, PublisherPropertiesByTag

    # Verify the annotations contain selection_type discriminator field
    assert "selection_type" in PublisherPropertiesAll.__annotations__
    assert "selection_type" in PublisherPropertiesById.__annotations__
    assert "selection_type" in PublisherPropertiesByTag.__annotations__


def test_publisher_properties_aliases_can_instantiate():
    """Test that PublisherProperties aliases can be used to create instances."""
    from adcp import (
        PublisherPropertiesAll,
        PublisherPropertiesById,
        PublisherPropertiesByTag,
    )

    # Create PublisherPropertiesAll
    props_all = PublisherPropertiesAll(publisher_domain="example.com", selection_type="all")
    assert props_all.publisher_domain == "example.com"
    assert props_all.selection_type == "all"

    # Create PublisherPropertiesById
    # Note: property_ids should be plain strings (PropertyId is a constrained string type)
    props_by_id = PublisherPropertiesById(
        publisher_domain="example.com",
        selection_type="by_id",
        property_ids=["homepage", "sports"],
    )
    assert props_by_id.publisher_domain == "example.com"
    assert props_by_id.selection_type == "by_id"
    assert len(props_by_id.property_ids) == 2

    # Create PublisherPropertiesByTag
    # Note: property_tags should be plain strings (PropertyTag is a constrained string type)
    props_by_tag = PublisherPropertiesByTag(
        publisher_domain="example.com",
        selection_type="by_tag",
        property_tags=["premium", "video"],
    )
    assert props_by_tag.publisher_domain == "example.com"
    assert props_by_tag.selection_type == "by_tag"
    assert len(props_by_tag.property_tags) == 2


def test_publisher_properties_aliases_in_exports():
    """Test that PublisherProperties aliases are properly exported."""
    import adcp
    import adcp.types.aliases as aliases_module

    # Check main package exports
    assert hasattr(adcp, "PropertyId")
    assert hasattr(adcp, "PropertyTag")
    assert hasattr(adcp, "PublisherPropertiesAll")
    assert hasattr(adcp, "PublisherPropertiesById")
    assert hasattr(adcp, "PublisherPropertiesByTag")

    assert "PropertyId" in adcp.__all__
    assert "PropertyTag" in adcp.__all__
    assert "PublisherPropertiesAll" in adcp.__all__
    assert "PublisherPropertiesById" in adcp.__all__
    assert "PublisherPropertiesByTag" in adcp.__all__

    # Check aliases module exports
    assert hasattr(aliases_module, "PropertyId")
    assert hasattr(aliases_module, "PropertyTag")
    assert hasattr(aliases_module, "PublisherPropertiesAll")
    assert hasattr(aliases_module, "PublisherPropertiesById")
    assert hasattr(aliases_module, "PublisherPropertiesByTag")

    assert "PropertyId" in aliases_module.__all__
    assert "PropertyTag" in aliases_module.__all__
    assert "PublisherPropertiesAll" in aliases_module.__all__
    assert "PublisherPropertiesById" in aliases_module.__all__
    assert "PublisherPropertiesByTag" in aliases_module.__all__


def test_property_id_and_tag_are_constrained_strings():
    """Test that core PropertyId and PropertyTag are properly constrained string types.

    Note: PropertyId is defined in both core/property_id.json and content_standards/artifact.json
    with different structures. The core PropertyId is a scalar string schema while the artifact
    PropertyId is an object type. This test verifies the core types from their original modules.

    Both scalar schemas are ANNOTATED ALIASES over ``str`` rather than ``RootModel``
    wrappers, so a value compares and hashes as its wire text — see #1277. An alias
    is not a class, so calling it is calling ``str`` and enforces nothing; the
    module's own ``strict_validate`` is what applies the document, and it is the
    entry point for a type that has no class to carry the method.
    """
    import pytest

    # Import directly from the core modules to avoid collision
    from adcp.types.domains.core import property_id as property_id_module
    from adcp.types.domains.core import property_tag as property_tag_module
    from pydantic import ValidationError

    # Create valid PropertyId and PropertyTag through each document's own half
    prop_id = property_id_module.strict_validate("my_property_id")
    prop_tag = property_tag_module.strict_validate("premium")

    # Each is its wire value
    assert prop_id == "my_property_id"
    assert prop_tag == "premium"
    assert isinstance(prop_id, str)
    assert isinstance(prop_tag, str)

    # And the pattern is applied there
    with pytest.raises(ValidationError) as excinfo:
        property_tag_module.strict_validate("Not A Tag")
    assert excinfo.value.errors()[0]["type"] == "pattern"

    # Neither is a class at all, so neither is a RootModel wrapper
    assert not isinstance(property_id_module.PropertyId, type)
    assert not isinstance(property_tag_module.PropertyTag, type)

    # They are separate aliases over two separate documents
    assert property_id_module.PropertyId is not property_tag_module.PropertyTag
    assert property_id_module.__adcp_schema__ != property_tag_module.__adcp_schema__


def test_deployment_aliases_imports():
    """Test that Deployment aliases can be imported."""
    from adcp import AgentDeployment, PlatformDeployment
    from adcp.types.aliases import AgentDeployment as AliasAgentDeployment
    from adcp.types.aliases import PlatformDeployment as AliasPlatformDeployment

    # Verify all import paths work
    assert PlatformDeployment is AliasPlatformDeployment
    assert AgentDeployment is AliasAgentDeployment


def test_deployment_aliases_point_to_correct_types():
    """Test that Deployment aliases point to the correct generated types."""
    from adcp import AgentDeployment, PlatformDeployment
    from adcp.types._generated import Deployment1, Deployment2

    # Verify aliases point to correct types
    assert PlatformDeployment is Deployment1
    assert AgentDeployment is Deployment2

    # Verify they're different types
    assert PlatformDeployment is not AgentDeployment


def test_deployment_aliases_can_instantiate():
    """Test that Deployment aliases can be used to create instances."""

    from adcp import AgentDeployment, PlatformDeployment

    # Create PlatformDeployment
    platform_deployment = PlatformDeployment(
        type="platform", platform="the-trade-desk", is_live=True
    )
    assert platform_deployment.type == "platform"
    assert platform_deployment.platform == "the-trade-desk"
    assert platform_deployment.is_live is True

    # Create AgentDeployment
    agent_deployment = AgentDeployment(
        type="agent", agent_url="https://agent.example.com", is_live=False
    )
    assert agent_deployment.type == "agent"
    assert str(agent_deployment.agent_url) == "https://agent.example.com"  # as given (#1610)
    assert agent_deployment.is_live is False


def test_destination_aliases_imports():
    """Test that Destination aliases can be imported."""
    from adcp import AgentDestination, PlatformDestination
    from adcp.types.aliases import AgentDestination as AliasAgentDestination
    from adcp.types.aliases import PlatformDestination as AliasPlatformDestination

    # Verify all import paths work
    assert PlatformDestination is AliasPlatformDestination
    assert AgentDestination is AliasAgentDestination


def test_destination_aliases_point_to_correct_types():
    """Test that Destination aliases point to the correct generated types."""
    from adcp import AgentDestination, PlatformDestination
    from adcp.types._generated import Destination1, Destination2

    # Verify aliases point to correct types
    assert PlatformDestination is Destination1
    assert AgentDestination is Destination2

    # Verify they're different types
    assert PlatformDestination is not AgentDestination


def test_destination_aliases_can_instantiate():
    """Test that Destination aliases can be used to create instances."""
    from adcp import AgentDestination, PlatformDestination

    # Create PlatformDestination
    platform_dest = PlatformDestination(type="platform", platform="amazon-dsp")
    assert platform_dest.type == "platform"
    assert platform_dest.platform == "amazon-dsp"

    # Create AgentDestination
    agent_dest = AgentDestination(type="agent", agent_url="https://agent.example.com")
    assert agent_dest.type == "agent"
    assert str(agent_dest.agent_url) == "https://agent.example.com"  # as given (#1610)


def test_deployment_destination_aliases_in_exports():
    """Test that Deployment and Destination aliases are properly exported."""
    import adcp
    import adcp.types.aliases as aliases_module

    # Check main package exports
    assert hasattr(adcp, "PlatformDeployment")
    assert hasattr(adcp, "AgentDeployment")
    assert hasattr(adcp, "PlatformDestination")
    assert hasattr(adcp, "AgentDestination")

    assert "PlatformDeployment" in adcp.__all__
    assert "AgentDeployment" in adcp.__all__
    assert "PlatformDestination" in adcp.__all__
    assert "AgentDestination" in adcp.__all__

    # Check aliases module exports
    assert hasattr(aliases_module, "PlatformDeployment")
    assert hasattr(aliases_module, "AgentDeployment")
    assert hasattr(aliases_module, "PlatformDestination")
    assert hasattr(aliases_module, "AgentDestination")

    assert "PlatformDeployment" in aliases_module.__all__
    assert "AgentDeployment" in aliases_module.__all__
    assert "PlatformDestination" in aliases_module.__all__
    assert "AgentDestination" in aliases_module.__all__


# ============================================================================
# UNION TYPE ALIASES TESTS
# ============================================================================


def test_pricing_option_union_import():
    """Test that PricingOption union type can be imported."""
    from adcp import PricingOption
    from adcp.types.aliases import PricingOption as AliasPricingOption

    # Verify all import paths work
    assert PricingOption is AliasPricingOption


def test_pricing_option_union_is_a_dispatching_base():
    """Test that PricingOption is the union's base, not a RootModel.

    Section 4 emits a `oneOf` of object types as a BASE plus one class per
    BRANCH: the base is a class a payload is handed to, each branch subclasses
    it, and `isinstance` holds against the base. So the union's parts are
    `__subclasses__()` and `get_args` answers nothing -- there is no
    `types.UnionType` to read.
    """
    from pydantic import RootModel

    from adcp import PricingOption

    assert isinstance(PricingOption, type)
    assert not issubclass(PricingOption, RootModel)


def test_pricing_option_union_contains_all_variants():
    """Test that PricingOption contains all ten pricing branches.

    Each branch of `core/pricing-option.json` is a bare `$ref`, so section 4
    names it for its target's distinguishing remainder -- `PricingOptionCpm`
    for `pricing-options/cpm-option.json` -- and the target's own root class
    (`CPMPricingOption`, bound publicly as `CpmPricingOption`) is that
    branch's second base rather than the branch itself. The list that stood
    here named nine of the document's TEN branches, omitting revenue share.
    """
    # EIGHT OF THE TEN BRANCHES ARE LEAF-SCOPED AND TWO ARE NOT, and the asymmetry is the
    # speller working rather than a defect.  `PricingOptionCpm` keeps the long form because
    # `Cpm` IS declared elsewhere -- `media_buy.proposal_refinement.Cpm` -- so section 4's
    # collision rule lengthened it.  `PricingOptionTime` keeps it with no class collision at
    # all; `Time` is declared nowhere in the tree, and the likeliest reason is that it
    # shadows the `time` stdlib module.  That one is a QUESTION recorded beside the import
    # and not a thing this test asserts: it names what section 4 derives today.
    from adcp.types.domains.core.pricing_option import (
        Cpa,
        Cpc,
        Cpcv,
        Cpp,
        Cpv,
        FlatRate,
        PricingOptionCpm,
        PricingOptionTime,
        RevenueShare,
        Vcpm,
    )

    from adcp import PricingOption

    # Verify all pricing option branches are branches of the base
    expected_branches = {
        PricingOptionCpm,
        Vcpm,
        Cpc,
        Cpcv,
        Cpv,
        Cpp,
        Cpa,
        RevenueShare,
        FlatRate,
        PricingOptionTime,
    }

    assert set(PricingOption.__subclasses__()) == expected_branches
    assert all(issubclass(branch, PricingOption) for branch in expected_branches)


def test_pricing_option_union_exported():
    """Test that PricingOption union is properly exported."""
    import adcp
    import adcp.types.aliases as aliases_module

    # Check main package exports
    assert hasattr(adcp, "PricingOption")
    assert "PricingOption" in adcp.__all__

    # Check aliases module exports
    assert hasattr(aliases_module, "PricingOption")
    assert "PricingOption" in aliases_module.__all__


def test_pricing_option_variants_type_compatible():
    """Test that pricing option variants are type-compatible with the union.

    This is the key test from issue #120 - verifying that individual pricing
    option types can be used where PricingOption is expected without mypy errors.
    """
    from adcp import CpmPricingOption, PricingOption, VcpmPricingOption

    # Create instances of variants (pricing_option_id is required)
    cpm = CpmPricingOption(
        pricing_option_id="cpm-1",
        pricing_model="cpm",
        floor_price=1.50,
        currency="USD",
    )
    vcpm = VcpmPricingOption(
        pricing_option_id="vcpm-1",
        pricing_model="vcpm",
        floor_price=2.00,
        currency="USD",
    )

    # These should be type-compatible with PricingOption union
    # (mypy will verify this at type-check time, but we can verify instances at runtime)
    options: list[PricingOption] = [cpm, vcpm]

    assert len(options) == 2
    assert options[0].pricing_model == "cpm"
    assert options[1].pricing_model == "vcpm"


def test_publisher_properties_union_import():
    """Test that PublisherProperties union type can be imported."""
    from adcp import PublisherProperties
    from adcp.types.aliases import PublisherProperties as AliasPublisherProperties

    # Verify all import paths work
    assert PublisherProperties is AliasPublisherProperties


def test_publisher_properties_union_is_a_parent_class_and_not_a_bare_union():
    """The union is a PARENT CLASS, which is the contract and not an accident.

    This clause asserted ``isinstance(PublisherProperties, types.UnionType)`` -- that the
    word named a bare ``A | B``. That is the shape the rebuild deliberately replaced, so the
    assertion is inverted here rather than the emission being bent back to satisfy it.
    ``CLAUDE.md`` states the contract as four obligations, in the owner's words: *"We are
    expected to have a union with a parent and children where each child represents one
    branch. We want to be able to throw a payload at the pydantic model instantiation and get
    the class for the right branch, which would pass isinstance both for the branch and the
    parent union, and then be able to construct the corresponding branch."*

    A bare ``A | B`` meets none of those: it has no parent to be an instance of, and
    ``isinstance`` against it is a ``TypeError`` on older interpreters and a shape question on
    newer ones. So a class is the right answer and this test says so.
    """
    import adcp.types._base

    from adcp import PublisherProperties

    assert isinstance(PublisherProperties, type), (
        "PublisherProperties should name the union's PARENT CLASS. A bare union cannot carry "
        "a discriminator, cannot be isinstance-checked against, and cannot dispatch a payload."
    )
    assert issubclass(PublisherProperties, adcp.types._base.AdCPBaseModel)
    assert PublisherProperties._BRANCH_DISCRIMINATOR == "selection_type", (
        "the parent must say which field decides the branch, or handing it a payload is a "
        "guess rather than a dispatch"
    )


def test_publisher_properties_parent_dispatches_a_payload_to_its_branch():
    """All four obligations at one node, which is what a ``get_args`` check could not see.

    The clause this replaces read ``set(get_args(PublisherProperties))`` against three
    branches -- a check on the union's *spelling*. These are the obligations themselves:
    hand the payload to the PARENT and get the BRANCH, ``isinstance`` holds against both, and
    the branch is constructible on its own.
    """
    from adcp import (
        PublisherProperties,
        PublisherPropertiesAll,
        PublisherPropertiesById,
        PublisherPropertiesByTag,
    )

    assert set(PublisherProperties.__subclasses__()) == {
        PublisherPropertiesAll,
        PublisherPropertiesById,
        PublisherPropertiesByTag,
    }

    # `publisher_domain` is required by the node a level up, so a bare `{"selection_type":
    # "all"}` is refused for the missing group and not for the discriminator -- requiredness
    # is a conjunction, which is why the payload carries it.
    payload = {"selection_type": "all", "publisher_domain": "example.com"}

    built = PublisherProperties.model_validate(payload)
    assert isinstance(built, PublisherPropertiesAll)
    assert isinstance(built, PublisherProperties)
    assert isinstance(PublisherPropertiesAll.model_validate(payload), PublisherPropertiesAll)


def test_publisher_properties_union_exported():
    """Test that PublisherProperties union is properly exported."""
    import adcp
    import adcp.types.aliases as aliases_module

    # Check main package exports
    assert hasattr(adcp, "PublisherProperties")
    assert "PublisherProperties" in adcp.__all__

    # Check aliases module exports
    assert hasattr(aliases_module, "PublisherProperties")
    assert "PublisherProperties" in aliases_module.__all__


def test_deployment_union_import():
    """Test that Deployment union type can be imported."""
    from adcp import Deployment
    from adcp.types.aliases import Deployment as AliasDeployment

    # Verify all import paths work
    assert Deployment is AliasDeployment


def test_deployment_union_is_a_dispatching_base():
    """Test that Deployment is the union's base, not a RootModel."""
    from pydantic import RootModel

    from adcp import Deployment

    assert isinstance(Deployment, type)
    assert not issubclass(Deployment, RootModel)


def test_deployment_union_contains_all_variants():
    """Test that Deployment contains both deployment branches."""
    from adcp import AgentDeployment, Deployment, PlatformDeployment

    # Verify both deployment branches are branches of the base
    expected_branches = {
        PlatformDeployment,
        AgentDeployment,
    }

    assert set(Deployment.__subclasses__()) == expected_branches
    assert all(issubclass(branch, Deployment) for branch in expected_branches)


def test_destination_union_import():
    """Test that Destination union type can be imported."""
    from adcp import Destination
    from adcp.types.aliases import Destination as AliasDestination

    # Verify all import paths work
    assert Destination is AliasDestination


def test_destination_union_is_a_dispatching_base():
    """Test that Destination is the union's base, not a RootModel."""
    from pydantic import RootModel

    from adcp import Destination

    assert isinstance(Destination, type)
    assert not issubclass(Destination, RootModel)


def test_destination_union_contains_all_variants():
    """Test that Destination contains both destination branches."""
    from adcp import AgentDestination, Destination, PlatformDestination

    # Verify both destination branches are branches of the base
    expected_branches = {
        PlatformDestination,
        AgentDestination,
    }

    assert set(Destination.__subclasses__()) == expected_branches
    assert all(issubclass(branch, Destination) for branch in expected_branches)


def test_get_signals_request_is_base_model_not_root_model():
    """GetSignalsRequest is a regular BaseModel class after schema flattening.

    This allows consumers to subclass GetSignalsRequest directly
    with custom model_config (e.g. extra='forbid' in CI, extra='ignore' in prod).
    See: https://github.com/adcontextprotocol/adcp-client-python/issues/138
    """
    from pydantic import BaseModel, RootModel

    from adcp import GetSignalsRequest

    # Must be a class (BaseModel subclass), not a UnionType or RootModel
    assert isinstance(GetSignalsRequest, type)
    assert issubclass(GetSignalsRequest, BaseModel)
    assert not issubclass(GetSignalsRequest, RootModel)


def test_get_signals_request_aliases_point_to_same_class():
    """GetSignalsDiscoveryRequest and GetSignalsLookupRequest are aliases to GetSignalsRequest."""
    from adcp import GetSignalsDiscoveryRequest, GetSignalsLookupRequest, GetSignalsRequest

    # After schema flattening, the discovery/lookup variants are both
    # aliases to the single GetSignalsRequest class
    assert GetSignalsDiscoveryRequest is GetSignalsRequest
    assert GetSignalsLookupRequest is GetSignalsRequest


def test_get_signals_request_variants_are_subclassable():
    """Consumers can subclass GetSignalsRequest variants with custom model_config."""
    from pydantic import ConfigDict

    from adcp import GetSignalsDiscoveryRequest, GetSignalsLookupRequest

    class MyDiscoveryRequest(GetSignalsDiscoveryRequest):
        model_config = ConfigDict(extra="forbid")

    class MyLookupRequest(GetSignalsLookupRequest):
        model_config = ConfigDict(extra="forbid")

    # Should construct without error
    req = MyDiscoveryRequest(signal_spec="targeting signals for automotive in-market buyers")
    assert req.signal_spec == "targeting signals for automotive in-market buyers"
