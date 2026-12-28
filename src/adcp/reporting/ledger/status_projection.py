"""Pure status projection shared by polling, source transactions and clock sweeps.

No connection, clock or checkpoint is consulted here. A provisional result
contains closed lifecycle intents; callers apply them and reproject before
publishing. Checkpoints remember notifications, never determine health.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from contextvars import ContextVar
from copy import copy
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import cached_property
from itertools import chain
from time import thread_time_ns
from typing import TYPE_CHECKING, Any, Literal, cast

from adcp.reporting.canonical_json import canonical_json_utf8_v1
from adcp.reporting.ledger.consumer_status import (
    condition_after_waiver,
    consumer_mismatch_issue_key,
    consumer_statement_conflicts,
    current_consumer_statement,
    mismatch_conflict_fingerprint,
    project_consumer_mismatch,
    stale_received_grace_deadline,
    waiver_covers_mismatch,
)
from adcp.reporting.ledger.coverage import _covered_subset_publishable
from adcp.reporting.ledger.delivery_models import ReportingDeliveryRecord
from adcp.reporting.ledger.health import (
    ObligationProjection,
    aggregate_reporting_health,
    current_required_revision,
    issue_id_for,
    issue_id_for_occurrence,
    project_obligation_health,
)
from adcp.reporting.ledger.models import (
    ConsumerStatusRecord,
    ReportingAdjustmentRecord,
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
    ReportingDeliveryEscalation,
    ReportingHealth,
    ReportingIssue,
    ReportingIssueLifecycle,
    ReportingObligationRecord,
    ReportingRevisionRecord,
    iso_duration_to_timedelta,
    ledger_asdict,
)
from adcp.reporting.ledger.notification_models import (
    ReportingNotificationError,
    ReportingStatusScope,
    validate_scope_refinement,
)
from adcp.reporting.ledger.period_close import DEFAULT_PERIOD_CLOSE_GRACE
from adcp.reporting.ledger.schedule import committed_periods, period_precedes_cutover
from adcp.reporting.revision_selection import select_reporting_revision

if TYPE_CHECKING:
    from adcp.reporting.ledger.reconciliation_projection import ReconciliationProjection


@dataclass(frozen=True)
class ReportingStatusSnapshot:
    account_id: str
    as_of: datetime
    configurations: tuple[ReportingConfiguration, ...] = ()
    obligations: tuple[ReportingObligationRecord, ...] = ()
    revisions: tuple[ReportingRevisionRecord, ...] = ()
    statuses: tuple[ConsumerStatusRecord, ...] = ()
    lifecycles: tuple[ReportingIssueLifecycle, ...] = ()
    issue_scopes: tuple[tuple[str, ReportingStatusScope], ...] = ()
    consumer_ids: tuple[str, ...] = ()
    adjustments: tuple[ReportingAdjustmentRecord, ...] = ()
    # Sequence, record kind, ID, authenticated generation/status owner.
    changes: tuple[tuple[int, str, str, str], ...] = ()
    #: Reporting-subscription owed sets: the horizon each owed-set generation's
    #: obligations are frozen through. A scope ending after it is not closed.
    owed_through: tuple[tuple[ReportingConfigurationGenerationKey, datetime], ...] = ()

    @property
    def max_sequence(self) -> int:
        return max((row[0] for row in self.changes), default=0)

    @cached_property
    def _index(self) -> _SnapshotIndex:
        # Built once per snapshot object, on first projection. Not a field:
        # equality, replace() and serialization see only the captured records.
        return _SnapshotIndex(self)


_PeriodKey = tuple[str, ReportingConfigurationGenerationKey, str, datetime, datetime]
_IssueScopeKey = tuple[
    str | None,
    ReportingConfigurationGenerationKey | None,
    str | None,
]


def _group_configurations(
    configurations: Sequence[ReportingConfiguration],
) -> dict[ReportingConfigurationGenerationKey, list[ReportingConfiguration]]:
    configurations_by_generation: dict[
        ReportingConfigurationGenerationKey, list[ReportingConfiguration]
    ] = {}
    for configuration in configurations:
        configurations_by_generation.setdefault(configuration.generation_key, []).append(
            configuration
        )
    return configurations_by_generation


class _SnapshotIndex:
    """Lookups over one snapshot that a projection would otherwise rescan.

    A projection relates each consumer status to obligations
    (:func:`status_matches_obligation`) and each obligation to its revisions.
    Scanning for those relations made one projection cost statuses x
    obligations, and a periods page ran one projection per record. Every
    lookup here returns exactly what the scan returns, in snapshot order.
    """

    def __init__(self, snapshot: ReportingStatusSnapshot) -> None:
        self._snapshot = snapshot
        self._generations: dict[
            tuple[str, str, str, int, str | None], ReportingConfigurationGenerationKey
        ] = {}
        obligations_by_id: dict[str, list[ReportingObligationRecord]] = {}
        first_by_id: dict[tuple[str, str | None], int] = {}
        first_by_period: dict[_PeriodKey, int] = {}
        for position, obligation in enumerate(snapshot.obligations):
            obligations_by_id.setdefault(obligation.reporting_obligation_id, []).append(obligation)
            first_by_id.setdefault(
                (obligation.account_id, obligation.reporting_obligation_id), position
            )
            first_by_period.setdefault(self._period_key(obligation), position)
        self._obligations_by_id = {k: tuple(v) for k, v in obligations_by_id.items()}
        revisions: dict[str, list[ReportingRevisionRecord]] = {}
        for revision in snapshot.revisions:
            revisions.setdefault(revision.reporting_obligation_id, []).append(revision)
        self._revisions = {k: tuple(v) for k, v in revisions.items()}
        statuses_by_id: dict[tuple[str, str | None], list[int]] = {}
        statuses_by_period: dict[_PeriodKey, list[int]] = {}
        owners: list[ReportingObligationRecord | None] = []
        for position, status in enumerate(snapshot.statuses):
            by_id = (status.account_id, status.reporting_obligation_id)
            by_period = self._period_key(status)
            statuses_by_id.setdefault(by_id, []).append(position)
            statuses_by_period.setdefault(by_period, []).append(position)
            # The first obligation status_matches_obligation accepts: by ID or
            # by period, within the account. A status naming no obligation
            # matches by period alone: no obligation's ID is None.
            candidates = [
                p for p in (first_by_id.get(by_id), first_by_period.get(by_period)) if p is not None
            ]
            owners.append(snapshot.obligations[min(candidates)] if candidates else None)
        self._statuses_by_id = statuses_by_id
        self._statuses_by_period = statuses_by_period
        self._owners = tuple(owners)
        self._mismatch_occurrences: dict[
            tuple[str, str, str | None, str | None, bool],
            tuple[str, ReportingIssueLifecycle | None],
        ] = {}
        self._mismatch_issue_key_by_chain: dict[
            tuple[str, str, str, int, str, datetime, datetime], str
        ] = {}

    def mismatch_key_for(self, status: ConsumerStatusRecord) -> str:
        chain = (
            status.account_id,
            status.consumer_id,
            status.delivery_config_id,
            status.delivery_config_version,
            status.report_definition_id,
            status.period_start,
            status.period_end,
        )
        key = self._mismatch_issue_key_by_chain.get(chain)
        if key is None:
            key = mismatch_key(status)
            self._mismatch_issue_key_by_chain[chain] = key
        return key

    def generation_for(
        self, record: ReportingObligationRecord | ConsumerStatusRecord
    ) -> ReportingConfigurationGenerationKey:
        identity = (
            record.account_id,
            record.consumer_id,
            record.delivery_config_id,
            record.delivery_config_version,
            record.offering_id,
        )
        key = self._generations.get(identity)
        if key is None:
            key = record.generation_key
            self._generations[identity] = key
        return key

    def _period_key(self, record: ReportingObligationRecord | ConsumerStatusRecord) -> _PeriodKey:
        if isinstance(record, ConsumerStatusRecord):
            start, end = record.period_start, record.period_end
        else:
            start, end = record.period.start, record.period.end
        return (
            record.account_id,
            self.generation_for(record),
            record.report_definition_id,
            start,
            end,
        )

    @cached_property
    def configurations_by_generation(
        self,
    ) -> dict[ReportingConfigurationGenerationKey, list[ReportingConfiguration]]:
        return _group_configurations(self._snapshot.configurations)

    @cached_property
    def official_obligation_ids(self) -> frozenset[str]:
        return frozenset(
            revision.reporting_obligation_id
            for revision in self._snapshot.revisions
            if revision.finality == "official"
        )

    @cached_property
    def closed_periods(
        self,
    ) -> dict[ReportingConfigurationGenerationKey, set[tuple[datetime, datetime]]]:
        closed: dict[ReportingConfigurationGenerationKey, set[tuple[datetime, datetime]]] = {}
        for obligation in self._snapshot.obligations:
            closed.setdefault(self.generation_for(obligation), set()).add(
                (obligation.period.start, obligation.period.end)
            )
        return closed

    def obligations_with_id(self, obligation_id: str) -> tuple[ReportingObligationRecord, ...]:
        """The snapshot's obligations with this ID, in snapshot order."""
        return self._obligations_by_id.get(obligation_id, ())

    def revisions_of(self, obligation_id: str) -> tuple[ReportingRevisionRecord, ...]:
        """The snapshot's revisions of this obligation, in snapshot order."""
        return self._revisions.get(obligation_id, ())

    @cached_property
    def obligations_by_generation(
        self,
    ) -> dict[ReportingConfigurationGenerationKey, tuple[ReportingObligationRecord, ...]]:
        grouped: dict[ReportingConfigurationGenerationKey, list[ReportingObligationRecord]] = {}
        for obligation in self._snapshot.obligations:
            grouped.setdefault(self.generation_for(obligation), []).append(obligation)
        return {key: tuple(obligations) for key, obligations in grouped.items()}

    def owner_at(self, position: int) -> ReportingObligationRecord | None:
        """The first obligation the status at ``position`` matches."""
        return self._owners[position]

    def statuses_matching(
        self, obligation: ReportingObligationRecord
    ) -> tuple[ConsumerStatusRecord, ...]:
        """Every status that matches ``obligation``, in snapshot order."""
        by_id = (obligation.account_id, obligation.reporting_obligation_id)
        positions = set(self._statuses_by_id.get(by_id, ()))
        positions.update(self._statuses_by_period.get(self._period_key(obligation), ()))
        return tuple(self._snapshot.statuses[p] for p in sorted(positions))

    @cached_property
    def live(self) -> dict[str, ReportingIssueLifecycle]:
        return {i.issue_key: i for i in self._snapshot.lifecycles if i.live}

    @cached_property
    def latest(self) -> dict[str, ReportingIssueLifecycle]:
        latest: dict[str, ReportingIssueLifecycle] = {}
        for issue in self._snapshot.lifecycles:
            if issue.generation >= getattr(latest.get(issue.issue_key), "generation", 0):
                latest[issue.issue_key] = issue
        return latest

    def mismatch_occurrence(
        self,
        status: ConsumerStatusRecord,
        obligation: ReportingObligationRecord | None,
        required: ReportingRevisionRecord | None,
        *,
        include_retired: bool = False,
    ) -> tuple[str, ReportingIssueLifecycle | None]:
        key = (
            status.consumer_id,
            status.reporting_status_id,
            obligation.reporting_obligation_id if obligation is not None else None,
            required.reporting_revision_id if required is not None else None,
            include_retired,
        )
        cached = self._mismatch_occurrences.get(key)
        if cached is None:
            cached = mismatch_occurrence(
                status,
                obligation,
                required,
                self.latest if include_retired else self.live,
                issue_key=self.mismatch_key_for(status),
            )
            self._mismatch_occurrences[key] = cached
        return cached

    @cached_property
    def _live_issue_scope_buckets(
        self,
    ) -> dict[_IssueScopeKey, tuple[tuple[int, ReportingIssueLifecycle], ...]]:
        scopes = dict(self._snapshot.issue_scopes)
        buckets: dict[_IssueScopeKey, list[tuple[int, ReportingIssueLifecycle]]] = {}
        for position, issue in enumerate(self.live.values()):
            if not issue.published or issue.issue_key in self.mismatch_keys:
                continue
            scope = scopes.get(
                issue.issue_id,
                ReportingStatusScope(self._snapshot.account_id, consumer_id=issue.consumer_id),
            )
            key = (
                scope.consumer_id,
                scope.generation_key,
                scope.reporting_obligation_id,
            )
            buckets.setdefault(key, []).append((position, issue))
        return {key: tuple(issues) for key, issues in buckets.items()}

    def live_issue_candidates(
        self, scope: ReportingStatusScope
    ) -> tuple[ReportingIssueLifecycle, ...]:
        """Live issues that can select an exact obligation scope, in snapshot order."""
        if scope.generation_key is None or scope.reporting_obligation_id is None:
            return tuple(self.live.values())
        candidates: dict[int, ReportingIssueLifecycle] = {}
        consumer_ids = tuple(dict.fromkeys((None, scope.consumer_id)))
        generations = (None, scope.generation_key)
        obligation_ids = (None, scope.reporting_obligation_id)
        for consumer_id in consumer_ids:
            for generation in generations:
                for obligation_id in obligation_ids:
                    for position, issue in self._live_issue_scope_buckets.get(
                        (consumer_id, generation, obligation_id), ()
                    ):
                        candidates[position] = issue
        return tuple(issue for _position, issue in sorted(candidates.items()))

    @cached_property
    def mismatch_keys(self) -> frozenset[str]:
        """Every status's mismatch key, plus the conditions its waivers moved to."""
        keys = {self.mismatch_key_for(status) for status in self._snapshot.statuses}
        live = self.live
        for initial in tuple(keys):
            condition_key = initial
            while (previous := live.get(condition_key)) is not None and (
                previous.issue_state == "waived"
            ):
                condition_key = condition_after_waiver(previous)
                if condition_key in keys:
                    break
                keys.add(condition_key)
        return frozenset(keys)

    @cached_property
    def intents(self) -> tuple[StatusLifecycleIntent, ...]:
        return _lifecycle_intents(self._snapshot, self)

    def at(self, snapshot: ReportingStatusSnapshot) -> _SnapshotIndex:
        """This index for ``snapshot``, the same records at another ``as_of``.

        Every lookup, ``live`` and ``mismatch_keys`` read records alone, so they
        are shared. ``as_of`` only timestamps lifecycle intents, never decides
        whether one exists, so an empty ``intents`` is shared too; a non-empty
        one is planned again at the new instant.
        """
        index = copy(self)
        index._snapshot = snapshot
        if self.__dict__.get("intents") != ():
            index.__dict__.pop("intents", None)
        return index


