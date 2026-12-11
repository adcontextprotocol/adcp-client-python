"""Tests for ADCP server framework."""

import pytest

from adcp.server import (
    ADCPHandler,
    ContentStandardsHandler,
    GovernanceHandler,
    MCPToolSet,
    NotImplementedResponse,
    ProposalBuilder,
    ProposalNotSupported,
    SponsoredIntelligenceHandler,
    ToolContext,
    create_mcp_tools,
    not_supported,
)
from adcp.server.proposal import proposals_not_supported
from adcp.types import (
    CalibrateContentResponse,
    CheckGovernanceResponse,
    CreateContentStandardsResponse,
    CreatePropertyListResponse,
    DeletePropertyListResponse,
    GetContentStandardsResponse,
    GetCreativeFeaturesResponse,
    GetMediaBuyArtifactsResponse,
    GetPlanAuditLogsResponse,
    GetPropertyListResponse,
    ListContentStandardsResponse,
    ListPropertyListsResponse,
    ReportPlanOutcomeResponse,
    SiGetOfferingResponse,
    SiInitiateSessionResponse,
    SiSendMessageResponse,
    SiTerminateSessionResponse,
    SyncPlansResponse,
    UpdateContentStandardsResponse,
    UpdatePropertyListResponse,
    ValidateContentDeliveryResponse,
)
from tests.conftest import validate_union


class TestNotSupported:
    """Tests for not_supported helper."""

    def test_not_supported_default_message(self):
        """Test not_supported with default message."""
        response = not_supported()
        assert response.supported is False
        assert response.error is not None
        assert response.error.code == "NOT_SUPPORTED"

    def test_not_supported_custom_message(self):
        """Test not_supported with custom message."""
        response = not_supported("Custom reason here")
        assert response.supported is False
        assert response.reason == "Custom reason here"
        assert response.error.message == "Custom reason here"


class TestToolContext:
    """Tests for ToolContext."""

    def test_tool_context_defaults(self):
        """Test ToolContext has sensible defaults."""
        ctx = ToolContext()
        assert ctx.request_id is None
        assert ctx.caller_identity is None
        assert ctx.metadata == {}

    def test_tool_context_with_values(self):
        """Test ToolContext with values."""
        ctx = ToolContext(
            request_id="req-123",
            caller_identity="agent@example.com",
            metadata={"key": "value"},
        )
        assert ctx.request_id == "req-123"
        assert ctx.caller_identity == "agent@example.com"
        assert ctx.metadata["key"] == "value"


class TestADCPHandler:
    """Tests for base ADCPHandler."""

    @pytest.mark.asyncio
    async def test_default_get_products_returns_not_supported(self):
        """Test default get_products returns not supported."""
        handler = ADCPHandler()
        result = await handler.get_products({})
        assert isinstance(result, NotImplementedResponse)
        assert result.supported is False
        assert "get_products" in result.reason

    @pytest.mark.asyncio
    async def test_default_create_media_buy_returns_not_supported(self):
        """Test default create_media_buy returns not supported."""
        handler = ADCPHandler()
        result = await handler.create_media_buy({})
        assert isinstance(result, NotImplementedResponse)
        assert result.supported is False

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "method_name",
        [
            "get_principal",
            "sync_principal",
            "get_reporting_status",
            "sync_reporting_receipts",
        ],
    )
    async def test_default_new_tasks_return_not_supported(self, method_name):
        handler = ADCPHandler()
        result = await getattr(handler, method_name)({})
        assert isinstance(result, NotImplementedResponse)
        assert result.supported is False
        assert method_name in result.reason

    @pytest.mark.asyncio
    async def test_default_content_standards_returns_not_supported(self):
        """Test default content standards methods return not supported."""
        handler = ADCPHandler()

        result = await handler.create_content_standards({})
        assert isinstance(result, NotImplementedResponse)

        result = await handler.calibrate_content({})
        assert isinstance(result, NotImplementedResponse)

    @pytest.mark.asyncio
    async def test_default_si_methods_return_not_supported(self):
        """Test default sponsored intelligence methods return not supported."""
        handler = ADCPHandler()

        result = await handler.si_get_offering({})
        assert isinstance(result, NotImplementedResponse)

        result = await handler.si_initiate_session({})
        assert isinstance(result, NotImplementedResponse)


