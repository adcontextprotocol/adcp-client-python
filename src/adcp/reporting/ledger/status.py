"""``get_reporting_status``: one authoritative read over the obligation ledger.

This is the buyer's answer to "do I have definitive reporting for this period --
and if not, whose problem is it?".  Polling it is the authoritative recovery
path; a polling-only seller is fully conformant, and push is a doorbell, never
the source of truth.

The handler is framework-agnostic on purpose.  It takes a plain request mapping
plus an authenticated caller and returns a plain response mapping, so the same
projection serves an :mod:`adcp.server` handler, a bare ASGI route, a CLI, or a
test.  Nothing here imports a web framework.

Three views:

``summary``
    Health, coverage, ``data_through``, obligation counts, and issues for a
    scope.  No records, no cursor.
``periods``
    The paginated flat union of obligations, revisions, adjustments, and (when
    the preview ingest is on) this caller's consumer statuses.  Every page from
    one cursor repeats the same ``ledger_snapshot_id`` and ``ledger_as_of``.
``revision``
    One exact revision plus its adjustments.

Caller isolation is not a filter applied at the end; it is a parameter to every
lookup.  Unknown and unauthorized identifiers deliberately produce the *same*
shape, because a distinguishable "not found" is an enumeration oracle.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from functools import cache, wraps
from time import perf_counter_ns, thread_time_ns
from typing import Any, Literal, NamedTuple, ParamSpec, TypeVar, cast

from pydantic import TypeAdapter
from pydantic_core import to_jsonable_python

from adcp._version import (
    is_adcp_version_at_least,
    normalize_to_release_precision,
    resolve_adcp_version,
)
from adcp.reporting.canonical_json import canonical_json_utf8_v1
from adcp.reporting.ledger.consumer_status import condition_after_waiver
from adcp.reporting.ledger.coverage import ReportingCoverageRecord
from adcp.reporting.ledger.delivery_models import ReportingDeliveryRecord
from adcp.reporting.ledger.models import (
    ConsumerStatusRecord,
    ReportingAdjustmentRecord,
    ReportingConfiguration,
    ReportingConfigurationGenerationKey,
    ReportingDefinitionBinding,
    ReportingDeliveryEscalation,
    ReportingHealth,
    ReportingIssue,
    ReportingObligationRecord,
    ReportingPeriodBoundary,
    ReportingRevisionRecord,
    ReportingScheduleSpec,
)
from adcp.reporting.ledger.notification_models import ReportingStatusScope
from adcp.reporting.ledger.period_close import DEFAULT_PERIOD_CLOSE_GRACE, bound_to_period_closes
from adcp.reporting.ledger.schedule import next_reporting_expectation, next_reporting_period_start
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusObligationProjection,
    StatusProjectionInput,
    StatusRetentionProof,
    apply_intents_to_snapshot,
    lifecycle_intents,
    mismatch_key,
    project_obligation_status_scopes,
    project_status_scope,
    prove_status_retention,
)
from adcp.reporting.ledger.status_snapshot import (
    _STATUS_PAGE_TIMING,
    ReportingExactRevisionParticipant,
    ReportingStatusWalk,
    ReportingStatusWalkPage,
    ReportingStatusWalkParticipant,
    ReportingStatusWalkRecord,
    StatusWalkRecordKind,
    _current_status_page_timing,
    _finish_status_page_timing,
    _start_status_page_timing,
)
from adcp.reporting.ledger.store import (
    LedgerConflictError,
    ReportingLedgerStore,
    decode_cursor,
    encode_cursor,
)
from adcp.validation.schema_validator import DEFAULT_MAX_PAYLOAD_NODES, count_payload_nodes

__all__ = [
    "DEFAULT_STATUS_PAGE_NODE_BUDGET",
    "ReportingStatusCaller",
    "ReportingStatusHandler",
    "ReportingStatusView",
]

logger = logging.getLogger(__name__)

ReportingStatusView = Literal["summary", "periods", "revision"]

# The most records a periods page carries, whatever the buyer asks for: the
# schema's ``pagination.max_results`` maximum. Also the batch size for reading
# a store that does not capture snapshots itself.
_DEFAULT_PAGE_SIZE = 100
# ``pagination.max_results`` bounds and default, from core/pagination-request.json.
_MAX_RESULTS_MIN = 1
_MAX_RESULTS_MAX = 100
_MAX_RESULTS_DEFAULT = 50

#: Default largest periods page, in JSON nodes as
#: :func:`adcp.validation.count_payload_nodes` counts them. A buyer's SDK
#: refuses a response of :data:`~adcp.validation.DEFAULT_MAX_PAYLOAD_NODES`
#: nodes or more as untrusted input, so a page must stay under that whatever
#: the seller's own validation allows. Four fifths of it leaves room for what
#: is added after the page is rendered: version conversion, subscription
#: coverage, and a seller's response enhancer.
DEFAULT_STATUS_PAGE_NODE_BUDGET = DEFAULT_MAX_PAYLOAD_NODES * 4 // 5

_PAGE_RECORD_KEYS = {
    "obligation": "periods",
    "revision": "revisions",
    "adjustment": "adjustments",
    "consumer_status": "consumer_statuses",
}
_STATUS_ISSUE_LIMIT = 100
_ISSUE_SEVERITY_PRIORITY = {"action_required": 0, "delayed": 1, "info": 2}
_DEFAULT_STATUS_WALK_TTL = timedelta(minutes=15)


async def revision_for_delivery(
    store: ReportingLedgerStore,
    *,
    caller: ReportingStatusCaller,
    reporting_revision_id: str,
    period_close_grace: timedelta = DEFAULT_PERIOD_CLOSE_GRACE,
) -> dict[str, Any]:
    """Read the wire metadata needed to serve one immutable revision."""
    if isinstance(store, ReportingExactRevisionParticipant):
        participant = cast(ReportingExactRevisionParticipant, store)
        selected = await participant.read_exact_revision(
            caller=caller,
            reporting_revision_id=reporting_revision_id,
            period_close_grace=period_close_grace,
        )
        if selected is None:
            raise LedgerConflictError(
                "REFERENCE_NOT_FOUND",
                "no such revision is available to this caller",
                field="reporting_revision_id",
            )
        if not selected.visible:
            raise LedgerConflictError(
                "REPORTING_STATUS_UNAVAILABLE",
                "reporting status is temporarily unavailable; retry the request",
            )
        return _revision_to_wire(selected.revision, selected.obligation)
    revision_view = await ReportingStatusHandler(store).handle(
        {"view": "revision", "reporting_revision_id": reporting_revision_id},
        caller=caller,
    )
    return cast(dict[str, Any], revision_view["revision"])


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return cast(str, to_jsonable_python(_utc(value)))


def _issues_to_wire(issues: Sequence[ReportingIssue]) -> list[dict[str, Any]]:
    prioritized = sorted(issues, key=lambda issue: _ISSUE_SEVERITY_PRIORITY[issue.severity])
    selected = prioritized[:_STATUS_ISSUE_LIMIT]
    if not any(issue.code == "HISTORY_UNAVAILABLE" for issue in selected):
        history = next(
            (issue for issue in prioritized if issue.code == "HISTORY_UNAVAILABLE"), None
        )
        if history is not None:
            # An incomplete scope requires a HISTORY_UNAVAILABLE issue in the capped response.
            selected = [history, *selected[:-1]]
    return [issue.to_wire() for issue in selected]


@dataclass(frozen=True)
class ReportingStatusCaller:
    """The authenticated caller, resolved from transport, never from the body.

    ``consumer_id`` is what scopes consumer-status visibility.  A request body
    that asserts a buyer principal is ignored: identity comes from the
    authenticated transport or it does not exist.
    """

    account_id: str
    consumer_id: str

    def __post_init__(self) -> None:
        from adcp.reporting.evidence import consumer_reference, principal_reference

        principal_reference(self.account_id)
        consumer_reference(self.consumer_id)


class _PeriodInput(NamedTuple):
    reporting_obligation_id: str
    account_id: str
    delivery_config_id: str
    delivery_config_version: int
    report_definition_id: str
    reporting_profile: str
    feed_purpose: str
    period: ReportingPeriodBoundary
    media_buy_ids: tuple[str, ...]
    required_finality: str
    schedule: ReportingScheduleSpec
    coverage_status: str
    package_ids: tuple[str, ...]
    coverage: ReportingCoverageRecord | None
    currency: str | None
    offering_id: str | None
    stub: bool
    definition: ReportingDefinitionBinding | None

    @property
    def scope_resolved_at(self) -> datetime:
        return self.period.end

    @classmethod
    def capture(cls, record: ReportingObligationRecord, *, revision: bool) -> _PeriodInput:
        definition = record.definition if revision else None
        if definition is not None and definition.finality_policy is not None:
            definition = replace(definition, finality_policy=None)
        return cls(
            record.reporting_obligation_id,
            record.account_id,
            record.delivery_config_id,
            record.delivery_config_version,
            record.report_definition_id,
            record.reporting_profile,
            record.feed_purpose,
            record.period,
            record.media_buy_ids,
            record.required_finality,
            record.schedule,
            record.coverage_status,
            record.package_ids,
            record.coverage,
            record.currency,
            record.offering_id,
            record.stub,
            definition,
        )


class _RecordCounts(NamedTuple):
    revisions: int
    statuses: int
    current_status: str | None

    @classmethod
    def capture(
        cls, revisions: Sequence[ReportingRevisionRecord], statuses: Sequence[ConsumerStatusRecord]
    ) -> _RecordCounts:
        current = next((s.reporting_status_id for s in statuses if not s.superseded), None)
        return cls(len(revisions), len(statuses), current)


class _ObligationInput(NamedTuple):
    obligation: _PeriodInput
    health: ReportingHealth
    production_status: str
    issues: tuple[ReportingIssue, ...]
    counts: _RecordCounts


@dataclass(frozen=True, slots=True)
class _RevisionInput:
    revision: ReportingRevisionRecord
    owner: _PeriodInput


_WALK_EXCLUSIONS: dict[str, Any] = {
    "revision": {
        "revision": {"source_publication_id", "source_manifest_sha256", "canonical_content_digest"},
    },
    "adjustment": {"reason_detail"},
}


@cache
def _walk_codec(kind: StatusWalkRecordKind) -> TypeAdapter[Any]:
    return TypeAdapter(
        {
            "obligation": _ObligationInput,
            "revision": _RevisionInput,
            "adjustment": ReportingAdjustmentRecord,
            "consumer_status": ConsumerStatusRecord,
        }[kind]
    )


def _freeze_selection(
    selected: Sequence[tuple[str, Any]],
    projections: Mapping[str, StatusObligationProjection],
    scopes: Mapping[str, tuple[ReportingHealth, tuple[ReportingIssue, ...]]],
    identity: list[Any],
) -> tuple[str, tuple[ReportingStatusWalkRecord, ...]]:
    digest = hashlib.sha256(canonical_json_utf8_v1(identity))
    records = []
    for ordinal, (key, record) in enumerate(selected):
        kind = cast(StatusWalkRecordKind, key)
        if kind == "obligation":
            item = projections[record.reporting_obligation_id]
            health, issues = scopes[record.reporting_obligation_id]
            record = _ObligationInput(
                _PeriodInput.capture(record, revision=False),
                health,
                item.projection.production_status,
                issues,
                _RecordCounts.capture(item.revisions, item.statuses),
            )
        elif kind == "revision":
            owner = projections[record.reporting_obligation_id].obligation
            record = _RevisionInput(record, _PeriodInput.capture(owner, revision=True))
        encoded = _walk_codec(kind).dump_json(
            record, exclude_defaults=True, exclude=_WALK_EXCLUSIONS.get(kind)
        )
        digest.update(kind.encode())
        digest.update(encoded)
        records.append(ReportingStatusWalkRecord(ordinal, kind, {"input": encoded.decode()}, 0))
    return "rplw2_" + digest.hexdigest()[:32], tuple(records)


def _record_nodes(record: dict[str, Any]) -> int:
    containers: list[Any] = [record]
    nodes = 1
    while containers:
        container = containers.pop()
        nodes += len(container)
        children = container.values() if type(container) is dict else container
        for child in children:
            if type(child) is dict or type(child) is list or type(child) is tuple:
                containers.append(child)
    return nodes


def _render_frozen_record(record: ReportingStatusWalkRecord) -> dict[str, Any]:
    try:
        value = _walk_codec(record.kind).validate_json(record.payload["input"])
    except (KeyError, ValueError, TypeError):
        raise LedgerConflictError(
            "STATUS_PROJECTION_UNAVAILABLE", "the saved status record is invalid"
        ) from None
    if isinstance(value, _ObligationInput):
        return _obligation_to_wire(
            value.obligation,
            health=value.health,
            production_status=value.production_status,
            issues=value.issues,
            counts=value.counts,
        )
    if isinstance(value, _RevisionInput):
        return _revision_to_wire(value.revision, value.owner)
    if isinstance(value, ReportingAdjustmentRecord):
        return _adjustment_to_wire(value)
    return _consumer_status_to_wire(value)


_StatusRenderParams = ParamSpec("_StatusRenderParams")
_StatusRenderResult = TypeVar("_StatusRenderResult")


def _timed_status_page_render(
    render: Callable[_StatusRenderParams, _StatusRenderResult],
) -> Callable[_StatusRenderParams, _StatusRenderResult]:
    @wraps(render)
    def timed(
        *args: _StatusRenderParams.args, **kwargs: _StatusRenderParams.kwargs
    ) -> _StatusRenderResult:
        caller = cast(ReportingStatusCaller, kwargs["caller"])
        timing = _current_status_page_timing(caller.account_id, caller.consumer_id)
        timing.render_depth += 1
        outermost = timing.render_depth == 1
        wall_started = perf_counter_ns() if outermost else 0
        cpu_started = thread_time_ns() if outermost else 0
        try:
            return render(*args, **kwargs)
        except BaseException as error:
            timing.outcome = getattr(error, "code", type(error).__name__)
            raise
        finally:
            timing.render_depth -= 1
            if outermost:
                timing.render_wall_ns += perf_counter_ns() - wall_started
                timing.render_thread_cpu_ns += thread_time_ns() - cpu_started
                if not timing.request_active and (
                    timing.outcome != "ok" or not timing.awaiting_persistence
                ):
                    _finish_status_page_timing(timing)

    return timed


class ReportingStatusHandler:
    """Render one captured status snapshot using the same pure projection as push.

    A ``periods`` page carries at most ``pagination.max_results`` records
    (schema default 50, maximum 100), and never more than ``page_size``.
    It is also cut short once its rendered size would pass
    ``page_node_budget`` JSON nodes, because a record names every media buy
    in its generation and a page of large generations can otherwise exceed
    what a buyer's SDK will parse. A shorter page is a correct step of the
    walk: the cursor carries the absolute offset of the next record under the
    same ``ledger_snapshot_id``. A page always carries at least one record,
    so a walk always ends.

    Args:
        store: The reporting ledger.
        page_size: The most records the seller serves on one page; a buyer's
            larger ``max_results`` is lowered to it. Also the batch size for
            reading a store that does not capture snapshots itself.
        page_node_budget: The most JSON nodes a periods page may hold, or
            ``None`` to bound pages by record count alone. Defaults to
            :data:`DEFAULT_STATUS_PAGE_NODE_BUDGET`.
        consumer_status_enabled: Include the caller's consumer statuses.
        escalation: Seller escalation contact projected into issues.
        period_close_grace: How long after a period boundary a read holds
            ``ledger_as_of`` at that boundary while the period's obligation is
            not yet committed. Defaults to
            :data:`~adcp.reporting.ledger.period_close.DEFAULT_PERIOD_CLOSE_GRACE`.
        status_walk_ttl: How long a store may retain a materialized periods
            walk for cursor continuations. Defaults to 15 minutes.
    """

    def __init__(
        self,
        store: ReportingLedgerStore,
        *,
        page_size: int = _DEFAULT_PAGE_SIZE,
        page_node_budget: int | None = DEFAULT_STATUS_PAGE_NODE_BUDGET,
        consumer_status_enabled: bool = False,
        escalation: ReportingDeliveryEscalation | None = None,
        period_close_grace: timedelta = DEFAULT_PERIOD_CLOSE_GRACE,
        status_walk_ttl: timedelta = _DEFAULT_STATUS_WALK_TTL,
    ) -> None:
        if type(page_size) is not int or page_size < 1:
            raise ValueError("page_size must be a positive integer")
        if page_node_budget is not None and (
            type(page_node_budget) is not int or page_node_budget < 1
        ):
            raise ValueError("page_node_budget must be a positive integer or None")
        if not isinstance(period_close_grace, timedelta) or period_close_grace < timedelta(0):
            raise ValueError("period_close_grace must be a non-negative timedelta")
        if not isinstance(status_walk_ttl, timedelta) or status_walk_ttl <= timedelta(0):
            raise ValueError("status_walk_ttl must be a positive timedelta")
        self._store = store
        self._page_size = page_size
        self._page_node_budget = page_node_budget
        self._consumer_status_enabled = consumer_status_enabled
        self._escalation = escalation
        self._period_close_grace = period_close_grace
        self._status_walk_ttl = status_walk_ttl

    @property
    def page_size(self) -> int:
        """The most records the seller serves on one periods page."""
        return self._page_size

    @property
    def page_node_budget(self) -> int | None:
        """The most JSON nodes a periods page may hold; ``None`` when unbounded."""
        return self._page_node_budget

    def _page_limit(self, request: Mapping[str, Any]) -> int:
        """The buyer's ``max_results`` within the schema, lowered to ``page_size``."""
        requested = (request.get("pagination") or {}).get("max_results")
        if requested is None:
            requested = _MAX_RESULTS_DEFAULT
        if type(requested) is not int or not _MAX_RESULTS_MIN <= requested <= _MAX_RESULTS_MAX:
            raise LedgerConflictError(
                "INVALID_PAGE_SIZE",
                f"pagination.max_results must be an integer from {_MAX_RESULTS_MIN}"
                f" to {_MAX_RESULTS_MAX}",
            )
        return min(requested, self._page_size)

    async def handle(
        self, request: dict[str, Any], *, caller: ReportingStatusCaller
    ) -> dict[str, Any]:
        timing = _start_status_page_timing(caller.account_id, caller.consumer_id)
        timing.request_active = True
        try:
            if request.get("view", "summary") == "periods" and isinstance(
                self._store, ReportingStatusWalkParticipant
            ):
                cursor = (request.get("pagination") or {}).get("cursor")
                decoded = decode_cursor(cursor) if cursor else None
                if decoded is not None and isinstance(decoded.get("walk"), str):
                    page = await self._read_status_walk_page(
                        request,
                        caller=caller,
                        decoded=decoded,
                    )
                    if page is not None:
                        return self._render_status_walk_page(
                            request,
                            caller=caller,
                            page=page,
                            offset=decoded.get("offset"),
                        )
                snapshot = await self._load(caller)
                response, walk = self._render_snapshot_result(
                    request,
                    caller=caller,
                    snapshot=snapshot,
                    materialize_walk=True,
                )
                if walk is not None and response["pagination"]["has_more"]:
                    storage_ready = getattr(self._store, "_status_walk_storage_ready", None)
                    if storage_ready is None or await storage_ready():
                        await self._store.save_status_walk(walk, ttl=self._status_walk_ttl)
                return response
            snapshot = await self._load(caller)
            return self.render_snapshot(request, caller=caller, snapshot=snapshot)
        except BaseException as error:
            _finish_status_page_timing(timing, error)
            raise
        finally:
            timing.request_active = False
            _finish_status_page_timing(timing)

    async def _read_status_walk_page(
        self,
        request: dict[str, Any],
        *,
        caller: ReportingStatusCaller,
        decoded: dict[str, Any],
    ) -> ReportingStatusWalkPage | None:
        timing = _current_status_page_timing(caller.account_id, caller.consumer_id)
        try:
            _require_owned_cursor(decoded, caller=caller)
            offset = decoded.get("offset")
            if type(offset) is not int or offset < 0:
                raise LedgerConflictError(
                    "INVALID_CURSOR", "the pagination cursor offset is invalid"
                )
            participant = cast(ReportingStatusWalkParticipant, self._store)
            return await participant.read_status_walk_page(
                caller=caller,
                walk_id=decoded["walk"],
                offset=offset,
                limit=self._page_limit(request),
            )
        except BaseException as error:
            if not timing.request_active:
                _finish_status_page_timing(timing, error)
            raise

    @_timed_status_page_render
    def _render_status_walk_page(
        self,
        request: dict[str, Any],
        *,
        caller: ReportingStatusCaller,
        page: ReportingStatusWalkPage,
        offset: Any,
    ) -> dict[str, Any]:
        walk = page.walk
        if type(offset) is not int or offset < 0:
            raise LedgerConflictError("INVALID_CURSOR", "the pagination cursor offset is invalid")
        filters = _filters(request)
        version = normalize_to_release_precision(
            request.get("adcp_version") or resolve_adcp_version(None)
        )
        if is_adcp_version_at_least(version, "3.2-rc.6"):
            filters["adcp_version"] = version
        compact = walk.walk_id.startswith("rplw2_")
        if compact:
            filters["walk_format"] = 2
        if filters != walk.filters:
            raise LedgerConflictError(
                "CURSOR_SNAPSHOT_MISMATCH",
                "this cursor belongs to a different snapshot, caller or filter set;"
                " restart the walk",
            )
        cursor = (request.get("pagination") or {}).get("cursor")
        if cursor:
            decoded = decode_cursor(cursor)
            _require_owned_cursor(decoded, caller=caller)
            cursor_lower = decoded.get("lower")
            if (
                decoded.get("snapshot") != walk.snapshot_id
                or (decoded.get("walk") is not None and decoded.get("walk") != walk.walk_id)
                or decoded.get("as_of") != walk.as_of.isoformat()
                or type(cursor_lower) is not int
                or cursor_lower != walk.lower
            ):
                raise LedgerConflictError(
                    "CURSOR_SNAPSHOT_MISMATCH",
                    "this cursor does not bind this materialized walk; restart the walk",
                )
            explicit_lower = _checkpoint_sequence(request.get("changes_after"), caller=caller)
            if "changes_after" in request and explicit_lower != walk.lower:
                raise LedgerConflictError(
                    "CURSOR_SNAPSHOT_MISMATCH",
                    "this cursor belongs to a different incremental lower bound; restart the walk",
                )
        records: dict[str, list[dict[str, Any]]] = {
            "periods": [],
            "revisions": [],
            "adjustments": [],
            "consumer_statuses": [],
        }
        payload = {
            **deepcopy(walk.header),
            "periods": records["periods"],
            "revisions": records["revisions"],
            "adjustments": records["adjustments"],
            "pagination": {"total_count": page.total_count, "has_more": True, "cursor": ""},
        }
        if "consumer_statuses" in walk.header:
            payload["consumer_statuses"] = records["consumer_statuses"]
        budget = self._page_node_budget
        base_nodes = count_payload_nodes(payload)
        page_nodes = base_nodes
        taken = 0
        for record in walk.records:
            if record.ordinal != offset + taken:
                raise LedgerConflictError(
                    "STATUS_PROJECTION_UNAVAILABLE", "status walk ordinals are incomplete"
                )
            if compact:
                wire = _render_frozen_record(record)
                nodes = _record_nodes(wire) if budget is not None else 0
            else:
                wire = record.payload
                nodes = record.node_count
            if budget is not None and taken and page_nodes + nodes > budget:
                break
            records[_PAGE_RECORD_KEYS[record.kind]].append(wire if compact else deepcopy(wire))
            page_nodes += nodes
            taken += 1
        if budget is not None and page_nodes > budget:
            logger.warning(
                "get_reporting_status periods page for account %s is %d nodes (%d of"
                " scope and issues, %d record(s)), over the %d page node budget",
                caller.account_id,
                page_nodes,
                base_nodes,
                taken,
                budget,
            )
        has_more = offset + taken < page.total_count
        cursor_payload = {
            "ownership": 2,
            "account": caller.account_id,
            "consumer": caller.consumer_id,
            "snapshot": walk.snapshot_id,
            "offset": offset + taken,
            "lower": walk.lower,
            "as_of": walk.as_of.isoformat(),
        }
        if walk.walk_id:
            cursor_payload["walk"] = walk.walk_id
        payload["pagination"] = {
            "total_count": page.total_count,
            "has_more": has_more,
            **({"cursor": encode_cursor(cursor_payload)} if has_more else {}),
        }
        return payload

    async def _load(self, caller: ReportingStatusCaller) -> ReportingStatusSnapshot:
        timing = _current_status_page_timing(caller.account_id, caller.consumer_id)
        try:
            return await self._load_snapshot(caller)
        except BaseException as error:
            if not timing.request_active:
                _finish_status_page_timing(timing, error)
            raise

    async def _load_snapshot(self, caller: ReportingStatusCaller) -> ReportingStatusSnapshot:
        from adcp.reporting.ledger.status_snapshot import ReportingStatusParticipant

        if isinstance(self._store, ReportingStatusParticipant):
            return await self._store.read_status_snapshot(caller=caller)
        # Optional upgrade: custom stores keep their original structural API.
        # This fallback cannot establish durable status-notification readiness.
        boundary = await self._store.open_snapshot(
            caller=caller, filters_fingerprint="status-projection-v1"
        )
        configurations = await self._store.list_configurations(caller=caller)
        obligations: list[ReportingObligationRecord] = []
        revisions: list[ReportingRevisionRecord] = []
        adjustments: list[ReportingAdjustmentRecord] = []
        statuses: list[ConsumerStatusRecord] = []
        offset = 0
        changes: list[tuple[int, str, str, str]] = []
        while True:
            page = await self._store.read_page(
                snapshot=boundary,
                consumer_id=caller.consumer_id,
                delivery_config_ids=None,
                media_buy_ids=None,
                offset=offset,
                limit=self._page_size,
                changes_after_sequence=None,
            )
            obligations.extend(page.obligations)
            revisions.extend(page.revisions)
            adjustments.extend(page.adjustments)
            statuses.extend(page.consumer_statuses)
            if not page.has_more:
                break
            offset += self._page_size
        lifecycles = []
        for key in sorted({mismatch_key(s) for s in statuses}):
            seen: set[str] = set()
            while (
                issue := await self._store.get_issue(account_id=caller.account_id, issue_key=key)
            ) is not None:
                if issue.issue_id in seen or issue.issue_key != key:
                    raise LedgerConflictError(
                        "STATUS_PROJECTION_UNAVAILABLE", "invalid waiver chain"
                    )
                seen.add(issue.issue_id)
                lifecycles.append(issue)
                if issue.issue_state != "waived":
                    break
                key = condition_after_waiver(issue)
        for kind, records, attribute in (
            ("obligation", obligations, "reporting_obligation_id"),
            ("revision", revisions, "reporting_revision_id"),
            ("adjustment", adjustments, "reporting_adjustment_id"),
            ("consumer_status", statuses, "reporting_status_id"),
        ):
            # The legacy page API has a durable boundary but no per-record
            # ordinals. Replay its retained records when that boundary advances;
            # incremental_repair permits identity-deduplicated over-inclusion.
            # Positional ordinals would instead omit later records after rebuilds.
            changes.extend(
                (boundary.max_sequence, kind, getattr(record, attribute), caller.consumer_id)
                for record in records
            )
        snapshot = ReportingStatusSnapshot(
            caller.account_id,
            boundary.ledger_as_of,
            tuple(configurations),
            tuple(obligations),
            tuple(revisions),
            tuple(statuses),
            tuple(lifecycles),
            adjustments=tuple(adjustments),
            changes=tuple(changes),
        )
        for _ in range(3):
            intents = lifecycle_intents(snapshot)
            if not intents:
                return snapshot
            for intent in intents:
                issue = intent.lifecycle
                if intent.action == "ensure_mismatch":
                    await self._store.ensure_issue_opened(
                        issue_key=issue.issue_key,
                        account_id=issue.account_id,
                        consumer_id=issue.consumer_id,
                        observed_at=issue.opened_at,
                    )
                elif intent.action == "retire_mismatch":
                    await self._store.retire_issue(
                        issue_key=issue.issue_key, account_id=issue.account_id, at=snapshot.as_of
                    )
            snapshot = apply_intents_to_snapshot(snapshot, intents)
        raise LedgerConflictError(
            "STATUS_PROJECTION_UNAVAILABLE", "status lifecycle did not converge"
        )

    def render_snapshot(
        self,
        request: dict[str, Any],
        *,
        caller: ReportingStatusCaller,
        snapshot: ReportingStatusSnapshot,
        reconciliation: tuple[ReportingDeliveryRecord, ...] | None = None,
        revision_ownership: bool = False,
    ) -> dict[str, Any]:
        """Render captured database evidence without any store calls or clock reads."""
        response, _ = self._render_snapshot_result(
            request,
            caller=caller,
            snapshot=snapshot,
            reconciliation=reconciliation,
            revision_ownership=revision_ownership,
        )
        return response

    @_timed_status_page_render
    def _render_snapshot_result(
        self,
        request: dict[str, Any],
        *,
        caller: ReportingStatusCaller,
        snapshot: ReportingStatusSnapshot,
        reconciliation: tuple[ReportingDeliveryRecord, ...] | None = None,
        revision_ownership: bool = False,
        materialize_walk: bool = False,
    ) -> tuple[dict[str, Any], ReportingStatusWalk | None]:
        view = request.get("view", "summary")
        if view not in {"summary", "periods", "revision"}:
            raise LedgerConflictError("INVALID_VIEW", "unsupported reporting status view")
        if snapshot.account_id != caller.account_id:
            raise LedgerConflictError("LOOKUP_UNAVAILABLE", "status is unavailable to this caller")
        filters = _filters(request)
        version = normalize_to_release_precision(
            request.get("adcp_version") or resolve_adcp_version(None)
        )
        complete_start_forecast = is_adcp_version_at_least(version, "3.2-rc.6")
        if complete_start_forecast:
            # Bind the new wire contract without relabelling explicit rc.3 snapshots.
            filters["adcp_version"] = version
        scope = ReportingStatusScope(
            caller.account_id,
            consumer_id=caller.consumer_id,
        )
        from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
        from adcp.reporting.materializer.capture import private_snapshot

        snapshot = private_snapshot(
            snapshot, ReportingDeliveryPrincipal(caller.account_id, caller.consumer_id)
        )
        if reconciliation is not None:
            from adcp.reporting.ledger._delivery_state import principal

            reconciliation = tuple(
                r
                for r in reconciliation
                if principal(r).account_id == caller.account_id
                and principal(r).consumer_id == caller.consumer_id
            )
        # No snapshot later than a period's end may omit its obligation, and a
        # read must not close the period itself: hold the boundary at a close
        # still in progress. See adcp.reporting.ledger.period_close.
        bounded = bound_to_period_closes(snapshot, reconciliation, grace=self._period_close_grace)
        snapshot, reconciliation = bounded.snapshot, bounded.reconciliation
        sequence = snapshot.max_sequence
        identity: int | list[int] = sequence
        if bounded.changes_through is not None:
            # The checkpoint stops before the first hidden record; the identity
            # still moves with every record shown, so a commit between pages
            # restarts the walk exactly as it does for an unbounded snapshot.
            sequence = min(sequence, bounded.changes_through)
            identity = [snapshot.max_sequence, sequence]
        snapshot_id = (
            "rpls_"
            + _fingerprint(
                [
                    caller.account_id,
                    caller.consumer_id,
                    filters,
                    identity,
                ]
            )[:32]
        )
        if reconciliation is not None:
            from adcp.reporting.ledger._delivery_state import fingerprint

            snapshot_id = (
                "rpls_"
                + _fingerprint(
                    [snapshot_id, [fingerprint(r) for r in reconciliation], _iso(snapshot.as_of)]
                )[:32]
            )
        offset = 0
        lower = _checkpoint_sequence(request.get("changes_after"), caller=caller) or 0
        cursor = (request.get("pagination") or {}).get("cursor")
        previous_walk = None
        if cursor:
            decoded = decode_cursor(cursor)
            _require_owned_cursor(decoded, caller=caller)
            previous_walk = decoded.get("walk")
            if decoded.get("snapshot") != snapshot_id:
                raise LedgerConflictError(
                    "CURSOR_SNAPSHOT_MISMATCH",
                    "this cursor belongs to a different snapshot, caller or filter set;"
                    " restart the walk",
                )
            cursor_lower = decoded.get("lower")
            if not isinstance(cursor_lower, int):
                raise LedgerConflictError(
                    "CURSOR_SNAPSHOT_MISMATCH",
                    "this cursor does not retain its incremental lower bound; restart the walk",
                )
            if "changes_after" in request and lower != cursor_lower:
                raise LedgerConflictError(
                    "CURSOR_SNAPSHOT_MISMATCH",
                    "this cursor belongs to a different incremental lower bound; restart the walk",
                )
            lower = cursor_lower
            offset = int(decoded.get("offset", 0))
            if "as_of" in decoded:
                snapshot = replace(snapshot, as_of=datetime.fromisoformat(decoded["as_of"]))
        value = StatusProjectionInput(
            snapshot,
            scope,
            self._escalation,
            tuple(filters["delivery_config_ids"] or ()),
            tuple(filters["media_buy_ids"] or ()),
            tuple(filters["feed_purposes"] or ()),
            _parse(filters["period_start"]),
            _parse(filters["period_end"]),
            reconciliation=reconciliation,
            consumer_status_enabled=self._consumer_status_enabled,
            period_close_grace=self._period_close_grace,
        )
        # A read renders this snapshot and schedules nothing, so no projection
        # here searches for the next deadline (next_due_at).
        result = project_status_scope(value, find_next_due_at=False)
        if result.intents:
            raise LedgerConflictError(
                "STATUS_PROJECTION_UNAVAILABLE", "status lifecycle is pending"
            )
        common: dict[str, Any] = {
            "status": "completed",
            "view": view,
            "ledger_snapshot_id": snapshot_id,
            "ledger_as_of": _iso(snapshot.as_of),
            "account_id": caller.account_id,
        }
        if view == "revision":
            revision_id = request.get("reporting_revision_id")
            if not revision_id:
                raise LedgerConflictError(
                    "MISSING_REVISION_ID", "a revision view requires reporting_revision_id"
                )
            revision = next(
                (r for r in snapshot.revisions if r.reporting_revision_id == revision_id), None
            )
            if revision is None and revision_id in bounded.hidden_revision_ids:
                # Published after a close that is still in progress, so not yet
                # in a snapshot this read may take. It exists: never not-found.
                raise LedgerConflictError(
                    "REPORTING_STATUS_UNAVAILABLE",
                    "reporting status is temporarily unavailable; retry the request",
                )
            if revision is None:
                raise LedgerConflictError(
                    "REFERENCE_NOT_FOUND",
                    "no such revision is available to this caller",
                    field="reporting_revision_id",
                )
            owner = next(
                (
                    o
                    for o in snapshot.obligations
                    if o.reporting_obligation_id == revision.reporting_obligation_id
                ),
                None,
            )
            response = {
                **common,
                "revision": _revision_to_wire(revision, owner),
                "adjustments": [
                    _adjustment_to_wire(a)
                    for a in snapshot.adjustments
                    if a.adjusts_reporting_revision_id == revision_id
                ],
                "materializations": [],
                "receipts": [],
                "pagination": {"total_count": 1, "has_more": False},
            }
            if reconciliation is not None:
                from adcp.reporting.projection.wire import exact_revision_evidence

                response.update(
                    exact_revision_evidence(snapshot, revision, owner, reconciliation, caller)
                )
                if revision_ownership:
                    from adcp.reporting.ownership import with_revision_ownership

                    response = with_revision_ownership(
                        response, {revision.reporting_revision_id: revision.reporting_obligation_id}
                    )
            return response, None
        common["scope"] = _scope_to_wire(
            result.configurations,
            ledger_as_of=snapshot.as_of,
            request=request,
            obligations=tuple(p.obligation for p in result.obligations),
            owed_through=dict(getattr(snapshot, "owed_through", ()) or ()),
            scope_closed=result.scope_closed,
            retention=result.retention,
        )
        obligations = tuple(p.obligation for p in result.obligations)
        if view == "summary":
            states: list[str] = [p.projection.health for p in result.obligations]
            counts = {
                "total": len(obligations),
                **{
                    state: states.count(state)
                    for state in ("waiting", "healthy", "delayed", "action_required", "complete")
                },
            }
            if self._consumer_status_enabled:
                counts["consumer_status_pending"] = result.pending_count
            watermark = _scope_data_through(p.projection for p in result.obligations)
            configurations = tuple(
                c
                for c in result.configurations
                if (not request.get("finality") or c.required_finality in request["finality"])
                and (
                    not request.get("health")
                    or project_status_scope(
                        replace(
                            value,
                            scope=ReportingStatusScope(
                                c.account_id, c.generation_key, consumer_id=scope.consumer_id
                            ),
                        ),
                        find_next_due_at=False,
                    ).health
                    in request["health"]
                )
            )
            selected_obligations = tuple(
                p.obligation
                for p in result.obligations
                if (
                    not request.get("finality")
                    or p.obligation.required_finality in request["finality"]
                )
                and (not request.get("health") or p.projection.health in request["health"])
            )
            next_expected = (
                next_reporting_period_start(configurations, as_of=snapshot.as_of)
                if complete_start_forecast and result.health == "complete"
                else next_reporting_expectation(
                    configurations,
                    selected_obligations,
                    as_of=snapshot.as_of,
                    period_start=value.period_start,
                    period_end=value.period_end,
                )
            )
            if (
                not obligations
                and next_expected is not None
                and value.period_end is not None
                and all(
                    configuration.activated_at is not None
                    and value.period_end <= configuration.activated_at
                    for configuration in configurations
                )
            ):
                next_expected = None
            return {
                **common,
                "health": result.health,
                "coverage": _coverage_roll_up(obligations, as_of=snapshot.as_of),
                "data_through": _iso(watermark) if watermark else None,
                **({"next_expected_at": _iso(next_expected)} if next_expected is not None else {}),
                "obligation_counts": counts,
                "issues": _issues_to_wire(result.issues),
            }, None
        owners = {o.reporting_obligation_id: o for o in obligations}
        projections = {item.obligation.reporting_obligation_id: item for item in result.obligations}
        coverage_by_obligation_id: dict[str, dict[str, Any]] = {}

        def wire_coverage(obligation: ReportingObligationRecord) -> dict[str, Any]:
            coverage = coverage_by_obligation_id.get(obligation.reporting_obligation_id)
            if coverage is None:
                coverage = _obligation_coverage(obligation)
                coverage_by_obligation_id[obligation.reporting_obligation_id] = coverage
            return coverage

        records: dict[tuple[str, str], Any] = {
            ("obligation", o.reporting_obligation_id): o for o in obligations
        }
        for r in snapshot.revisions:
            if r.reporting_obligation_id in owners:
                records[("revision", r.reporting_revision_id)] = r
        for a in snapshot.adjustments:
            if ("revision", a.adjusts_reporting_revision_id) in records:
                records[("adjustment", a.reporting_adjustment_id)] = a
        generation_keys = {c.generation_key for c in result.configurations}
        if self._consumer_status_enabled:
            for s in snapshot.statuses:
                if (
                    s.consumer_id == caller.consumer_id
                    and snapshot._index.generation_for(s) in generation_keys
                ):
                    if (value.period_start is not None and s.period_end <= value.period_start) or (
                        value.period_end is not None and s.period_start >= value.period_end
                    ):
                        continue
                    records[("consumer_status", s.reporting_status_id)] = s
        selected = [
            (kind, records[(kind, record_id)])
            for seq, kind, record_id, _ in sorted(snapshot.changes)
            if seq > lower and (kind, record_id) in records
        ]
        header: dict[str, Any] = {
            **common,
            "health": result.health,
            "issues": _issues_to_wire(result.issues),
            "changes_checkpoint": _encode_checkpoint(sequence, caller=caller),
            "materializations": [],
            "receipts": [],
        }
        if self._consumer_status_enabled:
            header["consumer_statuses"] = []
        limit = self._page_limit(request)
        start = 0 if materialize_walk else offset
        entries = selected if materialize_walk else selected[offset : offset + limit]
        page_obligations = tuple(
            projections[record.reporting_obligation_id]
            for kind, record in entries
            if kind == "obligation"
        )
        projection_statuses = project_obligation_status_scopes(
            value, replace(result, obligations=page_obligations)
        )
        compact = (
            materialize_walk
            and (
                not isinstance(self._store, ReportingStatusWalkParticipant)
                or getattr(self._store, "_compact_status_walks", False) is True
            )
            and (
                previous_walk is None
                or (isinstance(previous_walk, str) and previous_walk.startswith("rplw2_"))
            )
        )
        if compact:
            filters["walk_format"] = 2
            freeze_started = perf_counter_ns()
            try:
                walk_id, frozen = _freeze_selection(
                    entries,
                    projections,
                    projection_statuses,
                    [snapshot_id, lower, _iso(snapshot.as_of), header],
                )
            finally:
                timing = _STATUS_PAGE_TIMING.get()
                if timing is not None and timing.account_id == caller.account_id:
                    timing.compact_walk_serialize_ns += perf_counter_ns() - freeze_started
        else:
            rendered = []
            for ordinal, (kind, record) in enumerate(entries, start=start):
                if kind == "obligation":
                    item = projections[record.reporting_obligation_id]
                    health, issues = projection_statuses[record.reporting_obligation_id]
                    wire = _obligation_to_wire(
                        record,
                        revisions=item.revisions,
                        health=health,
                        production_status=item.projection.production_status,
                        issues=issues,
                        statuses=item.statuses,
                        coverage=wire_coverage(record),
                    )
                elif kind == "revision":
                    owner = owners.get(record.reporting_obligation_id)
                    wire = _revision_to_wire(
                        record,
                        owner,
                        coverage=wire_coverage(owner) if owner is not None else None,
                    )
                elif kind == "adjustment":
                    wire = _adjustment_to_wire(record)
                else:
                    wire = _consumer_status_to_wire(record)
                rendered.append(
                    ReportingStatusWalkRecord(
                        ordinal,
                        cast(StatusWalkRecordKind, kind),
                        wire,
                        count_payload_nodes(wire),
                    )
                )
            walk_id = (
                "rplw_"
                + _fingerprint(
                    [
                        snapshot_id,
                        lower,
                        _iso(snapshot.as_of),
                        header,
                        [[record.kind, record.payload, record.node_count] for record in rendered],
                    ]
                )[:32]
                if materialize_walk
                else ""
            )
            frozen = tuple(rendered)
        walk = ReportingStatusWalk(
            walk_id,
            caller.account_id,
            caller.consumer_id,
            snapshot_id,
            snapshot.max_sequence,
            lower,
            snapshot.as_of,
            filters,
            header,
            frozen,
        )
        page_walk = (
            replace(walk, records=walk.records[offset : offset + limit])
            if materialize_walk
            else walk
        )
        payload = self._render_status_walk_page(
            request,
            caller=caller,
            page=ReportingStatusWalkPage(page_walk, len(selected)),
            offset=offset,
        )
        if materialize_walk and payload["pagination"]["has_more"]:
            timing = _STATUS_PAGE_TIMING.get()
            if timing is not None and timing.account_id == caller.account_id:
                timing.awaiting_persistence = True
        return payload, walk if materialize_walk else None


