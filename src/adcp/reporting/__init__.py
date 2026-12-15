"""Reliable Reporting: buyer-side reconciliation and seller-side production.

Two halves of the same ledger live under this package.

Buyer side (:mod:`adcp.reporting._reconcile`, re-exported here)
    :func:`reconcile_reporting_core` and friends read a seller's
    ``get_reporting_status`` ledger and decide whether reporting for a scope is
    definitive.  These names were previously importable from ``adcp.reporting``
    when it was a single module; that import path is unchanged.

Seller side (:mod:`adcp.reporting.source`, :mod:`adcp.reporting.conformance`)
    The transport-independent producer contract: an executor fetches one frozen
    slice from a reporting source and returns one immutable
    :class:`~adcp.reporting.source.SourceBatchManifestV1` whose bytes are
    ``canonical_json_utf8_v1``.  The conformance validators are the executable
    definition of "conforming"; run them in your own test suite.

    :mod:`adcp.reporting.inline_source` is the on-ramp: wrap the delivery fetch
    you already have and it produces conforming publications for you.

    :mod:`adcp.reporting.ledger` is the other half -- obligations, immutable
    revisions, the ``reporting.core`` health projection, and a
    framework-agnostic ``get_reporting_status`` handler.

Submodules are imported lazily (:pep:`562`) so ``import adcp.reporting`` stays
cheap for buyers who never touch the producer contract.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from adcp._principal_ref import PrincipalRef
from adcp.reporting._reconcile import (
    ConsumerLoopView,
    ConsumerStatusCheckpoint,
    ConsumerStatusCheckpointStore,
    ConsumerStatusIntent,
    ConsumerStatusPlanError,
    ConsumerStatusPostError,
    ConsumerStatusPostResult,
    ExpectedReportingPeriod,
    InMemoryConsumerStatusCheckpoints,
    ObligationReconciliation,
    ReportingCheckpointStore,
    ReportingContentReading,
    ReportingFailureCode,
    ReportingInspectionContext,
    ReportingLedger,
    ReportingObservation,
    ReportingOperationsContactView,
    ReportingPinnedDefinition,
    ReportingReconciliationClient,
    ReportingReconciliationError,
    ReportingReconciliationResult,
    ReportingRevisionRead,
    ReportingRevisionReadObligation,
    ReportingRevisionReadTiming,
    ReportingStatusClient,
    ReportingTier,
    build_reporting_receipt,
    classify_content_mismatch,
    consumer_status_chain_key,
    evaluate_reporting_ledger,
    load_consumer_loop_view,
    load_reporting_ledger,
    plan_consumer_statuses,
    post_consumer_statuses,
    reconcile_reporting,
    reconcile_reporting_core,
    reporting_tiers,
    resolve_checkpointed_leaves,
)

if TYPE_CHECKING:
    from adcp.reporting import advanced as advanced
    from adcp.reporting import canonical_json as canonical_json
    from adcp.reporting import conformance as conformance
    from adcp.reporting import currency as currency
    from adcp.reporting import fixtures as fixtures
    from adcp.reporting import inline_source as inline_source
    from adcp.reporting import issue_events as issue_events
    from adcp.reporting import ledger as ledger
    from adcp.reporting import materializer as materializer
    from adcp.reporting import revision_selection as revision_selection
    from adcp.reporting import service as service
    from adcp.reporting import service_production as service_production
    from adcp.reporting import source as source
    from adcp.reporting import testing as testing
    from adcp.reporting.definition_versions import (
        ReportDefinitionContractVersion as ReportDefinitionContractVersion,
    )
    from adcp.reporting.definition_versions import (
        UndeclaredReportDefinitions as UndeclaredReportDefinitions,
    )
    from adcp.reporting.issue_events import (
        ReportingIssueEvent as ReportingIssueEvent,
    )
    from adcp.reporting.issue_events import (
        ReportingIssueEventDispatcher as ReportingIssueEventDispatcher,
    )
    from adcp.reporting.issue_events import (
        ReportingIssueEventKind as ReportingIssueEventKind,
    )
    from adcp.reporting.issue_events import (
        ReportingIssueObserver as ReportingIssueObserver,
    )
    from adcp.reporting.service import (
        ReliableReportingConfigurationError as ReliableReportingConfigurationError,
    )
    from adcp.reporting.service import (
        ReliableReportingService as ReliableReportingService,
    )
    from adcp.reporting.service import (
        ReportingAccountContext as ReportingAccountContext,
    )
    from adcp.reporting.service import (
        ReportingAdapter as ReportingAdapter,
    )
    from adcp.reporting.service_lifecycle import (
        ReliableReportingServiceError as ReliableReportingServiceError,
    )
    from adcp.reporting.service_lifecycle import (
        ReliableReportingShutdownTimeoutError as ReliableReportingShutdownTimeoutError,
    )
    from adcp.reporting.service_lifecycle import (
        ReliableReportingState as ReliableReportingState,
    )
    from adcp.reporting.service_lifecycle import (
        ReliableReportingUnavailableError as ReliableReportingUnavailableError,
    )
    from adcp.reporting.service_lifecycle import (
        ReportingOperatorActionError as ReportingOperatorActionError,
    )
    from adcp.reporting.service_lifecycle import (
        ReportingServiceResource as ReportingServiceResource,
    )
    from adcp.reporting.service_production import (
        ReportingProductionOptions as ReportingProductionOptions,
    )
    from adcp.reporting.service_production import (
        ReportingServiceOffering as ReportingServiceOffering,
    )
    from adcp.reporting.service_subscriptions import (
        SubscriptionOptions as SubscriptionOptions,
    )
    from adcp.reporting.testing import (
        DeterministicReportingClock as DeterministicReportingClock,
    )
    from adcp.reporting.testing import (
        FaultInjectingReportingSealStore as FaultInjectingReportingSealStore,
    )
    from adcp.reporting.testing import (
        FaultInjectingReportingStagingStore as FaultInjectingReportingStagingStore,
    )
    from adcp.reporting.testing import (
        ReportingFailurePlan as ReportingFailurePlan,
    )
    from adcp.reporting.testing import (
        ReportingLifecycleSnapshot as ReportingLifecycleSnapshot,
    )
    from adcp.reporting.testing import (
        ReportingTestBarrier as ReportingTestBarrier,
    )
    from adcp.reporting.testing import (
        ScriptedReportingAdapter as ScriptedReportingAdapter,
    )
    from adcp.reporting.testing import (
        assert_reporting_lifecycle_replay as assert_reporting_lifecycle_replay,
    )
    from adcp.reporting.testing import (
        capture_reporting_lifecycle as capture_reporting_lifecycle,
    )
    from adcp.reporting.testing import (
        run_reporting_adapter_conformance as run_reporting_adapter_conformance,
    )

_LAZY_SUBMODULES = frozenset(
    {
        "advanced",
        "canonical_json",
        "conformance",
        "currency",
        "fixtures",
        "inline_source",
        "issue_events",
        "ledger",
        "materializer",
        "revision_selection",
        "service",
        "service_production",
        "source",
        "subscriptions",
        "testing",
    }
)

_LAZY_EXPORTS = {
    "ReliableReportingConfigurationError": ("service", "ReliableReportingConfigurationError"),
    "ReliableReportingService": ("service", "ReliableReportingService"),
    "ReliableReportingServiceError": ("service_lifecycle", "ReliableReportingServiceError"),
    "ReliableReportingShutdownTimeoutError": (
        "service_lifecycle",
        "ReliableReportingShutdownTimeoutError",
    ),
    "ReliableReportingState": ("service_lifecycle", "ReliableReportingState"),
    "ReliableReportingUnavailableError": ("service_lifecycle", "ReliableReportingUnavailableError"),
    "ReportingOperatorActionError": ("service_lifecycle", "ReportingOperatorActionError"),
    "ReportingServiceResource": ("service_lifecycle", "ReportingServiceResource"),
    "ReportingAccountContext": ("service", "ReportingAccountContext"),
    "ReportingAdapter": ("service", "ReportingAdapter"),
    "ReportingMediaBuyDelta": ("adjustment_breakdown", "ReportingMediaBuyDelta"),
    "ReportingIssueEvent": ("issue_events", "ReportingIssueEvent"),
    "ReportingIssueEventDispatcher": ("issue_events", "ReportingIssueEventDispatcher"),
    "ReportingIssueEventKind": ("issue_events", "ReportingIssueEventKind"),
    "ReportingIssueObserver": ("issue_events", "ReportingIssueObserver"),
    "ReportDefinitionContractVersion": ("definition_versions", "ReportDefinitionContractVersion"),
    "UndeclaredReportDefinitions": ("definition_versions", "UndeclaredReportDefinitions"),
    "ReportingProductionOptions": ("service_production", "ReportingProductionOptions"),
    "ReportingServiceOffering": ("service_production", "ReportingServiceOffering"),
    "SubscriptionOptions": ("service_subscriptions", "SubscriptionOptions"),
    "DeterministicReportingClock": ("testing", "DeterministicReportingClock"),
    "FaultInjectingReportingSealStore": ("testing", "FaultInjectingReportingSealStore"),
    "FaultInjectingReportingStagingStore": ("testing", "FaultInjectingReportingStagingStore"),
    "ReportingFailurePlan": ("testing", "ReportingFailurePlan"),
    "ReportingLifecycleSnapshot": ("testing", "ReportingLifecycleSnapshot"),
    "ReportingTestBarrier": ("testing", "ReportingTestBarrier"),
    "ScriptedReportingAdapter": ("testing", "ScriptedReportingAdapter"),
    "assert_reporting_lifecycle_replay": ("testing", "assert_reporting_lifecycle_replay"),
    "capture_reporting_lifecycle": ("testing", "capture_reporting_lifecycle"),
    "run_reporting_adapter_conformance": ("testing", "run_reporting_adapter_conformance"),
}


def __getattr__(name: str) -> Any:
    lazy_export = _LAZY_EXPORTS.get(name)
    if lazy_export is not None:
        import importlib

        module_name, attribute = lazy_export
        return getattr(importlib.import_module(f"{__name__}.{module_name}"), attribute)
    if name in _LAZY_SUBMODULES:
        import importlib

        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(__all__) | _LAZY_SUBMODULES)


__all__ = [
    "ExpectedReportingPeriod",
    "ObligationReconciliation",
    "ReportingCheckpointStore",
    "ReportingInspectionContext",
    "ReportingLedger",
    "ReportingObservation",
    "ReportingReconciliationClient",
    "ReportingReconciliationError",
    "ReportingReconciliationResult",
    "ReportingStatusClient",
    "ReportingTier",
    "ReliableReportingConfigurationError",
    "ReliableReportingService",
    "ReliableReportingServiceError",
    "ReliableReportingShutdownTimeoutError",
    "ReliableReportingState",
    "ReliableReportingUnavailableError",
    "ReportingOperatorActionError",
    "ReportingServiceResource",
    "ReportingAccountContext",
    "ReportingAdapter",
    "ReportingMediaBuyDelta",
    "ReportingIssueEvent",
    "ReportingIssueEventDispatcher",
    "ReportingIssueEventKind",
    "ReportingIssueObserver",
    "ReportDefinitionContractVersion",
    "UndeclaredReportDefinitions",
    "ReportingProductionOptions",
    "ReportingServiceOffering",
    "PrincipalRef",
    "SubscriptionOptions",
    "DeterministicReportingClock",
    "FaultInjectingReportingSealStore",
    "FaultInjectingReportingStagingStore",
    "ReportingFailurePlan",
    "ReportingLifecycleSnapshot",
    "ReportingTestBarrier",
    "ScriptedReportingAdapter",
    "assert_reporting_lifecycle_replay",
    "capture_reporting_lifecycle",
    "run_reporting_adapter_conformance",
    "build_reporting_receipt",
    "evaluate_reporting_ledger",
    "load_reporting_ledger",
    "ConsumerLoopView",
    "ConsumerStatusCheckpoint",
    "ConsumerStatusCheckpointStore",
    "ConsumerStatusIntent",
    "ConsumerStatusPlanError",
    "ConsumerStatusPostError",
    "ConsumerStatusPostResult",
    "InMemoryConsumerStatusCheckpoints",
    "ReportingContentReading",
    "ReportingFailureCode",
    "ReportingOperationsContactView",
    "ReportingPinnedDefinition",
    "ReportingRevisionRead",
    "ReportingRevisionReadObligation",
    "ReportingRevisionReadTiming",
    "classify_content_mismatch",
    "consumer_status_chain_key",
    "load_consumer_loop_view",
    "plan_consumer_statuses",
    "post_consumer_statuses",
    "resolve_checkpointed_leaves",
    "reconcile_reporting",
    "reconcile_reporting_core",
    "reporting_tiers",
]
