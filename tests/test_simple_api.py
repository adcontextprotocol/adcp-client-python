"""Tests for the simplified API accessor."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from adcp.testing import test_agent
from adcp.types import GetProductsResponse, Product

# `LegacyFormat` is the v1 named-format DEFINITION, and `adcp.types.legacy` is
# the `Legacy`-prefixed surface over v1 DOCUMENTS -- a different thing, which does
# not carry it. CLAUDE.md pins the one address: `adcp.types.core.LegacyFormat`,
# beside `Format` for the canonical declaration.
from adcp.types.core import LegacyFormat, TaskResult, TaskStatus
from adcp.types.legacy import (
    LegacyListCreativeFormatsRequest,
    LegacyListCreativeFormatsResponse,
    LegacyPreviewCreativeResponse1,
)


@pytest.mark.asyncio
async def test_get_products_simple_api():
    """Test client.simple.get_products with kwargs.

    The fixture is VALIDATED rather than ``model_construct``-ed.  It used to be
    built with ``model_construct`` "to bypass validation for test data", and
    then handed to ``TaskResult[GetProductsResponse]``, which DOES validate its
    ``data`` field -- so the test dodged validation on one object and required a
    validating field to accept the result.  ``GetProductsResponse`` is a union
    BASE: a payload handed to it dispatches to the branch it satisfies, while
    ``model_construct`` skips that dispatch and yields a parent instance that is
    an instance of no branch, which the ``data`` field then refuses.  Building
    the response the way a seller would removes the contradiction and grades the
    simple API against a payload that could actually arrive on the wire.
    """
    mock_product = Product.model_validate(
        {
            "product_id": "prod_1",
            "name": "Test Product",
            "description": "A test product",
            "publisher_properties": [
                {"selection_type": "all", "publisher_domain": "pub.example.com"}
            ],
            "format_options": [
                {
                    "format_option_id": "prod_1-display",
                    "format_kind": "image",
                    "params": {"sizes": [{"width": 300, "height": 250}]},
                }
            ],
            "delivery_type": "non_guaranteed",
            "pricing_options": [
                {"pricing_model": "cpm", "pricing_option_id": "po1", "currency": "USD"}
            ],
            "reporting_capabilities": {
                "available_reporting_frequencies": ["daily"],
                "expected_delay_minutes": 60,
                "timezone": "UTC",
                "supports_webhooks": False,
                "available_metrics": ["impressions"],
                "date_range_support": "date_range",
            },
        }
    )
    # `status` is required by core/protocol-envelope.json, which this document
    # composes via allOf; `cache_scope` by the document's innermost `else`.
    mock_response = GetProductsResponse(
        status="completed", cache_scope="public", products=[mock_product]
    )
    mock_result = TaskResult[GetProductsResponse](
        status=TaskStatus.COMPLETED, data=mock_response, success=True
    )

    # Mock the client's get_products method
    with patch.object(test_agent, "get_products", new=AsyncMock(return_value=mock_result)):
        # Call simplified API with kwargs
        result = await test_agent.simple.get_products(
            buying_mode="brief", brief="Coffee subscription service"
        )

        # Verify it returns unwrapped data
        assert isinstance(result, GetProductsResponse)
        assert len(result.products) == 1
        assert result.products[0].product_id == "prod_1"

        # Verify the underlying call was made correctly
        test_agent.get_products.assert_called_once()
        call_args = test_agent.get_products.call_args[0][0]
        assert call_args.brief == "Coffee subscription service"


@pytest.mark.asyncio
async def test_get_products_simple_api_failure():
    """Test client.simple.get_products raises exception on failure."""
    from adcp.exceptions import ADCPSimpleAPIError

    # Create mock failure response
    mock_result = TaskResult[GetProductsResponse](
        status=TaskStatus.FAILED, data=None, success=False, error="Test error"
    )

    with patch.object(test_agent, "get_products", new=AsyncMock(return_value=mock_result)):
        # Should raise ADCPSimpleAPIError on failure
        with pytest.raises(ADCPSimpleAPIError, match="get_products failed"):
            await test_agent.simple.get_products(buying_mode="brief", brief="Test")


def test_simple_api_has_no_sync_methods():
    """Test that simple API only provides async methods.

    Users can wrap with asyncio.run() if they need sync behavior.
    """
    # Verify simple API doesn't have sync methods
    assert not hasattr(test_agent.simple, "get_products_sync")
    assert hasattr(test_agent.simple, "get_products")


@pytest.mark.asyncio
async def test_list_creative_formats_simple_api():
    """Test client.simple.list_creative_formats with kwargs."""
    # Create mock response (using model_construct to bypass validation for test data)
    mock_format = LegacyFormat.model_construct(
        format_id={"id": "banner_300x250"},
        name="Banner 300x250",
        description="Standard banner",
    )
    mock_response = LegacyListCreativeFormatsResponse.model_construct(formats=[mock_format])
    mock_result = TaskResult[LegacyListCreativeFormatsResponse](
        status=TaskStatus.COMPLETED, data=mock_response, success=True
    )

    with patch.object(
        test_agent, "list_creative_formats_legacy", new=AsyncMock(return_value=mock_result)
    ):
        # Call simplified API
        result = await test_agent.simple.list_creative_formats_legacy()

        # Verify it returns unwrapped data
        assert isinstance(result, LegacyListCreativeFormatsResponse)
        assert len(result.formats) == 1
        assert result.formats[0].format_id["id"] == "banner_300x250"


@pytest.mark.asyncio
async def test_list_creative_formats_with_filter_params():
    """Test client.simple.list_creative_formats with filter parameters.

    The SDK supports is_responsive and name_search parameters per the AdCP spec.
    """
    # Create mock response
    mock_format = LegacyFormat.model_construct(
        format_id={"id": "responsive_banner"},
        name="Mobile Responsive Banner",
        description="Responsive banner for mobile",
    )
    mock_response = LegacyListCreativeFormatsResponse.model_construct(formats=[mock_format])
    mock_result = TaskResult[LegacyListCreativeFormatsResponse](
        status=TaskStatus.COMPLETED, data=mock_response, success=True
    )

    with patch.object(
        test_agent, "list_creative_formats_legacy", new=AsyncMock(return_value=mock_result)
    ):
        # Call with filter parameters
        result = await test_agent.simple.list_creative_formats_legacy(
            is_responsive=True,
            name_search="mobile",
        )

        # Verify it returns unwrapped data
        assert isinstance(result, LegacyListCreativeFormatsResponse)

        # Verify the underlying call included the filter parameters
        test_agent.list_creative_formats_legacy.assert_called_once()
        call_args = test_agent.list_creative_formats_legacy.call_args[0][0]
        assert isinstance(call_args, LegacyListCreativeFormatsRequest)
        assert call_args.is_responsive is True
        assert call_args.name_search == "mobile"


def test_simple_api_exists_on_client():
    """Test that all clients have a .simple accessor."""
    from adcp.testing import creative_agent, test_agent_a2a

    # All clients should have .simple
    assert hasattr(test_agent, "simple")
    assert hasattr(test_agent_a2a, "simple")
    assert hasattr(creative_agent, "simple")

    # Should be SimpleAPI instance
    from adcp.simple import SimpleAPI

    assert isinstance(test_agent.simple, SimpleAPI)
    assert isinstance(test_agent_a2a.simple, SimpleAPI)
    assert isinstance(creative_agent.simple, SimpleAPI)


def test_simple_api_on_freshly_constructed_client():
    """Test that .simple accessor works on freshly constructed ADCPClient."""
    from adcp import ADCPClient, AgentConfig, Protocol
    from adcp.simple import SimpleAPI

    # Create a new client from scratch
    client = ADCPClient(
        AgentConfig(
            id="test-agent",
            agent_uri="https://test.example.com/mcp/",
            protocol=Protocol.MCP,
            auth_token="test-token",
        )
    )

    # Should have .simple accessor
    assert hasattr(client, "simple")
    assert isinstance(client.simple, SimpleAPI)

    # Should reference the same client
    assert client.simple._client is client


@pytest.mark.asyncio
async def test_preview_creative_simple_api():
    """Test the explicit legacy preview helper."""
    from adcp.testing import creative_agent

    # `status` is required by core/protocol-envelope.json, which this
    # document composes via allOf. Upstream's generator dropped
    # allOf-composed required fields, so their fixtures omit it.
    mock_response = LegacyPreviewCreativeResponse1(
        status="completed",
        response_type="single",
        expires_at="2025-12-01T00:00:00Z",
        previews=[
            {
                "preview_id": "prev-1",
                "input": {"name": "Default"},
                "renders": [
                    {
                        "render_id": "render-1",
                        "role": "primary",
                        "output_format": "both",
                        "preview_url": "https://preview.example.com/123",
                        "preview_html": "<html>...</html>",
                    }
                ],
            }
        ],
    )
    mock_result = TaskResult[LegacyPreviewCreativeResponse1](
        status=TaskStatus.COMPLETED, data=mock_response, success=True
    )

    with patch.object(
        creative_agent, "preview_creative_legacy", new=AsyncMock(return_value=mock_result)
    ):
        # Call simplified API with new schema structure
        from adcp.types._generated import CreativeManifest
        from adcp.types.legacy import LegacyFormatId as FormatId

        format_id = FormatId(agent_url="https://creative.example.com", id="banner_300x250")
        # VALIDATED, not ``model_construct``ed. ``core/creative-manifest.json``
        # is a union over the two addressing forms (``CLAUDE.md`` → Formats),
        # so the field's annotation is the BASE and the base's core schema is
        # the union over its branches -- ``rebuild-plan.md`` §4,
        # *"``__get_pydantic_core_schema__`` on the mixin returns the branches'
        # union"*. ``model_construct`` bypasses that dispatch, so the instance
        # it returns is a bare base, a member of no branch, and the field it is
        # handed to refuses it. Handing the payload to the base is how a
        # consumer reaches a branch: the ``format_id`` here selects
        # ``NamedFormatManifest``, which is the v1 addressing form this legacy
        # helper takes.
        creative_manifest = CreativeManifest.model_validate(
            {"format_id": format_id.model_dump(mode="json"), "assets": {}}
        )

        result = await creative_agent.simple.preview_creative_legacy(
            request_type="single",
            format_id=format_id,
            creative_manifest=creative_manifest,
        )

        # Verify it returns unwrapped data
        assert isinstance(result, LegacyPreviewCreativeResponse1)
        assert result.previews is not None
        assert len(result.previews) == 1


def test_simple_api_methods():
    """Test that SimpleAPI has all expected methods."""
    # Check all methods exist
    assert hasattr(test_agent.simple, "get_products")
    assert hasattr(test_agent.simple, "list_creative_formats_legacy")
    assert not hasattr(test_agent.simple, "preview_creative")
    assert hasattr(test_agent.simple, "preview_creative_legacy")
    assert hasattr(test_agent.simple, "sync_creatives")
    assert hasattr(test_agent.simple, "list_creatives")
    assert hasattr(test_agent.simple, "get_media_buy_delivery")
    assert hasattr(test_agent.simple, "get_signals")
    assert hasattr(test_agent.simple, "activate_signal")
    assert hasattr(test_agent.simple, "provide_performance_feedback")
    assert hasattr(test_agent.simple, "create_media_buy")
    assert hasattr(test_agent.simple, "update_media_buy")
    assert not hasattr(test_agent.simple, "build_creative")
    assert hasattr(test_agent.simple, "build_creative_legacy")

    # Verify they're all async methods (not sync)
    import inspect

    assert inspect.iscoroutinefunction(test_agent.simple.get_products)
    assert inspect.iscoroutinefunction(test_agent.simple.list_creative_formats_legacy)
    assert inspect.iscoroutinefunction(test_agent.simple.create_media_buy)
    assert inspect.iscoroutinefunction(test_agent.simple.update_media_buy)
    assert inspect.iscoroutinefunction(test_agent.simple.build_creative_legacy)
    assert inspect.iscoroutinefunction(test_agent.simple.preview_creative_legacy)
