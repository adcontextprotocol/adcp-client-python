"""Reliable Reporting ``reporting.core``, seller side.

Core makes one question machine-answerable: *do I have definitive reporting for
this period -- and if not, whose problem is it?*  Four ideas do the work.

1. **Obligations exist before reports.**  At each period close the seller
   freezes the scope and commits an obligation whether or not source data
   exists, so a missing first report is detectable rather than silent.
2. **A zero-row report differs from no report.**  An empty period commits a
   revision like any other; absence means something is wrong.
3. **Revisions are immutable.**  A provisional restatement is a new snapshot
   superseding the old one.  An official revision is terminal; later
   corrections are explicit accounting adjustments.
4. **``get_reporting_status`` answers "where am I?"** -- one authoritative read
   over the ledger, summarized by five health states.

What you assemble
-----------------

::

    from psycopg_pool import AsyncConnectionPool
    from adcp.reporting.ledger import (
        ProducerOfferings, ReportingProducer, ReportingStatusCaller, ReportingStatusHandler,
    )
    # pip install "adcp-reporting-storage[pg]"
    from adcp_reporting_storage import PgReportingLedgerStore

    store = PgReportingLedgerStore(pool=pool)
    await store.create_schema()

    producer = ReportingProducer(
        source=my_executor,                    # adcp.reporting.source
        offerings=ProducerOfferings(official_offering_id="DAILY_OFFICIAL_V1"),
        store=store,
    )
    await producer.run_worker()                # from cron, a loop, a supervisor

    status = ReportingStatusHandler(store)
    payload = await status.handle(
        {"view": "summary"},
        caller=ReportingStatusCaller(account_id=..., consumer_id=...),
    )

No Temporal, no Celery, no Redis lock.  Durability lives in the store; the
worker is a stateless leased turn, and the status handler is a pure projection
you can mount from :mod:`adcp.server` or any framework.  This package holds
the store *protocols* and the in-memory reference store; the PostgreSQL store
and the row storage providers ship separately as ``adcp-reporting-storage``.

Health is derived, never stored -- a pure function of obligations, revisions,
and the snapshot clock, so it cannot go stale and two readers of one snapshot
cannot disagree.

Opt-in surface
--------------

:mod:`adcp.reporting.ledger.consumer_status` implements ``sync_reporting_status``,
an additive opt-in extension in AdCP 3.2.0-rc.2 that is **off by default**.
See that module for what turning it on commits you to.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from adcp.reporting.currency import (
    ReportingCurrencyError,
    require_single_currency,
    validate_currency,
)
from adcp.reporting.evidence import ReportingCanonicalDigest
from adcp.reporting.ledger.consumer_status import (
    ConsumerMismatch,
    ConsumerStatusDisabledError,
    ConsumerStatusIngest,
    consumer_mismatch_issue_key,
    consumer_statement_conflicts,
    current_consumer_statement,
    project_consumer_mismatch,
    stale_received_grace_deadline,
)
from adcp.reporting.ledger.coverage import (
    ReportingCoverageLimitation,
    ReportingCoverageRecord,
    build_reporting_coverage,
)
from adcp.reporting.ledger.coverage_guard import (
    ReportingPackageScopeError,
    ReportingRowCoverageError,
)
from adcp.reporting.ledger.delivery import (
    InMemoryReportingReconciliationStore,
    ReportingDestinationStore,
    ReportingMaterializationStore,
    ReportingMaterializationView,
    ReportingReceiptStore,
    ReportingReconciliationSnapshot,
    ReportingReconciliationStore,
    adjustment_to_wire,
    materialization_to_wire,
    receipt_to_wire,
    revision_to_wire,
)
from adcp.reporting.ledger.delivery_changes import (
    ReportingReconciliationChange,
    ReportingReconciliationChangeStore,
    ReportingReconciliationCheckpoint,
    ReportingReconciliationCursor,
    ReportingReconciliationFeedStore,
    ReportingReconciliationFilter,
    ReportingReconciliationPage,
    ReportingReconciliationSnapshotToken,
)
from adcp.reporting.ledger.delivery_models import (
    ReportingAdjustmentReceiptRecord,
    ReportingControlTotalRecord,
    ReportingDeliveryPrincipal,
    ReportingDeliveryRecord,
    ReportingDeliveryScope,
    ReportingDestinationBinding,
    ReportingMaterializationAttempt,
    ReportingMaterializationCheck,
    ReportingMaterializationKey,
    ReportingMaterializationRecord,
    ReportingObligationDeliveryRecord,
    ReportingPhysicalChecksum,
    ReportingReceiptKey,
    ReportingReceiptRecord,
    ReportingReconciliationRecordKind,
    ReportingResourceRecord,
    ReportingRevisionReceiptRecord,
    ReportingVerificationRecord,
)
from adcp.reporting.ledger.finality import (
    ReportingContractualCutoffPolicy,
    ReportingFinalityPolicy,
    ReportingSourceFinalPolicy,
    ReportingStabilizedPolicy,
    reporting_finality_policy_from_storage,
)
from adcp.reporting.ledger.health import (
    ObligationProjection,
    aggregate_reporting_health,
    current_required_revision,
    issue_id_for,
    issue_id_for_occurrence,
    project_obligation_health,
)
from adcp.reporting.ledger.host_reads import ReportingCurrentRevisionsPageV1
from adcp.reporting.ledger.issue_events import (
    ReportingIssueEventLease,
    ReportingIssueEventStore,
    issue_event_id,
    supports_issue_events,
)
from adcp.reporting.ledger.media_buy_scope import (
    CompleteMediaBuyScope,
    MediaBuyScopeBatchResolver,
    MediaBuyScopeResolver,
    MissingHistoricalMediaBuyScope,
    ReportingScopeBuy,
    freeze_all_media_buys,
    reject_unsupported_media_buy_scope,
)
from adcp.reporting.ledger.models import (
    ConsumerStatusRecord,
    ConsumerStatusValue,
    LedgerChange,
    LedgerSnapshot,
    ReportingAdjustmentRecord,
    ReportingCaller,
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
    ReportingDataThroughPrecision,
    ReportingDefinitionBinding,
    ReportingDeliveryEscalation,
    ReportingFinality,
    ReportingHealth,
    ReportingIssue,
    ReportingIssueLifecycle,
    ReportingIssueStateValue,
    ReportingMismatchCode,
    ReportingObligationRecord,
    ReportingPeriodBoundary,
    ReportingProductionStatus,
    ReportingRevisionRecord,
    ReportingScheduleSpec,
    ReportingSubscriptionGeneration,
    derive_period,
    iso_duration_to_timedelta,
)
from adcp.reporting.ledger.package_roster import (
    CompletePackageRoster,
    MissingHistoricalPackageRoster,
    PackageRosterBatchResolver,
    PackageRosterPeriodRequest,
    PackageRosterResolver,
    PerMediaBuyPackageRoster,
    UnsupportedMediaBuyRoster,
)
from adcp.reporting.ledger.producer import (
    CurrencyResolver,
    FixedCurrencyResolver,
    LatestClosedPeriodOutcome,
    LatestClosedPeriodState,
    ProducerOfferings,
    ReportingProducer,
    WorkerTurn,
    recompute_revision_content_sha256,
    revision_binding_algorithm,
    revision_content_sha256,
)
from adcp.reporting.ledger.row_storage_errors import (
    ReportingRowStoreError,
    ReportingRowStoreErrorCode,
)
from adcp.reporting.ledger.status import (
    DEFAULT_STATUS_PAGE_NODE_BUDGET,
    ReportingStatusCaller,
    ReportingStatusHandler,
    ReportingStatusView,
)
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusLifecycleIntent,
    StatusProjectionInput,
    StatusProjectionResult,
    project_status_scope,
)
from adcp.reporting.ledger.status_snapshot import (
    ReportingStatusParticipant,
    ReportingStatusWalk,
    ReportingStatusWalkPage,
    ReportingStatusWalkParticipant,
    ReportingStatusWalkRecord,
)
from adcp.reporting.ledger.store import (
    InMemoryReportingLedgerStore,
    LeasedConfiguration,
    LedgerConflictError,
    LedgerPage,
    ReportingLedgerStore,
    ReportingObligationCreationStore,
    ReportingPeriodLeaseStore,
    ReportingRowPage,
    ReportingRowStagingStore,
    ReportingSourcePublicationStore,
    ReportingSubscriptionLedger,
    ReportingWorkerRetryPolicy,
    RestatementCheckpoint,
    RestatementCheckpointStore,
    RetryScheduleEntry,
    RetryScheduleStore,
    check_issue_state_transition,
    issue_is_retirable,
    reject_reserved_authoritative_party,
)
from adcp.reporting.revision_selection import (
    REPORTING_SELECTOR_VERSION,
    ReportingRevisionCorrupt,
    ReportingRevisionNotReady,
    ReportingRevisionSelected,
    ReportingRevisionSelection,
    select_reporting_revision,
)

if TYPE_CHECKING:
    from adcp.reporting.ledger.status_server import (
        ReportingStatusCallerResolver,
        ReportingStatusNotificationHandler,
    )

__all__ = [
    "DEFAULT_STATUS_PAGE_NODE_BUDGET",
    "CompleteMediaBuyScope",
    "CompletePackageRoster",
    "MediaBuyScopeBatchResolver",
    "MediaBuyScopeResolver",
    "MissingHistoricalMediaBuyScope",
    "MissingHistoricalPackageRoster",
    "PackageRosterBatchResolver",
    "PackageRosterPeriodRequest",
    "PackageRosterResolver",
    "PerMediaBuyPackageRoster",
    "ReportingCoverageLimitation",
    "ReportingCoverageRecord",
    "ReportingPackageScopeError",
    "ReportingRowCoverageError",
    "ReportingScopeBuy",
    "UnsupportedMediaBuyRoster",
    "build_reporting_coverage",
    "freeze_all_media_buys",
    "reject_unsupported_media_buy_scope",
    "ReportingCaller",
    "ReportingIssueEventLease",
    "ReportingIssueEventStore",
    "issue_event_id",
    "supports_issue_events",
    "REPORTING_SELECTOR_VERSION",
    "ReportingRevisionCorrupt",
    "ReportingRevisionNotReady",
    "ReportingRevisionSelected",
    "ReportingRevisionSelection",
    "select_reporting_revision",
    "ReportingStatusCallerResolver",
    "ReportingStatusNotificationHandler",
    "ReportingStatusSnapshot",
    "StatusLifecycleIntent",
    "StatusProjectionInput",
    "StatusProjectionResult",
    "project_status_scope",
    "ReportingStatusParticipant",
    "ReportingStatusWalk",
    "ReportingStatusWalkPage",
    "ReportingStatusWalkParticipant",
    "ReportingStatusWalkRecord",
    "ConsumerMismatch",
    "ConsumerStatusDisabledError",
    "ConsumerStatusIngest",
    "ConsumerStatusRecord",
    "ConsumerStatusValue",
    "CurrencyResolver",
    "FixedCurrencyResolver",
    "InMemoryReportingLedgerStore",
    "InMemoryReportingReconciliationStore",
    "LeasedConfiguration",
    "LedgerChange",
    "LedgerConflictError",
    "LedgerPage",
    "LedgerSnapshot",
    "LatestClosedPeriodOutcome",
    "LatestClosedPeriodState",
    "ObligationProjection",
    "ProducerOfferings",
    "ReportingAdjustmentReceiptRecord",
    "ReportingAdjustmentRecord",
    "ReportingCanonicalDigest",
    "ReportingConfiguration",
    "ReportingConfigurationGenerationKey",
    "ReportingContractualCutoffPolicy",
    "ReportingDataThroughPrecision",
    "ReportingControlTotalRecord",
    "ReportingCurrencyError",
    "ReportingCurrentRevisionsPageV1",
    "ReportingDefinitionBinding",
    "ReportingDeliveryEscalation",
    "ReportingDeliveryPrincipal",
    "ReportingDeliveryRecord",
    "ReportingDeliveryScope",
    "ReportingDestinationBinding",
    "ReportingDestinationStore",
    "ReportingFinality",
    "ReportingFinalityPolicy",
    "ReportingHealth",
    "ReportingIssue",
    "ReportingIssueLifecycle",
    "ReportingIssueStateValue",
    "ReportingLedgerStore",
    "ReportingObligationCreationStore",
    "ReportingPeriodLeaseStore",
    "ReportingMaterializationAttempt",
    "ReportingMaterializationCheck",
    "ReportingMaterializationKey",
    "ReportingMaterializationRecord",
    "ReportingMaterializationStore",
    "ReportingMaterializationView",
    "ReportingMismatchCode",
    "ReportingObligationDeliveryRecord",
    "ReportingObligationRecord",
    "ReportingPeriodBoundary",
    "ReportingPhysicalChecksum",
    "ReportingProducer",
    "ReportingProductionStatus",
    "ReportingReceiptKey",
    "ReportingReceiptRecord",
    "ReportingReceiptStore",
    "ReportingReconciliationSnapshot",
    "ReportingReconciliationChange",
    "ReportingReconciliationChangeStore",
    "ReportingReconciliationCheckpoint",
    "ReportingReconciliationCursor",
    "ReportingReconciliationFeedStore",
    "ReportingReconciliationFilter",
    "ReportingReconciliationPage",
    "ReportingReconciliationSnapshotToken",
    "ReportingReconciliationRecordKind",
    "ReportingReconciliationStore",
    "ReportingResourceRecord",
    "ReportingRevisionReceiptRecord",
    "ReportingRevisionRecord",
    "ReportingRowPage",
    "ReportingRowStagingStore",
    "ReportingSourcePublicationStore",
    "ReportingWorkerRetryPolicy",
    "ReportingRowStoreError",
    "ReportingRowStoreErrorCode",
    "ReportingSourceFinalPolicy",
    "ReportingStabilizedPolicy",
    "RestatementCheckpoint",
    "RestatementCheckpointStore",
    "RetryScheduleEntry",
    "RetryScheduleStore",
    "ReportingScheduleSpec",
    "ReportingSubscriptionGeneration",
    "ReportingSubscriptionLedger",
    "ReportingStatusCaller",
    "ReportingStatusHandler",
    "ReportingStatusView",
    "ReportingVerificationRecord",
    "WorkerTurn",
    "adjustment_to_wire",
    "aggregate_reporting_health",
    "derive_period",
    "check_issue_state_transition",
    "consumer_mismatch_issue_key",
    "consumer_statement_conflicts",
    "current_consumer_statement",
    "current_required_revision",
    "iso_duration_to_timedelta",
    "issue_id_for",
    "issue_is_retirable",
    "issue_id_for_occurrence",
    "materialization_to_wire",
    "project_consumer_mismatch",
    "project_obligation_health",
    "receipt_to_wire",
    "recompute_revision_content_sha256",
    "reject_reserved_authoritative_party",
    "reporting_finality_policy_from_storage",
    "require_single_currency",
    "revision_binding_algorithm",
    "revision_content_sha256",
    "revision_to_wire",
    "stale_received_grace_deadline",
    "validate_currency",
]


def __getattr__(name: str) -> object:
    """Keep core evidence imports independent of the server adapters."""
    if name in {"ReportingStatusCallerResolver", "ReportingStatusNotificationHandler"}:
        from adcp.reporting.ledger import status_server

        return getattr(status_server, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