def _snapshot_at(snapshot: ReportingStatusSnapshot, as_of: datetime) -> ReportingStatusSnapshot:
    """``snapshot`` at another instant, reusing its index instead of rebuilding it."""
    moved = replace(snapshot, as_of=as_of)
    moved.__dict__["_index"] = snapshot._index.at(moved)
    return moved


@dataclass(frozen=True)
class StatusLifecycleIntent:
    action: Literal["ensure_mismatch", "retire_mismatch", "refine_scope"]
    lifecycle: ReportingIssueLifecycle
    scope: ReportingStatusScope


@dataclass(frozen=True)
class StatusProjectionInput:
    snapshot: ReportingStatusSnapshot
    scope: ReportingStatusScope
    escalation: ReportingDeliveryEscalation | None = None
    delivery_config_ids: tuple[str, ...] = ()
    media_buy_ids: tuple[str, ...] = ()
    feed_purposes: tuple[str, ...] = ()
    period_start: datetime | None = None
    period_end: datetime | None = None
    # None selects the immutable legacy C representation. Versioned callers
    # pass the complete captured account history, even when it is empty.
    reconciliation: tuple[ReportingDeliveryRecord, ...] | None = None
    consumer_status_enabled: bool = True
    period_close_grace: timedelta = DEFAULT_PERIOD_CLOSE_GRACE


