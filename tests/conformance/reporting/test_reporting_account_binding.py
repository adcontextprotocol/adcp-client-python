"""Account offering pins survive configuration persistence and recovery."""

import asyncio
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ReportingConfiguration,
    ReportingScheduleSpec,
    ReportingStatusCaller,
)
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.service import ReliableReportingService, ReportingAccountContext
from adcp.reporting.source import (
    ReportingSourceCapabilitiesV1,
    reporting_source_capabilities_sha256_v1,
)
from adcp.reporting.testing import DeterministicReportingClock, ScriptedReportingAdapter
from tests.test_reliable_reporting_service import _account_binding, _rows

from ._generation_support import configuration, isolated_reporting_pool


def _unexpected_deactivation(*args):
    raise AssertionError("unexpected deactivation")


class _CatalogService(ReliableReportingService):
    def __init__(self, **kwargs):
        kwargs.setdefault("supports_frozen_offering", lambda *_: True)
        kwargs.setdefault("deactivate_unserved_generation", _unexpected_deactivation)
        super().__init__(**kwargs)


async def test_postgres_retains_account_binding_and_rejects_a_changed_generation() -> None:
    accepted = replace(configuration(), account_binding_sha256="c" * 64)
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()
        await store.put_configuration(accepted)

        assert await store.list_all_configurations() == (accepted,)
        with pytest.raises(LedgerConflictError, match="different content"):
            await store.put_configuration(replace(accepted, account_binding_sha256="d" * 64))


async def test_postgres_recovers_pinned_agent_offering_after_catalog_changes() -> None:
    generation, context, capabilities, offering = _account_binding("a")
    context = replace(context, serving_agent_id="agent-a")
    generation = replace(generation, account_binding_sha256=context.binding_sha256())
    offerings = [offering]
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool)
        await store.create_schema()

        def service_for(bound):
            service = _CatalogService(
                store=store,
                account_context=lambda _: bound,
                agent_offerings=lambda _: offerings,
                supports_frozen_offering=lambda *_: True,
            )
            service.sources.register("gam", ScriptedReportingAdapter(capabilities, []))
            return service

        original = service_for(context)
        await original.configure(generation, serving_agent_id="agent-a")
        await original.initialize()
        offerings.clear()
        recovered = service_for(context)
        await recovered.initialize()
        assert generation.generation_key in recovered._bindings
        assert await store.list_all_configurations() == (generation,)
        drifted = replace(
            context, capability_offering={**offering, "standard_dimensions": ["campaign_id"]}
        )
        refused = service_for(drifted)
        await refused.initialize()
        assert "frozen configuration" in str(
            refused.initialization_errors[generation.generation_key]
        )
        assert generation.generation_key not in refused._bindings
        assert await store.list_all_configurations() == (generation,)


async def test_postgres_fences_deactivation_against_a_stale_worker() -> None:
    started = asyncio.Event()
    resume = asyncio.Event()

    class PausingStore(PgReportingLedgerStore):
        async def commit_agent_obligation(self, configuration, obligation):
            started.set()
            await resume.wait()
            return await super().commit_agent_obligation(configuration, obligation)

    generation, context, capabilities, offering = _account_binding("a")
    context = replace(context, serving_agent_id="agent-a")
    generation = replace(generation, account_binding_sha256=context.binding_sha256())
    cutoff = datetime(2026, 11, 1, 3, tzinfo=timezone.utc)
    now = datetime(2026, 11, 1, 5, tzinfo=timezone.utc)
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PausingStore(pool=pool)
        await store.create_schema()
        service = _CatalogService(
            store=store,
            account_context=lambda _: context,
            agent_offerings=lambda _: [offering],
            supports_frozen_offering=lambda *_: True,
        )
        service.sources.register("gam", ScriptedReportingAdapter(capabilities, [_rows(10)]))
        await service.configure(generation, serving_agent_id="agent-a")
        await service.initialize()
        turn = asyncio.create_task(service.run_worker(now=now))
        await asyncio.wait_for(started.wait(), timeout=2)
        await store.put_configuration(replace(generation, deactivated_at=cutoff))
        resume.set()
        await asyncio.wait_for(turn, timeout=2)
        await service.run_worker(now=now)
        snapshot = await store.read_status_snapshot(
            caller=ReportingStatusCaller(generation.account_id, generation.consumer_id)
        )
        assert snapshot.obligations
        assert all(obligation.period.end <= cutoff for obligation in snapshot.obligations)