def _consumer_status_pending(
    obligation: ReportingObligationRecord,
    statuses: Sequence[ConsumerStatusRecord],
    *,
    ledger_as_of: datetime,
) -> bool:
    """Whether this caller owes a status it has not filed.

    The deadline is ``expected_at + automated_recovery_window_seconds``, which
    the obligation already carries as ``automated_recovery_deadline_at``. A
    chain with *any* unsuperseded leaf counts as current whatever that leaf
    says; only an empty chain is pending.

    Visibility only. This never changes health, another count, or
    seller-advertised reliability statistics -- a buyer that has not integrated
    the loop is not evidence about the seller.
    """
    if _utc(ledger_as_of) < _utc(obligation.automated_recovery_deadline_at):
        return False
    return not any(not status.superseded for status in statuses)


def _degraded(projection: Any, severity: str = "action_required") -> Any:
    from dataclasses import replace

    return replace(projection, health=severity)


def _filters(request: dict[str, Any]) -> dict[str, Any]:
    period = request.get("period") or {}
    start, end = _parse(period.get("start")), _parse(period.get("end"))
    if start is not None and end is not None and end <= start:
        raise LedgerConflictError("INVALID_PERIOD", "the status horizon must be nonempty")
    return {
        "delivery_config_ids": sorted(set(request.get("delivery_config_ids") or [])) or None,
        "media_buy_ids": sorted(set(request.get("media_buy_ids") or [])) or None,
        "feed_purposes": sorted(set(request.get("feed_purposes") or [])) or None,
        "period_start": start.isoformat() if start else None,
        "period_end": end.isoformat() if end else None,
    }