@dataclass(frozen=True)
class StatusObligationProjection:
    obligation: ReportingObligationRecord
    projection: ObligationProjection
    revisions: tuple[ReportingRevisionRecord, ...]
    statuses: tuple[ConsumerStatusRecord, ...]
    reconciliation: ReconciliationProjection | None = None


@dataclass(frozen=True)
class StatusProjectionResult:
    scope: ReportingStatusScope
    health: ReportingHealth
    issues: tuple[ReportingIssue, ...]
    obligations: tuple[StatusObligationProjection, ...]
    configurations: tuple[ReportingConfiguration, ...]
    pending_count: int
    next_due_at: datetime | None
    intents: tuple[StatusLifecycleIntent, ...]
    scope_closed: bool
    fingerprint: str
    retention: StatusRetentionProof

    @property
    def publishable(self) -> bool:
        return not self.intents and (
            any(i.severity == self.health for i in self.issues)
            if self.health in {"delayed", "action_required"}
            else not self.issues
        )

    @property
    def issue_ids(self) -> tuple[str, ...]:
        return tuple(sorted({issue.issue_id for issue in self.issues}))[:16]

    def canonical(self) -> dict[str, Any]:
        return {
            "health": self.health,
            "issues": [issue.to_wire() for issue in self.issues],
        }


def status_matches_obligation(
    status: ConsumerStatusRecord, obligation: ReportingObligationRecord
) -> bool:
    return status.account_id == obligation.account_id and (
        status.reporting_obligation_id == obligation.reporting_obligation_id
        or (
            status.generation_key == obligation.generation_key
            and status.report_definition_id == obligation.report_definition_id
            and status.period_start == obligation.period.start
            and status.period_end == obligation.period.end
        )
    )


def mismatch_key(status: ConsumerStatusRecord) -> str:
    return consumer_mismatch_issue_key(
        account_id=status.account_id,
        consumer_id=status.consumer_id,
        delivery_config_id=status.delivery_config_id,
        delivery_config_version=status.delivery_config_version,
        report_definition_id=status.report_definition_id,
        period_start=status.period_start,
        period_end=status.period_end,
    )


def mismatch_occurrence(
    status: ConsumerStatusRecord,
    obligation: ReportingObligationRecord | None,
    required: ReportingRevisionRecord | None,
    latest: dict[str, ReportingIssueLifecycle],
    *,
    issue_key: str | None = None,
) -> tuple[str, ReportingIssueLifecycle | None]:
    """Follow terminal exact waivers; keep an unwaived occurrence stable."""
    key = issue_key if issue_key is not None else mismatch_key(status)
    seen: set[str] = set()
    while (previous := latest.get(key)) is not None and previous.issue_state == "waived":
        if key in seen:
            raise ReportingNotificationError("invalid_waiver_chain")
        seen.add(key)
        if waiver_covers_mismatch(previous, status, obligation, required):
            return key, previous
        key = condition_after_waiver(previous)
    return key, latest.get(key)


def bind_mismatch_waiver(
    snapshot: ReportingStatusSnapshot, issue: ReportingIssueLifecycle
) -> ReportingIssueLifecycle:
    """Capture the exact current statement/diagnosis before the operator move.

    Bilateral consent and its private audit are the adopter's prerequisite for
    calling set_issue_state(waived); external_ref is never interpreted as proof.
    """
    if issue.issue_state == "waived":
        return issue
    for status in snapshot.statuses:
        if status.superseded or status.consumer_id != issue.consumer_id:
            continue
        owner = next(
            (o for o in snapshot.obligations if status_matches_obligation(status, o)), None
        )
        revisions = tuple(
            r
            for r in snapshot.revisions
            if owner is not None and r.reporting_obligation_id == owner.reporting_obligation_id
        )
        required = current_required_revision(owner, revisions) if owner else None
        key, _ = snapshot._index.mismatch_occurrence(status, owner, required, include_retired=True)
        if key == issue.issue_key and consumer_statement_conflicts(
            current=status, current_revision=required, revisions=revisions
        ):
            return replace(
                issue,
                waived_reporting_status_id=status.reporting_status_id,
                waived_conflict_sha256=mismatch_conflict_fingerprint(status, owner, required),
            )
    return issue


def lifecycle_intents(snapshot: ReportingStatusSnapshot) -> tuple[StatusLifecycleIntent, ...]:
    """Plan lifecycle from current chains, including pre-obligation statements.

    Repair old status-without-issue rows using their earliest provable recorded
    observation (or the first superseding revision for stale receipts), never
    a sweeper's later wall clock.
    """
    return snapshot._index.intents