class TestContentStandardsHandler:
    """Tests for ContentStandardsHandler."""

    def create_concrete_handler(self):
        """Create a concrete handler for testing."""

        class ConcreteCSHandler(ContentStandardsHandler):
            async def handle_create_content_standards(self, request, context=None):
                return validate_union(CreateContentStandardsResponse, {"standards_id": "test"})

            async def handle_get_content_standards(self, request, context=None):
                return validate_union(GetContentStandardsResponse, {"standards_id": "test"})

            async def handle_list_content_standards(self, request, context=None):
                return validate_union(ListContentStandardsResponse, {"standards": []})

            async def handle_update_content_standards(self, request, context=None):
                return validate_union(
                    UpdateContentStandardsResponse,
                    {"standards_id": "test", "success": True},
                )

            async def handle_calibrate_content(self, request, context=None):
                return validate_union(CalibrateContentResponse, {"verdict": "pass"})

            async def handle_validate_content_delivery(self, request, context=None):
                return validate_union(
                    ValidateContentDeliveryResponse,
                    {
                        "results": [],
                        "summary": {
                            "total_records": 0,
                            "passed_records": 0,
                            "failed_records": 0,
                        },
                    },
                )

            async def handle_get_media_buy_artifacts(self, request, context=None):
                return validate_union(
                    GetMediaBuyArtifactsResponse,
                    {"artifacts": [], "media_buy_id": "test"},
                )

        return ConcreteCSHandler()

    @pytest.mark.asyncio
    async def test_get_products_returns_not_supported(self):
        """Test get_products is stubbed as not supported."""
        handler = self.create_concrete_handler()
        result = await handler.get_products({})
        assert isinstance(result, NotImplementedResponse)
        assert result.supported is False
        assert "Content Standards" in result.reason

    @pytest.mark.asyncio
    async def test_create_media_buy_returns_not_supported(self):
        """Test create_media_buy is stubbed as not supported."""
        handler = self.create_concrete_handler()
        result = await handler.create_media_buy({})
        assert isinstance(result, NotImplementedResponse)
        assert "media buying" in result.reason.lower() or "Content Standards" in result.reason

    @pytest.mark.asyncio
    async def test_si_methods_return_not_supported(self):
        """Test SI methods are stubbed as not supported."""
        handler = self.create_concrete_handler()

        result = await handler.si_get_offering({})
        assert isinstance(result, NotImplementedResponse)
        assert "Content Standards" in result.reason

    @pytest.mark.asyncio
    async def test_signal_methods_return_not_supported(self):
        """Test signal methods are stubbed as not supported."""
        handler = self.create_concrete_handler()

        result = await handler.get_signals({})
        assert isinstance(result, NotImplementedResponse)

        result = await handler.activate_signal({})
        assert isinstance(result, NotImplementedResponse)

    @pytest.mark.asyncio
    async def test_governance_methods_return_not_supported(self):
        """Test governance methods are stubbed as not supported."""
        handler = self.create_concrete_handler()

        result = await handler.sync_plans({})
        assert isinstance(result, NotImplementedResponse)

        result = await handler.create_property_list({})
        assert isinstance(result, NotImplementedResponse)
        assert "Content Standards" in result.reason

        result = await handler.list_property_lists({})
        assert isinstance(result, NotImplementedResponse)


