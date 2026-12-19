"""Adopter-facing ReliableReportingService composition and adapter tooling."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Literal

import pytest

from adcp.reporting.conformance import ReportingSourceConformanceError
from adcp.reporting.fixtures import (
    OFFICIAL_OFFERING_ID,
    SNAPSHOT_OFFERING_ID,
    redacted_capabilities,
    redacted_snapshot_request,
)
from adcp.reporting.inline_source import InlineFetchResult
from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
    ReportingContractualCutoffPolicy,
    ReportingDefinitionBinding,
    ReportingProducer,
    ReportingScheduleSpec,
    ReportingSourceFinalPolicy,
    ReportingStatusCaller,
    ReportingStatusHandler,
    WorkerTurn,
)
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.service import (
    ProducerFactory,
    ReliableReportingConfigurationError,
    ReliableReportingService,
    ReliableReportingState,
    ReportingAccountContext,
    _current_daily_due,
)
from adcp.reporting.source import (
    ReportingFinalityEvidenceV1,
    ReportingSourceCapabilitiesV1,
    reporting_source_capabilities_sha256_v1,
)
from adcp.reporting.testing import (
    DeterministicReportingClock,
    ReportingFailurePlan,
    ReportingTestBarrier,
    ScriptedReportingAdapter,
    run_reporting_adapter_conformance,
)
from adcp.server import ADCPHandler
from adcp.server.mcp_tools import get_tools_for_handler
from adcp.types import GetMediaBuyDeliveryResponse
from adcp.validation.schema_loader import get_named_validator
from tests.test_reporting_settling import _capabilities as settling_capabilities

# The snapshot fixture declares a thirty-minute availability lag.
NOW = datetime(2026, 11, 1, 3, 30, tzinfo=timezone.utc)
SCHEDULE = ReportingScheduleSpec(period_duration="PT1H", delivery_sla="PT10M", alignment="utc")
DEFINITION = ReportingDefinitionBinding(
    report_definition_uri="https://contracts.example.test/reporting/paid-media-daily-v1",
    report_definition_sha256="a" * 64,
    schema_version="1.0.0",
    schema_uri="https://contracts.example.test/reporting/paid-media-daily-v1/schema",
    schema_sha256="b" * 64,
)


def _generation_key(route: str) -> ReportingConfigurationGenerationKey:
    return ReportingConfigurationGenerationKey(
        account_id="account-redacted",
        consumer_id="buyer-1",
        delivery_config_id=f"{route}-delivery",
        delivery_config_version=1,
    )


def _configuration(
    route: str = "gam", *, account_id: str = "account-redacted"
) -> ReportingConfiguration:
    return ReportingConfiguration(
        delivery_config_id=f"{route}-delivery",
        delivery_config_version=1,
        account_id=account_id,
        consumer_id="buyer-1",
        report_definition_id="PAID_MEDIA_DAILY_V1",
        reporting_profile="paid_media_delivery",
        feed_purpose="analytics",
        schedule=SCHEDULE,
        required_finality="snapshot",
        activated_at=datetime(2026, 11, 1, 1, 20, tzinfo=timezone.utc),
        media_buy_ids=("media-buy-redacted",),
        definition=DEFINITION,
    )


def _capability_offering(route: str) -> dict[str, Any]:
    return {
        "offering_id": f"{route.upper()}_SNAPSHOT_V1",
        "feed_purpose": "analytics",
        "report_definition_id": "PAID_MEDIA_DAILY_V1",
        "report_definition_uri": DEFINITION.report_definition_uri,
        "report_definition_sha256": DEFINITION.report_definition_sha256,
        "reporting_profile": {
            "id": "paid_media_delivery",
            "version": DEFINITION.schema_version,
            "schema_uri": DEFINITION.schema_uri,
            "schema_sha256": DEFINITION.schema_sha256,
            "schema_dialect": "https://json-schema.org/draft/2020-12/schema",
            "schema_ref_policy": "local_fragment_only",
            "grain": "one row per media buy per period",
            "primary_keys": ["media_buy_id"],
        },
        "schedule": {
            "period_duration": "PT1H",
            "delivery_sla": "PT10M",
            "alignment": "utc",
        },
        "supported_finality": ["snapshot"],
        "reconciliation_mode": "delivery_only",
    }


def _account_context(configuration: ReportingConfiguration) -> ReportingAccountContext:
    route = configuration.delivery_config_id.removesuffix("-delivery")
    capabilities = redacted_capabilities()
    return ReportingAccountContext(
        account_id=configuration.account_id,
        adapter=route,
        currency="USD",
        account_timezone=configuration.account_timezone,
        source_scope=capabilities.source_scope,
        snapshot_offering_id=SNAPSHOT_OFFERING_ID,
        requested_dimensions=("campaign_id",),
        capability_offering=_capability_offering(route),
        publication_namespace="reporting-source:fixture",
    )


def _account_binding(
    label: str,
) -> tuple[
    ReportingConfiguration,
    ReportingAccountContext,
    ReportingSourceCapabilitiesV1,
    dict[str, Any],
]:
    definition = replace(
        DEFINITION,
        report_definition_uri=f"https://contracts.example.test/reporting/{label}",
        report_definition_sha256=label * 64,
    )
    configuration = replace(_configuration(account_id=f"account-{label}"), definition=definition)
    raw = redacted_capabilities().model_dump(mode="json")
    raw["source_scope"]["source_account_id"] = configuration.account_id
    raw["capability_version"] = f"fixture-{label}"
    for offering in raw["offerings"]:
        offering["offering_id"] = f"{offering['offering_id']}_{label}"
        offering["source_timezone"] = "UTC"
        offering["product_ids"] = [configuration.report_definition_id]
        offering["contract"]["report_definition_uri"] = definition.report_definition_uri
        offering["contract"]["report_definition_sha256"] = definition.report_definition_sha256
    raw["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(raw)
    capabilities = ReportingSourceCapabilitiesV1.model_validate(raw)
    public = _capability_offering("gam")
    public["offering_id"] = f"GAM_SNAPSHOT_{label}"
    public["report_definition_uri"] = definition.report_definition_uri
    public["report_definition_sha256"] = definition.report_definition_sha256
    context = replace(
        _account_context(configuration),
        source_scope=capabilities.source_scope,
        snapshot_offering_id=capabilities.offerings[0].offering_id,
        capability_offering=public,
        source_capabilities=capabilities,
    )
    configuration = replace(configuration, account_binding_sha256=context.binding_sha256())
    return configuration, context, capabilities, public


def _capabilities_with_digest(
    capabilities: ReportingSourceCapabilitiesV1, digest: str
) -> ReportingSourceCapabilitiesV1:
    raw = capabilities.model_dump(mode="json")
    for offering in raw["offerings"]:
        offering["contract"]["report_definition_sha256"] = digest
    raw["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(raw)
    return ReportingSourceCapabilitiesV1.model_validate(raw)


def _rows(impressions: int) -> list[dict[str, Any]]:
    return [
        {
            "media_buy_id": "media-buy-redacted",
            "campaign_id": "campaign-redacted-1",
            "impressions": impressions,
            "spend": "1.25",
        }
    ]


def _finality_service(
    configuration: ReportingConfiguration,
    *,
    snapshot: bool,
    official: bool,
    close: bool = False,
    store: InMemoryReportingLedgerStore | None = None,
    producer_factory: ProducerFactory = ReportingProducer,
    results: tuple[InlineFetchResult | None, ...] = (),
    clock: DeterministicReportingClock | None = None,
    source_format: str | None = None,
    cadence: str | None = None,
    products: tuple[str, ...] = (),
    adapter_type: type[ScriptedReportingAdapter] = ScriptedReportingAdapter,
) -> ReliableReportingService:
    public = _capability_offering("gam")
    public["supported_finality"] = [configuration.required_finality]
    context = replace(
        _account_context(configuration),
        snapshot_offering_id=SNAPSHOT_OFFERING_ID if snapshot else None,
        official_offering_id=OFFICIAL_OFFERING_ID if official else None,
        capability_offering=public,
    )
    raw = redacted_capabilities().model_dump(mode="json")
    for offering in raw["offerings"]:
        offering.update(
            source_timezone="UTC", product_ids=products or [configuration.report_definition_id]
        )
        offering["windowing"]["minimum_window"] = "PT1H"
    if close:
        raw["offerings"][0].update(restatement_window="P1D", official_close_lag="P2D")
    if cadence is not None:
        raw["offerings"][0].update(restatement_window="P1D", restatement_cadence=cadence)
    raw["offerings"] = [
        offering for offering, enabled in zip(raw["offerings"], (snapshot, official)) if enabled
    ]
    if source_format:
        for offering in raw["offerings"]:
            offering["formats"] = [{"media_type": source_format, "compression": "none"}]
    raw["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(raw)
    adapter = adapter_type(ReportingSourceCapabilitiesV1.model_validate(raw), results)
    service = ReliableReportingService(
        store=store or InMemoryReportingLedgerStore(),
        account_context=lambda _: context,
        producer_factory=producer_factory,
        clock=clock,
    )
    service.sources.register("gam", adapter, capability_offerings=[public])
    return service


async def test_official_configuration_requires_a_selected_finality_policy() -> None:
    configuration = replace(_configuration(), required_finality="official")
    public = {**_capability_offering("gam"), "supported_finality": ["official"]}
    context = replace(
        _account_context(configuration),
        snapshot_offering_id=None,
        official_offering_id=OFFICIAL_OFFERING_ID,
        capability_offering=public,
    )
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register(
        "gam", ScriptedReportingAdapter(redacted_capabilities(), []), capability_offerings=[public]
    )

    with pytest.raises(ReliableReportingConfigurationError, match="selected finality policy"):
        await service.configure(configuration)

    snapshot = await service.store.read_status_snapshot(
        caller=ReportingStatusCaller(configuration.account_id, configuration.consumer_id)
    )
    assert snapshot.configurations == ()


async def test_snapshot_close_requires_a_selected_finality_policy() -> None:
    configuration = _configuration()
    capabilities = redacted_capabilities().model_dump(mode="json")
    capabilities["offerings"][0].update(restatement_window="P1D", official_close_lag="P2D")
    capabilities["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(capabilities)
    service = ReliableReportingService.memory(account_context=_account_context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(ReportingSourceCapabilitiesV1.model_validate(capabilities), []),
    )

    with pytest.raises(ReliableReportingConfigurationError, match="selected finality policy"):
        await service.configure(configuration)


async def test_cutoff_policy_rejects_an_authoritative_only_source() -> None:
    configuration = replace(
        _configuration(),
        required_finality="official",
        definition=replace(
            DEFINITION,
            finality_policy=ReportingContractualCutoffPolicy("cutoff-v1", "P2D"),
        ),
    )
    public = {**_capability_offering("gam"), "supported_finality": ["official"]}
    context = replace(
        _account_context(configuration),
        snapshot_offering_id=None,
        official_offering_id=OFFICIAL_OFFERING_ID,
        capability_offering=public,
    )
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register(
        "gam", ScriptedReportingAdapter(redacted_capabilities(), []), capability_offerings=[public]
    )

    with pytest.raises(ReliableReportingConfigurationError, match="snapshot source offering"):
        await service.configure(configuration)


async def test_service_routes_two_frozen_generations_and_resolves_each_once() -> None:
    clock = DeterministicReportingClock(NOW)
    resolutions: list[str] = []

    def resolve(configuration: ReportingConfiguration) -> ReportingAccountContext:
        resolutions.append(configuration.delivery_config_id)
        return _account_context(configuration)

    service = ReliableReportingService.memory(account_context=resolve, clock=clock)
    gam = ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)])
    freewheel = ScriptedReportingAdapter(redacted_capabilities(), [_rows(20)])
    service.sources.register("gam", gam, capability_offerings=[_capability_offering("gam")])
    service.sources.register(
        "freewheel", freewheel, capability_offerings=[_capability_offering("freewheel")]
    )
    gam_config = _configuration("gam")
    freewheel_config = _configuration("freewheel")
    await service.configure(gam_config)
    await service.configure(freewheel_config)
    await service.configure(gam_config)  # the frozen generation is idempotent

    turn = await service.run_worker(now=NOW)

    assert resolutions == ["gam-delivery", "freewheel-delivery"]
    assert set(turn.configurations) == {
        _generation_key("gam"),
        _generation_key("freewheel"),
    }
    assert all(item.revisions_committed for item in turn.configurations.values())
    assert len(gam.calls) == len(freewheel.calls) == 1
    assert gam.calls[0].identity.delivery_config_id == "gam-delivery"
    assert freewheel.calls[0].identity.delivery_config_id == "freewheel-delivery"


async def test_agent_rejects_an_offering_not_registered_for_the_agent() -> None:
    first, first_context, first_capabilities, first_public = _account_binding("c")
    second, second_context, _, _ = _account_binding("d")
    contexts = {first.account_id: first_context, second.account_id: second_context}
    service = ReliableReportingService.memory(
        account_context=lambda configuration: contexts[configuration.account_id]
    )
    service.sources.register(
        "gam", ScriptedReportingAdapter(first_capabilities, []), capability_offerings=[first_public]
    )
    await service.configure(first)
    with pytest.raises(ReliableReportingConfigurationError, match="registered public offering"):
        await service.configure(second)


async def test_account_source_can_use_an_offering_registered_by_the_agent() -> None:
    configuration, context, capabilities, public = _account_binding("c")
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register("gam", ScriptedReportingAdapter(capabilities, []))
    service.sources.register(
        "another-source", ScriptedReportingAdapter(capabilities, []), capability_offerings=[public]
    )
    await service.configure(configuration)
    assert service.capability_block()["offerings"] == [public]


async def test_capabilities_use_agent_offerings_for_every_account() -> None:
    configuration, context, capabilities, public = _account_binding("c")
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register(
        "gam", ScriptedReportingAdapter(capabilities, []), capability_offerings=[public]
    )
    await service.configure(configuration)
    other = ReliableReportingService.memory(account_context=lambda _: context)
    _, _, other_capabilities, other_public = _account_binding("d")
    other.sources.register(
        "gam", ScriptedReportingAdapter(other_capabilities, []), capability_offerings=[other_public]
    )
    first = service.capability_block()
    assert first["offerings"] == [public]
    assert other.capability_block()["offerings"] == [other_public]


async def test_context_offerings_are_shared_and_deduplicated_across_callers() -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), []),
        capability_offerings=[_capability_offering("gam")],
    )
    service.sources.register("freewheel", ScriptedReportingAdapter(redacted_capabilities(), []))
    await service.configure(_configuration("gam", account_id="account-a"))
    await service.configure(_configuration("freewheel", account_id="account-b"))

    class Seller(ADCPHandler):
        async def get_adcp_capabilities(self, params: Any, context: Any = None) -> Any:
            return {"supported_protocols": ["media_buy"]}

    handler = service.install(Seller())
    first = await handler.get_adcp_capabilities(
        {}, SimpleNamespace(account_id="account-a", resolved_adcp_version="3.3")
    )
    second = await handler.get_adcp_capabilities(
        {}, SimpleNamespace(account_id="account-b", resolved_adcp_version="3.3")
    )
    expected = [_capability_offering("freewheel"), _capability_offering("gam")]
    assert first["media_buy"]["reporting_delivery"]["offerings"] == expected
    assert second["media_buy"]["reporting_delivery"]["offerings"] == expected


async def test_account_sources_share_storage_and_use_the_agent_offering() -> None:
    first, first_context, capabilities, public = _account_binding("c")
    second_context = replace(first_context, account_id="account-other")
    second = replace(
        first,
        account_id=second_context.account_id,
        account_binding_sha256=second_context.binding_sha256(),
        automated_recovery_window=timedelta(days=2),
        status_retention_days=500,
    )
    contexts = {first.account_id: first_context, second.account_id: second_context}
    service = ReliableReportingService.memory(
        account_context=lambda configuration: contexts[configuration.account_id]
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(capabilities, [_rows(10), _rows(20)]),
        capability_offerings=[public],
    )
    await service.configure(first)
    await service.configure(second)
    first_source = service._bindings[first.generation_key].producer._source
    second_source = service._bindings[second.generation_key].producer._source
    assert first_source.capabilities == second_source.capabilities == capabilities
    assert first_source._staging is second_source._staging
    assert first_source._seals is second_source._seals
    assert service.capability_block()["offerings"] == [public]


async def test_account_capability_rejects_a_conflicting_registered_offering_id() -> None:
    configuration, context, capabilities, public = _account_binding("c")
    conflicting = {**public, "report_definition_sha256": "e" * 64}
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(_capabilities_with_digest(capabilities, "e" * 64), []),
        capability_offerings=[conflicting],
    )

    with pytest.raises(ReliableReportingConfigurationError, match="registered public offering"):
        await service.configure(configuration)


async def test_account_capability_rejects_reusing_an_offering_id_for_another_generation() -> None:
    first, context, capabilities, public = _account_binding("c")
    revised_context = replace(
        context,
        capability_offering={**public, "standard_dimensions": ["country"]},
    )
    second = replace(
        first,
        delivery_config_version=2,
        account_binding_sha256=revised_context.binding_sha256(),
    )
    contexts = {1: context, 2: revised_context}
    service = ReliableReportingService.memory(
        account_context=lambda configuration: contexts[configuration.delivery_config_version]
    )
    service.sources.register(
        "gam", ScriptedReportingAdapter(capabilities, []), capability_offerings=[public]
    )
    await service.configure(first)

    with pytest.raises(ReliableReportingConfigurationError, match="registered public offering"):
        await service.configure(second)
    assert first.generation_key in service._pending_bindings
    assert second.generation_key not in service._pending_bindings


async def test_account_capabilities_keep_the_registered_source_authority() -> None:
    configuration, context, capabilities, public = _account_binding("c")

    class AuthorizedAdapter(ScriptedReportingAdapter):
        def __init__(self) -> None:
            super().__init__(capabilities, [])
            self.checked: list[ReportingConfigurationGenerationKey] = []

        def configuration_binding(self, item: ReportingConfiguration) -> None:
            self.checked.append(item.generation_key)
            return None

    adapter = AuthorizedAdapter()
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register("gam", adapter, capability_offerings=[public])
    await service.configure(configuration)

    source = service._bindings[configuration.generation_key].producer._source
    assert source.configuration_binding(configuration) is None
    assert adapter.checked == [configuration.generation_key]


async def test_account_capabilities_bind_a_selected_official_source() -> None:
    configuration, context, capabilities, public = _account_binding("c")
    configuration = replace(
        configuration,
        required_finality="official",
        schedule=replace(configuration.schedule, period_duration="P1D"),
        definition=replace(
            configuration.definition,
            finality_policy=ReportingSourceFinalPolicy("declared-close", "delivery.is_final"),
        ),
    )
    context = replace(
        context,
        snapshot_offering_id=None,
        official_offering_id=capabilities.offerings[1].offering_id,
        capability_offering={
            **public,
            "schedule": {**public["schedule"], "period_duration": "P1D"},
            "supported_finality": ["official"],
        },
    )
    configuration = replace(configuration, account_binding_sha256=context.binding_sha256())
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(capabilities, []),
        capability_offerings=[context.capability_offering],
    )

    await service.configure(configuration)

    source = service._bindings[configuration.generation_key].producer._source
    assert source.capabilities.capabilities_sha256 == capabilities.capabilities_sha256
    assert configuration.generation_key in service._bindings


async def test_decisioning_capabilities_are_identical_for_two_accounts() -> None:
    from adcp.decisioning import DecisioningCapabilities, DecisioningPlatform, SingletonAccounts
    from adcp.decisioning.capabilities import Account, SupportedProtocol
    from adcp.decisioning.serve import create_adcp_server_from_platform
    from adcp.server import AccountAwareToolContext

    first, context, capabilities, public = _account_binding("a")
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register(
        "gam", ScriptedReportingAdapter(capabilities, []), capability_offerings=[public]
    )
    await service.configure(first)

    class Seller(DecisioningPlatform):
        capabilities = DecisioningCapabilities(
            supported_protocols=[SupportedProtocol.media_buy],
            account=Account(supported_billing=["agent"]),
        )
        accounts = SingletonAccounts(account_id=first.account_id)

    handler, executor, _registry = create_adcp_server_from_platform(
        service.install(Seller()), validate_at_init=False, auto_emit_completion_webhooks=False
    )
    try:
        first_response = await handler.get_adcp_capabilities(
            {},
            AccountAwareToolContext(account_id=first.account_id, resolved_adcp_version="3.3"),
        )
        second_response = await handler.get_adcp_capabilities(
            {},
            AccountAwareToolContext(account_id="account-other", resolved_adcp_version="3.3"),
        )
    finally:
        executor.shutdown(wait=True)
        await service.close()

    assert first_response["media_buy"]["reporting_delivery"]["offerings"] == [public]
    assert second_response["media_buy"]["reporting_delivery"]["offerings"] == [public]


@pytest.mark.parametrize(
    "mismatch",
    [
        "source_scope",
        "definition",
        "public_contract",
        "source_class",
        "format",
        "window",
        "requested_metric",
        "requested_dimension",
        "product",
        "source_timezone",
        "adapter_build",
        "checksum",
        "publication_namespace",
        "schedule",
        "period_timezone",
        "period_anchor",
        "managed_method",
        "reconciliation_mode",
        "unsupported_finality",
    ],
)
async def test_account_capability_mismatch_is_rejected_before_binding(mismatch: str) -> None:
    configuration, context, capabilities, public = _account_binding("c")
    if mismatch == "source_scope":
        context = replace(context, source_scope={"source_account_id": "another-account"})
    elif mismatch == "definition":
        context = replace(
            context, source_capabilities=_capabilities_with_digest(capabilities, "e" * 64)
        )
    elif mismatch == "public_contract":
        context = replace(
            context,
            capability_offering={**public, "report_definition_sha256": "e" * 64},
        )
    elif mismatch == "source_class":
        context = replace(context, snapshot_offering_id=capabilities.offerings[1].offering_id)
    elif mismatch == "requested_metric":
        context = replace(context, requested_metrics=("impressions", "clicks"))
    elif mismatch == "requested_dimension":
        context = replace(context, requested_dimensions=("missing_dimension",))
    elif mismatch == "publication_namespace":
        context = replace(context, publication_namespace="reporting-source:other")
    elif mismatch == "schedule":
        context = replace(
            context,
            capability_offering={
                **public,
                "schedule": {**public["schedule"], "delivery_sla": "PT15M"},
            },
        )
    elif mismatch in {"period_timezone", "period_anchor"}:
        field_name = "period_timezone" if mismatch == "period_timezone" else "period_anchor"
        field_value = "Europe/Berlin" if mismatch == "period_timezone" else "2026-11-01T00:00:00Z"
        context = replace(
            context,
            capability_offering={
                **public,
                "schedule": {**public["schedule"], field_name: field_value},
            },
        )
    elif mismatch == "managed_method":
        context = replace(
            context,
            capability_offering={
                **public,
                "method": {
                    "pattern": "file_transfer",
                    "transport": "https",
                    "orchestration": "producer_managed",
                    "destination_modes": ["existing"],
                },
            },
        )
    elif mismatch == "reconciliation_mode":
        context = replace(
            context, capability_offering={**public, "reconciliation_mode": "consumer_receipt"}
        )
    elif mismatch == "unsupported_finality":
        context = replace(
            context,
            capability_offering={**public, "supported_finality": ["snapshot", "official"]},
        )
    elif mismatch in {"format", "window", "source_timezone", "adapter_build", "product"}:
        raw = capabilities.model_dump(mode="json")
        if mismatch == "format":
            raw["offerings"][0]["formats"] = [
                {"media_type": "application/x-ndjson", "compression": "gzip"}
            ]
        elif mismatch == "window":
            raw["offerings"][0]["windowing"]["minimum_window"] = "P1D"
        elif mismatch == "source_timezone":
            raw["offerings"][0]["source_timezone"] = "America/New_York"
        elif mismatch == "product":
            raw["offerings"][0]["product_ids"] = ["another-product"]
        else:
            raw["adapter_build"]["adapter_version"] = "another-build"
        raw["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(raw)
        context = replace(
            context, source_capabilities=ReportingSourceCapabilitiesV1.model_validate(raw)
        )
    else:
        context = replace(
            context,
            source_capabilities=capabilities.model_copy(
                update={"capability_version": "edited-without-checksum"}
            ),
        )
    service = ReliableReportingService.memory(account_context=lambda _: context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(capabilities, []),
        capability_offerings=[public],
    )
    configuration = replace(configuration, account_binding_sha256=context.binding_sha256())

    with pytest.raises(ReliableReportingConfigurationError):
        await service.configure(configuration)

    assert configuration.generation_key not in service._bindings
    assert configuration.generation_key not in service._pending_bindings


async def test_account_capabilities_recover_the_original_generation_contract() -> None:
    configuration, context, capabilities, public = _account_binding("c")
    configuration = replace(configuration, account_binding_sha256=context.binding_sha256())
    store = InMemoryReportingLedgerStore()

    def service_for(
        resolved: ReportingAccountContext, offering: dict[str, Any] = public
    ) -> ReliableReportingService:
        service = ReliableReportingService(store=store, account_context=lambda _: resolved)
        service.sources.register(
            "gam",
            ScriptedReportingAdapter(capabilities, []),
            capability_offerings=[offering],
        )
        return service

    original = service_for(context)
    await original.configure(configuration)
    await original.initialize()

    recovered = service_for(context)
    await recovered.initialize()
    source = recovered._bindings[configuration.generation_key].producer._source
    assert source.capabilities.capabilities_sha256 == capabilities.capabilities_sha256

    changed = replace(
        context,
        source_capabilities=_capabilities_with_digest(capabilities, "e" * 64),
        capability_offering={**public, "report_definition_sha256": "e" * 64},
    )
    with pytest.raises(ReliableReportingConfigurationError):
        await service_for(changed).initialize()

    raw = capabilities.model_dump(mode="json")
    raw["offerings"][0]["fastest_safe_cadence"] = "PT48M"
    raw["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(raw)
    changed_source = replace(
        context, source_capabilities=ReportingSourceCapabilitiesV1.model_validate(raw)
    )
    with pytest.raises(ReliableReportingConfigurationError):
        await service_for(changed_source).initialize()

    changed_offering = {**public, "standard_dimensions": ["campaign_id"]}
    changed_public = replace(context, capability_offering=changed_offering)
    with pytest.raises(ReliableReportingConfigurationError):
        await service_for(changed_public, changed_offering).initialize()
    assert await store.list_all_configurations() == (configuration,)


async def test_recovery_preserves_a_generation_without_a_binding_digest() -> None:
    configuration = _configuration()
    assert configuration.account_binding_sha256 is None
    store = InMemoryReportingLedgerStore()

    def service_for() -> ReliableReportingService:
        service = ReliableReportingService(store=store, account_context=_account_context)
        service.sources.register(
            "gam",
            ScriptedReportingAdapter(redacted_capabilities(), []),
            capability_offerings=[_capability_offering("gam")],
        )
        return service

    original = service_for()
    await original.configure(configuration)
    await original.initialize()
    recovered = service_for()
    await recovered.initialize()
    assert recovered._bindings[configuration.generation_key].configuration == configuration
    assert await store.list_all_configurations() == (configuration,)


@pytest.mark.parametrize("window", [None, timedelta(0), timedelta(minutes=2)])
async def test_service_exposes_first_read_jitter_control(window: timedelta | None) -> None:
    service = ReliableReportingService.memory(
        account_context=_account_context, read_jitter_window=window
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)]),
        capability_offerings=[_capability_offering("gam")],
    )
    await service.configure(_configuration())
    assert service._bindings[_generation_key("gam")].producer._read_jitter_window == (
        timedelta(minutes=5) if window is None else window
    )


def test_service_refuses_negative_read_jitter_window() -> None:
    with pytest.raises(ReliableReportingConfigurationError, match="nonnegative"):
        ReliableReportingService.memory(
            account_context=_account_context, read_jitter_window=timedelta(seconds=-1)
        )


async def test_default_jitter_preserves_existing_custom_producer_factory_signature() -> None:
    from adcp.reporting.ledger import ReportingProducer

    def factory(*, source, offerings, store, object_reader, escalation, worker_id, clock):
        return ReportingProducer(
            source=source,
            offerings=offerings,
            store=store,
            object_reader=object_reader,
            escalation=escalation,
            worker_id=worker_id,
            clock=clock,
        )

    service = ReliableReportingService.memory(
        account_context=_account_context, producer_factory=factory
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)]),
        capability_offerings=[_capability_offering("gam")],
    )
    await service.configure(_configuration())
    assert service._bindings[_generation_key("gam")].producer._read_jitter_window == timedelta(
        minutes=5
    )


async def test_service_serves_status_and_exact_revision_content() -> None:
    clock = DeterministicReportingClock(NOW)
    service = ReliableReportingService.memory(
        account_context=_account_context,
        caller_resolver=lambda _request, _context: ReportingStatusCaller(
            account_id="account-redacted", consumer_id="buyer-1"
        ),
        clock=clock,
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(17)]),
        capability_offerings=[_capability_offering("gam")],
    )
    await service.configure(_configuration())
    turn = await service.run_worker(now=NOW)
    revision_id = turn.configurations[_generation_key("gam")].revisions_committed[0]

    status = await service.get_reporting_status({"view": "periods"})
    assert status["revisions"][0]["reporting_revision_id"] == revision_id
    fallback = await ReportingStatusHandler(service.store).handle(
        {"view": "revision", "reporting_revision_id": revision_id},
        caller=ReportingStatusCaller("account-redacted", "buyer-1"),
    )

    snapshot_reads = 0
    read_status_snapshot = service.store.read_status_snapshot

    async def counted_status_snapshot(*, caller):
        nonlocal snapshot_reads
        snapshot_reads += 1
        return await read_status_snapshot(caller=caller)

    service.store.read_status_snapshot = counted_status_snapshot  # type: ignore[method-assign]
    exact = await service.get_revision_content(
        {
            "reporting_revision_id": revision_id,
            "pagination": {"limit": 100},
            "context": {"trace": "kept"},
        }
    )
    parsed = GetMediaBuyDeliveryResponse.model_validate(exact)
    assert parsed.reporting_revision_binding.reporting_revision_id == revision_id
    assert exact["reporting_revision"] == fallback["revision"]
    assert exact["reporting_rows"][0]["impressions"] == 17

    assert exact["context"] == {"trace": "kept"}
    assert snapshot_reads == 0

    foreign = ReliableReportingService(
        store=service.store,
        account_context=_account_context,
        caller_resolver=lambda *_: ReportingStatusCaller("account-redacted", "buyer-2"),
        clock=clock,
    )
    with pytest.raises(LedgerConflictError) as error:
        await foreign._get_revision_content({"reporting_revision_id": revision_id}, None)
    assert error.value.code == "REFERENCE_NOT_FOUND"


async def test_service_passes_status_walk_ttl_to_store(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.test_reporting_ledger import CALLER
    from tests.test_reporting_status_paging import _ledger

    store = await _ledger(2)
    saved_ttls: list[timedelta] = []
    save_status_walk = store.save_status_walk

    async def record_status_walk(walk: Any, *, ttl: timedelta) -> None:
        saved_ttls.append(ttl)
        await save_status_walk(walk, ttl=ttl)

    monkeypatch.setattr(store, "save_status_walk", record_status_walk)
    service = ReliableReportingService(
        store=store,
        account_context=_account_context,
        caller_resolver=lambda _request, _context: CALLER,
        status_walk_ttl=timedelta(minutes=90),
    )

    response = await service._get_reporting_status(
        {"view": "periods", "pagination": {"max_results": 1}}, None
    )

    assert response["pagination"]["has_more"]
    assert saved_ttls == [timedelta(minutes=90)]


@pytest.mark.parametrize("ttl", [timedelta(0), timedelta(minutes=-1), "90 minutes"])
def test_service_rejects_invalid_status_walk_ttl(ttl: Any) -> None:
    with pytest.raises(ValueError, match="status_walk_ttl must be a positive timedelta"):
        ReliableReportingService.memory(account_context=_account_context, status_walk_ttl=ttl)


async def test_install_preserves_handlers_and_intercepts_only_exact_reads() -> None:
    clock = DeterministicReportingClock(NOW)
    service = ReliableReportingService.memory(
        account_context=_account_context,
        caller_resolver=lambda _request, _context: ReportingStatusCaller(
            account_id="account-redacted", consumer_id="buyer-1"
        ),
        clock=clock,
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(7)]),
        capability_offerings=[_capability_offering("gam")],
    )
    await service.configure(_configuration())
    turn = await service.run_worker(now=NOW)
    revision_id = turn.configurations[_generation_key("gam")].revisions_committed[0]

    class Seller(ADCPHandler):
        async def get_adcp_capabilities(self, params: Any, context: Any = None) -> Any:
            return {"supported_protocols": ["media_buy"]}

        async def get_products(self, params: Any, context: Any = None) -> Any:
            return {"products": [{"product_id": "kept"}]}

        async def get_media_buy_delivery(self, params: Any, context: Any = None) -> Any:
            return {"legacy": True}

    seller = service.install(Seller())
    assert (await seller.get_products({}))["products"][0]["product_id"] == "kept"
    assert await seller.get_media_buy_delivery({}) == {"legacy": True}
    exact = await seller.get_media_buy_delivery({"reporting_revision_id": revision_id})
    assert exact["reporting_revision_binding"]["reporting_revision_id"] == revision_id
    capabilities = await seller.get_adcp_capabilities(
        {}, SimpleNamespace(account_id="account-redacted")
    )
    assert capabilities["media_buy"]["reporting_delivery"]["supported"] is True
    tools = {item["name"] for item in get_tools_for_handler(seller, _include_schemas=False)}
    assert {"get_products", "get_reporting_status", "get_media_buy_delivery"} <= tools


@pytest.mark.parametrize("consumer_status_enabled", [False, True])
async def test_capability_block_is_schema_valid_and_only_advertises_installed_tiers(
    consumer_status_enabled: bool,
) -> None:
    service = ReliableReportingService.memory(
        account_context=_account_context, consumer_status_enabled=consumer_status_enabled
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(1)]),
        capability_offerings=[_capability_offering("gam")],
    )
    await service.configure(_configuration())
    assert service.capability_block()["offerings"]
    await service.initialize()
    assert service.capability_block()["offerings"]
    await service.start()
    block = service.capability_block()

    assert block["managed_delivery"] is False
    assert block["reconciled_billing"] is False
    assert "receipt_task" not in block
    if consumer_status_enabled:
        assert block["consumer_status_task"] == "sync_reporting_status"
    else:
        assert "consumer_status_task" not in block
    validator = get_named_validator("core/reporting-delivery-capabilities.json")
    assert validator is not None
    assert list(validator.iter_errors(block)) == []
    await service.close()


async def test_startup_rejects_impossible_component_combinations() -> None:
    class Worker:
        async def run_once(self) -> None:
            return None

    class Receipts:
        async def handle(self, request: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
            return request

    with pytest.raises(ReliableReportingConfigurationError, match="attempt storage"):
        await ReliableReportingService.memory(
            account_context=_account_context, notification_worker=Worker()
        ).initialize()
    with pytest.raises(ReliableReportingConfigurationError, match="managed delivery"):
        await ReliableReportingService.memory(
            account_context=_account_context, receipt_handler=Receipts()
        ).initialize()
    with pytest.raises(ReliableReportingConfigurationError, match="reconciled billing"):
        await ReliableReportingService.memory(
            account_context=_account_context, reconciled_billing=True
        ).initialize()


async def test_worker_isolates_configuration_and_extension_errors_and_retries() -> None:
    configuration_error = LedgerConflictError("LEASE_LOST", "secret-store-body")
    errors: list[tuple[str, BaseException]] = []

    class FlakyLedger(InMemoryReportingLedgerStore):
        failed = False

        async def find_obligation(self, **kwargs: Any) -> Any:
            if kwargs["account_id"] == "account-a" and not self.failed:
                self.failed = True
                raise configuration_error
            return await super().find_obligation(**kwargs)

    class FlakyWorker:
        def __init__(self, name: str) -> None:
            self.name = name
            self.error = RuntimeError(f"secret-{name}-body")
            self.calls = 0

        async def run_once(self) -> str:
            self.calls += 1
            if self.calls == 1:
                raise self.error
            return self.name

    materializer = FlakyWorker("materialization")
    notifier = FlakyWorker("notification")
    service = ReliableReportingService(
        store=FlakyLedger(),
        account_context=_account_context,
        clock=lambda: NOW,
        materialization_worker=materializer,
        notification_worker=notifier,
        notification_attempt_store=object(),
        worker_error_handler=lambda component, error: errors.append((component, error)),
    )
    adapter = ScriptedReportingAdapter(redacted_capabilities(), [_rows(10), _rows(20)])
    service.sources.register("gam", adapter, capability_offerings=[_capability_offering("gam")])
    failed_config = _configuration(account_id="account-a")
    healthy_config = _configuration(account_id="account-b")
    await service.configure(failed_config)
    await service.configure(healthy_config)
    try:
        first = await service.run_worker()
        assert first.configuration_errors == {failed_config.generation_key: configuration_error}
        assert set(first.configurations) == {healthy_config.generation_key}
        assert first.configurations[healthy_config.generation_key].revisions_committed
        assert first.extension_errors == {
            "materialization": materializer.error,
            "notification": notifier.error,
        }
        assert first.did_work
        assert errors == [
            ("configuration:account-a:gam-delivery@1", configuration_error),
            ("materialization", materializer.error),
            ("notification", notifier.error),
        ]
        assert service.ready
        assert service.failure is None

        recovered = await service.run_worker()
        assert not recovered.configuration_errors
        assert not recovered.extension_errors
        assert recovered.configurations[failed_config.generation_key].revisions_committed
        assert recovered.extension_results == ["materialization", "notification"]
        assert len(adapter.calls) == 2
        assert service.ready
    finally:
        await service.close()
    await service.wait()


async def test_scheduled_lock_retry_runs_before_the_full_pass_finishes() -> None:
    from adcp.reporting.inline_storage import _InlineStorageLockContentionError

    retry_finished = asyncio.Event()
    release_other_configuration = asyncio.Event()
    attempts = 0
    service = ReliableReportingService.memory(
        account_context=_account_context,
        clock=lambda: NOW,
        worker_interval=timedelta(hours=1),
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)]),
        capability_offerings=[_capability_offering("gam")],
    )
    failed = _configuration(account_id="account-a")
    other = _configuration(account_id="account-b")
    await service.configure(failed)
    await service.configure(other)
    await service.initialize()

    async def contested(*args: Any, **kwargs: Any) -> WorkerTurn:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise _InlineStorageLockContentionError()
        retry_finished.set()
        return WorkerTurn()

    async def slow(*args: Any, **kwargs: Any) -> WorkerTurn:
        await release_other_configuration.wait()
        return WorkerTurn()

    service._bindings[failed.generation_key].producer.run_configuration = contested
    service._bindings[other.generation_key].producer.run_configuration = slow
    try:
        await service.start()
        await asyncio.wait_for(retry_finished.wait(), 4)
        assert attempts == 2
    finally:
        release_other_configuration.set()
        await service.close()


async def test_reconfigured_worker_releases_idle_generation_guards() -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), []),
        capability_offerings=[_capability_offering("gam")],
    )
    try:
        for version in range(1, 6):
            configuration = replace(_configuration(), delivery_config_version=version)
            await service.configure(configuration)
            await service.run_worker()
            assert service._generation_locks == {}
    finally:
        await service.close()


async def test_removed_generation_keeps_guard_until_waiting_turns_finish(monkeypatch) -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), []),
        capability_offerings=[_capability_offering("gam")],
    )
    configuration = _configuration()
    await service.configure(configuration)
    await service.initialize()
    key = configuration.generation_key
    first_entered, second_entered = asyncio.Event(), asyncio.Event()
    release_first, release_second = asyncio.Event(), asyncio.Event()

    async def turn(entered: asyncio.Event, release: asyncio.Event) -> None:
        async with service._generation_turn(key):
            entered.set()
            await release.wait()

    first = asyncio.create_task(turn(first_entered, release_first))
    second: asyncio.Task[None] | None = None
    try:
        await first_entered.wait()
        guard = service._generation_locks[key]
        second = asyncio.create_task(turn(second_entered, release_second))
        await asyncio.sleep(0)
        assert service._generation_lock_users[key] == 2

        async def unavailable(_store: InMemoryReportingLedgerStore) -> tuple[()]:
            return ()

        monkeypatch.setattr(InMemoryReportingLedgerStore, "list_all_configurations", unavailable)
        await service._refresh_agent_bindings()
        assert key not in service._bindings
        assert service._generation_locks[key] is guard

        release_first.set()
        await second_entered.wait()
        assert service._generation_locks[key] is guard
        release_second.set()
        await asyncio.gather(first, second)
        assert key not in service._generation_locks
    finally:
        release_first.set()
        release_second.set()
        if second is not None:
            await asyncio.gather(first, second, return_exceptions=True)
        else:
            await asyncio.gather(first, return_exceptions=True)
        await service.close()


async def test_removed_generation_releases_guard_after_retry_finishes(monkeypatch) -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), []),
        capability_offerings=[_capability_offering("gam")],
    )
    configuration = _configuration()
    await service.configure(configuration)
    await service.initialize()
    key = configuration.generation_key
    monkeypatch.setattr("adcp.reporting.service._LOCK_RETRY_INITIAL_SECONDS", 0.01)

    async def unavailable(_store: InMemoryReportingLedgerStore) -> tuple[()]:
        return ()

    monkeypatch.setattr(InMemoryReportingLedgerStore, "list_all_configurations", unavailable)
    service._scheduled_retry_enabled = True
    async with service._generation_turn(key):
        service._schedule_lock_retry(key)
    retry = service._lock_retry_tasks[key]
    try:
        await service._refresh_agent_bindings()
        assert key not in service._bindings
        assert key in service._generation_locks
        await asyncio.wait_for(retry, 1)
        assert key not in service._lock_retry_tasks
        assert key not in service._generation_locks
    finally:
        service._scheduled_retry_enabled = False
        if not retry.done():
            retry.cancel()
            await asyncio.gather(retry, return_exceptions=True)
        await service.close()


def test_retry_classifies_only_lock_contention() -> None:
    from adcp.reporting.inline_storage import InlineStorageError, _InlineStorageLockContentionError

    service = ReliableReportingService.memory(account_context=_account_context)
    storage_error = InlineStorageError("RESOURCE_UNAVAILABLE")
    assert not service._is_lock_contention(storage_error)
    assert service._is_lock_contention(_InlineStorageLockContentionError())
    assert not service._is_lock_contention(RuntimeError("other failure"))


async def test_scheduled_retry_commits_after_real_postgres_row_lock_timeout(monkeypatch) -> None:
    psycopg = pytest.importorskip("psycopg")
    from adcp_reporting_storage import PgReportingLedgerStore
    from adcp_reporting_storage.migrations import migrate
    from adcp_reporting_storage.outbox.status_pg import PgStatusNotificationStore

    from tests.conformance.reporting._generation_support import (
        isolated_reporting_pool,
        obligation_for,
    )
    from tests.conformance.reporting.test_reporting_production_lock_retry import lock_limit

    first_failed = asyncio.Event()
    other_started = asyncio.Event()
    retry_finished = asyncio.Event()
    release_other = asyncio.Event()
    attempts = 0
    failed = _configuration(account_id="account-a")
    other = _configuration(account_id="account-b")
    obligation = obligation_for(failed)
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool, notifications=True)
        await store.create_schema()
        await migrate(pool)
        await PgStatusNotificationStore(store).create_schema()
        await store.put_configuration(failed)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO reporting_status_accounts (account_id) VALUES (%s)"
                " ON CONFLICT DO NOTHING",
                (failed.account_id,),
            )

        async def capture(_component: str, error: BaseException) -> None:
            if isinstance(error, psycopg.errors.LockNotAvailable):
                first_failed.set()

        service = ReliableReportingService(
            store=store,
            account_context=_account_context,
            clock=lambda: NOW,
            worker_interval=timedelta(hours=1),
            worker_error_handler=capture,
        )
        service.sources.register(
            "gam",
            ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)]),
            capability_offerings=[_capability_offering("gam")],
        )
        await service.configure(failed)
        await service.configure(other)
        await service.initialize()

        async def contested(*args: Any, **kwargs: Any) -> WorkerTurn:
            nonlocal attempts
            attempts += 1
            await store.commit_agent_obligation(failed, obligation)
            retry_finished.set()
            return WorkerTurn()

        async def slow(*args: Any, **kwargs: Any) -> WorkerTurn:
            other_started.set()
            await release_other.wait()
            return WorkerTurn()

        service._bindings[failed.generation_key].producer.run_configuration = contested
        service._bindings[other.generation_key].producer.run_configuration = slow
        try:
            async with lock_limit(pool, monkeypatch, "30ms"):
                async with pool.connection() as blocker, blocker.transaction():
                    await blocker.execute(
                        "SELECT 1 FROM reporting_status_accounts WHERE account_id=%s FOR UPDATE",
                        (failed.account_id,),
                    )
                    await service.start()
                    await asyncio.wait_for(first_failed.wait(), 5)
                    await asyncio.wait_for(other_started.wait(), 5)
                await asyncio.wait_for(retry_finished.wait(), 5)
            assert attempts == 2
            async with pool.connection() as connection:
                stored = await (
                    await connection.execute(
                        "SELECT reporting_obligation_id FROM reporting_obligations"
                        " WHERE account_id=%s",
                        (failed.account_id,),
                    )
                ).fetchall()
            assert stored == [(obligation.reporting_obligation_id,)]
        finally:
            release_other.set()
            await service.close()


async def test_latest_subday_service_filters_definitions_and_waits_for_the_turn_lock() -> None:
    service = ReliableReportingService.memory(account_context=_account_context, clock=lambda: NOW)
    adapter = ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)])
    service.sources.register("gam", adapter)
    configuration = _configuration()
    await service.configure(configuration)
    try:
        skipped = await service.run_latest_closed_subday_periods(
            NOW, definition_ids=["another-definition"]
        )
        assert skipped.configurations == {}
        assert adapter.calls == []

        async with service._turn_lock:
            pending = asyncio.create_task(
                service.run_latest_closed_subday_periods(
                    NOW, definition_ids=[configuration.report_definition_id]
                )
            )
            await asyncio.sleep(0)
            assert not pending.done()
        completed = await asyncio.wait_for(pending, timeout=2)
        assert set(completed.configurations) == {configuration.generation_key}
        assert completed.configuration_definition_ids == {
            configuration.generation_key: configuration.report_definition_id
        }
        assert (
            len(completed.configurations[configuration.generation_key].obligations_committed) == 1
        )
        assert len(completed.configurations[configuration.generation_key].revisions_committed) == 1
        outcome = completed.configurations[configuration.generation_key].latest_period
        assert outcome is not None
        assert outcome.state == "published"
        assert outcome.report_definition_id == configuration.report_definition_id
        assert outcome.period_end == datetime(2026, 11, 1, 3, tzinfo=timezone.utc)
        assert outcome.obligation_created_at == NOW
        assert outcome.revision_committed_at == NOW
        assert len(adapter.calls) == 1

        ordinary = await service.run_worker(now=NOW)
        assert ordinary.configurations[configuration.generation_key].revisions_committed == []
        assert len(adapter.calls) == 1
    finally:
        await service.close()


async def test_due_daily_official_runs_before_bounded_subday_catch_up() -> None:
    subday = replace(
        _configuration("aaa-history"),
        schedule=ReportingScheduleSpec(
            period_duration="PT5M", delivery_sla="PT2M", alignment="utc"
        ),
        activated_at=NOW - timedelta(days=8),
    )
    daily = replace(
        _configuration("zzz-daily"),
        schedule=ReportingScheduleSpec(period_duration="P1D", delivery_sla="PT5M", alignment="utc"),
        required_finality="official",
        activated_at=NOW - timedelta(days=2),
        definition=replace(
            DEFINITION,
            finality_policy=ReportingSourceFinalPolicy("daily-close", "delivery.is_final"),
        ),
    )
    subday_public = _capability_offering("aaa-history")
    subday_public["schedule"] = {
        "period_duration": "PT5M",
        "delivery_sla": "PT2M",
        "alignment": "utc",
    }
    daily_public = _capability_offering("zzz-daily")
    daily_public.update(
        schedule={
            "period_duration": "P1D",
            "delivery_sla": "PT5M",
            "alignment": "utc",
        },
        supported_finality=["official"],
    )
    contexts = {
        subday.delivery_config_id: replace(
            _account_context(subday), capability_offering=subday_public
        ),
        daily.delivery_config_id: replace(
            _account_context(daily),
            snapshot_offering_id=None,
            official_offering_id=OFFICIAL_OFFERING_ID,
            capability_offering=daily_public,
        ),
    }
    service = ReliableReportingService.memory(
        account_context=lambda configuration: contexts[configuration.delivery_config_id],
        clock=lambda: NOW,
    )
    catch_up_blocked = asyncio.Event()
    release_catch_up = asyncio.Event()
    call_order: list[str] = []

    class BlockingSubdayAdapter(ScriptedReportingAdapter):
        async def fetch_slice(self, request: Any) -> Any:
            self.calls.append(request)
            call_order.append("subday")
            catch_up_blocked.set()
            await release_catch_up.wait()
            return self._next()

    class DailyAdapter(ScriptedReportingAdapter):
        async def fetch_slice(self, request: Any) -> Any:
            self.calls.append(request)
            call_order.append("daily")
            return self._next()

    subday_adapter = BlockingSubdayAdapter(
        redacted_capabilities(), [_rows(1)] * 64, asynchronous=True
    )
    daily_capabilities_payload = redacted_capabilities().model_dump(mode="json")
    daily_offering = next(
        offering
        for offering in daily_capabilities_payload["offerings"]
        if offering["offering_id"] == OFFICIAL_OFFERING_ID
    )
    daily_offering.update(
        source_timezone="UTC",
        product_ids=[daily.report_definition_id],
        source_local_ready_time="00:05",
        days_after_period_end=0,
        expected_availability_lag="PT5M",
        worst_case_availability_lag="PT1H",
    )
    daily_capabilities_payload["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(
        daily_capabilities_payload
    )
    daily_capabilities = ReportingSourceCapabilitiesV1.model_validate(daily_capabilities_payload)
    daily_adapter = DailyAdapter(
        daily_capabilities,
        [
            InlineFetchResult(
                rows=_rows(10),
                finality_evidence=ReportingFinalityEvidenceV1(
                    basis="provider_declared",
                    observed_at=NOW,
                    evidence_ref="delivery.is_final",
                ),
            )
        ],
        asynchronous=True,
    )
    service.sources.register("aaa-history", subday_adapter, capability_offerings=[subday_public])
    service.sources.register("zzz-daily", daily_adapter, capability_offerings=[daily_public])
    await service.configure(subday)
    await service.configure(daily)

    turn = asyncio.create_task(service.run_worker(now=NOW))
    try:
        await asyncio.wait_for(catch_up_blocked.wait(), 10)
        release_catch_up.set()
        completed = await asyncio.wait_for(turn, 10)
        assert completed.configuration_errors == {}
        assert call_order[0] == "daily"
        daily_obligations = await service.store.list_generation_obligations(daily.generation_key)
        assert len(daily_obligations) == 1
        daily_revisions = await service.store.list_revisions(
            account_id=daily.account_id,
            reporting_obligation_id=daily_obligations[0].reporting_obligation_id,
        )
        assert len(daily_revisions) == 1
        assert daily_revisions[0].finality == "official"
        subday_obligations = await service.store.list_generation_obligations(subday.generation_key)
        assert len(subday_obligations) == 64
        assert completed.configurations[subday.generation_key].revisions_committed
    finally:
        release_catch_up.set()
        if not turn.done():
            await asyncio.wait_for(turn, 10)
        await service.close()


async def test_due_daily_worker_preempts_remaining_latest_subday_bindings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    subday = replace(
        _configuration("aaa-history"),
        schedule=ReportingScheduleSpec(
            period_duration="PT5M", delivery_sla="PT2M", alignment="utc"
        ),
        activated_at=NOW - timedelta(days=8),
    )
    second_subday = replace(
        _configuration("bbb-history"),
        schedule=ReportingScheduleSpec(
            period_duration="PT5M", delivery_sla="PT2M", alignment="utc"
        ),
        activated_at=NOW - timedelta(days=8),
    )
    daily = replace(
        _configuration("zzz-daily"),
        schedule=ReportingScheduleSpec(period_duration="P1D", delivery_sla="PT5M", alignment="utc"),
        required_finality="official",
        activated_at=NOW - timedelta(days=2),
        definition=replace(
            DEFINITION,
            finality_policy=ReportingSourceFinalPolicy("daily-close", "delivery.is_final"),
        ),
    )
    subday_public = _capability_offering("aaa-history")
    subday_public["schedule"] = {
        "period_duration": "PT5M",
        "delivery_sla": "PT2M",
        "alignment": "utc",
    }
    second_subday_public = _capability_offering("bbb-history")
    second_subday_public["schedule"] = dict(subday_public["schedule"])
    daily_public = _capability_offering("zzz-daily")
    daily_public.update(
        schedule={
            "period_duration": "P1D",
            "delivery_sla": "PT5M",
            "alignment": "utc",
        },
        supported_finality=["official"],
    )
    contexts = {
        subday.delivery_config_id: replace(
            _account_context(subday), capability_offering=subday_public
        ),
        second_subday.delivery_config_id: replace(
            _account_context(second_subday), capability_offering=second_subday_public
        ),
        daily.delivery_config_id: replace(
            _account_context(daily),
            snapshot_offering_id=None,
            official_offering_id=OFFICIAL_OFFERING_ID,
            capability_offering=daily_public,
        ),
    }
    service = ReliableReportingService.memory(
        account_context=lambda configuration: contexts[configuration.delivery_config_id],
        clock=lambda: NOW,
    )
    service.sources.register(
        "aaa-history",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(1)], asynchronous=True),
        capability_offerings=[subday_public],
    )
    service.sources.register(
        "bbb-history",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(1)], asynchronous=True),
        capability_offerings=[second_subday_public],
    )
    daily_capabilities_payload = redacted_capabilities().model_dump(mode="json")
    daily_offering = next(
        offering
        for offering in daily_capabilities_payload["offerings"]
        if offering["offering_id"] == OFFICIAL_OFFERING_ID
    )
    daily_offering.update(
        source_timezone="UTC",
        product_ids=[daily.report_definition_id],
        source_local_ready_time="00:05",
        days_after_period_end=0,
        expected_availability_lag="PT5M",
        worst_case_availability_lag="PT1H",
    )
    daily_capabilities_payload["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(
        daily_capabilities_payload
    )
    service.sources.register(
        "zzz-daily",
        ScriptedReportingAdapter(
            ReportingSourceCapabilitiesV1.model_validate(daily_capabilities_payload),
            [_rows(1)],
            asynchronous=True,
        ),
        capability_offerings=[daily_public],
    )
    await service.configure(subday)
    await service.configure(second_subday)
    await service.configure(daily)

    daily_started = asyncio.Event()
    release_daily = asyncio.Event()
    first_latest_started = asyncio.Event()
    release_first_latest = asyncio.Event()
    second_latest_started = asyncio.Event()
    order: list[str] = []
    daily_producer = service._bindings[daily.generation_key].producer
    subday_producer = service._bindings[subday.generation_key].producer
    second_subday_producer = service._bindings[second_subday.generation_key].producer

    async def run_daily(*args: Any, **kwargs: Any) -> WorkerTurn:
        order.append("daily")
        daily_started.set()
        await release_daily.wait()
        return WorkerTurn()

    async def run_first_subday_configuration(*args: Any, **kwargs: Any) -> WorkerTurn:
        order.append("ordinary-first-subday")
        return WorkerTurn()

    async def run_second_subday_configuration(*args: Any, **kwargs: Any) -> WorkerTurn:
        order.append("ordinary-second-subday")
        return WorkerTurn()

    async def run_first_latest(*args: Any, **kwargs: Any) -> WorkerTurn:
        order.append("first-latest-subday")
        first_latest_started.set()
        await release_first_latest.wait()
        return WorkerTurn()

    async def run_second_latest(*args: Any, **kwargs: Any) -> WorkerTurn:
        order.append("second-latest-subday")
        second_latest_started.set()
        return WorkerTurn()

    monkeypatch.setattr(daily_producer, "run_configuration", run_daily)
    monkeypatch.setattr(subday_producer, "run_configuration", run_first_subday_configuration)
    monkeypatch.setattr(
        second_subday_producer, "run_configuration", run_second_subday_configuration
    )
    monkeypatch.setattr(subday_producer, "_publish_latest_period", run_first_latest)
    monkeypatch.setattr(second_subday_producer, "_publish_latest_period", run_second_latest)

    latest = asyncio.create_task(
        service.run_latest_closed_subday_periods(
            NOW,
            generation_keys=[subday.generation_key, second_subday.generation_key],
        )
    )
    worker = None
    try:
        await asyncio.wait_for(first_latest_started.wait(), 1)
        worker = asyncio.create_task(service.run_worker(now=NOW))
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(daily_started.wait(), 0.05)
        release_first_latest.set()
        await asyncio.wait_for(daily_started.wait(), 1)
        assert not second_latest_started.is_set()
        release_daily.set()
        await asyncio.wait_for(worker, 1)
        await asyncio.wait_for(latest, 1)
        assert order == [
            "first-latest-subday",
            "daily",
            "ordinary-first-subday",
            "ordinary-second-subday",
            "second-latest-subday",
        ]
    finally:
        release_first_latest.set()
        release_daily.set()
        for task in (latest, worker):
            if task is not None and not task.done():
                task.cancel()
        await service.close()


def test_daily_priority_keeps_malformed_schedule_in_ordinary_order(
    caplog: pytest.LogCaptureFixture,
) -> None:
    configuration = replace(
        _configuration(),
        required_finality="official",
        schedule=replace(SCHEDULE, period_duration="invalid"),
    )

    with caplog.at_level(logging.WARNING, logger="adcp.reporting.service"):
        assert not _current_daily_due(configuration, now=NOW)
    assert "daily priority classification failed; using ordinary order" in caplog.text


def test_daily_priority_includes_due_snapshot() -> None:
    configuration = replace(
        _configuration(),
        required_finality="snapshot",
        schedule=replace(SCHEDULE, period_duration="P1D", delivery_sla="PT5M"),
        activated_at=NOW - timedelta(days=2),
    )

    assert _current_daily_due(configuration, now=NOW)


async def _five_minute_service(
    store: InMemoryReportingLedgerStore,
    failures: ReportingFailurePlan,
    *,
    clock: Callable[[], datetime] = lambda: NOW,
) -> tuple[ReliableReportingService, list[ReportingConfiguration], list[ScriptedReportingAdapter]]:
    contexts: dict[str, ReportingAccountContext] = {}
    service = ReliableReportingService(
        store=store,
        account_context=lambda config: contexts[config.delivery_config_id],
        clock=clock,
        read_jitter_window=timedelta(0),
    )
    raw = redacted_capabilities().model_dump(mode="json")
    for offering in raw["offerings"]:
        if offering["offering_id"] == SNAPSHOT_OFFERING_ID:
            offering.update(expected_availability_lag="PT0S", worst_case_availability_lag="PT0S")
    raw["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(raw)
    capabilities = ReportingSourceCapabilitiesV1.model_validate(raw)
    configurations = []
    adapters = []
    for route in ("gam", "freewheel"):
        config = replace(
            _configuration(route),
            schedule=ReportingScheduleSpec("PT5M", "PT5M", "utc"),
            activated_at=NOW - timedelta(minutes=5),
        )
        public = _capability_offering(route)
        public["schedule"] = {"period_duration": "PT5M", "delivery_sla": "PT5M", "alignment": "utc"}
        contexts[config.delivery_config_id] = replace(
            _account_context(config), capability_offering=public
        )
        adapter = ScriptedReportingAdapter(
            capabilities, [_rows(10)], failures=failures if route == "gam" else None
        )
        service.sources.register(route, adapter, capability_offerings=[public])
        await service.configure(config)
        configurations.append(config)
        adapters.append(adapter)
    return service, configurations, adapters


async def test_subday_closes_all_bindings_before_fetch_and_during_cancelled_sync_fetch() -> None:
    store = InMemoryReportingLedgerStore()
    failures = ReportingFailurePlan()
    held = ReportingTestBarrier(timeout=3)
    failures.at("fetch.before", held)
    service, configs, adapters = await _five_minute_service(store, failures)
    first = asyncio.create_task(service.run_latest_closed_subday_periods(NOW))
    try:
        await held.wait()
        for config in configs:
            obligations = await store.list_generation_obligations(config.generation_key)
            assert [o.period.end for o in obligations] == [NOW]
        first.cancel()
        following = NOW + timedelta(minutes=5)
        closed = await asyncio.wait_for(
            service.run_latest_closed_subday_periods(following, publication="none"), 1
        )
        assert not first.done()
        assert not closed.configuration_errors
        for config in configs:
            obligations = await store.list_generation_obligations(config.generation_key)
            assert {o.period.end for o in obligations} == {NOW, following}
            assert len(closed.configurations[config.generation_key].obligations_committed) == 1
        assert not adapters[1].calls
    finally:
        held.release()
        await asyncio.gather(first, return_exceptions=True)
        await service.close()
    assert first.cancelled()


async def test_subday_background_publication_is_bounded_and_drains_at_shutdown() -> None:
    store = InMemoryReportingLedgerStore()
    failures = ReportingFailurePlan()
    held = ReportingTestBarrier(timeout=3)
    failures.at("fetch.before", held)
    service, configs, adapters = await _five_minute_service(store, failures)
    try:
        first = await asyncio.wait_for(
            service.run_latest_closed_subday_periods(NOW, publication="background"), 1
        )
        assert not first.latest_publication_deferred
        await held.wait()
        for n in (1, 2):
            closed = await asyncio.wait_for(
                service.run_latest_closed_subday_periods(
                    NOW + timedelta(minutes=5 * n), publication="background"
                ),
                1,
            )
            assert closed.latest_publication_deferred
            for config in configs:
                assert len(await store.list_generation_obligations(config.generation_key)) == n + 1
        assert len(adapters[0].calls) == 1
        assert not adapters[1].calls
        closing = asyncio.create_task(service.close())
        await asyncio.sleep(0)
        assert not closing.done()
    finally:
        held.release()
        await service.close()
    await closing
    assert not store._period_leases
    assert all(not turn.revisions_committed for turn in first.configurations.values())


@pytest.mark.parametrize("after_commit", [False, True])
async def test_subday_cancel_at_commit_retries_without_duplicate_or_leaked_lease(
    after_commit: bool,
) -> None:
    held = ReportingTestBarrier(timeout=3)

    armed = True

    class Store(InMemoryReportingLedgerStore):
        @asynccontextmanager
        async def source_publication(
            self, account_id: str, *, seals: Any = None
        ) -> AsyncIterator[None]:
            # commit_revision is nested inside this transaction. Only leaving
            # source_publication makes its revision durable.
            nonlocal armed
            async with super().source_publication(account_id, seals=seals):
                yield
                pause = armed and bool(self._revisions)
                if pause:
                    armed = False
                    if not after_commit:
                        await held.pause()
            if pause and after_commit:
                await held.pause()

    store = Store()
    service, configs, _ = await _five_minute_service(store, ReportingFailurePlan())
    config = configs[0]
    first = asyncio.create_task(
        service.run_latest_closed_subday_periods(NOW, generation_keys=[config.generation_key])
    )
    try:
        await held.wait()
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(first, 1)
        assert not store._period_leases
        (obligation,) = await store.list_generation_obligations(config.generation_key)
        revisions = await store.list_revisions(
            account_id=config.account_id, reporting_obligation_id=obligation.reporting_obligation_id
        )
        assert len(revisions) == int(after_commit)
        retried = await service.run_latest_closed_subday_periods(
            NOW, generation_keys=[config.generation_key]
        )
        assert not retried.configuration_errors
        outcome = retried.configurations[config.generation_key].latest_period
        assert outcome is not None
        assert outcome.state == ("already_published" if after_commit else "published")
        assert (
            len(
                await store.list_revisions(
                    account_id=config.account_id,
                    reporting_obligation_id=obligation.reporting_obligation_id,
                )
            )
            == 1
        )
        assert not store._period_leases
    finally:
        held.release()
        await asyncio.gather(first, return_exceptions=True)
        await service.close()


async def test_subday_cancellation_during_period_release_settles_the_lease() -> None:
    releasing = asyncio.Event()

    class Store(InMemoryReportingLedgerStore):
        @asynccontextmanager
        async def lease_reporting_period(self, *args: Any, **kwargs: Any) -> AsyncIterator[bool]:
            async with super().lease_reporting_period(*args, **kwargs) as acquired:
                yield acquired
                # Hold the lock as a competing writer when the real lease exits.
                if not releasing.is_set():
                    await self._lock.acquire()
                    releasing.set()

    store = Store()
    service, configs, adapters = await _five_minute_service(store, ReportingFailurePlan())
    key = configs[0].generation_key
    first = asyncio.create_task(
        service.run_latest_closed_subday_periods(NOW, generation_keys=[key])
    )
    try:
        await asyncio.wait_for(releasing.wait(), 2)
        assert len(store._revisions) == 1
        first.cancel()
        # Allow cancellation to reach the admission task while release is blocked.
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        store._lock.release()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(first, 1)
        assert not store._period_leases
        retried = await service.run_latest_closed_subday_periods(NOW, generation_keys=[key])
        outcome = retried.configurations[key].latest_period
        assert outcome is not None and outcome.state == "already_published"
        assert len(store._revisions) == len(adapters[0].calls) == 1
        assert not store._period_leases
    finally:
        if store._lock.locked():
            store._lock.release()
        await service.close()


@pytest.mark.parametrize("mode", ["wait", "background"])
async def test_subday_historical_retry_uses_dispatch_time(
    mode: Literal["wait", "background"],
) -> None:
    store = InMemoryReportingLedgerStore()
    failures = ReportingFailurePlan()
    failures.at("fetch.before", TimeoutError("seller timeout"))
    clock = NOW + timedelta(minutes=6)
    service, configs, adapters = await _five_minute_service(store, failures, clock=lambda: clock)
    key = configs[0].generation_key

    async def publish() -> None:
        turn = await service.run_latest_closed_subday_periods(
            NOW, generation_keys=[key], publication=mode
        )
        assert not turn.configuration_errors
        assert not turn.latest_publication_deferred
        if mode == "background":
            assert service._latest_publication is not None
            await service._latest_publication

    try:
        await publish()
        await publish()
        assert len(adapters[0].calls) == 1
        assert not store._revisions
        clock = NOW + timedelta(hours=1)
        await publish()
        assert len(adapters[0].calls) == 2
        first, retry = adapters[0].calls
        assert first.period == retry.period
        assert retry.deadline_at > clock
        (obligation,) = await store.list_generation_obligations(key)
        assert obligation.period.end == NOW
        assert (
            len(
                await store.list_revisions(
                    account_id=key.account_id,
                    reporting_obligation_id=obligation.reporting_obligation_id,
                )
            )
            == 1
        )
    finally:
        await service.close()


async def test_concurrent_subday_closes_obey_capacity_while_publisher_is_blocked() -> None:
    class Store(InMemoryReportingLedgerStore):
        latest_period_batch_capacity = 1
        active = 0
        peak = 0

        async def find_obligation(self, **kwargs: Any) -> Any:
            self.active += 1
            self.peak = max(self.peak, self.active)
            try:
                await asyncio.sleep(0.01)
                return await super().find_obligation(**kwargs)
            finally:
                self.active -= 1

    store = Store()
    failures = ReportingFailurePlan()
    held = ReportingTestBarrier(timeout=4)
    failures.at("fetch.before", held)
    service, configs, _ = await _five_minute_service(store, failures)
    try:
        await service.run_latest_closed_subday_periods(NOW, publication="background")
        await held.wait()
        following = NOW + timedelta(minutes=5)
        turns = await asyncio.wait_for(
            asyncio.gather(
                *(
                    service.run_latest_closed_subday_periods(following, publication="none")
                    for _ in range(8)
                )
            ),
            2,
        )
        assert all(not turn.configuration_errors for turn in turns)
        assert store.peak == 1
        for config in configs:
            obligations = await store.list_generation_obligations(config.generation_key)
            assert sorted(o.period.end for o in obligations) == [NOW, following]
    finally:
        held.release()
        await service.close()


async def test_latest_subday_service_runs_only_the_requested_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ConstrainedStore(InMemoryReportingLedgerStore):
        latest_period_batch_capacity = 1

    service = ReliableReportingService(
        store=ConstrainedStore(), account_context=_account_context, clock=lambda: NOW
    )
    configurations = (_configuration("gam"), _configuration("freewheel"))
    for route, configuration in zip(("gam", "freewheel"), configurations):
        service.sources.register(
            route, ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)])
        )
        await service.configure(configuration)
    unrelated = service._bindings[configurations[0].generation_key].producer
    unrelated_called = asyncio.Event()

    async def block_unrelated(*args: Any, **kwargs: Any) -> None:
        unrelated_called.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(unrelated, "_publish_latest_period", block_unrelated)
    try:
        stalled = asyncio.create_task(
            service.run_latest_closed_subday_periods(
                NOW, definition_ids=[configurations[1].report_definition_id]
            )
        )
        await asyncio.wait_for(unrelated_called.wait(), timeout=1)
        assert (
            len(await service.store.list_generation_obligations(configurations[1].generation_key))
            == 1
        )
        stalled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await stalled
        unrelated_called.clear()

        result = await asyncio.wait_for(
            service.run_latest_closed_subday_periods(
                NOW + timedelta(hours=1),
                definition_ids=[configurations[1].report_definition_id],
                generation_keys=[configurations[1].generation_key],
            ),
            timeout=1,
        )
        assert not unrelated_called.is_set()
        assert (
            len(await service.store.list_generation_obligations(configurations[0].generation_key))
            == 1
        )
        assert set(result.configurations) == {configurations[1].generation_key}
        assert (
            len(result.configurations[configurations[1].generation_key].obligations_committed) == 1
        )
    finally:
        await service.close()


async def test_latest_subday_service_respects_store_batch_capacity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ConstrainedStore(InMemoryReportingLedgerStore):
        latest_period_batch_capacity = 1

    service = ReliableReportingService(
        store=ConstrainedStore(), account_context=_account_context, clock=lambda: NOW
    )
    configurations = (_configuration("gam"), _configuration("freewheel"))
    for route, configuration in zip(("gam", "freewheel"), configurations):
        service.sources.register(
            route, ScriptedReportingAdapter(redacted_capabilities(), [_rows(10)])
        )
        await service.configure(configuration)
    active = 0
    peak = 0

    async def run(*args: Any, **kwargs: Any) -> None:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1

    try:
        for configuration in configurations:
            producer = service._bindings[configuration.generation_key].producer
            monkeypatch.setattr(producer, "_publish_latest_period", run)
        turn = await service.run_latest_closed_subday_periods(NOW)
        assert set(turn.configurations) == {
            configuration.generation_key for configuration in configurations
        }
        assert peak == 1
    finally:
        await service.close()


async def test_latest_subday_service_rejects_insufficient_store_capacity() -> None:
    class ConstrainedStore(InMemoryReportingLedgerStore):
        latest_period_batch_capacity = 0

    service = ReliableReportingService(
        store=ConstrainedStore(), account_context=_account_context, clock=lambda: NOW
    )
    service.sources.register("gam", ScriptedReportingAdapter(redacted_capabilities(), []))
    await service.configure(_configuration())
    try:
        with pytest.raises(ReliableReportingConfigurationError, match="positive batch capacity"):
            await service.run_latest_closed_subday_periods(NOW)
    finally:
        await service.close()


async def test_latest_subday_service_does_not_restate_a_published_period() -> None:
    clock = [datetime(2026, 11, 1, 3, 1, tzinfo=timezone.utc)]
    service = ReliableReportingService.memory(
        account_context=_account_context, clock=lambda: clock[0], read_jitter_window=timedelta(0)
    )
    adapter = ScriptedReportingAdapter(
        settling_capabilities(restatement_window="PT1H", restatement_cadence="PT47M"),
        [_rows(10), _rows(20)],
    )
    service.sources.register("gam", adapter)
    configuration = _configuration()
    await service.configure(configuration)
    try:
        first = await service.run_latest_closed_subday_periods(clock[0])
        assert len(first.configurations[configuration.generation_key].revisions_committed) == 1
        assert len(adapter.calls) == 1

        clock[0] += timedelta(minutes=47)
        repeated = await service.run_latest_closed_subday_periods(clock[0])
        assert repeated.configurations[configuration.generation_key].revisions_committed == []
        outcome = repeated.configurations[configuration.generation_key].latest_period
        assert outcome is not None
        assert outcome.state == "already_published"
        assert outcome.obligation_created_at is None
        assert outcome.revision_committed_at is None
        assert len(adapter.calls) == 1

        ordinary = await service.run_worker(now=clock[0])
        assert len(ordinary.configurations[configuration.generation_key].revisions_committed) == 1
        assert len(adapter.calls) == 2
    finally:
        await service.close()


async def test_background_worker_reports_an_error_and_recovers_on_the_next_turn() -> None:
    errors: list[tuple[str, BaseException]] = []
    failure = RuntimeError("temporary materializer failure")
    recovered = asyncio.Event()

    class FlakyWorker:
        calls = 0

        async def run_once(self) -> str:
            self.calls += 1
            if self.calls == 1:
                raise failure
            recovered.set()
            return "recovered"

    async def capture(component: str, error: BaseException) -> None:
        errors.append((component, error))

    worker = FlakyWorker()
    service = ReliableReportingService.memory(
        account_context=_account_context,
        materialization_worker=worker,
        worker_interval=timedelta(milliseconds=1),
        worker_error_handler=capture,
    )
    await service.start()
    try:
        await asyncio.wait_for(recovered.wait(), timeout=2)
        assert errors == [("materialization", failure)]
        assert worker.calls >= 2
        assert service.ready
        assert service.failure is None
    finally:
        await service.close()

    await service.wait()
    assert service.state is ReliableReportingState.CLOSED


async def test_scheduled_producer_does_not_join_the_notification_loop_run() -> None:
    notification_started = asyncio.Event()
    release_notification = asyncio.Event()
    second_producer_turn = asyncio.Event()

    class BlockingNotificationWorker:
        async def run_once(self) -> None:
            notification_started.set()
            await release_notification.wait()

    service = ReliableReportingService.memory(
        account_context=_account_context,
        notification_worker=BlockingNotificationWorker(),
        notification_attempt_store=object(),
        worker_interval=timedelta(milliseconds=1),
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), []),
        capability_offerings=[_capability_offering("gam")],
    )
    configuration = _configuration()
    await service.configure(configuration)
    await service.initialize()
    calls = 0

    async def producer_turn(*args: Any, **kwargs: Any) -> WorkerTurn:
        nonlocal calls
        calls += 1
        if calls == 2:
            second_producer_turn.set()
        return WorkerTurn()

    service._bindings[configuration.generation_key].producer.run_configuration = producer_turn
    try:
        await service.start()
        await asyncio.wait_for(notification_started.wait(), 1)
        await asyncio.wait_for(second_producer_turn.wait(), 1)
        assert calls >= 2
    finally:
        release_notification.set()
        await service.close()


async def test_configuration_rejects_unregistered_routes_and_mutated_generations() -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    with pytest.raises(ReliableReportingConfigurationError, match="unregistered"):
        await service.configure(_configuration())

    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [_rows(1)]),
        capability_offerings=[_capability_offering("gam")],
    )
    configuration = _configuration()
    await service.configure(configuration)
    changed = ReportingConfiguration(
        **{
            **configuration.__dict__,
            "media_buy_ids": ("another-media-buy",),
        }
    )
    with pytest.raises(ReliableReportingConfigurationError, match="other facts"):
        await service.configure(changed)


@pytest.mark.parametrize("mismatch", ["definition", "schema", "profile"])
def test_public_offering_requires_matching_adapter_contract(mismatch: str) -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    offering = _capability_offering("gam")
    if mismatch == "definition":
        offering["report_definition_sha256"] = "c" * 64
    elif mismatch == "schema":
        offering["reporting_profile"]["schema_sha256"] = "c" * 64
    else:
        offering["reporting_profile"]["id"] = "other-profile"
    with pytest.raises(ReliableReportingConfigurationError, match="no matching snapshot"):
        service.sources.register(
            "gam",
            ScriptedReportingAdapter(redacted_capabilities(), []),
            capability_offerings=[offering],
        )
    assert service.sources.names == ()


async def test_public_offering_conflicts_are_rejected_and_identical_ids_are_deduplicated() -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    offering = _capability_offering("gam")
    for route in ("gam", "freewheel"):
        service.sources.register(
            route,
            ScriptedReportingAdapter(redacted_capabilities(), []),
            capability_offerings=[offering],
        )
    offering["schedule"]["delivery_sla"] = "P1D"
    with pytest.raises(ReliableReportingConfigurationError, match="conflicting declarations"):
        service.sources.register(
            "other",
            ScriptedReportingAdapter(redacted_capabilities(), []),
            capability_offerings=[offering],
        )
    try:
        await service.start()
        assert len(service.capability_block()["offerings"]) == 1
        assert service.capability_block()["offerings"][0]["schedule"]["delivery_sla"] == "PT10M"
    finally:
        await service.close()


async def test_configuration_must_honor_its_registered_public_contract() -> None:
    def resolve(configuration: ReportingConfiguration) -> ReportingAccountContext:
        offering = _capability_offering("gam")
        offering["schedule"]["delivery_sla"] = "P1D"
        return replace(_account_context(configuration), capability_offering=offering)

    service = ReliableReportingService.memory(account_context=resolve)
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), []),
        capability_offerings=[_capability_offering("gam")],
    )
    with pytest.raises(ReliableReportingConfigurationError, match="registered public offering"):
        await service.configure(_configuration())
    assert await service.store.list_all_configurations() == ()


@pytest.mark.parametrize("tier", ["managed", "reconciled"])
async def test_first_boot_offerings_require_their_installed_tier(tier: str) -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    offering = _capability_offering("gam")
    if tier == "managed":
        offering["method"] = {
            "pattern": "file_transfer",
            "transport": "https",
            "orchestration": "producer_managed",
            "destination_modes": ["existing"],
        }
    else:
        offering["reconciliation_mode"] = "consumer_receipt"
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), []),
        capability_offerings=[offering],
    )
    try:
        with pytest.raises(ReliableReportingConfigurationError, match="require"):
            await service.start()
        assert not service.ready
        assert service.capability_block()["offerings"]
    finally:
        await service.close()


def test_account_context_validates_currency_timezone_and_frozen_scope() -> None:
    context = _account_context(_configuration())
    with pytest.raises(TypeError):
        context.source_scope["provider"] = "changed"  # type: ignore[index]
    with pytest.raises(ReliableReportingConfigurationError, match="currency"):
        ReportingAccountContext(
            account_id="account-redacted",
            adapter="gam",
            currency="usd",
            source_scope={},
            snapshot_offering_id=SNAPSHOT_OFFERING_ID,
        )
    with pytest.raises(ReliableReportingConfigurationError, match="timezone"):
        ReportingAccountContext(
            account_id="account-redacted",
            adapter="gam",
            currency="USD",
            source_scope={},
            account_timezone="Mars/Olympus",
            snapshot_offering_id=SNAPSHOT_OFFERING_ID,
        )


async def test_adapter_conformance_covers_sync_async_and_failure_injection() -> None:
    request = redacted_snapshot_request()
    sync_adapter = ScriptedReportingAdapter(redacted_capabilities(), [_rows(3)])
    sync_manifest = await run_reporting_adapter_conformance(sync_adapter, request)
    assert sync_manifest.row_count == 1
    assert len(sync_adapter.calls) == 1  # the replay comes from the immutable seal

    async_adapter = ScriptedReportingAdapter(redacted_capabilities(), [_rows(4)], asynchronous=True)
    async_manifest = await run_reporting_adapter_conformance(async_adapter, request)
    assert async_manifest.control_totals[0].value == "4"

    failing = ScriptedReportingAdapter(redacted_capabilities(), [RuntimeError("provider down")])
    with pytest.raises(ReportingSourceConformanceError) as captured:
        await run_reporting_adapter_conformance(failing, request)
    assert captured.value.code == "EXECUTION_FAILED"


def test_deterministic_clock_is_aware_and_monotonic() -> None:
    clock = DeterministicReportingClock(NOW)
    assert clock.advance(timedelta(minutes=5)) == NOW + timedelta(minutes=5)
    with pytest.raises(ValueError, match="cannot move backward"):
        clock.advance(timedelta(seconds=-1))
    with pytest.raises(ValueError, match="aware"):
        clock.set(datetime(2026, 1, 1))


@dataclass
class _CallerContext:
    account_id: str
    caller_identity: str


async def test_default_caller_requires_trusted_transport_identity() -> None:
    service = ReliableReportingService.memory(account_context=_account_context)
    caller = await service.caller_for(
        {}, _CallerContext(account_id="account-redacted", caller_identity="buyer-1")
    )
    assert caller == ReportingStatusCaller(account_id="account-redacted", consumer_id="buyer-1")
    with pytest.raises(ReliableReportingConfigurationError, match="authenticated"):
        await service.caller_for({}, SimpleNamespace(account_id="account-redacted"))


@pytest.mark.parametrize("principal", [None, "other-buyer"])
async def test_default_caller_keeps_account_aware_context_after_account_resolution(
    principal: str | None,
) -> None:
    from adcp.server import AccountAwareToolContext
    from adcp.server.auth import current_principal
    from adcp.server.helpers import resolve_account_into_context

    account = SimpleNamespace(account_id="account-redacted")

    async def resolve(ref: Any) -> Any:
        assert ref == {"account_id": "account-redacted"}
        return account

    context = AccountAwareToolContext(caller_identity="buyer-1")
    request = {"account": {"account_id": "account-redacted"}, "consumer_id": "other-buyer"}
    assert await resolve_account_into_context(request, context, resolve) is None
    assert context.account is account
    service = ReliableReportingService.memory(account_context=_account_context)
    token = current_principal.set(principal)
    try:
        assert await service.caller_for(request, context) == ReportingStatusCaller(
            account_id="account-redacted", consumer_id="buyer-1"
        )
    finally:
        current_principal.reset(token)


async def test_decisioning_caller_uses_live_principal_not_account_cache_identity() -> None:
    from adcp.decisioning import Account, RequestContext
    from adcp.server.auth import current_principal

    service = ReliableReportingService.memory(account_context=_account_context)
    context = RequestContext(
        account=Account(id="account-redacted"),
        caller_identity="adopter.AccountStore:account-redacted",
        auth_principal="earlier-principal",
    )
    for principal in ("buyer-1", "buyer-2", None):
        token = current_principal.set(principal)
        try:
            # Caller-supplied identity fields must never choose the reader.
            request = {"account_id": "other-account", "consumer_id": "other-buyer"}
            if principal is None:
                with pytest.raises(ReliableReportingConfigurationError, match="authenticated"):
                    await service.caller_for(request, context)
            else:
                assert await service.caller_for(request, context) == ReportingStatusCaller(
                    account_id="account-redacted", consumer_id=principal
                )
        finally:
            current_principal.reset(token)


@pytest.mark.parametrize("with_packages", [False, True])
async def test_sdk_delivery_floats_publish_canonical_revision(with_packages: bool) -> None:
    response = GetMediaBuyDeliveryResponse.model_validate(
        {
            "reporting_period": {
                "start": "2026-11-01T02:00:00Z",
                "end": "2026-11-01T03:00:00Z",
            },
            "media_buy_deliveries": [
                {
                    "media_buy_id": "media-buy-redacted",
                    "status": "active",
                    "totals": {"impressions": 10.0, "spend": 1.25},
                    "by_package": (
                        [
                            {
                                "package_id": "pkg-1",
                                "pricing_model": "cpm",
                                "rate": 1.0,
                                "currency": "USD",
                                "impressions": 10.0,
                                "spend": 1.25,
                            }
                        ]
                        if with_packages
                        else []
                    ),
                }
            ],
        }
    )
    service = ReliableReportingService.memory(
        account_context=_account_context,
        caller_resolver=lambda *_: ReportingStatusCaller("account-redacted", "buyer-1"),
        clock=lambda: NOW,
    )
    service.sources.register(
        "gam",
        ScriptedReportingAdapter(redacted_capabilities(), [response]),
        capability_offerings=[_capability_offering("gam")],
    )
    await service.configure(_configuration())
    try:
        turn = await service.run_worker()
        assert not turn.configuration_errors
        (revision_id,) = turn.configurations[_generation_key("gam")].revisions_committed
        content = await service.get_revision_content({"reporting_revision_id": revision_id})
        rows = content["reporting_rows"]
        assert rows[0]["spend"] == "1.25"
        assert rows[0]["impressions"] in (10, "10")
        from adcp.reporting.canonical_json import canonical_json_utf8_v1

        assert canonical_json_utf8_v1(rows)
    finally:
        await service.close()


async def test_unconfigured_service_declares_nothing_in_any_lifecycle_state():
    service = ReliableReportingService.memory(account_context=_account_context)
    assert service.capability_block() == {}
    await service.start()
    assert service.capability_block() == {}
    await service.close()
    assert service.capability_block() == {}
