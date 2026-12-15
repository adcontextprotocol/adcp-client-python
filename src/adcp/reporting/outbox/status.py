"""Optional durable status lifecycle API and deterministic worker turns.

Importable without PostgreSQL. Stores own the transaction; neither the
projector nor the sweeper performs HTTP or supplies a second persistence seam.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from time import perf_counter
from typing import Any, Literal, Protocol, runtime_checkable
from uuid import uuid4

from adcp.reporting.ledger.models import ReportingDeliveryEscalation
from adcp.reporting.ledger.notification_models import (
    ReportingDomainEvent,
    ReportingNotificationError,
    ReportingStatusDirty,
    ReportingStatusScope,
    StatusChanged,
)
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusProjectionResult,
    _projection_timing,
    _ProjectionTiming,
    apply_intents_to_snapshot,
    lifecycle_intents,
)
from adcp.reporting.revision_selection import REPORTING_SELECTOR_VERSION

logger = logging.getLogger(__name__)


@contextmanager
def _status_timing(phase: Literal["projection", "sweep"]) -> Iterator[None]:
    timing = _ProjectionTiming()
    token = _projection_timing.set(timing)
    start = perf_counter()
    try:
        yield
    finally:
        _projection_timing.reset(token)
        logger.info(
            "reporting_task_timing",
            extra={
                "phase": phase,
                "elapsed_ms": (perf_counter() - start) * 1000,
                "projection_cpu_ms": timing.cpu_ns / 1_000_000,
                "scopes": timing.scopes,
            },
        )


@dataclass(frozen=True)
class StatusBoundary:
    transaction_id: str
    through: int
    dirty: tuple[ReportingStatusDirty, ...]
    snapshot: ReportingStatusSnapshot


@dataclass(frozen=True)
class StatusCheckpoint:
    scope: ReportingStatusScope
    fingerprint: str
    generation: int
    snapshot: dict[str, Any]
    next_due_at: datetime | None
    source_sequence: int
    baseline: bool
    publishable: bool
    lease_token: str | None = field(default=None, repr=False)
    lease_expires_at: datetime | None = None
    selector_semantics_version: int = REPORTING_SELECTOR_VERSION
    selector_writer_floor: int = REPORTING_SELECTOR_VERSION


@dataclass(frozen=True)
class StatusDueLease:
    scope: ReportingStatusScope
    token: str = field(repr=False)
    expires_at: datetime
    due_at: datetime


@dataclass(frozen=True)
class StatusTurn:
    did_work: bool
    events: int = 0


@dataclass(frozen=True)
class StatusRevisionTransition:
    reporting_revision_id: str
    as_of: datetime


def revision_transition_from_dirty(
    snapshot: ReportingStatusSnapshot,
    dirty: tuple[ReportingStatusDirty, ...],
) -> StatusRevisionTransition | None:
    """Return the revision when a captured transaction contains only its commit."""
    if len(dirty) != 1:
        return None
    change = dirty[0]
    if (
        change.reason != "revision"
        or change.before is not None
        or change.after is None
        or change.after.record_kind != "revision"
    ):
        return None
    return StatusRevisionTransition(change.after.record_id, snapshot.as_of)


def revision_transition_from_snapshots(
    before: ReportingStatusSnapshot,
    after: ReportingStatusSnapshot,
    *,
    other_changes: bool = False,
) -> StatusRevisionTransition | None:
    """Prove that consecutive captured inputs differ only by one revision commit."""
    if other_changes:
        return None
    unchanged = (
        "configurations",
        "obligations",
        "statuses",
        "lifecycles",
        "issue_scopes",
        "consumer_ids",
        "adjustments",
        "owed_through",
    )
    if any(getattr(before, name) != getattr(after, name) for name in unchanged):
        return None
    previous = {revision.reporting_revision_id: revision for revision in before.revisions}
    current = {revision.reporting_revision_id: revision for revision in after.revisions}
    added = current.keys() - previous.keys()
    if len(added) != 1 or previous.keys() - current.keys():
        return None
    if any(current[key] != value for key, value in previous.items()):
        return None
    return StatusRevisionTransition(next(iter(added)), after.as_of)


def _empty_first_snapshot_is_only_health_change(
    previous: StatusCheckpoint | None,
    result: StatusProjectionResult,
    transition: StatusRevisionTransition | None,
) -> bool:
    if (
        previous is None
        or transition is None
        or previous.snapshot.get("health") != "waiting"
        or result.health not in {"healthy", "complete"}
        or previous.snapshot.get("issues") != result.canonical()["issues"]
    ):
        return False
    owners = [
        obligation
        for obligation in result.obligations
        if any(
            revision.reporting_revision_id == transition.reporting_revision_id
            for revision in obligation.revisions
        )
    ]
    if len(owners) != 1:
        return False
    if transition.as_of >= owners[0].obligation.period.expected_at:
        return False
    revisions = owners[0].revisions
    if len(revisions) != 1:
        return False
    revision = revisions[0]
    return (
        revision.reporting_revision_id == transition.reporting_revision_id
        and revision.finality == "snapshot"
        and revision.row_count == 0
    )


class StatusNotificationStore(Protocol):
    """Opt-in C participant; no methods are added to the ledger/outbox protocols."""

    async def create_schema(self) -> None: ...

    async def baseline(self, *, account_id: str) -> bool: ...

    async def baseline_ready(self, *, account_id: str) -> bool: ...

    async def project_one(self, *, account_id: str) -> StatusTurn: ...

    async def claim_due(
        self, *, account_id: str, lease_seconds: float
    ) -> StatusDueLease | None: ...

    async def complete_due(self, lease: StatusDueLease) -> StatusTurn: ...

    async def release_due(self, lease: StatusDueLease) -> bool: ...

    async def checkpoints(self, *, account_id: str) -> tuple[StatusCheckpoint, ...]: ...


@runtime_checkable
class StatusSelectorRebuildStore(Protocol):
    """Indexed, account-discovering C cutover seam; no materializer work queue."""

    async def rebuild_one(self) -> StatusTurn: ...


@dataclass(frozen=True)
class ReportingStatusProjector:
    store: StatusNotificationStore

    async def run_once(self, *, account_id: str) -> StatusTurn:
        with _status_timing("projection"):
            return await self.store.project_one(account_id=account_id)

    async def rebuild_once(self) -> StatusTurn:
        """Reproject one populated old scope's account, without an account list."""
        if not isinstance(self.store, StatusSelectorRebuildStore):
            raise ReportingNotificationError("status_selector_rebuild_unsupported")
        return await self.store.rebuild_one()