class TestSponsoredIntelligenceHandler:
    """Tests for SponsoredIntelligenceHandler."""

    def create_concrete_handler(self):
        """Create a concrete handler for testing."""

        class ConcreteSIHandler(SponsoredIntelligenceHandler):
            async def handle_si_get_offering(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                # `available` is required by sponsored-intelligence/si-get-offering-response.json.
                #   Upstream's generator dropped declared and allOf-composed `required`, so their
                #   fixtures omit it.
                # available=True -- the affirmative of the success arm this response is.
                return SiGetOfferingResponse(available=True, status="completed")

            async def handle_si_initiate_session(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                # `session_id`, `session_status` are required by
                #   sponsored-intelligence/si-initiate-session-response.json. Upstream's generator
                #   dropped declared and allOf-composed `required`, so their fixtures omit them.
                # session_id="session_123" -- an opaque identifier with no `pattern` and no example,
                #   spelled with the suffix this file's other identifiers use.
                # session_status="active" -- first member of the document's enum ['active',
                #   'pending_handoff', 'complete', 'terminated'].
                return SiInitiateSessionResponse(
                    session_id="session_123",
                    session_status="active",
                    status="completed",
                )

            async def handle_si_send_message(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                # `session_id`, `session_status` are required by
                #   sponsored-intelligence/si-send-message-response.json. Upstream's generator
                #   dropped declared and allOf-composed `required`, so their fixtures omit them.
                # session_id="session_123" -- an opaque identifier with no `pattern` and no example,
                #   spelled with the suffix this file's other identifiers use.
                # session_status="active" -- the first member the document names for a successful
                #   response: 'active, pending_handoff, or complete'.
                return SiSendMessageResponse(
                    session_id="session_123",
                    session_status="active",
                    status="completed",
                )

            async def handle_si_terminate_session(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                # `session_id`, `terminated` are required by
                #   sponsored-intelligence/si-terminate-session-response.json. Upstream's generator
                #   dropped declared and allOf-composed `required`, so their fixtures omit them.
                # session_id="session_123" -- an opaque identifier with no `pattern` and no example,
                #   spelled with the suffix this file's other identifiers use.
                # terminated=True -- the affirmative of the success arm this response is.
                return SiTerminateSessionResponse(
                    session_id="session_123",
                    terminated=True,
                    status="completed",
                )

        return ConcreteSIHandler()

    @pytest.mark.asyncio
    async def test_get_products_returns_not_supported(self):
        """Test get_products is stubbed as not supported."""
        handler = self.create_concrete_handler()
        result = await handler.get_products({})
        assert isinstance(result, NotImplementedResponse)
        assert result.supported is False
        assert "Sponsored Intelligence" in result.reason

    @pytest.mark.asyncio
    async def test_create_media_buy_returns_not_supported(self):
        """Test create_media_buy is stubbed as not supported."""
        handler = self.create_concrete_handler()
        result = await handler.create_media_buy({})
        assert isinstance(result, NotImplementedResponse)
        assert (
            "si_initiate_session" in result.reason.lower()
            or "Sponsored Intelligence" in result.reason
        )

    @pytest.mark.asyncio
    async def test_content_standards_returns_not_supported(self):
        """Test content standards methods are stubbed as not supported."""
        handler = self.create_concrete_handler()

        result = await handler.create_content_standards({})
        assert isinstance(result, NotImplementedResponse)
        assert "Sponsored Intelligence" in result.reason

        result = await handler.calibrate_content({})
        assert isinstance(result, NotImplementedResponse)

    @pytest.mark.asyncio
    async def test_governance_methods_return_not_supported(self):
        """Test governance methods are stubbed as not supported."""
        handler = self.create_concrete_handler()

        result = await handler.create_property_list({})
        assert isinstance(result, NotImplementedResponse)
        assert "Sponsored Intelligence" in result.reason

        result = await handler.list_property_lists({})
        assert isinstance(result, NotImplementedResponse)


class TestGovernanceHandler:
    """Tests for GovernanceHandler."""

    def create_concrete_handler(self):
        """Create a concrete handler for testing."""

        class ConcreteGovHandler(GovernanceHandler):
            async def handle_get_creative_features(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf; 9-member enum, "completed" chosen
                # for a results branch that is already complete.
                return validate_union(
                    GetCreativeFeaturesResponse, {"status": "completed", "results": []}
                )

            async def handle_sync_plans(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                return SyncPlansResponse(status="completed", plans=[])

            async def handle_check_governance(self, request, context=None):
                # `verdict` is required by governance/check-governance-response.json, which
                #   renamed the field from `status`; upstream's generator dropped declared and
                #   allOf-composed `required`, so their fixtures omit it.
                # AdCP 3.3: the rename is complete and `status` is no longer this document's
                #   field at all -- it is the task status the protocol envelope wraps the
                #   payload in. Measured on the merged tree, `CheckGovernanceResponse` declares
                #   no `status` of its own and requires check_id/verdict/explanation, so the
                #   `status="approved"` this call used to pass alongside `verdict` puts a
                #   value on the wire that the envelope's own enum refuses.
                # The document composes core/protocol-envelope.json, which requires the
                #   envelope's `status`, so the call states the task state instead: this
                #   verdict is already complete.
                return CheckGovernanceResponse(
                    status="completed",
                    check_id="chk_123",
                    verdict="approved",
                    plan_id="plan_123",
                    explanation="Approved",
                )

            async def handle_report_plan_outcome(self, request, context=None):
                # `outcome_state` is required by governance/report-plan-outcome-response.json,
                #   which renamed the field from `status`; upstream's generator dropped declared
                #   and allOf-composed `required`, so their fixtures omit it.
                # AdCP 3.3 completes the rename: measured on the merged tree,
                #   `ReportPlanOutcomeResponse` declares no `status` and requires
                #   outcome_id/outcome_state of its own, so the `status="accepted"` this call
                #   used to pass alongside it is a value the envelope's enum refuses.
                # The document composes core/protocol-envelope.json, which requires the
                #   envelope's `status`, so the call states the task state instead.
                return ReportPlanOutcomeResponse(
                    status="completed",
                    outcome_id="out_123",
                    outcome_state="accepted",
                )

            async def handle_get_plan_audit_logs(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                return GetPlanAuditLogsResponse(status="completed", plans=[])

            async def handle_create_property_list(self, request, context=None):
                return CreatePropertyListResponse.model_construct()

            async def handle_get_property_list(self, request, context=None):
                from adcp.types.domains.property.property_list import PropertyList

                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                return GetPropertyListResponse(
                    status="completed",
                    list=PropertyList(list_id="pl-1", name="test"),
                )

            async def handle_list_property_lists(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                return ListPropertyListsResponse(status="completed", lists=[])

            async def handle_update_property_list(self, request, context=None):
                return UpdatePropertyListResponse.model_construct()

            async def handle_delete_property_list(self, request, context=None):
                # `status` is required by core/protocol-envelope.json, which this
                # document composes via allOf. Upstream's generator dropped
                # allOf-composed required fields, so their fixtures omit it.
                return DeletePropertyListResponse(status="completed", deleted=True, list_id="pl-1")

        return ConcreteGovHandler()

    @pytest.mark.asyncio
    async def test_get_products_returns_not_supported(self):
        """Test get_products is stubbed as not supported."""
        handler = self.create_concrete_handler()
        result = await handler.get_products({})
        assert isinstance(result, NotImplementedResponse)
        assert result.supported is False
        assert "Governance" in result.reason

    @pytest.mark.asyncio
    async def test_create_media_buy_returns_not_supported(self):
        """Test create_media_buy is stubbed as not supported."""
        handler = self.create_concrete_handler()
        result = await handler.create_media_buy({})
        assert isinstance(result, NotImplementedResponse)
        assert "Governance" in result.reason

    @pytest.mark.asyncio
    async def test_content_standards_returns_not_supported(self):
        """Test content standards methods are stubbed as not supported."""
        handler = self.create_concrete_handler()

        result = await handler.create_content_standards({})
        assert isinstance(result, NotImplementedResponse)
        assert "Governance" in result.reason

        result = await handler.calibrate_content({})
        assert isinstance(result, NotImplementedResponse)

    @pytest.mark.asyncio
    async def test_campaign_governance_methods_validate(self):
        """Test campaign governance methods are wired through the handler."""
        handler = self.create_concrete_handler()

        result = await handler.sync_plans({"idempotency_key": "test-idempotency-key", "plans": []})
        assert isinstance(result, SyncPlansResponse)

        result = await handler.check_governance(
            {
                "plan_id": "plan_123",
                "caller": "https://buyer.example.com",
            }
        )
        assert isinstance(result, CheckGovernanceResponse)

        result = await handler.report_plan_outcome(
            {
                "idempotency_key": "test-idempotency-key",
                "plan_id": "plan_123",
                "check_id": "check_123",
                "outcome": "completed",
                "governance_context": "ctx-abc-123-governance",
                "seller_response": {},
            }
        )
        assert isinstance(result, ReportPlanOutcomeResponse)

        result = await handler.get_plan_audit_logs({"plan_ids": ["plan_123"]})
        assert isinstance(result, GetPlanAuditLogsResponse)

    @pytest.mark.asyncio
    async def test_modern_governance_response_must_match_request_shape(self):
        """A modern intent cannot silently receive the legacy response arm."""
        handler = self.create_concrete_handler()
        with pytest.raises(ValueError, match="check_type"):
            await handler.check_governance(
                {
                    "plan_id": "plan_123",
                    "caller": "https://buyer.example.com",
                    "target_agent": "https://seller.example.com",
                    "tool": "create_media_buy",
                    "payload": {"idempotency_key": "request-12345678"},
                }
            )

    @pytest.mark.asyncio
    async def test_invalid_governance_conditionals_do_not_reach_adopter(self):
        handler = self.create_concrete_handler()
        check_called = False
        outcome_called = False

        async def check_spy(request, context=None):
            nonlocal check_called
            check_called = True
            return await handler.__class__.handle_check_governance(handler, request, context)

        async def outcome_spy(request, context=None):
            nonlocal outcome_called
            outcome_called = True
            return await handler.__class__.handle_report_plan_outcome(handler, request, context)

        handler.handle_check_governance = check_spy  # type: ignore[method-assign]
        handler.handle_report_plan_outcome = outcome_spy  # type: ignore[method-assign]

        invalid_check = await handler.check_governance(
            {
                "plan_id": "plan_123",
                "caller": "https://buyer.example.com",
                "target_agent": "https://seller.example.com",
                "tool": "create_media_buy",
            }
        )
        invalid_outcome = await handler.report_plan_outcome(
            {
                "idempotency_key": "test-idempotency-key",
                "plan_id": "plan_123",
                "check_id": "check_123",
                "outcome": "completed",
                "governance_context": "ctx-abc-123-governance",
            }
        )

        assert isinstance(invalid_check, NotImplementedResponse)
        assert isinstance(invalid_outcome, NotImplementedResponse)
        assert not check_called
        assert not outcome_called

    @pytest.mark.asyncio
    async def test_si_methods_return_not_supported(self):
        """Test SI methods are stubbed as not supported."""
        handler = self.create_concrete_handler()

        result = await handler.si_get_offering({})
        assert isinstance(result, NotImplementedResponse)
        assert "Governance" in result.reason

    @pytest.mark.asyncio
    async def test_get_creative_features_validates(self):
        """Test get_creative_features happy path through the handler."""
        handler = self.create_concrete_handler()
        result = await handler.get_creative_features(
            {
                "creative_manifest": {
                    "creative_id": "cr-1",
                    "name": "Test",
                    "format_id": {"id": "fmt-1", "agent_url": "https://a.example.com/"},
                    "assets": {},
                },
            }
        )
        assert not isinstance(result, NotImplementedResponse)

    @pytest.mark.asyncio
    async def test_property_list_delegation(self):
        """Test property list methods validate and delegate to handlers."""
        handler = self.create_concrete_handler()

        result = await handler.create_property_list(
            {"idempotency_key": "test-idempotency-key", "name": "test"}
        )
        assert isinstance(result, CreatePropertyListResponse)

        result = await handler.get_property_list({"list_id": "pl-1"})
        assert isinstance(result, GetPropertyListResponse)

        result = await handler.list_property_lists({})
        assert isinstance(result, ListPropertyListsResponse)

        result = await handler.update_property_list(
            {"idempotency_key": "test-idempotency-key", "list_id": "pl-1"}
        )
        assert isinstance(result, UpdatePropertyListResponse)

        result = await handler.delete_property_list(
            {"idempotency_key": "test-idempotency-key", "list_id": "pl-1"}
        )
        assert isinstance(result, DeletePropertyListResponse)

    @pytest.mark.asyncio
    async def test_validation_error_returns_error_response(self):
        """Test that invalid params return VALIDATION_ERROR, not exceptions."""
        handler = self.create_concrete_handler()

        # check_governance requires plan_id, buyer_campaign_ref, binding, caller
        result = await handler.check_governance({"invalid_field": True})
        assert isinstance(result, NotImplementedResponse)
        assert result.error is not None
        assert result.error.code == "VALIDATION_ERROR"

    @pytest.mark.asyncio
    async def test_get_plan_audit_logs_validation_error(self):
        """Test TypeAdapter validation error path for request type."""
        handler = self.create_concrete_handler()

        # plan_ids must be a list, not a string
        result = await handler.get_plan_audit_logs({"plan_ids": "not_a_list"})
        assert isinstance(result, NotImplementedResponse)
        assert result.error is not None
        assert result.error.code == "VALIDATION_ERROR"

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "method_name",
        [
            "get_media_buys",
            "get_account_financials",
            "report_usage",
            "sync_audiences",
            "sync_catalogs",
        ],
    )
    async def test_rc2_tasks_return_not_supported(self, method_name):
        """Test RC2 tasks are stubbed as not supported."""
        handler = self.create_concrete_handler()
        method = getattr(handler, method_name)
        result = await method({})
        assert isinstance(result, NotImplementedResponse)
        assert "Governance" in result.reason


class TestProposalBuilder:
    """Tests for ProposalBuilder."""

    def test_build_simple_proposal(self):
        """Test building a simple proposal."""
        proposal = ProposalBuilder("Test Campaign").add_allocation("product-1", 100).build()

        assert proposal["name"] == "Test Campaign"
        assert "proposal_id" in proposal
        assert len(proposal["allocations"]) == 1
        assert proposal["allocations"][0]["product_id"] == "product-1"
        assert proposal["allocations"][0]["allocation_percentage"] == 100

    def test_build_multi_allocation_proposal(self):
        """Test building a proposal with multiple allocations."""
        proposal = (
            ProposalBuilder("Multi Product Campaign")
            .with_description("A balanced approach")
            .add_allocation("product-1", 60)
            .with_rationale("High-impact display")
            .add_allocation("product-2", 40)
            .with_rationale("Contextual targeting")
            .build()
        )

        assert proposal["name"] == "Multi Product Campaign"
        assert proposal["description"] == "A balanced approach"
        assert len(proposal["allocations"]) == 2
        assert proposal["allocations"][0]["allocation_percentage"] == 60
        assert proposal["allocations"][0]["rationale"] == "High-impact display"
        assert proposal["allocations"][1]["allocation_percentage"] == 40

    def test_build_proposal_with_budget_guidance(self):
        """Test building proposal with budget guidance."""
        proposal = (
            ProposalBuilder("Budget Campaign")
            .add_allocation("product-1", 100)
            .with_budget_guidance(min=5000, recommended=10000, max=20000)
            .build()
        )

        assert "total_budget_guidance" in proposal
        guidance = proposal["total_budget_guidance"]
        assert guidance["min"] == 5000
        assert guidance["recommended"] == 10000
        assert guidance["max"] == 20000
        assert guidance["currency"] == "USD"

    def test_build_proposal_with_custom_id(self):
        """Test building proposal with custom ID."""
        proposal = (
            ProposalBuilder("Custom ID Campaign", proposal_id="my-custom-id")
            .add_allocation("product-1", 100)
            .build()
        )

        assert proposal["proposal_id"] == "my-custom-id"

    def test_allocation_validation_fails_if_not_100(self):
        """Test that allocations must sum to 100."""
        with pytest.raises(ValueError, match="sum to 100"):
            ProposalBuilder("Bad Campaign").add_allocation("product-1", 50).build()

    def test_allocation_validation_empty_allocations(self):
        """Test that at least one allocation is required."""
        with pytest.raises(ValueError, match="at least one allocation"):
            ProposalBuilder("Empty Campaign").build()

    def test_validate_without_building(self):
        """Test validate method returns errors without raising."""
        builder = ProposalBuilder("Incomplete Campaign").add_allocation("product-1", 50)
        errors = builder.validate()
        assert len(errors) == 1
        assert "sum to 100" in errors[0]

    def test_validate_valid_proposal(self):
        """Test validate returns empty for valid proposal."""
        builder = ProposalBuilder("Valid Campaign").add_allocation("product-1", 100)
        errors = builder.validate()
        assert errors == []


class TestProposalNotSupported:
    """Tests for ProposalNotSupported."""

    def test_proposals_not_supported_helper(self):
        """Test proposals_not_supported helper."""
        response = proposals_not_supported("Custom reason")
        assert isinstance(response, ProposalNotSupported)
        assert response.proposals_supported is False
        assert response.reason == "Custom reason"
        assert response.error.code == "PROPOSALS_NOT_SUPPORTED"


class TestMCPToolSet:
    """Tests for MCPToolSet and create_mcp_tools."""

    def test_create_mcp_tools(self):
        """Test creating MCP tools from a handler."""
        handler = ADCPHandler()
        tools = create_mcp_tools(handler)

        assert isinstance(tools, MCPToolSet)
        assert len(tools.tool_definitions) > 0

    def test_tool_definitions_have_required_fields(self):
        """Test tool definitions have name, description, inputSchema."""
        handler = ADCPHandler()
        tools = create_mcp_tools(handler)

        for tool_def in tools.tool_definitions:
            assert "name" in tool_def
            assert "description" in tool_def
            assert "inputSchema" in tool_def

    def test_get_tool_names(self):
        """Test getting list of tool names."""
        handler = ADCPHandler()
        tools = create_mcp_tools(handler)
        names = tools.get_tool_names()

        # Should include core ADCP operations
        assert "get_products" in names
        assert "create_media_buy" in names
        assert "get_adcp_capabilities" in names

        # Should include V3 Content Standards
        assert "create_content_standards" in names
        assert "calibrate_content" in names

        # Should include V3 Sponsored Intelligence
        assert "si_get_offering" in names
        assert "si_send_message" in names

    @pytest.mark.asyncio
    async def test_call_tool_invokes_handler(self):
        """Test calling a tool invokes the handler method.

        Sends a minimum-valid ``GetProductsRequest`` payload (just
        ``buying_mode``) so the framework's typed-dispatch path actually
        invokes the handler. Pre-fix, the framework's TYPE_CHECKING bug
        meant the resolver fell back to dict dispatch and any payload
        flowed through; post-fix the handler IS reached but typed
        validation rejects empty dicts (which is the correct
        spec-compliant behavior for ``GetProductsRequest``)."""
        handler = ADCPHandler()
        tools = create_mcp_tools(handler)

        result = await tools.call_tool("get_products", {"buying_mode": "brief"})

        # Should return the not_supported response as a dict
        assert result["supported"] is False

    @pytest.mark.asyncio
    async def test_call_unknown_tool_raises(self):
        """Test calling unknown tool raises KeyError."""
        handler = ADCPHandler()
        tools = create_mcp_tools(handler)

        with pytest.raises(KeyError, match="Unknown tool"):
            await tools.call_tool("nonexistent_tool", {})


class TestServerModuleExports:
    """Test that server module exports are correct."""

    def test_all_exports_available(self):
        """Test all expected exports are available from adcp.server."""
        from adcp.server import (
            ADCPHandler,
            ContentStandardsHandler,
            NotImplementedResponse,
            ProposalBuilder,
            ProposalNotSupported,
            SponsoredIntelligenceHandler,
            ToolContext,
            create_mcp_tools,
            not_supported,
        )

        # Just verify they're importable and are the right types
        assert ADCPHandler is not None
        assert ContentStandardsHandler is not None
        assert SponsoredIntelligenceHandler is not None
        assert ProposalBuilder is not None
        assert ProposalNotSupported is not None
        assert NotImplementedResponse is not None
        assert ToolContext is not None
        assert create_mcp_tools is not None
        assert not_supported is not None
