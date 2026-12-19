"""Optional status participants and connection-bound snapshot/lifecycle helpers."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any, Literal, Protocol, runtime_checkable
from uuid import uuid4

from adcp.reporting._timestamp import aware_timestamp
from adcp.reporting.ledger.models import ConsumerStatusRecord, ReportingConfigurationGenerationKey
from adcp.reporting.ledger.notification_models import ReportingNotificationError
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusLifecycleIntent,
    lifecycle_intents,
    status_matches_obligation,
)
from adcp.reporting.revision_selection import select_reporting_revision

if TYPE_CHECKING:
    from adcp.reporting.ledger.models import (
        ReportingCaller,
        ReportingConfiguration,
        ReportingObligationRecord,
        ReportingRevisionRecord,
    )
    from adcp.reporting.ledger.store import InMemoryReportingLedgerStore


@dataclass(slots=True)
class _StatusPageTiming:
    request_id: str
    account_id: str
    consumer_id: str = ""
    raw_db_read_ns: int = 0
    json_decode_ns: int = 0
    lifecycle_projection_ns: int = 0
    compact_walk_serialize_ns: int = 0
    render_wall_ns: int = 0
    render_thread_cpu_ns: int = 0
    render_depth: int = 0
    outcome: str = "ok"
    emitted: bool = False
    request_active: bool = False
    awaiting_persistence: bool = False


_STATUS_PAGE_TIMING: ContextVar[_StatusPageTiming | None] = ContextVar(
    "reporting_status_page_timing", default=None
)


def _start_status_page_timing(account_id: str, consumer_id: str = "") -> _StatusPageTiming:
    timing = _StatusPageTiming(uuid4().hex, account_id, consumer_id)
    _STATUS_PAGE_TIMING.set(timing)
    return timing


def _current_status_page_timing(account_id: str, consumer_id: str = "") -> _StatusPageTiming:
    timing = _STATUS_PAGE_TIMING.get()
    if (
        timing is None
        or timing.account_id != account_id
        or timing.emitted
        or bool(timing.consumer_id and consumer_id and timing.consumer_id != consumer_id)
    ):
        return _start_status_page_timing(account_id, consumer_id)
    if consumer_id:
        timing.consumer_id = consumer_id
    return timing


def _finish_status_page_timing(
    timing: _StatusPageTiming, error: BaseException | None = None
) -> None:
    if timing.emitted:
        return
    if error is not None:
        timing.outcome = getattr(error, "code", type(error).__name__)
    timing.emitted = True
    logging.getLogger("adcp.reporting.ledger.status").info(
        "Reporting status page timing",
        extra={
            "account_id": timing.account_id,
            "consumer_id": timing.consumer_id,
            "status_request_id": timing.request_id,
            "status_outcome": timing.outcome,
            "status_raw_db_read_ms": timing.raw_db_read_ns / 1_000_000,
            "status_json_decode_ms": timing.json_decode_ns / 1_000_000,
            "status_lifecycle_projection_ms": timing.lifecycle_projection_ns / 1_000_000,
            "status_compact_walk_serialize_ms": timing.compact_walk_serialize_ns / 1_000_000,
            "status_render_wall_ms": timing.render_wall_ns / 1_000_000,
            "status_render_thread_cpu_ms": timing.render_thread_cpu_ns / 1_000_000,
        },
    )


@runtime_checkable
class ReportingStatusParticipant(Protocol):
    """Optional upgrade; existing ReportingLedgerStore implementations stay valid."""

    async def read_status_snapshot(self, *, caller: ReportingCaller) -> ReportingStatusSnapshot: ...

    async def record_consumer_status_with_lifecycle(
        self, status: ConsumerStatusRecord
    ) -> tuple[ConsumerStatusRecord, bool]: ...


@dataclass(frozen=True, slots=True)
class ReportingExactRevisionRead:
    """One caller-owned revision and whether a pending close permits its read."""

    revision: ReportingRevisionRecord
    obligation: ReportingObligationRecord
    visible: bool


@runtime_checkable
class ReportingExactRevisionParticipant(Protocol):
    """Optional point read for exact delivery; other stores retain snapshot reads."""

    async def read_exact_revision(
        self,
        *,
        caller: ReportingCaller,
        reporting_revision_id: str,
        period_close_grace: timedelta,
    ) -> ReportingExactRevisionRead | None: ...


def exact_revision_read(
    revision: ReportingRevisionRecord,
    obligation: ReportingObligationRecord,
    configurations: Sequence[ReportingConfiguration],
    closed_through: Mapping[ReportingConfigurationGenerationKey, datetime],
    owed_through: Mapping[ReportingConfigurationGenerationKey, datetime],
    *,
    as_of: datetime,
    grace: timedelta,
) -> ReportingExactRevisionRead:
    """Apply status period-close visibility to point-read revision metadata."""
    from adcp.reporting.ledger.period_close import pending_period_close_from_progress

    boundary = pending_period_close_from_progress(
        configurations,
        closed_through,
        owed_through,
        as_of=as_of,
        grace=grace,
    )
    visible = boundary is None or (
        obligation.period.end.astimezone(timezone.utc) < boundary
        and revision.created_at.astimezone(timezone.utc) < boundary
    )
    return ReportingExactRevisionRead(revision, obligation, visible)


StatusWalkRecordKind = Literal["obligation", "revision", "adjustment", "consumer_status"]


@dataclass(frozen=True, slots=True)
class ReportingStatusWalkRecord:
    """One pre-rendered periods record at its stable walk ordinal."""

    ordinal: int
    kind: StatusWalkRecordKind
    payload: dict[str, Any]
    node_count: int


@dataclass(frozen=True, slots=True)
class ReportingStatusWalk:
    """The cursor-stable projection shared by every page in one periods walk."""

    walk_id: str
    account_id: str
    consumer_id: str
    snapshot_id: str
    source_sequence: int
    lower: int
    as_of: datetime
    filters: dict[str, Any]
    header: dict[str, Any]
    records: tuple[ReportingStatusWalkRecord, ...]


@dataclass(frozen=True, slots=True)
class ReportingStatusWalkPage:
    """A bounded ordinal slice plus the immutable walk header."""

    walk: ReportingStatusWalk
    total_count: int


@runtime_checkable
class ReportingStatusWalkParticipant(Protocol):
    """Optional materialized periods walks; other stores retain snapshot paging."""

    async def save_status_walk(self, walk: ReportingStatusWalk, *, ttl: timedelta) -> None: ...

    async def read_status_walk_page(
        self,
        *,
        caller: ReportingCaller,
        walk_id: str,
        offset: int,
        limit: int,
    ) -> ReportingStatusWalkPage | None: ...


def validate_status_evidence(
    status: ConsumerStatusRecord, snapshot: ReportingStatusSnapshot
) -> None:
    """Repeat ingest validation under the source transaction's account lock.

    Transport validation cannot fence a concurrent restatement. These readers
    consume only already captured evidence and never acquire a connection.
    """
    from adcp.reporting.ledger.consumer_status import validate_consumer_status_timing
    from adcp.reporting.ledger.store import LedgerConflictError

    generation = next(
        (c for c in snapshot.configurations if c.generation_key == status.generation_key), None
    )
    if generation is None:
        raise LedgerConflictError(
            "UNKNOWN_CONFIGURATION_GENERATION", "status generation is unavailable"
        )
    if status.report_definition_id != generation.report_definition_id:
        raise LedgerConflictError("REPORT_DEFINITION_MISMATCH", "status definition differs")
    if (status.seller_ledger_snapshot_id is None) != (status.seller_ledger_as_of is None):
        raise LedgerConflictError(
            "SELLER_SNAPSHOT_EVIDENCE_INCOMPLETE", "seller snapshot evidence is incomplete"
        )
    obligation = next(
        (o for o in snapshot.obligations if status_matches_obligation(status, o)),
        None,
    )
    if status.reporting_obligation_id is not None:
        # Trusted legacy writers retained a claimed ID on obligation_missing
        # before an account-local obligation existed. It is never an ownership
        # coordinate: attachment uses the validated generation and period only.
        # Public ingest still resolves every supplied ID before this participant.
        if obligation is None and status.consumer_status != "obligation_missing":
            raise LedgerConflictError("LOOKUP_UNAVAILABLE", "status evidence is unavailable")
        if obligation is not None and (
            obligation.generation_key != status.generation_key
            or obligation.report_definition_id != status.report_definition_id
            or obligation.period.start != status.period_start
            or obligation.period.end != status.period_end
        ):
            raise LedgerConflictError("OBLIGATION_IDENTITY_MISMATCH", "status evidence differs")
    validate_consumer_status_timing(
        status,
        generation,
        as_of=snapshot.as_of,
        accepted_period=obligation.period if obligation is not None else None,
    )
    required = None
    if obligation is not None:
        revisions = tuple(
            r
            for r in snapshot.revisions
            if r.reporting_obligation_id == obligation.reporting_obligation_id
        )
        selection = select_reporting_revision(
            revisions,
            account_id=obligation.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
            required_finality=obligation.required_finality,
        )
        if selection.kind == "corrupt":
            raise LedgerConflictError("HISTORY_UNAVAILABLE", "the revision history requires repair")
        if selection.kind == "selected":
            required = selection.revision
    if status.reporting_revision_id is None:
        return
    revision = next(
        (r for r in snapshot.revisions if r.reporting_revision_id == status.reporting_revision_id),
        None,
    )
    if revision is None or (
        obligation is not None
        and revision.reporting_obligation_id != obligation.reporting_obligation_id
    ):
        raise LedgerConflictError("LOOKUP_UNAVAILABLE", "status evidence is unavailable")
    if status.consumer_status == "content_mismatch" and obligation is not None:
        if required is None or required.reporting_revision_id != status.reporting_revision_id:
            raise LedgerConflictError(
                "REVISION_NOT_CURRENTLY_REQUIRED", "status revision is no longer required"
            )


def memory_snapshot(
    store: InMemoryReportingLedgerStore, account_id: str
) -> ReportingStatusSnapshot:
    """Caller holds the memory transaction. No public method or lock acquisition."""
    statuses = tuple(s for s in store._statuses.values() if s.account_id == account_id)
    issues = tuple(i for i in store._issues.values() if i.account_id == account_id)
    consumer_ids = {s.consumer_id for s in statuses} | {
        i.consumer_id for i in issues if i.consumer_id is not None
    }
    # Reconciliation subclasses retain independently scoped destination/receipt evidence.
    for _, who, _ in getattr(store, "_delivery_records", []):
        if who.account_id == account_id:
            consumer_ids.add(who.consumer_id)
    return ReportingStatusSnapshot(
        account_id=account_id,
        as_of=store._clock(),
        configurations=tuple(
            c for c in store._configurations.values() if c.account_id == account_id
        ),
        obligations=tuple(o for o in store._obligations.values() if o.account_id == account_id),
        revisions=tuple(r for r in store._revisions.values() if r.account_id == account_id),
        statuses=statuses,
        lifecycles=issues,
        issue_scopes=tuple(
            (i, s) for (a, i), s in store._issue_status_scopes.items() if a == account_id
        ),
        consumer_ids=tuple(sorted(consumer_ids)),
        adjustments=tuple(a for a in store._adjustments.values() if a.account_id == account_id),
        changes=tuple(
            (seq, kind, record_id, store._change_owners[seq])
            for seq, a, kind, record_id, _ in store._changes
            if a == account_id
        ),
    )


def apply_memory_intents(
    store: InMemoryReportingLedgerStore, intents: tuple[StatusLifecycleIntent, ...]
) -> None:
    for intent in intents:
        issue = intent.lifecycle
        key = (issue.account_id, issue.issue_key)
        previous = store._issues.get(key)
        store._issues[key] = issue
        store._issue_generations[key] = max(store._issue_generations.get(key, 0), issue.generation)
        store._dirty_issue(issue, intent.scope, enqueue=False)
        store._record_issue_transition(
            (
                previous.issue_state
                if previous is not None and previous.issue_id == issue.issue_id
                else None
            ),
            issue,
        )


def settle_memory_snapshot(
    store: InMemoryReportingLedgerStore, account_id: str
) -> ReportingStatusSnapshot:
    for _ in range(3):
        snapshot = memory_snapshot(store, account_id)
        intents = lifecycle_intents(snapshot)
        if not intents:
            return snapshot
        apply_memory_intents(store, intents)
    raise ReportingNotificationError("status_lifecycle_did_not_converge")


def snapshot_from_storage(raw: dict[str, Any]) -> ReportingStatusSnapshot:
    """Decode the exact SQL boundary input through the ledger's existing mappers."""
    from adcp.reporting.ledger._record_rows import (
        _ADJUSTMENT_COLUMNS,
        _CONFIGURATION_COLUMNS,
        _ISSUE_COLUMNS,
        _OBLIGATION_COLUMNS,
        _REVISION_COLUMNS,
        _STATUS_COLUMNS_BARE,
        _adjustment_from_row,
        _configuration_from_row,
        _issue_from_row,
        _obligation_from_row,
        _revision_from_row,
        _status_from_row,
    )
    from adcp.reporting.ledger.notification_models import decode_status_scope

    dates = {
        "activated_at",
        "deactivated_at",
        "period_start",
        "period_end",
        "expected_at",
        "scope_resolved_at",
        "automated_recovery_deadline_at",
        "created_at",
        "observed_at",
        "data_through",
        "finalized_at",
        "status_as_of",
        "recorded_at",
        "seller_ledger_as_of",
        "opened_at",
        "retired_at",
        "accounting_period_start",
        "accounting_period_end",
        "correction_observed_at",
    }

    def decode(key: str, columns: str, builder: Callable[[Any], Any]) -> tuple[Any, ...]:
        names = [name.strip() for name in columns.split(",")]
        result = []
        for row in raw.get(key, []):
            values = [
                (aware_timestamp(row[n]) if n in dates and row.get(n) is not None else row.get(n))
                for n in names
            ]
            result.append(builder(values))
        return tuple(result)

    configurations = decode(
        "configurations",
        _CONFIGURATION_COLUMNS,
        _configuration_from_row,
    )
    statuses = decode("statuses", _STATUS_COLUMNS_BARE, _status_from_row)
    lifecycles = decode(
        "lifecycles",
        _ISSUE_COLUMNS + ", waived_reporting_status_id, waived_conflict_sha256",
        _issue_from_row,
    )
    waivers = {
        (w["account_id"], w["issue_key"], w["generation"]): w for w in raw.get("waivers", [])
    }
    lifecycles = tuple(
        (
            replace(
                issue,
                waived_reporting_status_id=binding["reporting_status_id"],
                waived_conflict_sha256=binding["conflict_sha256"],
            )
            if (binding := waivers.get((issue.account_id, issue.issue_key, issue.generation)))
            else issue
        )
        for issue in lifecycles
    )
    consumers = {row["consumer_id"] for row in raw.get("consumers", [])}
    consumers.update(s.consumer_id for s in statuses)
    consumers.update(i.consumer_id for i in lifecycles if i.consumer_id is not None)
    return ReportingStatusSnapshot(
        account_id=raw["account_id"],
        as_of=aware_timestamp(raw["as_of"]),
        configurations=configurations,
        obligations=decode("obligations", _OBLIGATION_COLUMNS, _obligation_from_row),
        revisions=decode("revisions", _REVISION_COLUMNS, _revision_from_row),
        statuses=statuses,
        lifecycles=lifecycles,
        issue_scopes=tuple(
            (row["issue_id"], decode_status_scope(row["scope"]))
            for row in raw.get("issue_scopes", [])
        ),
        consumer_ids=tuple(sorted(consumers)),
        adjustments=decode("adjustments", _ADJUSTMENT_COLUMNS, _adjustment_from_row),
        changes=tuple(
            (row["seq"], row["record_kind"], row["record_id"], row["consumer_id"])
            for row in raw.get("changes", [])
        ),
        owed_through=tuple(
            (
                ReportingConfigurationGenerationKey(
                    row["account_id"],
                    row["consumer_id"],
                    row["delivery_config_id"],
                    int(row["delivery_config_version"]),
                    row["offering_id"],
                ),
                aware_timestamp(row["owed_through"]),
            )
            for row in raw.get("owed_sets", [])
        ),
    )
