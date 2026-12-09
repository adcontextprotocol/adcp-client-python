"""Keep a status snapshot behind every period close that is still in progress.

AdCP's ``obligation_availability`` rule: before taking any
``get_reporting_status`` ledger snapshot whose ``ledger_as_of`` is later than
``period.end``, the seller must have committed that period's obligation, and a
snapshot at or before the boundary must not expose it. The producer commits
obligations on its own turn, which can run some time after the boundary, so a
read taken in between would otherwise stamp ``ledger_as_of`` with the read
time and omit an obligation the buyer has already derived. A buyer treats that
omission as a protocol failure.

A read cannot close the period itself: closing freezes an ``all_media_buys``
denominator and a package roster through adopter resolvers, and every ledger
writer serializes on the account's writer lock, which status reads must never
take. Instead the read places its boundary at the earliest close still in
progress. The snapshot is then exactly what the spec says a snapshot at that
instant is: no obligation whose period ends at or after it, no revision or
adjustment committed at or after it, and a ``changes_checkpoint`` that does not
pass anything it hides, so an incremental reader replays those records on its
next read instead of skipping them.

A close that is still open ``grace`` after its boundary is stuck, not in
progress -- an unresolvable media buy scope, a broken roster resolver, or a
worker that is not running. Holding every later read at that boundary would
freeze the caller's whole ledger view and hide lateness everywhere, so past
the grace the boundary advances again. Only the first open period of each
generation counts: the producer closes a generation's periods in order, so the
ones behind a stuck period are stuck with it.

Everything here is pure: it reads the captured snapshot and its ``as_of`` and
never a clock or a store.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

from adcp.reporting.ledger.models import (
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
)

if TYPE_CHECKING:
    from adcp.reporting.ledger.delivery_models import ReportingDeliveryRecord
    from adcp.reporting.ledger.status_projection import ReportingStatusSnapshot

__all__ = [
    "DEFAULT_PERIOD_CLOSE_GRACE",
    "BoundedStatusSnapshot",
    "bound_to_period_closes",
    "first_open_period_end",
    "pending_period_close",
    "pending_period_close_from_progress",
]

#: How long after a period boundary a status read waits for its obligation by
#: holding ``ledger_as_of`` at the boundary. Comfortably longer than a
#: once-a-minute worker turn; a close still open after it is stuck.
DEFAULT_PERIOD_CLOSE_GRACE = timedelta(minutes=5)

# Ledger record kinds a bounded snapshot can hide. Consumer statuses are the
# caller's own statements and stay visible; lifecycle settles against them.
_HIDEABLE = frozenset({"obligation", "revision", "adjustment"})


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


def first_open_period_end(
    configuration: ReportingConfiguration, *, closed_through: datetime | None, as_of: datetime
) -> datetime | None:
    """End of the generation's first elapsed period not yet closed, if any.

    ``closed_through`` is the latest period end the generation has committed
    (or, for a reporting subscription's owed set, frozen through). A period is
    elapsed when it ends strictly before ``as_of``: a snapshot exactly at the
    boundary does not owe it.
    """
    from adcp.reporting.ledger.schedule import committed_periods

    if configuration.quarantined or configuration.activated_at is None:
        return None
    boundary = _utc(as_of)
    for period in committed_periods(configuration, near_start=closed_through):
        end = _utc(period.end)
        if closed_through is not None and end <= _utc(closed_through):
            continue
        return end if end < boundary else None
    return None


def pending_period_close(
    snapshot: ReportingStatusSnapshot, *, grace: timedelta = DEFAULT_PERIOD_CLOSE_GRACE
) -> datetime | None:
    """The earliest period end whose close is still in progress at ``snapshot.as_of``.

    ``None`` when every elapsed period of every generation in the snapshot is
    committed, or when each one still open has been open longer than ``grace``.
    """
    closed: dict[ReportingConfigurationGenerationKey, datetime] = {}
    for obligation in snapshot.obligations:
        key = obligation.generation_key
        end = _utc(obligation.period.end)
        if key not in closed or end > closed[key]:
            closed[key] = end
    return pending_period_close_from_progress(
        snapshot.configurations,
        closed,
        dict(snapshot.owed_through),
        as_of=snapshot.as_of,
        grace=grace,
    )


def pending_period_close_from_progress(
    configurations: Sequence[ReportingConfiguration],
    closed_through: Mapping[ReportingConfigurationGenerationKey, datetime],
    owed_through: Mapping[ReportingConfigurationGenerationKey, datetime],
    *,
    as_of: datetime,
    grace: timedelta = DEFAULT_PERIOD_CLOSE_GRACE,
) -> datetime | None:
    """Return the earliest close in progress from generation-level progress."""
    boundary = _utc(as_of)
    pending: list[datetime] = []
    for configuration in configurations:
        key = configuration.generation_key
        through = closed_through.get(key)
        if configuration.owed_set and key in owed_through:
            planned = _utc(owed_through[key])
            through = planned if through is None else max(through, planned)
        open_end = first_open_period_end(configuration, closed_through=through, as_of=boundary)
        if open_end is not None and boundary < open_end + grace:
            pending.append(open_end)
    return min(pending, default=None)


@dataclass(frozen=True)
class BoundedStatusSnapshot:
    """A status snapshot moved back to an in-progress close, and what that hid.

    ``changes_through`` caps the ``changes_checkpoint``: it stops before the
    first hidden record, so an incremental reader replays everything after it
    rather than skipping what this snapshot could not show. ``None`` when
    nothing was hidden.
    """

    snapshot: ReportingStatusSnapshot
    reconciliation: tuple[ReportingDeliveryRecord, ...] | None
    changes_through: int | None = None
    hidden_obligation_ids: frozenset[str] = frozenset()
    hidden_revision_ids: frozenset[str] = frozenset()
    hidden_adjustment_ids: frozenset[str] = frozenset()

    def shows(self, record: Any) -> bool:
        """Whether delivery evidence ``record`` belongs to a record still shown."""
        return not (
            getattr(record, "reporting_obligation_id", None) in self.hidden_obligation_ids
            or getattr(record, "reporting_revision_id", None) in self.hidden_revision_ids
            or getattr(record, "adjusts_reporting_revision_id", None) in self.hidden_revision_ids
            or getattr(record, "reporting_adjustment_id", None) in self.hidden_adjustment_ids
        )


def bound_to_period_closes(
    snapshot: ReportingStatusSnapshot,
    reconciliation: tuple[ReportingDeliveryRecord, ...] | None = None,
    *,
    grace: timedelta = DEFAULT_PERIOD_CLOSE_GRACE,
) -> BoundedStatusSnapshot:
    """Move ``snapshot`` back to the earliest close still in progress, if any.

    The result is the snapshot as of that boundary: obligations whose period
    ends at or after it are hidden, with their revisions and adjustments, and
    so is any revision or adjustment created at or after it. Consumer statuses
    and issue lifecycles are left as they are.
    """
    boundary = pending_period_close(snapshot, grace=grace)
    if boundary is None or boundary >= _utc(snapshot.as_of):
        return BoundedStatusSnapshot(snapshot, reconciliation)
    obligations = tuple(o for o in snapshot.obligations if _utc(o.period.end) < boundary)
    owners = {o.reporting_obligation_id for o in obligations}
    revisions = tuple(
        r
        for r in snapshot.revisions
        if r.reporting_obligation_id in owners and _utc(r.created_at) < boundary
    )
    kept_revisions = {r.reporting_revision_id for r in revisions}
    adjustments = tuple(
        a
        for a in snapshot.adjustments
        if a.adjusts_reporting_revision_id in kept_revisions and _utc(a.created_at) < boundary
    )
    hidden: dict[str, set[str]] = {
        "obligation": {o.reporting_obligation_id for o in snapshot.obligations} - owners,
        "revision": {r.reporting_revision_id for r in snapshot.revisions} - kept_revisions,
        "adjustment": {a.reporting_adjustment_id for a in snapshot.adjustments}
        - {a.reporting_adjustment_id for a in adjustments},
    }
    changes = tuple(
        row for row in snapshot.changes if row[1] not in _HIDEABLE or row[2] not in hidden[row[1]]
    )
    first_hidden = min(
        (row[0] for row in snapshot.changes if row[1] in _HIDEABLE and row[2] in hidden[row[1]]),
        default=None,
    )
    bounded = replace(
        snapshot,
        as_of=boundary,
        obligations=obligations,
        revisions=revisions,
        adjustments=adjustments,
        changes=changes,
    )
    result = BoundedStatusSnapshot(
        bounded,
        None,
        changes_through=None if first_hidden is None else first_hidden - 1,
        hidden_obligation_ids=frozenset(hidden["obligation"]),
        hidden_revision_ids=frozenset(hidden["revision"]),
        hidden_adjustment_ids=frozenset(hidden["adjustment"]),
    )
    if reconciliation is None:
        return result
    return replace(result, reconciliation=tuple(r for r in reconciliation if result.shows(r)))