def _lifecycle_intents(
    snapshot: ReportingStatusSnapshot,
    index: _SnapshotIndex,
    configurations: dict[ReportingConfigurationGenerationKey, ReportingConfiguration] | None = None,
) -> tuple[StatusLifecycleIntent, ...]:
    latest = index.latest
    scopes = dict(snapshot.issue_scopes)
    if configurations is None:
        configurations = {c.generation_key: c for c in snapshot.configurations}
    result: list[StatusLifecycleIntent] = []
    for position, status in enumerate(snapshot.statuses):
        if status.superseded:
            continue
        generation_key = index.generation_for(status)
        configuration = configurations.get(generation_key)
        if configuration is None:
            continue
        owner = index.owner_at(position)
        revisions = index.revisions_of(owner.reporting_obligation_id) if owner is not None else ()
        required = None
        if owner is not None:
            selection = select_reporting_revision(
                revisions,
                account_id=owner.account_id,
                reporting_obligation_id=owner.reporting_obligation_id,
                required_finality=owner.required_finality,
            )
            if selection.kind == "corrupt":
                # Keep prior consumer occurrences intact until seller history
                # can establish agreement. Health exposes HISTORY_UNAVAILABLE.
                continue
            if selection.kind == "selected":
                required = selection.revision
        conflicts = consumer_statement_conflicts(
            current=status, current_revision=required, revisions=revisions
        )
        if not conflicts and not latest:
            continue
        scope = ReportingStatusScope(
            snapshot.account_id,
            generation_key,
            owner.reporting_obligation_id if owner is not None else None,
            status.consumer_id,
            cast(Literal["pacing", "analytics", "billing"], configuration.feed_purpose),
        )
        key, previous = index.mismatch_occurrence(status, owner, required, include_retired=True)
        live = previous if previous is not None and previous.live else None
        if live is not None:
            existing_scope = scopes.get(live.issue_id)
            validate_scope_refinement(existing_scope, scope)
            if existing_scope != scope:
                result.append(StatusLifecycleIntent("refine_scope", live, scope))
        if not conflicts:
            if live is not None and live.issue_state != "waived":
                result.append(
                    StatusLifecycleIntent(
                        "retire_mismatch",
                        replace(live, issue_state="resolved", retired_at=snapshot.as_of),
                        scope,
                    )
                )
            continue
        if live is not None:
            continue
        generation = previous.generation + 1 if previous is not None else 1
        observed_at = status.recorded_at
        superseders = [
            r.created_at
            for r in revisions
            if r.supersedes_reporting_revision_id == status.reporting_revision_id
        ]
        if status.consumer_status == "received" and superseders:
            observed_at = max(observed_at, min(superseders))
        if previous is not None and previous.retired_at is not None:
            observed_at = max(observed_at, previous.retired_at)
        waived_parent = next(
            (
                i
                for i in latest.values()
                if i.issue_state == "waived" and condition_after_waiver(i) == key
            ),
            None,
        )
        if waived_parent is not None:
            # A distinct post-waiver diagnosis is observed at this source
            # boundary, not when the earlier immutable statement was filed.
            # Replayed boundaries retain their original as_of timestamp.
            observed_at = max(observed_at, snapshot.as_of)
        result.append(
            StatusLifecycleIntent(
                "ensure_mismatch",
                ReportingIssueLifecycle(
                    issue_key=key,
                    issue_id=issue_id_for_occurrence(key, generation),
                    account_id=snapshot.account_id,
                    consumer_id=status.consumer_id,
                    opened_at=observed_at,
                    generation=generation,
                ),
                scope,
            )
        )
    return tuple(result)


def apply_intents_to_snapshot(
    snapshot: ReportingStatusSnapshot, intents: Sequence[StatusLifecycleIntent]
) -> ReportingStatusSnapshot:
    """Pure replay helper. Durable callers persist the same intents first."""
    lifecycles = {(i.issue_key, i.generation): i for i in snapshot.lifecycles}
    scopes = dict(snapshot.issue_scopes)
    for intent in intents:
        issue = intent.lifecycle
        lifecycles[(issue.issue_key, issue.generation)] = issue
        scopes[issue.issue_id] = intent.scope
    return replace(
        snapshot, lifecycles=tuple(lifecycles.values()), issue_scopes=tuple(scopes.items())
    )


def with_replay_lifecycles(
    snapshot: ReportingStatusSnapshot,
    prior: ReportingStatusSnapshot | None,
) -> ReportingStatusSnapshot:
    """Carry derived occurrences across old-writer boundaries lacking lifecycle.

    A later capture may contain an old writer's still-open occurrence after a
    matching statement already retired it in replay. Never regress that state,
    drop a derived recurrence, or broaden its validated persisted scope.
    """
    if prior is None:
        return snapshot
    issues = {(i.issue_key, i.generation): i for i in prior.lifecycles}
    rank = {"open": 0, "acknowledged": 1, "resolved": 2, "waived": 2}
    for issue in snapshot.lifecycles:
        key = (issue.issue_key, issue.generation)
        old = issues.get(key)
        if (
            old is None
            or (
                rank[issue.issue_state] >= rank[old.issue_state]
                and old.issue_state not in {"resolved", "waived"}
            )
            or (
                old.issue_state == issue.issue_state == "waived"
                and old.waived_reporting_status_id == issue.waived_reporting_status_id
                and old.waived_conflict_sha256 == issue.waived_conflict_sha256
                and old.retired_at == issue.retired_at
            )
        ):
            issues[key] = issue
    scopes = dict(prior.issue_scopes)
    for issue_id, scope in snapshot.issue_scopes:
        previous = scopes.get(issue_id)
        if previous is None:
            scopes[issue_id] = scope
            continue
        try:
            validate_scope_refinement(previous, scope)
            scopes[issue_id] = scope
        except ReportingNotificationError:
            validate_scope_refinement(scope, previous)
    return replace(snapshot, lifecycles=tuple(issues.values()), issue_scopes=tuple(scopes.items()))


def projection_scopes(snapshot: ReportingStatusSnapshot) -> tuple[ReportingStatusScope, ...]:
    """Seller mutations affect every extant private view of that account.

    Conservative expansion deliberately includes configurations without a
    consumer statement yet. No opaque issue key is parsed to discover scope.
    """
    scopes = [
        ReportingStatusScope(
            snapshot.account_id,
            configuration.generation_key,
            consumer_id=configuration.consumer_id,
            feed_purpose=cast(
                Literal["pacing", "analytics", "billing"], configuration.feed_purpose
            ),
        )
        for configuration in snapshot.configurations
    ]
    scopes.extend(ReportingStatusScope.for_obligation(o) for o in snapshot.obligations)
    return tuple(sorted(scopes, key=lambda s: s.checkpoint_key))


def _selected(scope: ReportingStatusScope, target: ReportingStatusScope) -> bool:
    return (
        scope.account_id == target.account_id
        and (scope.consumer_id is None or scope.consumer_id == target.consumer_id)
        and (
            scope.feed_purpose is None
            or target.feed_purpose is None
            or scope.feed_purpose == target.feed_purpose
        )
        and (
            scope.generation_key is None
            or target.generation_key is None
            or scope.generation_key == target.generation_key
        )
        and (
            scope.reporting_obligation_id is None
            or target.reporting_obligation_id is None
            or scope.reporting_obligation_id == target.reporting_obligation_id
        )
    )