def _fingerprint(value: object) -> str:
    return hashlib.sha256(canonical_json_utf8_v1(value)).hexdigest()


def _encode_checkpoint(sequence: int, *, caller: ReportingStatusCaller) -> str:
    return encode_cursor(
        {
            "ownership": 2,
            "account": caller.account_id,
            "consumer": caller.consumer_id,
            "seq": sequence,
        }
    )


def _checkpoint_sequence(checkpoint: str | None, *, caller: ReportingStatusCaller) -> int | None:
    if not checkpoint:
        return None
    decoded = decode_cursor(checkpoint)
    _require_owned_cursor(decoded, caller=caller)
    value = decoded.get("seq")
    if not isinstance(value, int):
        raise LedgerConflictError("INVALID_CHECKPOINT", "changes_after is not a valid checkpoint")
    return value


def _scope_closed(
    obligations: Sequence[ReportingObligationRecord], *, ledger_as_of: datetime
) -> bool:
    """A scope is closed when no further obligation can arrive inside it.

    An empty denominator is vacuously closed -- and vacuously complete, which
    is a valid answer and not an error.
    """
    return all(_obligation_closed(item, ledger_as_of) for item in obligations)


def _obligation_closed(obligation: ReportingObligationRecord, ledger_as_of: datetime) -> bool:
    return _utc(ledger_as_of) >= _utc(obligation.period.end)