@dataclass(frozen=True)
class ReportingStatusSweeper:
    """Claim one due scope, then complete it in one account transaction.

    ``lease_seconds`` fences the claim until its turn starts. The turn holds the
    account and the claimed row from then until it commits, so a unit that
    outlives the lease still commits. A unit's cost grows with the account's
    scopes x deadline candidates; bound it with the pool's transaction budget.
    """

    store: StatusNotificationStore
    lease_seconds: float = 30

    async def run_once(self, *, account_id: str) -> StatusTurn:
        with _status_timing("sweep"):
            lease = await self.store.claim_due(
                account_id=account_id, lease_seconds=self.lease_seconds
            )
            if lease is None:
                return StatusTurn(False)
            return await self.store.complete_due(lease)


def advance_checkpoint(
    previous: StatusCheckpoint | None,
    result: StatusProjectionResult,
    *,
    fired_at: datetime,
    source_sequence: int,
    baseline: bool = False,
    revision_transition: StatusRevisionTransition | None = None,
) -> tuple[StatusCheckpoint, ReportingDomainEvent | None]:
    """Shared mutation/sweep primitive. Caller already owns the typed scope lock."""
    if result.intents:
        raise ReportingNotificationError("status_lifecycle_pending")
    generation = previous.generation if previous is not None else 0
    event = None
    changed = (
        not baseline
        and result.publishable
        and (previous is None or previous.fingerprint != result.fingerprint)
    )
    if changed:
        generation += 1
        if not _empty_first_snapshot_is_only_health_change(previous, result, revision_transition):
            event = ReportingDomainEvent(
                result.scope.account_id,
                str(uuid4()),
                fired_at,
                StatusChanged(
                    scope=result.scope,
                    health=result.health,
                    fingerprint=result.fingerprint,
                    checkpoint_generation=generation,
                    previous_health=previous.snapshot["health"] if previous else None,
                    issue_ids=result.issue_ids,
                ),
                cause_generation=generation,
            )
            event.body(subscriber_id="validation", idempotency_key="0" * 32)
    return (
        StatusCheckpoint(
            scope=result.scope,
            fingerprint=(
                result.fingerprint
                if result.publishable or previous is None
                else previous.fingerprint
            ),
            generation=generation,
            snapshot=result.canonical(),
            next_due_at=result.next_due_at,
            source_sequence=source_sequence,
            baseline=baseline or bool(previous and previous.baseline),
            publishable=result.publishable,
            lease_token=previous.lease_token if previous else None,
            lease_expires_at=previous.lease_expires_at if previous else None,
        ),
        event,
    )


def settled_replay(snapshot: ReportingStatusSnapshot) -> ReportingStatusSnapshot:
    """Replay a captured committed boundary without consulting final current rows."""
    for _ in range(3):
        intents = lifecycle_intents(snapshot)
        if not intents:
            return snapshot
        snapshot = apply_intents_to_snapshot(snapshot, intents)
    raise ReportingNotificationError("status_lifecycle_did_not_converge")


def escalation_identity(escalation: ReportingDeliveryEscalation | None) -> dict[str, Any]:
    return {
        **(escalation.to_wire() if escalation else {}),
        "selector_semantics_version": REPORTING_SELECTOR_VERSION,
    }