def _sorted_issues(issues: Sequence[ReportingIssue]) -> tuple[ReportingIssue, ...]:
    by_id: dict[str, ReportingIssue] = {}
    for issue in issues:
        existing = by_id.get(issue.issue_id)
        if existing is not None and existing.to_wire() != issue.to_wire():
            raise ReportingNotificationError("conflicting_projected_issue")
        by_id[issue.issue_id] = issue
    return tuple(by_id[key] for key in sorted(by_id))


@dataclass
class _ProjectionTiming:
    scopes: int = 0
    cpu_ns: int = 0


# asyncio.to_thread propagates the turn's context into boundary preparation.
_projection_timing: ContextVar[_ProjectionTiming | None] = ContextVar(
    "reporting_projection_timing", default=None
)


def project_status_scope(
    value: StatusProjectionInput, *, find_next_due_at: bool = True
) -> StatusProjectionResult:
    """Project exact semantics and only deadlines that can change those semantics.

    ``find_next_due_at=False`` skips the search for the next deadline that
    would change the result, which reprojects the scope at each candidate
    instant; ``next_due_at`` is then ``None`` and every other field is
    unchanged. For a reader that renders the snapshot and schedules nothing.

    The search costs one projection per candidate walked, so projecting every
    scope of an account grows with scopes x deadline candidates. Each
    reprojection reuses the snapshot's index rather than rebuilding it.
    """
    timing = _projection_timing.get()
    if timing is None:
        return _project_with_deadlines(value, find_next_due_at)
    start = thread_time_ns()
    try:
        return _project_with_deadlines(value, find_next_due_at)
    finally:
        timing.cpu_ns += thread_time_ns() - start
        timing.scopes += 1


def _project_with_deadlines(
    value: StatusProjectionInput, find_next_due_at: bool
) -> StatusProjectionResult:
    result, candidates = _project(value)
    if result.intents or not find_next_due_at:
        return result
    candidates.update(_retention_deadlines(value, result.configurations))
    for at in sorted(candidates):
        if at <= value.snapshot.as_of:
            continue
        future, _ = _project(replace(value, snapshot=_snapshot_at(value.snapshot, at)))
        if future.intents or future.fingerprint != result.fingerprint:
            return replace(result, next_due_at=at)
    return result


def _last_owned_end(configuration: ReportingConfiguration) -> datetime | None:
    if configuration.deactivated_at is None:
        return None
    return max(
        (
            period.end
            for period in committed_periods(configuration, near_start=configuration.deactivated_at)
        ),
        default=None,
    )


def _retention_deadlines(
    value: StatusProjectionInput, configurations: Sequence[ReportingConfiguration]
) -> set[datetime]:
    deadlines: set[datetime] = set()
    for configuration in configurations:
        if configuration.owed_set or configuration.quarantined:
            continue
        first = next(committed_periods(configuration), None)
        if first is None:
            continue
        start = max(first.start, value.period_start or first.start)
        end = _last_owned_end(configuration)
        if value.period_end is not None:
            end = min(value.period_end, end or value.period_end)
        if end is not None and end <= start:
            continue
        retention = timedelta(days=configuration.status_retention_days)
        deadlines.add(start + retention + timedelta.resolution)
        if end is not None:
            deadlines.add(end + retention)
    return deadlines


@dataclass(frozen=True)
class StatusRetentionProof:
    period_start: datetime
    retained_from: datetime
    coverage_complete: bool
    generation_issues: tuple[tuple[ReportingConfigurationGenerationKey, ReportingIssue], ...]


def prove_status_retention(
    configurations: Sequence[ReportingConfiguration],
    obligations: Sequence[ReportingObligationRecord],
    *,
    as_of: datetime,
    period_start: datetime | None,
    period_end: datetime | None,
) -> StatusRetentionProof:
    known = {configuration.generation_key for configuration in configurations}
    obligations_by_generation: dict[
        ReportingConfigurationGenerationKey, list[ReportingObligationRecord]
    ] = {}
    for obligation in obligations:
        obligations_by_generation.setdefault(obligation.generation_key, []).append(obligation)

    def lifecycle_origin(configuration: ReportingConfiguration) -> datetime:
        if configuration.activated_at is not None:
            return min(configuration.activated_at, as_of)
        records = obligations_by_generation.get(configuration.generation_key, ())
        if records:
            return min(record.period.start for record in records)
        if configuration.quarantined:
            return as_of - timedelta(days=configuration.status_retention_days)
        return as_of

    origin = min(
        chain(
            (lifecycle_origin(configuration) for configuration in configurations),
            (
                obligation.period.start
                for obligation in obligations
                if obligation.generation_key not in known
            ),
        ),
        default=as_of,
    )
    start = period_start or origin
    end = min(period_end or as_of, as_of)
    missing: list[tuple[ReportingConfigurationGenerationKey, str, datetime, datetime]] = []

    def add_gap(
        generation: ReportingConfigurationGenerationKey,
        feed_purpose: str,
        missing_start: datetime,
        missing_end: datetime,
    ) -> None:
        if missing_start < missing_end:
            missing.append((generation, feed_purpose, missing_start, missing_end))

    if origin < as_of:
        for configuration in configurations:
            if (
                configuration.quarantined
                or (
                    configuration.activated_at is None
                    and not configuration.owed_set
                    and obligations_by_generation.get(configuration.generation_key)
                )
                or (
                    configuration.deactivated_at is not None
                    and configuration.activated_at is not None
                    and configuration.deactivated_at < configuration.activated_at
                )
            ):
                add_gap(configuration.generation_key, configuration.feed_purpose, origin, as_of)
                continue
            if configuration.activated_at is None or configuration.owed_set:
                continue
            floor = as_of - timedelta(days=configuration.status_retention_days)
            if floor <= origin:
                continue
            first = next(committed_periods(configuration, near_start=origin), None)
            first_start = first.start if first is not None and first.start < as_of else None
            last_end = as_of
            if configuration.deactivated_at is not None:
                last_end = _last_owned_end(configuration) or origin
            if first_start is not None and first_start < floor:
                add_gap(
                    configuration.generation_key,
                    configuration.feed_purpose,
                    max(origin, first_start),
                    min(as_of, floor, last_end),
                )
        for generation, records in obligations_by_generation.items():
            if generation in known:
                continue
            add_gap(
                generation,
                records[0].feed_purpose,
                min(record.period.start for record in records),
                min(as_of, max(record.period.end for record in records)),
            )
    issues = tuple(
        (
            generation,
            ReportingIssue(
                issue_id=issue_id_for(
                    "history-unavailable-v1",
                    generation.account_id,
                    generation.delivery_config_id,
                    generation.delivery_config_version,
                    *((generation.offering_id,) if generation.offering_id is not None else ()),
                    (period_start or max(start, missing_start)).isoformat(),
                    period_end.isoformat() if period_end is not None else "",
                ),
                code="HISTORY_UNAVAILABLE",
                severity="action_required",
                responsible_party="seller",
                recommended_action="contact_seller",
                delivery_config_id=generation.delivery_config_id,
                delivery_config_version=generation.delivery_config_version,
                feed_purpose=feed_purpose,
                period_start=max(start, missing_start),
                period_end=min(end, missing_end),
                message="The requested horizon predates retained reporting evidence.",
            ),
        )
        for generation, feed_purpose, missing_start, missing_end in missing
        if missing_end > start and missing_start < end
    )
    return StatusRetentionProof(
        start,
        max((missing_end for _, _, _, missing_end in missing), default=origin),
        not issues,
        issues,
    )