def _dynamic_offerings_retry_inputs() -> tuple[
    ReportingConfiguration,
    ReportingAccountContext,
    ReportingSourceCapabilitiesV1,
    dict[str, Any],
    datetime,
]:
    generation, context, capabilities, offering = _account_binding("a")
    now = datetime(2026, 11, 1, 8, tzinfo=timezone.utc)
    schedule = ReportingScheduleSpec(period_duration="PT5M", delivery_sla="PT1M", alignment="utc")
    generation = replace(
        generation,
        schedule=schedule,
        activated_at=now - timedelta(minutes=5 * 66),
        deactivated_at=now,
    )
    offering = {
        **offering,
        "schedule": {
            "period_duration": "PT5M",
            "delivery_sla": "PT1M",
            "alignment": "utc",
        },
    }
    raw_capabilities = capabilities.model_dump(mode="json")
    for source_offering in raw_capabilities["offerings"]:
        if "fastest_safe_cadence" in source_offering:
            source_offering["fastest_safe_cadence"] = "PT5M"
            source_offering["expected_availability_lag"] = "PT0S"
            source_offering["worst_case_availability_lag"] = "PT0S"
    raw_capabilities["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(
        raw_capabilities
    )
    capabilities = ReportingSourceCapabilitiesV1.model_validate(raw_capabilities)
    context = replace(
        context,
        serving_agent_id="agent-a",
        capability_offering=offering,
        source_capabilities=capabilities,
    )
    generation = replace(generation, account_binding_sha256=context.binding_sha256())
    return generation, context, capabilities, offering, now


async def _assert_dynamic_offerings_retry_history_without_starving_current_period(
    store: InMemoryReportingLedgerStore | PgReportingLedgerStore,
) -> None:
    generation, context, capabilities, offering, now = _dynamic_offerings_retry_inputs()
    assert generation.definition is not None
    definition_sha256 = generation.definition.report_definition_sha256
    clock = DeterministicReportingClock(now)
    adapter = ScriptedReportingAdapter(capabilities, [None] * (64 * 3))

    await store.create_schema()

    def service_for_turn() -> _CatalogService:
        service = _CatalogService(
            store=store,
            account_context=lambda _: context,
            agent_offerings=lambda _: [offering],
            clock=clock,
            read_jitter_window=timedelta(0),
            report_definition_versions={definition_sha256: "1.0"},
        )
        service.sources.register("gam", adapter)
        return service

    service = service_for_turn()
    await service.configure(generation, serving_agent_id="agent-a")

    await service.run_worker(now=now)
    await service.close()
    service = service_for_turn()
    clock.advance(timedelta(hours=2))
    await service.run_worker(now=clock())

    current = now
    assert current in [call.period.end for call in adapter.calls]

    clock.advance(timedelta(hours=2))
    await service.run_worker(now=clock())
    await service.close()

    attempts = Counter(call.period.end for call in adapter.calls)
    historical = [now - timedelta(minutes=5 * offset) for offset in range(1, 66)]
    assert all(attempts[period_end] >= 2 for period_end in historical)
    snapshot = await store.read_status_snapshot(
        caller=ReportingStatusCaller(generation.account_id, generation.consumer_id)
    )
    assert len(snapshot.obligations) == 66
    assert snapshot.revisions == ()


async def test_dynamic_offerings_alternate_current_and_history_with_one_period_turns() -> None:
    generation, context, capabilities, offering, current = _dynamic_offerings_retry_inputs()
    assert generation.definition is not None
    store = InMemoryReportingLedgerStore()
    await store.create_schema()
    service = _CatalogService(
        store=store,
        account_context=lambda _: context,
        agent_offerings=lambda _: [offering],
        read_jitter_window=timedelta(0),
        report_definition_versions={generation.definition.report_definition_sha256: "1.0"},
    )
    service.sources.register("gam", ScriptedReportingAdapter(capabilities, []))
    await service.configure(generation, serving_agent_id="agent-a")
    try:
        producer = service._bindings[generation.generation_key].producer
        producer._max_periods_per_turn = 1
        first_periods = [
            (await producer._fair_elapsed_periods(generation, now=current))[0].end for _ in range(4)
        ]
    finally:
        await service.close()

    assert first_periods == [
        current,
        current - timedelta(minutes=5 * 65),
        current,
        current - timedelta(minutes=5 * 64),
    ]


async def test_memory_dynamic_offerings_retry_history_without_starving_current_period() -> None:
    await _assert_dynamic_offerings_retry_history_without_starving_current_period(
        InMemoryReportingLedgerStore()
    )


async def test_postgres_dynamic_offerings_retry_history_without_starving_current_period() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await _assert_dynamic_offerings_retry_history_without_starving_current_period(
            PgReportingLedgerStore(pool=pool)
        )