def _scope_data_through(projections: Any) -> datetime | None:
    """The earliest watermark across the scope, not the latest.

    A scope is only good through its *weakest* member: reporting the newest
    watermark would claim completeness the laggard has not delivered.
    """
    revisions = [
        projection.current_revision
        for projection in projections
        if projection.current_revision is not None
    ]
    if any(revision.data_through is None for revision in revisions):
        return None
    watermarks = [
        revision.data_through for revision in revisions if revision.data_through is not None
    ]
    return min(watermarks) if watermarks else None


def _scope_to_wire(
    configurations: Sequence[ReportingConfiguration],
    *,
    ledger_as_of: datetime,
    request: dict[str, Any],
    obligations: Sequence[ReportingObligationRecord] = (),
    owed_through: Mapping[ReportingConfigurationGenerationKey, datetime] | None = None,
    scope_closed: bool | None = None,
    retention: StatusRetentionProof | None = None,
) -> dict[str, Any]:
    """The denominator this read's health was computed over.

    Stated explicitly rather than implied, because health means nothing without
    it: "healthy" over a scope that silently excluded half the periods is worse
    than no answer.  An empty denominator is a valid, vacuously complete closed
    scope -- not an error and not an inaccessible-identifier signal.

    Derived from the caller's **configuration generations**, not from whichever
    obligations happened to land on a page.  Configurations *are* the
    denominator, and deriving from them is the only way every page of one
    cursor reports the identical scope -- a scope that shifted mid-walk would
    make the consumer's record count meaningless.
    """
    requested = request.get("period") or {}
    retention = retention or prove_status_retention(
        configurations,
        obligations,
        as_of=ledger_as_of,
        period_start=_parse(requested.get("start")),
        period_end=_parse(requested.get("end")),
    )
    retained_from = retention.retained_from
    horizon_start = retention.period_start
    horizon_end = _parse(requested.get("end")) or _utc(ledger_as_of)
    # A reporting subscription keeps one generation per resolved offering;
    # they share (id, version, feed_purpose), which the wire lists once.
    generations = {
        (
            item.account_id,
            item.delivery_config_id,
            item.delivery_config_version,
            item.feed_purpose,
        ): item
        for item in configurations
    }
    owed = owed_through or {}
    return {
        "period_start": _iso(horizon_start),
        "period_end": _iso(horizon_end),
        # No further obligation can enter a horizon that has already elapsed,
        # and a subscription's owed set must also be frozen through it: until
        # then a period may still be added, which is not missing history.
        "scope_closed": (
            scope_closed
            if scope_closed is not None
            else horizon_end <= _utc(ledger_as_of)
            and all(o.period.end <= ledger_as_of for o in obligations)
            and all(
                owed.get(item.generation_key) is not None
                and owed[item.generation_key] >= horizon_end
                for item in configurations
                if item.owed_set
            )
        ),
        # True when the caller named no media buys, so the scope is every buy
        # it can reach rather than an enumerated subset.
        "all_accessible_media_buys": not request.get("media_buy_ids"),
        **(
            {"media_buy_ids": sorted(set(request["media_buy_ids"]))}
            if request.get("media_buy_ids")
            else {}
        ),
        "delivery_config_generations": [
            {
                "delivery_config_id": generation.delivery_config_id,
                "delivery_config_version": generation.delivery_config_version,
                "feed_purpose": generation.feed_purpose,
            }
            for generation in sorted(
                generations.values(),
                key=lambda item: (
                    item.account_id,
                    item.delivery_config_id,
                    item.delivery_config_version,
                ),
            )
        ],
        "feed_purposes": sorted({item.feed_purpose for item in configurations}),
        "finality": sorted({item.required_finality for item in configurations}),
        "ledger_retained_from": _iso(retained_from),
        "coverage_complete": retention.coverage_complete,
    }