def configuration_selected(
    configuration: ReportingConfiguration,
    *,
    delivery_config_ids: Sequence[str] = (),
    media_buy_ids: Sequence[str] = (),
    feed_purposes: Sequence[str] = (),
) -> bool:
    return (
        (not delivery_config_ids or configuration.delivery_config_id in delivery_config_ids)
        and (not feed_purposes or configuration.feed_purpose in feed_purposes)
        and (
            not media_buy_ids
            or configuration.media_buy_scope == "all_media_buys"
            or bool(set(configuration.media_buy_ids).intersection(media_buy_ids))
        )
    )


def period_selected(
    start: datetime,
    end: datetime,
    requested_start: datetime | None,
    requested_end: datetime | None,
) -> bool:
    """One half-open intersection rule for records and aggregate projection."""
    return (requested_start is None or end > requested_start) and (
        requested_end is None or start < requested_end
    )


def _configuration_required_issues(
    snapshot: ReportingStatusSnapshot,
    scope: ReportingStatusScope,
    configurations: Sequence[ReportingConfiguration],
    obligation_ids: set[str],
    live_issues: Sequence[ReportingIssueLifecycle],
    issue_scopes: dict[str, ReportingStatusScope],
) -> tuple[ReportingIssue, ...]:
    generations = {configuration.generation_key for configuration in configurations}
    issues = []
    for issue in live_issues:
        if not issue.published:
            continue
        issue_scope = issue_scopes.get(
            issue.issue_id,
            ReportingStatusScope(snapshot.account_id, consumer_id=issue.consumer_id),
        )
        if not _selected(issue_scope, scope):
            continue
        if issue_scope.generation_key is not None and issue_scope.generation_key not in generations:
            continue
        if (
            issue_scope.reporting_obligation_id is not None
            and issue_scope.reporting_obligation_id not in obligation_ids
        ):
            continue
        if issue.issue_key in snapshot._index.mismatch_keys:
            continue
        key = issue_scope.generation_key
        issues.append(
            ReportingIssue(
                issue_id=issue.issue_id,
                code="CONFIGURATION_REQUIRED",
                severity="action_required",
                responsible_party="seller",
                recommended_action="contact_seller",
                reporting_obligation_id=issue_scope.reporting_obligation_id,
                delivery_config_id=key.delivery_config_id if key else None,
                delivery_config_version=key.delivery_config_version if key else None,
                feed_purpose=issue_scope.feed_purpose,
                opened_at=issue.opened_at,
                issue_state=issue.issue_state,
                external_ref=issue.external_ref,
            )
        )
    return tuple(issues)


def project_obligation_status_scopes(
    value: StatusProjectionInput,
    result: StatusProjectionResult,
) -> dict[str, tuple[ReportingHealth, tuple[ReportingIssue, ...]]]:
    """Project obligation wire health from an existing account projection."""
    index = value.snapshot._index
    has_live_issues = bool(index.live)
    issue_scopes = dict(value.snapshot.issue_scopes) if has_live_issues else {}
    configurations_by_generation = _group_configurations(result.configurations)
    retained_issues: dict[ReportingConfigurationGenerationKey, list[ReportingIssue]] = {}
    for generation, issue in result.retention.generation_issues:
        retained_issues.setdefault(generation, []).append(issue)
    scoped = {}
    for item in result.obligations:
        obligation_id = item.obligation.reporting_obligation_id
        scope = ReportingStatusScope.for_obligation(item.obligation, value.scope.consumer_id)
        generation_key = item.obligation.generation_key
        configurations = tuple(configurations_by_generation.get(generation_key, ()))
        configuration_issues: tuple[ReportingIssue, ...] = ()
        if has_live_issues:
            configuration_issues = _configuration_required_issues(
                value.snapshot,
                scope,
                configurations,
                {obligation_id},
                index.live_issue_candidates(scope),
                issue_scopes,
            )
        issues = _sorted_issues(
            (
                *item.projection.issues,
                *retained_issues.get(generation_key, ()),
                *configuration_issues,
            )
        )
        health = item.projection.health
        if any(issue.severity == "action_required" for issue in issues):
            health = "action_required"
        elif any(issue.severity == "delayed" for issue in issues):
            health = "delayed"
        scoped[obligation_id] = health, issues
    return scoped


def _missing_obligation_issues(
    value: StatusProjectionInput,
    configurations: Sequence[ReportingConfiguration],
) -> tuple[tuple[ReportingIssue, ...], set[datetime]]:
    """Project the first period a generation failed to close after its grace."""
    if value.scope.reporting_obligation_id is not None:
        return (), set()
    snapshot = value.snapshot
    closed = snapshot._index.closed_periods
    issues: list[ReportingIssue] = []
    deadlines: set[datetime] = set()
    for configuration in configurations:
        if (
            configuration.owed_set
            or configuration.quarantined
            or configuration.activated_at is None
        ):
            continue
        retained_from = max(
            snapshot.as_of - timedelta(days=configuration.status_retention_days),
            configuration.activated_at,
        )
        scan_from = max(
            retained_from,
            value.period_start or retained_from,
        )
        closed_periods = closed.get(configuration.generation_key, set())
        for period in committed_periods(configuration, near_start=scan_from):
            if value.period_end is not None and period.start >= value.period_end:
                break
            if period.end <= retained_from or not period_selected(
                period.start, period.end, value.period_start, value.period_end
            ):
                continue
            if (period.start, period.end) in closed_periods:
                continue
            visible_at = period.end + value.period_close_grace
            deadlines.add(visible_at)
            if snapshot.as_of < visible_at:
                break
            recovery_deadline = period.expected_at + configuration.automated_recovery_window
            action_required = snapshot.as_of >= recovery_deadline
            deadlines.add(recovery_deadline)
            deadlines.add(period.end + timedelta(days=configuration.status_retention_days))
            issues.append(
                ReportingIssue(
                    issue_id=issue_id_for(
                        "missing-reporting-obligation-v1",
                        configuration.account_id,
                        configuration.consumer_id,
                        configuration.delivery_config_id,
                        configuration.delivery_config_version,
                        configuration.generation_key.offering_id,
                        period.start,
                        period.end,
                    ),
                    code="PRODUCTION_FAILED",
                    severity="action_required" if action_required else "delayed",
                    responsible_party="seller",
                    recommended_action=("contact_seller" if action_required else "wait_for_retry"),
                    delivery_config_id=configuration.delivery_config_id,
                    delivery_config_version=configuration.delivery_config_version,
                    feed_purpose=configuration.feed_purpose,
                    period_start=period.start,
                    period_end=period.end,
                    expected_at=period.expected_at,
                )
            )
            break
    return tuple(issues), deadlines


