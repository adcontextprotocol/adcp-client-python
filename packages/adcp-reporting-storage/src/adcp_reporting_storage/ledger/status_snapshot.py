"""Connection-bound status snapshot reads and lifecycle persistence over PostgreSQL.

The pure projection helpers (memory snapshots, evidence validation, decoding a
stored snapshot) are :mod:`adcp.reporting.ledger.status_snapshot`; these
functions run on a caller-owned connection. Settlement writes hold the account
transaction. Standalone status reads use a consistent read-only snapshot; a
bound read shares the adopter's transaction boundary.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from time import perf_counter_ns
from typing import TYPE_CHECKING, Any

from adcp.reporting.ledger.consumer_status_timing import CONSUMER_STATUS_TIMING
from adcp.reporting.ledger.notification_models import ReportingNotificationError
from adcp.reporting.ledger.status_projection import (
    ReportingStatusSnapshot,
    StatusLifecycleIntent,
    apply_intents_to_snapshot,
    lifecycle_intents,
)
from adcp.reporting.ledger.status_snapshot import (
    _STATUS_PAGE_TIMING,
    ReportingExactRevisionRead,
    exact_revision_read,
    snapshot_from_storage,
)

if TYPE_CHECKING:
    from adcp.reporting.ledger.models import ConsumerStatusRecord, ReportingCaller
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

__all__ = [
    "apply_intents_on",
    "persist_replay_lifecycles_on",
    "project_snapshot",
    "project_snapshot_on",
    "project_snapshot_rows",
    "prepare_consumer_projection",
    "read_exact_revision_on",
    "read_snapshot_fingerprint_on",
    "read_snapshot_rows_on",
    "read_status_evidence_on",
    "read_settled_snapshot_on",
    "read_snapshot_on",
    "settle_snapshot_on",
]


_TABLES = {
    "configurations": "reporting_configurations",
    "obligations": "reporting_obligations",
    "revisions": "reporting_revisions",
    "statuses": "reporting_consumer_statuses",
    "lifecycles": "reporting_issue_lifecycle",
    "waivers": "reporting_issue_waiver_bindings",
    "issue_scopes": "reporting_issue_status_scopes",
    "adjustments": "reporting_adjustments",
    "changes": "reporting_ledger_changes",
    "consumers": "reporting_reconciliation_heads",
}


@dataclass
class ConsumerProjectionCursor:
    snapshot: ReportingStatusSnapshot
    fingerprint: tuple[tuple[str, ...], ...]
    include_issue_scopes: bool


@dataclass(frozen=True)
class PreparedConsumerProjection:
    account_id: str
    fingerprint: tuple[tuple[str, ...], ...]
    statuses: tuple[ConsumerStatusRecord, ...]
    intents: tuple[StatusLifecycleIntent, ...]
    cursor: ConsumerProjectionCursor
    next_snapshot: ReportingStatusSnapshot
    evidence: dict[tuple[str, str], ReportingStatusSnapshot]
    leaf_ids: dict[tuple[str, str], str | None]


async def prepare_consumer_projection(
    store: PgReportingLedgerStore,
    account_id: str,
    statuses: tuple[ConsumerStatusRecord, ...],
    cursor: ConsumerProjectionCursor | None = None,
) -> PreparedConsumerProjection:
    if cursor is None:
        async with store._connection() as connection, store._snapshot_read(connection):
            has_scope_storage = await store._issue_scope_storage_on(connection)
            snapshot = await read_snapshot_on(
                connection,
                account_id=account_id,
                clock=store._clock,
                include_issue_scopes=has_scope_storage,
            )
            fingerprint = await read_snapshot_fingerprint_on(
                connection, account_id=account_id, include_issue_scopes=has_scope_storage
            )
        cursor = ConsumerProjectionCursor(snapshot, fingerprint, has_scope_storage)
    else:
        from adcp_reporting_storage.outbox.pg import database_now

        async with store._connection() as connection:
            as_of = await database_now(connection, store._clock)
        snapshot = replace(cursor.snapshot, as_of=as_of)
        fingerprint = cursor.fingerprint
        has_scope_storage = cursor.include_issue_scopes
    existing_ids = {
        (status.consumer_id, status.reporting_status_id) for status in snapshot.statuses
    }
    live_by_chain = {
        status.chain_key: status for status in snapshot.statuses if not status.superseded
    }

    def matches_leaf(status: ConsumerStatusRecord) -> bool:
        leaf = live_by_chain.get(status.chain_key)
        return (
            leaf.reporting_status_id == status.supersedes_reporting_status_id
            if leaf is not None
            else not status.supersedes_reporting_status_id
        )

    appended = tuple(
        status
        for status in statuses
        if (status.consumer_id, status.reporting_status_id) not in existing_ids
        and matches_leaf(status)
    )
    if not appended:
        return PreparedConsumerProjection(account_id, fingerprint, (), (), cursor, snapshot, {}, {})
    superseded_ids = {
        (status.consumer_id, status.supersedes_reporting_status_id) for status in appended
    }
    prepared = replace(
        snapshot,
        statuses=tuple(
            (
                replace(status, superseded=True)
                if (status.consumer_id, status.reporting_status_id) in superseded_ids
                else status
            )
            for status in snapshot.statuses
        )
        + appended,
    )
    revision_by_id = {revision.reporting_revision_id: revision for revision in snapshot.revisions}
    evidence: dict[tuple[str, str], ReportingStatusSnapshot] = {}
    leaf_ids: dict[tuple[str, str], str | None] = {}
    for position, status in enumerate(appended, start=len(snapshot.statuses)):
        leaf = live_by_chain.get(status.chain_key)
        leaf_ids[(status.consumer_id, status.reporting_status_id)] = (
            leaf.reporting_status_id if leaf is not None else None
        )
        obligation = prepared._index.owner_at(position)
        revisions = (
            prepared._index.revisions_of(obligation.reporting_obligation_id)
            if obligation is not None
            else ()
        )
        named_revision = (
            revision_by_id.get(status.reporting_revision_id)
            if status.reporting_revision_id is not None
            else None
        )
        if named_revision is not None and named_revision not in revisions:
            revisions += (named_revision,)
        evidence[(status.consumer_id, status.reporting_status_id)] = ReportingStatusSnapshot(
            account_id=account_id,
            as_of=snapshot.as_of,
            configurations=tuple(
                configuration
                for configuration in snapshot.configurations
                if configuration.generation_key == status.generation_key
            ),
            obligations=(obligation,) if obligation is not None else (),
            revisions=revisions,
        )
    intents: list[StatusLifecycleIntent] = []
    timing = CONSUMER_STATUS_TIMING.get()
    for _ in range(3):
        plan_started = perf_counter_ns()
        prepared, pending = await asyncio.to_thread(_plan_snapshot, prepared, has_scope_storage)
        if timing is not None:
            timing.plan_ns += perf_counter_ns() - plan_started
        if not pending:
            return PreparedConsumerProjection(
                account_id,
                fingerprint,
                appended,
                tuple(intents),
                cursor,
                replace(
                    prepared,
                    consumer_ids=tuple(
                        dict.fromkeys(
                            prepared.consumer_ids + tuple(s.consumer_id for s in appended)
                        )
                    ),
                ),
                evidence,
                leaf_ids,
            )
        intents.extend(pending)
        prepared = apply_intents_to_snapshot(prepared, pending)
    raise ReportingNotificationError("status_lifecycle_did_not_converge")


def _snapshot_from_rows(
    account_id: str,
    as_of: datetime,
    rows: dict[str, Any],
) -> ReportingStatusSnapshot:
    from adcp.reporting.ledger._record_rows import _obligation_from_row, _status_from_row

    started = perf_counter_ns()
    try:
        raw: dict[str, Any] = {"account_id": account_id, "as_of": as_of.isoformat()}
        raw.update(
            {
                key: (
                    json.loads(values)
                    if isinstance(values, str)
                    else [json.loads(value) for value in values]
                )
                for key, values in rows.items()
                if key not in {"obligations", "statuses"}
                or not values
                or isinstance(values[0], str)
            }
        )
        snapshot = snapshot_from_storage(raw)
        obligation_rows = rows.get("obligations", ())
        status_rows = rows.get("statuses", ())
        if obligation_rows and not isinstance(obligation_rows[0], str):
            snapshot = replace(
                snapshot,
                obligations=tuple(_obligation_from_row(row) for row in obligation_rows),
            )
        if status_rows and not isinstance(status_rows[0], str):
            statuses = tuple(_status_from_row(row) for row in status_rows)
            snapshot = replace(
                snapshot,
                statuses=statuses,
                consumer_ids=tuple(
                    sorted(
                        set(snapshot.consumer_ids).union(status.consumer_id for status in statuses)
                    )
                ),
            )
        return snapshot
    finally:
        timing = _STATUS_PAGE_TIMING.get()
        if timing is not None and timing.account_id == account_id:
            timing.json_decode_ns += perf_counter_ns() - started


async def read_status_evidence_on(
    connection: Any,
    status: ConsumerStatusRecord,
    *,
    clock: Callable[[], datetime] | None = None,
) -> ReportingStatusSnapshot:
    """Read only the generation and seller evidence a status statement can name."""
    from adcp.reporting.ledger._record_rows import (
        _CONFIGURATION_COLUMNS,
        _OBLIGATION_COLUMNS,
        _REVISION_COLUMNS,
        _configuration_from_row,
        _obligation_from_row,
        _revision_from_row,
    )
    from adcp_reporting_storage.outbox.pg import database_now

    key = status.generation_key
    configuration_rows = await (
        await connection.execute(
            f"SELECT {_CONFIGURATION_COLUMNS} FROM reporting_configurations"  # noqa: S608  # nosec B608
            " WHERE account_id=%s AND consumer_id=%s AND delivery_config_id=%s"
            " AND delivery_config_version=%s AND offering_id=%s",
            (
                key.account_id,
                key.consumer_id,
                key.delivery_config_id,
                key.delivery_config_version,
                key.offering_id or "",
            ),
        )
    ).fetchall()
    obligation_rows = await (
        await connection.execute(
            f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
            " WHERE account_id=%s AND (reporting_obligation_id=%s OR"
            " (consumer_id=%s AND delivery_config_id=%s AND delivery_config_version=%s"
            " AND offering_id=%s AND report_definition_id=%s"
            " AND period_start=%s AND period_end=%s))",
            (
                status.account_id,
                status.reporting_obligation_id,
                key.consumer_id,
                key.delivery_config_id,
                key.delivery_config_version,
                key.offering_id or "",
                status.report_definition_id,
                status.period_start,
                status.period_end,
            ),
        )
    ).fetchall()
    obligations = tuple(_obligation_from_row(row) for row in obligation_rows)
    revision_rows = await (
        await connection.execute(
            f"SELECT {_REVISION_COLUMNS} FROM reporting_revisions"  # noqa: S608  # nosec B608
            " WHERE account_id=%s AND (reporting_obligation_id=ANY(%s)"
            " OR reporting_revision_id=%s)",
            (
                status.account_id,
                [obligation.reporting_obligation_id for obligation in obligations],
                status.reporting_revision_id,
            ),
        )
    ).fetchall()
    return ReportingStatusSnapshot(
        account_id=status.account_id,
        as_of=await database_now(connection, clock),
        configurations=tuple(_configuration_from_row(row) for row in configuration_rows),
        obligations=obligations,
        revisions=tuple(_revision_from_row(row) for row in revision_rows),
    )


async def read_exact_revision_on(
    store: PgReportingLedgerStore,
    connection: Any,
    *,
    caller: ReportingCaller,
    reporting_revision_id: str,
    period_close_grace: timedelta,
) -> ReportingExactRevisionRead | None:
    """Point-read one caller-owned revision and generation close progress."""
    from adcp.reporting.ledger._record_rows import (
        _CONFIGURATION_COLUMNS,
        _OBLIGATION_COLUMNS,
        _REVISION_COLUMNS,
        _configuration_from_row,
        _obligation_from_row,
        _revision_from_row,
    )
    from adcp_reporting_storage.outbox.pg import database_now

    at = await database_now(connection, store._clock)
    revision_row = await (
        await connection.execute(
            f"SELECT {_REVISION_COLUMNS} FROM reporting_revisions"  # noqa: S608  # nosec B608
            " WHERE account_id = %s AND reporting_revision_id = %s",
            (caller.account_id, reporting_revision_id),
        )
    ).fetchone()
    if revision_row is None:
        return None
    revision = _revision_from_row(revision_row)
    obligation_row = await (
        await connection.execute(
            f"SELECT {_OBLIGATION_COLUMNS} FROM reporting_obligations"  # noqa: S608  # nosec B608
            " WHERE account_id = %s AND consumer_id = %s"
            " AND reporting_obligation_id = %s",
            (caller.account_id, caller.consumer_id, revision.reporting_obligation_id),
        )
    ).fetchone()
    if obligation_row is None:
        return None
    obligation = _obligation_from_row(obligation_row)
    configuration_query = (
        f"SELECT {_CONFIGURATION_COLUMNS} FROM reporting_configurations"  # noqa: S608  # nosec B608
        " WHERE account_id = %s AND consumer_id = %s"
    )
    configuration_rows = await (
        await connection.execute(
            configuration_query,
            (caller.account_id, caller.consumer_id),
        )
    ).fetchall()
    configurations = tuple(_configuration_from_row(row) for row in configuration_rows)
    keys = {configuration.generation_key for configuration in configurations}
    if obligation.generation_key not in keys:
        return None
    identities = {
        (
            key.delivery_config_id,
            key.delivery_config_version,
            key.offering_id or "",
        ): key
        for key in keys
    }
    closed_rows = await (
        await connection.execute(
            "SELECT delivery_config_id, delivery_config_version, offering_id, max(period_end)"
            " FROM reporting_obligations WHERE account_id = %s AND consumer_id = %s"
            " GROUP BY delivery_config_id, delivery_config_version, offering_id",
            (caller.account_id, caller.consumer_id),
        )
    ).fetchall()
    closed = {
        identities[(row[0], row[1], row[2] or "")]: row[3]
        for row in closed_rows
        if (row[0], row[1], row[2] or "") in identities
    }
    owed_rows = await (
        await connection.execute(
            "SELECT delivery_config_id, delivery_config_version, offering_id, owed_through"
            " FROM adcp_reporting_owed_set_progress"
            " WHERE account_id = %s AND consumer_id = %s",
            (caller.account_id, caller.consumer_id),
        )
    ).fetchall()
    owed = {
        identities[(row[0], row[1], row[2] or "")]: row[3]
        for row in owed_rows
        if (row[0], row[1], row[2] or "") in identities
    }
    return exact_revision_read(
        revision,
        obligation,
        configurations,
        closed,
        owed,
        as_of=at,
        grace=period_close_grace,
    )


async def read_snapshot_rows_on(
    connection: Any,
    *,
    account_id: str,
    clock: Callable[[], datetime] | None = None,
    as_of: datetime | None = None,
    include_issue_scopes: bool = True,
) -> tuple[datetime, dict[str, Any]]:
    from adcp.reporting.ledger._record_rows import _OBLIGATION_COLUMNS, _STATUS_COLUMNS_BARE
    from adcp_reporting_storage.ledger.pg import _waiver_storage_on
    from adcp_reporting_storage.outbox.pg import database_now

    at = as_of or await database_now(connection, clock)
    started = perf_counter_ns()
    raw: dict[str, Any] = {}
    consumer_timing = CONSUMER_STATUS_TIMING.get()
    for key, table in _TABLES.items():
        if key == "issue_scopes" and not include_issue_scopes:
            continue
        if key == "waivers" and not await _waiver_storage_on(connection):
            continue
        table_started = perf_counter_ns()
        # Table names are the closed SDK constants above. Parameters are bound.
        if key in {"obligations", "statuses"}:
            columns = _OBLIGATION_COLUMNS if key == "obligations" else _STATUS_COLUMNS_BARE
            rows = await (
                await connection.execute(
                    f"SELECT {columns} FROM {table} WHERE account_id = %s",  # noqa: S608  # nosec B608
                    (account_id,),
                )
            ).fetchall()
            raw[key] = rows
        elif key == "changes":
            row = await (
                await connection.execute(
                    f"SELECT json_agg(row_to_json(r))::text FROM {table} r WHERE account_id = %s",  # nosec B608
                    (account_id,),
                )
            ).fetchone()
            raw[key] = row[0] if row is not None and row[0] is not None else "[]"
        else:
            rows = await (
                await connection.execute(
                    f"SELECT row_to_json(r)::text FROM {table} r WHERE account_id = %s",  # nosec B608
                    (account_id,),
                )
            ).fetchall()
            raw[key] = [row[0] for row in rows]
        if consumer_timing is not None:
            consumer_timing.add_snapshot_sql(key, perf_counter_ns() - table_started)
    # A reporting subscription's owed-set horizons (AdCP 3.3). The key is
    # present only when some exist, so earlier snapshots decode unchanged.
    owed_started = perf_counter_ns()
    owed = await (
        await connection.execute(
            "SELECT row_to_json(p)::text FROM adcp_reporting_owed_set_progress p"
            " WHERE account_id = %s",
            (account_id,),
        )
    ).fetchall()
    if owed:
        raw["owed_sets"] = [row[0] for row in owed]
    if consumer_timing is not None:
        consumer_timing.add_snapshot_sql("owed_sets", perf_counter_ns() - owed_started)
    timing = _STATUS_PAGE_TIMING.get()
    if timing is not None and timing.account_id == account_id:
        timing.raw_db_read_ns += perf_counter_ns() - started
    return at, raw


async def read_snapshot_fingerprint_on(
    connection: Any, *, account_id: str, include_issue_scopes: bool
) -> tuple[tuple[str, ...], ...]:
    from psycopg import sql

    from adcp_reporting_storage.ledger.pg import _waiver_storage_on

    fingerprint: list[tuple[str, ...]] = []
    consumer_timing = CONSUMER_STATUS_TIMING.get()
    for key, table in _TABLES.items():
        if key == "issue_scopes" and not include_issue_scopes:
            continue
        if key == "waivers" and not await _waiver_storage_on(connection):
            continue
        table_started = perf_counter_ns()
        row = await (
            await connection.execute(
                sql.SQL(
                    "SELECT array_agg(ctid::text || ':' || xmin::text ORDER BY ctid) FROM {}"
                    " WHERE account_id=%s"
                ).format(sql.Identifier(table)),
                (account_id,),
            )
        ).fetchone()
        fingerprint.append(tuple(row[0] or ()) if row is not None else ())
        if consumer_timing is not None:
            consumer_timing.add_freshness_sql(key, perf_counter_ns() - table_started)
    owed_started = perf_counter_ns()
    owed = await (
        await connection.execute(
            "SELECT array_agg(ctid::text || ':' || xmin::text ORDER BY ctid)"
            " FROM adcp_reporting_owed_set_progress WHERE account_id=%s",
            (account_id,),
        )
    ).fetchone()
    fingerprint.append(tuple(owed[0] or ()) if owed is not None else ())
    if consumer_timing is not None:
        consumer_timing.add_freshness_sql("owed_sets", perf_counter_ns() - owed_started)
    return tuple(fingerprint)


async def read_snapshot_on(
    connection: Any,
    *,
    account_id: str,
    clock: Callable[[], datetime] | None = None,
    as_of: datetime | None = None,
    include_issue_scopes: bool = True,
) -> ReportingStatusSnapshot:
    at, raw = await read_snapshot_rows_on(
        connection,
        account_id=account_id,
        clock=clock,
        as_of=as_of,
        include_issue_scopes=include_issue_scopes,
    )
    decode_started = perf_counter_ns()
    snapshot = await asyncio.to_thread(_snapshot_from_rows, account_id, at, raw)
    timing = CONSUMER_STATUS_TIMING.get()
    if timing is not None:
        timing.decode_ns += perf_counter_ns() - decode_started
    return snapshot


def project_snapshot(snapshot: ReportingStatusSnapshot) -> ReportingStatusSnapshot:
    from adcp.reporting.outbox.status import settled_replay

    started = perf_counter_ns()
    try:
        if any(intent.action == "retire_mismatch" for intent in lifecycle_intents(snapshot)):
            return snapshot
        return settled_replay(snapshot)
    finally:
        timing = _STATUS_PAGE_TIMING.get()
        if timing is not None and timing.account_id == snapshot.account_id:
            timing.lifecycle_projection_ns += perf_counter_ns() - started


def project_snapshot_rows(
    account_id: str, as_of: datetime, rows: dict[str, Any]
) -> ReportingStatusSnapshot:
    return project_snapshot(_snapshot_from_rows(account_id, as_of, rows))


async def project_snapshot_on(
    store: PgReportingLedgerStore, connection: Any, *, account_id: str
) -> ReportingStatusSnapshot:
    """Project one captured account view without persisting lifecycle transitions.

    A retirement timestamp names a durable transition. Until a writer commits
    it, retain the persisted lifecycle rather than presenting a synthetic time.
    """
    snapshot = await read_snapshot_on(
        connection,
        account_id=account_id,
        clock=store._clock,
        include_issue_scopes=await store._issue_scope_storage_on(connection),
    )
    return project_snapshot(snapshot)


async def apply_intents_on(
    store: PgReportingLedgerStore, connection: Any, intents: tuple[StatusLifecycleIntent, ...]
) -> None:
    """No pooled calls. The source/projector owns account and checkpoint locks."""
    for intent in intents:
        issue = intent.lifecycle
        if intent.action == "ensure_mismatch":
            await store._ensure_issue_opened_on(
                connection,
                issue_key=issue.issue_key,
                account_id=issue.account_id,
                consumer_id=issue.consumer_id,
                observed_at=issue.opened_at,
                status_scope=intent.scope,
                enqueue=False,
            )
        elif intent.action == "retire_mismatch":
            assert issue.retired_at is not None
            await store._retire_issue_on(
                connection,
                issue_key=issue.issue_key,
                account_id=issue.account_id,
                at=issue.retired_at,
                status_scope=intent.scope,
                enqueue=False,
            )
        else:
            await store._dirty_issue(connection, issue, intent.scope, enqueue=False)


async def persist_replay_lifecycles_on(
    store: PgReportingLedgerStore, connection: Any, snapshot: ReportingStatusSnapshot
) -> None:
    """Persist derived historical occurrences without regressing later evidence.

    Captured source rows remain immutable. These are the same public lifecycle
    rows used by polling, including repairs for an old writer's interrupted
    status/issue pair. The enclosing account lock fences concurrent ingestion.
    """
    from adcp_reporting_storage.ledger.issue_events import record_issue_transition_on
    from adcp_reporting_storage.ledger.pg import _save_waiver_binding

    scopes = dict(snapshot.issue_scopes)
    for issue in sorted(snapshot.lifecycles, key=lambda i: (i.issue_key, i.generation)):
        inserted = await (
            await connection.execute(
                "INSERT INTO reporting_issue_lifecycle"
                " (account_id, issue_key, generation, issue_id, consumer_id, opened_at,"
                " issue_state, external_ref, retired_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)"
                " ON CONFLICT (account_id, issue_key, generation) DO NOTHING RETURNING 1",
                (
                    issue.account_id,
                    issue.issue_key,
                    issue.generation,
                    issue.issue_id,
                    issue.consumer_id,
                    issue.opened_at,
                    issue.issue_state,
                    issue.external_ref,
                    issue.retired_at,
                ),
            )
        ).fetchone()
        if inserted is not None:
            await record_issue_transition_on(
                connection, before_state=None, after=issue, clock=store._clock
            )
        await _save_waiver_binding(connection, issue)
        if issue.issue_state != "open":
            # The account lock is held, so the state read here is the one the
            # update below replaces.
            before = await (
                await connection.execute(
                    "SELECT issue_state FROM reporting_issue_lifecycle"
                    " WHERE account_id=%s AND issue_key=%s AND generation=%s",
                    (issue.account_id, issue.issue_key, issue.generation),
                )
            ).fetchone()
            moved = await (
                await connection.execute(
                    "UPDATE reporting_issue_lifecycle SET issue_state=%s, external_ref=%s,"
                    " retired_at=%s"
                    " WHERE account_id=%s AND issue_key=%s AND generation=%s"
                    " AND issue_state IN ('open','acknowledged') RETURNING 1",
                    (
                        issue.issue_state,
                        issue.external_ref,
                        issue.retired_at,
                        issue.account_id,
                        issue.issue_key,
                        issue.generation,
                    ),
                )
            ).fetchone()
            if moved is not None and before is not None:
                await record_issue_transition_on(
                    connection, before_state=before[0], after=issue, clock=store._clock
                )
        scope = scopes.get(issue.issue_id)
        if scope is not None:
            # Existing scope may already be more precise because a later source
            # transaction attached this occurrence. Historical replay retains it.
            row = await (
                await connection.execute(
                    "SELECT scope FROM reporting_issue_status_scopes"
                    " WHERE account_id=%s AND issue_id=%s",
                    (issue.account_id, issue.issue_id),
                )
            ).fetchone()
            if row is not None:
                from adcp.reporting.ledger.notification_models import (
                    decode_status_scope,
                    validate_scope_refinement,
                )

                old = decode_status_scope(row[0])
                try:
                    validate_scope_refinement(old, scope)
                except ReportingNotificationError:
                    validate_scope_refinement(scope, old)
                    scope = old
            await store._dirty_issue(connection, issue, scope, enqueue=False)


async def settle_snapshot_on(
    store: PgReportingLedgerStore,
    connection: Any,
    *,
    account_id: str,
    as_of: datetime | None = None,
) -> ReportingStatusSnapshot:
    from adcp_reporting_storage.outbox.pg import database_now

    at = as_of or await database_now(connection, store._clock)
    has_scope_storage = await store._issue_scope_storage_on(connection)
    for _ in range(3):
        snapshot, intents = await _planned_snapshot_on(
            connection, account_id=account_id, as_of=at, has_scope_storage=has_scope_storage
        )
        if not intents:
            return snapshot
        await apply_intents_on(store, connection, intents)
    raise ReportingNotificationError("status_lifecycle_did_not_converge")


async def read_settled_snapshot_on(
    store: PgReportingLedgerStore, connection: Any, *, account_id: str
) -> ReportingStatusSnapshot | None:
    """The account's snapshot when it is already settled, without writing.

    Returns ``None`` when lifecycle intents are still owed: persisting them
    allocates issue identities, which only :func:`settle_snapshot_on` may do
    under the account lock. Consumer-status ingestion, and every status-dirtying
    write of a notification-enabled ledger, settle lifecycle in their own
    transaction, so a committed boundary normally has nothing owed and a
    read-only snapshot transaction can answer without the account lock.
    """
    from adcp_reporting_storage.outbox.pg import database_now

    at = await database_now(connection, store._clock)
    has_scope_storage = await store._issue_scope_storage_on(connection)
    snapshot, intents = await _planned_snapshot_on(
        connection, account_id=account_id, as_of=at, has_scope_storage=has_scope_storage
    )
    return None if intents else snapshot


async def _planned_snapshot_on(
    connection: Any, *, account_id: str, as_of: datetime, has_scope_storage: bool
) -> tuple[ReportingStatusSnapshot, tuple[StatusLifecycleIntent, ...]]:
    snapshot = await read_snapshot_on(
        connection, account_id=account_id, as_of=as_of, include_issue_scopes=has_scope_storage
    )
    return await asyncio.to_thread(_plan_snapshot, snapshot, has_scope_storage)


def _plan_snapshot(
    snapshot: ReportingStatusSnapshot, has_scope_storage: bool
) -> tuple[ReportingStatusSnapshot, tuple[StatusLifecycleIntent, ...]]:
    if not has_scope_storage:
        # Pre-outbox Core schemas retain lifecycle but have no scope table.
        # Derive scope from authenticated status evidence for this read;
        # notification-enabled participants require durable scope storage.
        snapshot = apply_intents_to_snapshot(
            snapshot,
            tuple(i for i in lifecycle_intents(snapshot) if i.action == "refine_scope"),
        )
    return snapshot, lifecycle_intents(snapshot)