def _parse(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        result = (
            value
            if isinstance(value, datetime)
            else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        )
        if result.tzinfo is not None and result.utcoffset() is not None:
            return _utc(result)
    except (TypeError, ValueError):
        # Raise the closed timestamp error below, after parser context has cleared.
        pass
    raise LedgerConflictError("INVALID_PERIOD", "status timestamps must include a timezone")


def _period_to_wire(obligation: ReportingObligationRecord | _PeriodInput) -> dict[str, Any]:
    """A period is only unambiguous with its source calendar.

    "Local midnight to local midnight" is 25 hours in New York on the day DST
    ends and 24 in UTC, so a period without its timezone is two different
    windows depending on who reads it.
    """
    return {
        "start": _iso(obligation.period.start),
        "end": _iso(obligation.period.end),
        "source_timezone": obligation.period.source_timezone,
    }


def _obligation_coverage(obligation: ReportingObligationRecord | _PeriodInput) -> dict[str, Any]:
    """One obligation's frozen coverage, evaluated at the scope-resolution boundary.

    ``evaluated_at`` is ``scope_resolved_at``, not "now": the denominator froze
    at the period boundary, and a coverage claim carrying a later evaluation
    instant is describing a scope that did not exist when the period closed.
    """
    if obligation.coverage is not None:
        return obligation.coverage.to_wire()
    media_buy_ids = list(obligation.media_buy_ids)
    package_ids = list(obligation.package_ids)
    full = obligation.coverage_status == "full"
    return {
        "status": obligation.coverage_status,
        "evaluated_at": _iso(obligation.scope_resolved_at),
        "media_buy_ids": media_buy_ids,
        "fully_covered_media_buy_ids": media_buy_ids if full else [],
        "partially_covered_media_buy_ids": [],
        "unsupported_media_buy_ids": [],
        "unknown_media_buy_ids": [] if full else media_buy_ids,
        "package_ids": package_ids,
        "covered_package_ids": package_ids if full else [],
        "unsupported_package_ids": [],
        "unknown_package_ids": [] if full else package_ids,
        "limitations": [],
    }


def _coverage_roll_up(
    obligations: Sequence[ReportingObligationRecord], *, as_of: datetime
) -> dict[str, Any]:
    buy_states: dict[str, set[str]] = {}
    package_states: dict[str, set[str]] = {}
    limitations: dict[tuple[str, str, tuple[str, ...]], dict[str, Any]] = {}
    for obligation in obligations:
        buys, packages = _item_states(obligation)
        for media_buy_id, state in buys.items():
            buy_states.setdefault(media_buy_id, set()).add(state)
        for package_id, state in packages.items():
            package_states.setdefault(package_id, set()).add(state)
        if obligation.coverage is not None:
            for item in obligation.coverage.limitations:
                key = (item.media_buy_id, item.reason, item.package_ids)
                limitations[key] = item.to_wire()
    fully_covered_buys = sorted(
        buy_id for buy_id, states in buy_states.items() if states == {"full"}
    )
    partially_covered_buys = sorted(
        buy_id
        for buy_id, states in buy_states.items()
        if "partial" in states or ("full" in states and states != {"full"})
    )
    unsupported_buys = sorted(buy_id for buy_id, states in buy_states.items() if states == {"none"})
    unknown_buys = sorted(
        buy_id
        for buy_id, states in buy_states.items()
        if buy_id not in fully_covered_buys
        and buy_id not in partially_covered_buys
        and buy_id not in unsupported_buys
    )
    covered_packages = sorted(
        package_id for package_id, states in package_states.items() if states == {"full"}
    )
    unsupported_packages = sorted(
        package_id for package_id, states in package_states.items() if states == {"none"}
    )
    unknown_packages = sorted(
        package_id
        for package_id in package_states
        if package_id not in covered_packages and package_id not in unsupported_packages
    )
    covered = bool(fully_covered_buys or partially_covered_buys or covered_packages)
    incomplete = bool(
        partially_covered_buys
        or unsupported_buys
        or unknown_buys
        or unsupported_packages
        or unknown_packages
    )
    status = (
        "full"
        if not incomplete
        else "partial" if covered else "unknown" if unknown_buys or unknown_packages else "none"
    )
    evaluated = (
        max(obligation.scope_resolved_at for obligation in obligations) if obligations else as_of
    )
    return {
        "status": status,
        "evaluated_at": _iso(evaluated),
        "media_buy_ids": sorted(buy_states),
        "fully_covered_media_buy_ids": fully_covered_buys,
        "partially_covered_media_buy_ids": partially_covered_buys,
        "unsupported_media_buy_ids": unsupported_buys,
        "unknown_media_buy_ids": unknown_buys,
        "package_ids": sorted(package_states),
        "covered_package_ids": covered_packages,
        "unsupported_package_ids": unsupported_packages,
        "unknown_package_ids": unknown_packages,
        "limitations": [limitations[key] for key in sorted(limitations)],
    }


def _item_states(
    obligation: ReportingObligationRecord,
) -> tuple[dict[str, str], dict[str, str]]:
    """Each buy's and package's coverage state in one obligation."""
    coverage = obligation.coverage
    if coverage is None:
        return (
            {buy: obligation.coverage_status for buy in obligation.media_buy_ids},
            {package: obligation.coverage_status for package in obligation.package_ids},
        )
    buys = {
        **{buy: "full" for buy in coverage.fully_covered_media_buy_ids},
        **{buy: "partial" for buy in coverage.partially_covered_media_buy_ids},
        **{buy: "none" for buy in coverage.unsupported_media_buy_ids},
        **{buy: "unknown" for buy in coverage.unknown_media_buy_ids},
    }
    packages = {
        **{package: "full" for package in coverage.covered_package_ids},
        **{package: "none" for package in coverage.unsupported_package_ids},
        **{package: "unknown" for package in coverage.unknown_package_ids},
    }
    return buys, packages


def _obligation_to_wire(
    obligation: ReportingObligationRecord | _PeriodInput,
    *,
    revisions: Sequence[ReportingRevisionRecord] = (),
    health: ReportingHealth,
    production_status: str,
    issues: Sequence[ReportingIssue],
    statuses: Sequence[ConsumerStatusRecord] = (),
    counts: _RecordCounts | None = None,
    coverage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    counts = counts or _RecordCounts.capture(revisions, statuses)
    payload: dict[str, Any] = {
        "reporting_obligation_id": obligation.reporting_obligation_id,
        "delivery_config_id": obligation.delivery_config_id,
        "delivery_config_version": obligation.delivery_config_version,
        "report_definition_id": obligation.report_definition_id,
        "feed_purpose": obligation.feed_purpose,
        "reporting_profile": obligation.reporting_profile,
        "account_id": obligation.account_id,
        "media_buy_ids": list(obligation.media_buy_ids),
        "scope_resolved_at": _iso(obligation.scope_resolved_at),
        "period": _period_to_wire(obligation),
        "expected_at": _iso(obligation.period.expected_at),
        "schedule": {
            "period_duration": obligation.schedule.period_duration,
            "alignment": obligation.schedule.alignment,
            "delivery_sla": obligation.schedule.delivery_sla,
        },
        "coverage": _obligation_coverage(obligation) if coverage is None else coverage,
        "required_finality": obligation.required_finality,
        # Core is delivery_only by definition: no destination, no receipt.
        # managed_delivery and reconciled_billing are separately advertised.
        "reconciliation_mode": "delivery_only",
        "reconciliation_status": "not_required",
        "health": health,
        "production_status": production_status,
        "revision_count": counts.revisions,
        "adjustment_count": 0,
        "issues": _issues_to_wire(issues),
    }
    if obligation.schedule.period_timezone is not None:
        payload["schedule"]["period_timezone"] = obligation.schedule.period_timezone
    if obligation.offering_id is not None:
        # 3.3 reporting-obligation.json: the subscription's resolved offering,
        # authoritative for the obligation's timing.
        payload["offering_id"] = obligation.offering_id
    if obligation.stub:
        # adcp#8617: a billing cutover stub, present and true only on one.
        payload["stub"] = True
    if counts.statuses:
        payload["consumer_status_count"] = counts.statuses
        if counts.current_status is not None:
            payload["current_consumer_status_id"] = counts.current_status
    return payload


def _revision_to_wire(
    revision: ReportingRevisionRecord,
    obligation: ReportingObligationRecord | _PeriodInput | None = None,
    *,
    coverage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Project a retained revision onto the wire.

    A wire revision is self-describing: it names the exact report definition
    and row schema it was produced under, by URI and digest, plus the scope and
    period it covers.  Those come from its obligation, so a caller that omits
    ``obligation`` (or a configuration with no
    :class:`~adcp.reporting.ledger.models.ReportingDefinitionBinding`) gets a
    record that will not validate against ``reporting-revision.json`` -- which
    is the honest outcome, because the seller has not supplied what Core
    requires.
    """
    data_through_precision = revision.data_through_precision
    assert data_through_precision is not None
    payload: dict[str, Any] = {
        "reporting_revision_id": revision.reporting_revision_id,
        "revision_content_sha256": revision.revision_content_sha256,
        "account_id": revision.account_id,
        "finality": revision.finality,
        "observed_at": _iso(revision.observed_at),
        "data_through": _iso(revision.data_through) if revision.data_through else None,
        "data_through_precision": data_through_precision,
        "row_count": revision.row_count,
        "control_totals": [
            _legacy_total_to_wire(name, value, obligation)
            for name, value in revision.control_totals
        ],
        "created_at": _iso(revision.created_at),
    }
    if revision.managed_control_totals is not None:
        payload["control_totals"] = [item.to_wire() for item in revision.managed_control_totals]
    if obligation is not None:
        payload.update(
            report_definition_id=obligation.report_definition_id,
            reporting_profile=obligation.reporting_profile,
            media_buy_ids=list(obligation.media_buy_ids),
            coverage=_obligation_coverage(obligation) if coverage is None else coverage,
            period=_period_to_wire(obligation),
        )
        if obligation.definition is not None:
            payload.update(obligation.definition.to_wire())
    optional = {
        "supersedes_reporting_revision_id": revision.supersedes_reporting_revision_id,
        "finality_basis": revision.finality_basis,
        "finality_policy_id": revision.finality_policy_id,
        "finalized_at": _iso(revision.finalized_at) if revision.finalized_at else None,
    }
    payload.update({key: value for key, value in optional.items() if value is not None})
    return payload


def _legacy_total_to_wire(
    name: str, value: str, obligation: ReportingObligationRecord | _PeriodInput | None = None
) -> dict[str, str]:
    """Project retained Core totals without altering their immutable evidence.

    Legacy Core stores canonical numeric strings. Preserve that representation;
    monetary units, where known, come only from the frozen obligation.
    """
    units = {}
    if obligation is not None:
        if obligation.currency is not None:
            units["spend"] = obligation.currency
        if obligation.definition is not None:
            units.update(obligation.definition.monetary_control_total_units)
    return {
        "name": name,
        "value": value,
        "value_type": "decimal" if "." in value or name in units else "integer",
        **({"unit": units[name]} if name in units else {}),
    }


def _adjustment_to_wire(adjustment: ReportingAdjustmentRecord) -> dict[str, Any]:
    result = {
        "reporting_adjustment_id": adjustment.reporting_adjustment_id,
        "adjusts_reporting_revision_id": adjustment.adjusts_reporting_revision_id,
        "reason_code": adjustment.reason_code,
        "accounting_period": {
            "start": _iso(adjustment.accounting_period_start),
            "end": _iso(adjustment.accounting_period_end),
        },
        "control_total_deltas": (
            [_legacy_total_to_wire(name, value) for name, value in adjustment.control_total_deltas]
            if adjustment.managed_control_total_deltas is None
            else [total.to_wire() for total in adjustment.managed_control_total_deltas]
        ),
        "correction_observed_at": _iso(adjustment.correction_observed_at),
        "created_at": _iso(adjustment.created_at),
    }
    if adjustment.media_buy_deltas is not None:
        result["media_buy_deltas"] = [item.to_wire() for item in adjustment.media_buy_deltas]
    return result


def _consumer_status_to_wire(status: ConsumerStatusRecord) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "reporting_status_id": status.reporting_status_id,
        "delivery_config_id": status.delivery_config_id,
        "delivery_config_version": status.delivery_config_version,
        "report_definition_id": status.report_definition_id,
        "period": {
            "start": _iso(status.period_start),
            "end": _iso(status.period_end),
            "source_timezone": status.period_source_timezone,
        },
        "consumer_status": status.consumer_status,
        "status_as_of": _iso(status.status_as_of),
        "recorded_at": _iso(status.recorded_at),
    }
    optional = {
        "supersedes_reporting_status_id": status.supersedes_reporting_status_id,
        "reporting_obligation_id": status.reporting_obligation_id,
        "reporting_revision_id": status.reporting_revision_id,
        "observed_revision_content_sha256": status.observed_revision_content_sha256,
        "failure_code": status.failure_code,
        "mismatch_code": status.mismatch_code,
        "consumer_commit_ref": status.consumer_commit_ref,
        "seller_ledger_snapshot_id": status.seller_ledger_snapshot_id,
        "seller_ledger_as_of": (
            _iso(status.seller_ledger_as_of) if status.seller_ledger_as_of else None
        ),
    }
    payload.update({key: value for key, value in optional.items() if value is not None})
    return payload


def _require_owned_cursor(decoded: dict[str, Any], *, caller: ReportingStatusCaller) -> None:
    if (
        decoded.get("ownership") != 2
        or decoded.get("account") != caller.account_id
        or decoded.get("consumer") != caller.consumer_id
    ):
        from adcp.exceptions import ADCPTaskError

        raise ADCPTaskError(
            "get_reporting_status",
            [
                {
                    "code": "INVALID_CHECKPOINT",
                    "message": "Restart reporting pagination without the previous cursor or chang"
                    "es_after checkpoint.",
                    "recovery": "correctable",
                    "field": "pagination.cursor",
                }
            ],
        )
