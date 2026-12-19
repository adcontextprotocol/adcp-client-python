"""Immutable finish boundaries and a real, isolated notification enqueue path.

B2.1 does not expose a delivery worker or an activation certificate. A/B/C
workers cannot see this queue. Pre-activation events stay quarantined forever.
B2.4 must prove the mounted projection and tier components before admitting new
events in the original verified-finish transaction; it cannot release old ones.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from pydantic import TypeAdapter, ValidationError

from adcp._deferred_adapters import deferred_adapter
from adcp.reporting.evidence import aware_utc, reporting_identifier
from adcp.reporting.ledger._delivery_state import decode_record, payload, principal
from adcp.reporting.ledger.delivery_models import (
    ReportingDeliveryPrincipal,
    ReportingDeliveryRecord,
    ReportingMaterializationRecord,
)
from adcp.reporting.ledger.notification_models import (
    ReportingDomainEvent,
    ReportingNotificationError,
)
from adcp.reporting.ledger.status_projection import ReportingStatusSnapshot
from adcp.reporting.outbox.memory import NotificationState


@deferred_adapter
def _core_adapter() -> TypeAdapter[ReportingStatusSnapshot]:
    return TypeAdapter(ReportingStatusSnapshot)


@dataclass(frozen=True)
class ReportingMaterializerBoundary:
    """Private frozen projection inputs; never returned as a public wire blob."""

    caller: ReportingDeliveryPrincipal
    sequence: int
    account_sequence: int
    reporting_materialization_id: str
    as_of: datetime
    core: ReportingStatusSnapshot = field(repr=False)
    reconciliation: tuple[ReportingDeliveryRecord, ...] = field(repr=False)

    def __post_init__(self) -> None:
        outcomes = tuple(
            record
            for record in self.reconciliation
            if isinstance(record, ReportingMaterializationRecord)
            and record.reporting_materialization_id == self.reporting_materialization_id
        )
        if (
            type(self.sequence) is not int
            or self.sequence < 1
            or type(self.account_sequence) is not int
            or self.account_sequence < self.sequence
            or self.core.account_id != self.caller.account_id
            or self.core.as_of != self.as_of
            or self.core.consumer_ids != (self.caller.consumer_id,)
            or any(s.consumer_id != self.caller.consumer_id for s in self.core.statuses)
            or any(
                i.consumer_id not in {None, self.caller.consumer_id} for i in self.core.lifecycles
            )
            or any(principal(r) != self.caller for r in self.reconciliation)
            or len(outcomes) != 1
            or outcomes[0].completed_at != self.as_of
        ):
            raise ReportingNotificationError("materializer_boundary_invalid")
        reporting_identifier(self.reporting_materialization_id, maximum=255)
        object.__setattr__(self, "as_of", aware_utc(self.as_of))

    def to_storage(self) -> dict[str, Any]:
        return {
            "version": 1,
            "account_id": self.caller.account_id,
            "consumer_id": self.caller.consumer_id,
            "sequence": self.sequence,
            "account_sequence": self.account_sequence,
            "reporting_materialization_id": self.reporting_materialization_id,
            "as_of": self.as_of.isoformat(),
            "core": _core_adapter().dump_python(self.core, mode="json"),
            "reconciliation": [payload(r) for r in self.reconciliation],
        }


def decode_materializer_boundary(value: dict[str, Any]) -> ReportingMaterializerBoundary:
    result = None
    try:
        if type(value) is dict and type(value.get("version")) is int and value["version"] == 1:
            result = ReportingMaterializerBoundary(
                ReportingDeliveryPrincipal(value["account_id"], value["consumer_id"]),
                value["sequence"],
                value["account_sequence"],
                value["reporting_materialization_id"],
                datetime.fromisoformat(value["as_of"]),
                _core_adapter().validate_python(value["core"]),
                tuple(decode_record(r) for r in value["reconciliation"]),
            )
    except (ValueError, TypeError, KeyError, ValidationError):
        # Convert malformed persisted input to the closed protocol error below.
        pass
    if result is None or result.to_storage() != value:
        raise ReportingNotificationError("materializer_boundary_invalid")
    return result


def private_snapshot(
    snapshot: ReportingStatusSnapshot, caller: ReportingDeliveryPrincipal
) -> ReportingStatusSnapshot:
    """Internal boundaries also exclude other consumers' private statements."""
    if snapshot.account_id != caller.account_id:
        raise ReportingNotificationError("private_snapshot_unavailable")
    if snapshot.consumer_ids == (caller.consumer_id,):
        generation_keys = {
            configuration.generation_key for configuration in snapshot.configurations
        }
        obligation_ids = {obligation.reporting_obligation_id for obligation in snapshot.obligations}
        revision_ids = {revision.reporting_revision_id for revision in snapshot.revisions}
        adjustment_ids = {adjustment.reporting_adjustment_id for adjustment in snapshot.adjustments}
        status_ids = {status.reporting_status_id for status in snapshot.statuses}
        visible_ids = obligation_ids | revision_ids | adjustment_ids | status_ids
        issue_ids = {issue.issue_id for issue in snapshot.lifecycles}
        if (
            all(c.consumer_id == caller.consumer_id for c in snapshot.configurations)
            and all(
                o.account_id == caller.account_id and o.consumer_id == caller.consumer_id
                for o in snapshot.obligations
            )
            and all(r.reporting_obligation_id in obligation_ids for r in snapshot.revisions)
            and all(a.adjusts_reporting_revision_id in revision_ids for a in snapshot.adjustments)
            and all(
                s.consumer_id == caller.consumer_id and s.generation_key in generation_keys
                for s in snapshot.statuses
            )
            and all(change[3] == caller.consumer_id for change in snapshot.changes)
            and all(change[2] in visible_ids for change in snapshot.changes)
            and all(
                issue.consumer_id in {None, caller.consumer_id} for issue in snapshot.lifecycles
            )
            and all(
                issue_id in issue_ids
                and (scope.generation_key is None or scope.generation_key in generation_keys)
                for issue_id, scope in snapshot.issue_scopes
            )
            and all(
                issue.consumer_id == caller.consumer_id
                or any(
                    issue_id == issue.issue_id and scope.generation_key in generation_keys
                    for issue_id, scope in snapshot.issue_scopes
                )
                for issue in snapshot.lifecycles
            )
        ):
            return snapshot
    configurations = tuple(
        c for c in snapshot.configurations if c.consumer_id == caller.consumer_id
    )
    keys = {c.generation_key for c in configurations}
    obligations = tuple(
        o
        for o in snapshot.obligations
        if o.account_id == caller.account_id and o.consumer_id == caller.consumer_id
    )
    obligation_ids = {o.reporting_obligation_id for o in obligations}
    revisions = tuple(r for r in snapshot.revisions if r.reporting_obligation_id in obligation_ids)
    revision_ids = {r.reporting_revision_id for r in revisions}
    adjustments = tuple(
        a for a in snapshot.adjustments if a.adjusts_reporting_revision_id in revision_ids
    )
    statuses = tuple(
        s
        for s in snapshot.statuses
        if s.consumer_id == caller.consumer_id and s.generation_key in keys
    )
    issue_scopes = dict(snapshot.issue_scopes)
    issues = tuple(
        i
        for i in snapshot.lifecycles
        if i.consumer_id == caller.consumer_id
        or (
            i.consumer_id is None
            and i.issue_id in issue_scopes
            and issue_scopes[i.issue_id].generation_key in keys
        )
    )
    issue_ids = {i.issue_id for i in issues}
    visible_ids = (
        obligation_ids
        | revision_ids
        | {a.reporting_adjustment_id for a in adjustments}
        | {s.reporting_status_id for s in statuses}
    )
    return replace(
        snapshot,
        configurations=configurations,
        obligations=obligations,
        revisions=revisions,
        adjustments=adjustments,
        statuses=statuses,
        lifecycles=issues,
        consumer_ids=(caller.consumer_id,),
        issue_scopes=tuple((i, scope) for i, scope in snapshot.issue_scopes if i in issue_ids),
        changes=tuple(
            c for c in snapshot.changes if c[3] == caller.consumer_id and c[2] in visible_ids
        ),
    )


class MaterializerNotificationState(NotificationState):
    """Pre-activation events remain permanently quarantined, including on restart."""

    def enqueue(self, event: ReportingDomainEvent) -> None:
        super().enqueue(event)
        for (account, consumer, notification_id, _), work in self.expansions.items():
            if (account, consumer, notification_id) == (
                event.account_id,
                event.consumer_namespace,
                event.notification_id,
            ):
                work.state = "quarantined"