def _project(value: StatusProjectionInput) -> tuple[StatusProjectionResult, set[datetime]]:
    snapshot, scope = value.snapshot, value.scope
    if snapshot.account_id != scope.account_id:
        raise ReportingNotificationError("invalid_status_scope")
    index = snapshot._index
    configurations = tuple(
        c
        for c in (
            snapshot.configurations
            if scope.generation_key is None
            else index.configurations_by_generation.get(scope.generation_key, ())
        )
        if (scope.feed_purpose is None or c.feed_purpose == scope.feed_purpose)
        and configuration_selected(
            c,
            delivery_config_ids=value.delivery_config_ids,
            media_buy_ids=value.media_buy_ids,
            feed_purposes=value.feed_purposes,
        )
    )
    generations = {c.generation_key: c for c in configurations}
    candidate_obligations = (
        index.obligations_with_id(scope.reporting_obligation_id)
        if scope.reporting_obligation_id is not None
        else (
            index.obligations_by_generation.get(scope.generation_key, ())
            if scope.generation_key is not None
            else snapshot.obligations
        )
    )
    obligations = tuple(
        o
        for o in candidate_obligations
        # Frozen obligation evidence can outlive the configuration registry in
        # restored/custom stores. Never erase its health by filtering through
        # only the extant configuration rows; apply the same typed selection.
        if (scope.generation_key is None or index.generation_for(o) == scope.generation_key)
        and (scope.feed_purpose is None or o.feed_purpose == scope.feed_purpose)
        and (not value.delivery_config_ids or o.delivery_config_id in value.delivery_config_ids)
        and (not value.feed_purposes or o.feed_purpose in value.feed_purposes)
        and (
            scope.reporting_obligation_id is None
            or o.reporting_obligation_id == scope.reporting_obligation_id
        )
        and (not value.media_buy_ids or set(o.media_buy_ids).intersection(value.media_buy_ids))
        and period_selected(o.period.start, o.period.end, value.period_start, value.period_end)
        and (
            scope.reporting_obligation_id is not None
            or (generation := generations.get(index.generation_for(o))) is None
            or period_precedes_cutover(o.period.start, generation.deactivated_at)
            or o.reporting_obligation_id in index.official_obligation_ids
        )
    )
    retention = prove_status_retention(
        configurations,
        obligations,
        as_of=snapshot.as_of,
        period_start=value.period_start,
        period_end=value.period_end,
    )
    filtered = value.media_buy_ids or value.delivery_config_ids or value.feed_purposes
    candidate_intents = (
        _lifecycle_intents(snapshot, index, generations)
        if filtered and "intents" not in index.__dict__
        else index.intents
    )
    intents = tuple(
        i
        for i in candidate_intents
        if _selected(i.scope, scope)
        and i.scope.generation_key in generations
        and (value.consumer_status_enabled or i.scope.consumer_id is None)
    )
    live = index.live
    issue_scopes = dict(snapshot.issue_scopes)
    issues: list[ReportingIssue] = []
    projected: list[StatusObligationProjection] = []
    candidates: set[datetime] = set()
    pending = 0
    missing_obligation_issues, missing_obligation_deadlines = _missing_obligation_issues(
        value, configurations
    )
    issues.extend(missing_obligation_issues)
    candidates.update(missing_obligation_deadlines)
    if (scope.reporting_obligation_id is not None and not obligations) or (
        scope.generation_key is not None and not configurations and not obligations
    ):
        # A retained checkpoint can outlive the registry/obligation that made
        # its scope discoverable. Keep the row and its event identity, publish
        # the absence honestly, and leave no obsolete clock deadline behind.
        issues.append(
            ReportingIssue(
                issue_id=issue_id_for(
                    "retained-scope-history-unavailable-v2",
                    canonical_json_utf8_v1(ledger_asdict(scope)).hex(),
                ),
                code="HISTORY_UNAVAILABLE",
                severity="action_required",
                responsible_party="seller",
                recommended_action="contact_seller",
                reporting_obligation_id=scope.reporting_obligation_id,
                delivery_config_id=(
                    scope.generation_key.delivery_config_id if scope.generation_key else None
                ),
                delivery_config_version=(
                    scope.generation_key.delivery_config_version if scope.generation_key else None
                ),
                feed_purpose=scope.feed_purpose,
                message="The retained reporting scope has no available source history.",
            )
        )
    issues.extend(issue for _, issue in retention.generation_issues)
    for obligation in obligations:
        revisions = tuple(
            sorted(
                index.revisions_of(obligation.reporting_obligation_id),
                key=lambda r: (r.created_at, r.reporting_revision_id),
            )
        )
        statuses = (
            tuple(
                s for s in index.statuses_matching(obligation) if s.consumer_id == scope.consumer_id
            )
            if value.consumer_status_enabled
            else ()
        )
        generation = generations.get(index.generation_for(obligation))
        projection = project_obligation_health(
            obligation,
            revisions,
            ledger_as_of=snapshot.as_of,
            scope_closed=snapshot.as_of >= obligation.period.end,
        )
        if (
            scope.reporting_obligation_id == obligation.reporting_obligation_id
            and generation is not None
            and not period_precedes_cutover(obligation.period.start, generation.deactivated_at)
            and not any(revision.finality == "official" for revision in revisions)
        ):
            projection = replace(
                projection,
                health="complete",
                production_status="published" if revisions else "not_due",
                issues=(),
                satisfied=True,
            )
            projected.append(
                StatusObligationProjection(obligation, projection, revisions, statuses)
            )
            continue
        local = list(projection.issues)
        # A full generation requires full coverage. An allow_partial one
        # publishes a partial period over its covered packages and is judged by
        # that delivery; its coverage still says partial on every record.
        if obligation.coverage_status != "full" and not (
            generation is not None
            and _covered_subset_publishable(generation.coverage_requirement, obligation.coverage)
        ):
            local.append(
                ReportingIssue(
                    issue_id=issue_id_for(
                        "coverage-incomplete-v1",
                        snapshot.account_id,
                        obligation.reporting_obligation_id,
                    ),
                    code="REPORTING_COVERAGE_INCOMPLETE",
                    severity="action_required",
                    responsible_party="seller",
                    recommended_action="change_reporting_scope",
                    reporting_obligation_id=obligation.reporting_obligation_id,
                    delivery_config_id=obligation.delivery_config_id,
                    delivery_config_version=obligation.delivery_config_version,
                    feed_purpose=obligation.feed_purpose,
                    media_buy_ids=obligation.media_buy_ids,
                )
            )
            projection = replace(projection, health="action_required")
        current = current_consumer_statement(statuses)
        if (
            value.consumer_status_enabled
            and scope.consumer_id is not None
            and current is None
            and (snapshot.as_of >= obligation.automated_recovery_deadline_at)
        ):
            pending += 1
        sla = iso_duration_to_timedelta(
            (generation.schedule if generation else obligation.schedule).delivery_sla
        )
        recovery = (
            generation.automated_recovery_window
            if generation
            else obligation.automated_recovery_deadline_at - obligation.period.expected_at
        )
        if current is not None:
            _, lifecycle = index.mismatch_occurrence(
                current, obligation, projection.current_revision
            )
            mismatch = project_consumer_mismatch(
                obligation=obligation,
                current_revision=projection.current_revision,
                statuses=statuses,
                seller_health=projection.health,
                revisions=revisions,
                ledger_as_of=snapshot.as_of,
                delivery_sla=sla,
                automated_recovery_window=recovery,
                escalation=value.escalation,
                lifecycle=lifecycle,
            )
            if mismatch is not None and mismatch.published:
                projection = replace(projection, health=mismatch.severity)
                if mismatch.published:
                    local.append(mismatch.issue)
                if current.consumer_status == "received" and current.reporting_revision_id:
                    grace = stale_received_grace_deadline(
                        received_revision_id=current.reporting_revision_id,
                        revisions=revisions,
                        delivery_sla=sla,
                        automated_recovery_window=recovery,
                    )
                    if grace is not None:
                        candidates.add(grace)
                if (
                    lifecycle is not None
                    and value.escalation is not None
                    and value.escalation.consumer_mismatch_escalation is not None
                ):
                    candidates.add(
                        lifecycle.opened_at + value.escalation.consumer_mismatch_escalation
                    )
        reconciliation = None
        if value.reconciliation is not None:
            from adcp.reporting.ledger.reconciliation_projection import project_reconciliation
            from adcp.reporting.ledger.store import LedgerConflictError

            try:
                reconciliation = project_reconciliation(
                    obligation,
                    revisions,
                    snapshot.adjustments,
                    value.reconciliation,
                    consumer_id=scope.consumer_id,
                    as_of=snapshot.as_of,
                )
            except LedgerConflictError:
                local.append(
                    ReportingIssue(
                        issue_id_for(
                            "reconciliation-history-v2",
                            snapshot.account_id,
                            scope.consumer_id,
                            obligation.reporting_obligation_id,
                        ),
                        "HISTORY_UNAVAILABLE",
                        "action_required",
                        "seller",
                        "contact_seller",
                        reporting_obligation_id=obligation.reporting_obligation_id,
                        delivery_config_id=obligation.delivery_config_id,
                        delivery_config_version=obligation.delivery_config_version,
                        feed_purpose=obligation.feed_purpose,
                    )
                )
                projection = replace(projection, health="action_required", satisfied=False)
            else:
                local.extend(reconciliation.issues)
                candidates.update(reconciliation.deadlines)
                if not reconciliation.satisfied:
                    projection = replace(projection, satisfied=False)
                    if projection.health in {"healthy", "complete"}:
                        projection = replace(projection, health="waiting")
                if any(i.severity == "action_required" for i in local):
                    projection = replace(projection, health="action_required")
                elif any(i.severity == "delayed" for i in local):
                    projection = replace(projection, health="delayed")
        projection = replace(projection, issues=_sorted_issues(local))
        projected.append(
            StatusObligationProjection(obligation, projection, revisions, statuses, reconciliation)
        )
        issues.extend(local)
        candidates.update(
            (
                obligation.period.expected_at,
                obligation.automated_recovery_deadline_at,
                obligation.period.end,
            )
        )

    # A pre-obligation missing statement remains a configuration-scoped issue.
    for position, status in enumerate(
        # An obligation scope never carries one.
        snapshot.statuses
        if value.consumer_status_enabled and scope.reporting_obligation_id is None
        else ()
    ):
        if status.superseded or status.consumer_id != scope.consumer_id:
            continue
        generation_key = index.generation_for(status)
        if generation_key not in generations:
            continue
        if (value.period_start is not None and status.period_end <= value.period_start) or (
            value.period_end is not None and status.period_start >= value.period_end
        ):
            continue
        if index.owner_at(position) is not None:
            continue
        _, lifecycle = index.mismatch_occurrence(status, None, None)
        if lifecycle is not None and lifecycle.published:
            issues.append(
                ReportingIssue(
                    issue_id=lifecycle.issue_id,
                    code="CONSUMER_STATUS_MISMATCH",
                    severity="action_required",
                    responsible_party="seller",
                    recommended_action="contact_seller",
                    delivery_config_id=status.delivery_config_id,
                    delivery_config_version=status.delivery_config_version,
                    feed_purpose=generations[generation_key].feed_purpose,
                    reporting_status_id=status.reporting_status_id,
                    opened_at=lifecycle.opened_at,
                    issue_state=lifecycle.issue_state,
                    external_ref=lifecycle.external_ref,
                )
            )
    obligation_ids = {o.reporting_obligation_id for o in obligations}
    issues.extend(
        _configuration_required_issues(
            snapshot,
            scope,
            configurations,
            obligation_ids,
            tuple(live.values()),
            issue_scopes,
        )
    )
    full_issues = _sorted_issues(issues)
    horizon_end = value.period_end or snapshot.as_of
    owed_through = dict(snapshot.owed_through)
    scope_closed = (
        not missing_obligation_issues
        and horizon_end <= snapshot.as_of
        and all(snapshot.as_of >= o.period.end for o in obligations)
        and all(
            owed_through.get(c.generation_key) is not None
            and owed_through[c.generation_key] >= horizon_end
            for c in configurations
            if c.owed_set
        )
    )
    if scope.reporting_obligation_id is not None and projected:
        health = projected[0].projection.health
    else:
        health = aggregate_reporting_health(
            (p.projection.health for p in projected),
            scope_closed=scope_closed,
            coverage_complete=all(o.coverage_status == "full" for o in obligations),
        )
    if any(i.severity == "action_required" for i in full_issues):
        health = "action_required"
    elif any(i.severity == "delayed" for i in full_issues):
        health = "delayed"
    canonical = {
        "version": 1,
        "scope": ledger_asdict(scope),
        "health": health,
        "issues": [i.to_wire() for i in full_issues],
        "filters": {
            "delivery_config_ids": sorted(value.delivery_config_ids),
            "media_buy_ids": sorted(value.media_buy_ids),
            "feed_purposes": sorted(value.feed_purposes),
            "period_start": value.period_start.isoformat() if value.period_start else None,
            "period_end": value.period_end.isoformat() if value.period_end else None,
        },
    }
    if value.reconciliation is not None:
        canonical["version"] = 2
        canonical["reconciliation"] = [
            (
                p.reconciliation.evidence_json.decode("utf-8")
                if p.reconciliation is not None
                else {
                    "reporting_obligation_id": p.obligation.reporting_obligation_id,
                    "unavailable": True,
                }
            )
            for p in projected
        ]
    fingerprint = hashlib.sha256(canonical_json_utf8_v1(canonical)).hexdigest()
    return (
        StatusProjectionResult(
            scope,
            health,
            full_issues,
            tuple(projected),
            configurations,
            pending,
            None,
            intents,
            scope_closed,
            fingerprint,
            retention,
        ),
        candidates,
    )
