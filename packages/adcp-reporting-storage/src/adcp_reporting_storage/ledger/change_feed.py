"""Host-facing reporting change feed (shared SDK persistence spec, sections 2.1 and 3.7).

``PgReportingLedgerStore(change_feed=True)`` appends one row to ``adcp_reporting_changes``
per committed obligation, revision, adjustment and retirement, in the transaction that
writes the record. The JavaScript SDK writes the same table, so a host reads one feed.

* **Every feed**, account-scoped or deployment-wide, orders by ``(xid, seq)`` and returns
  only changes whose transaction precedes every transaction still in flight
  (``xid < pg_snapshot_xmin(pg_current_snapshot())``), so a slow commit is never skipped.
  The order does not depend on the account lock, on the order a writer drew ``seq`` in, or
  on which lock key a writer took: a change with a lower ``seq`` and a higher ``xid`` that
  commits late is returned on a later page, after the cursor. A long-running transaction
  delays every feed; it never makes one lose a record.
* **Account cursors carry ``xid``.** A cursor from before that, which carries only ``seq``,
  is accepted and mapped to a position that skips nothing (see :func:`changes_after`).
* Cursors are opaque, versioned and stable across restarts, processes and SDKs. A cursor
  older than the retained history raises :class:`ReportingChangeCursorExpiredError`; the
  consumer then resynchronizes from ``list_current_revisions`` and resumes from the
  cursor that read returns. The horizon is read again after the page, so a prune that
  commits mid-read raises the same error (for a cursorless read too) instead of returning
  a page that skipped the pruned changes.
* A named consumer registered with ``save_feed_consumer_cursor`` holds back change pruning
  (and period retirement) until it has passed those changes in ``(xid, seq)`` order, up to
  ``max_feed_hold_days``
  after its last update, so a dead consumer cannot block retention indefinitely. Its
  checkpoint is forward-only within a feed scope; ``rewind=True`` replays deliberately and
  ``remove_feed_consumer`` unregisters it.

These are host APIs, not buyer surfaces. Buyers keep the protocol's ``changes_checkpoint``
and ``changes_after``, which project from ``reporting_ledger_changes`` until the shared
Core layout (persistence Stage 3).
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, NamedTuple

if TYPE_CHECKING:
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

__all__ = [
    "REPORTING_CHANGES_DDL_PATH",
    "ReportingChangeCursorExpiredError",
    "ReportingSnapshotStallV1",
    "ReportingChangeKindV1",
    "ReportingChangeRecordV1",
    "ReportingChangesPageV1",
    "changes_after",
    "decode_reporting_change_cursor_v1",
    "encode_reporting_change_cursor_v1",
    "is_legacy_account_change_cursor",
    "prune_changes",
    "remove_feed_consumer",
    "save_feed_consumer_cursor",
]

REPORTING_CHANGES_DDL_PATH = Path(__file__).with_name("reporting_changes.sql")

ReportingChangeKindV1 = Literal["obligation", "revision", "adjustment", "retirement"]
_KINDS = ("obligation", "revision", "adjustment", "retirement")
_CONSUMER_NAME = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_STALL_EVENT = "reporting_change_feed_snapshot_stalled"
_STALL_CHECK_EVENT = "reporting_change_feed_snapshot_check_failed"
_STALL_WARNING_INTERVAL_SECONDS = 60.0
_STALL_PROBE_INTERVAL_SECONDS = 60.0
_STALL_PROBE_SCOPE_LIMIT = 64
_STALL_PROBE_WAITING_LIMIT = 64
_STALL_PROBE_RESERVATION_SECONDS = 5.0
_STALL_COUNT_LIMIT = 1_000
_STALL_PROBE_DEADLINE_SECONDS = 0.25
_STALL_PROBE_CLEANUP_SECONDS = 0.05
_LOGGER = logging.getLogger(__name__)


def _warn(event: str, details: dict[str, Any], *, exc_info: bool = False) -> None:
    try:
        _LOGGER.warning(event, extra=details, exc_info=exc_info)
    except Exception:
        return


def _emit_metric(callback: Callable[[dict[str, str]], None], event: str) -> None:
    try:
        callback({"name": event})
    except Exception:
        return


def _consume_probe_result(task: asyncio.Task[Any]) -> None:
    if not task.cancelled():
        task.exception()


def _discard_probe_connection(connection: Any) -> None:
    connection.pgconn.finish()


def _snapshot_probe_order(
    scope: tuple[str | None, tuple[ReportingChangeKindV1, ...] | None],
) -> bytes:
    return json.dumps([scope[0], scope[1]], ensure_ascii=False, separators=(",", ":")).encode()


def _record_snapshot_probe_waiter(
    store: PgReportingLedgerStore,
    scope: tuple[str | None, tuple[ReportingChangeKindV1, ...] | None],
) -> None:
    order = _snapshot_probe_order(scope)
    cursor = store._snapshot_stall_probe_overflow_cursor
    candidates = (
        store._snapshot_stall_probe_overflow_above
        if cursor is None or order > cursor
        else store._snapshot_stall_probe_overflow_wrap
    )
    if scope in candidates:
        return
    if len(candidates) < _STALL_PROBE_SCOPE_LIMIT:
        candidates[scope] = order
        return
    largest = max(candidates, key=candidates.__getitem__)
    if order < candidates[largest]:
        del candidates[largest]
        candidates[scope] = order


def _advance_snapshot_probe_overflow(store: PgReportingLedgerStore, now: float) -> None:
    ready_at = store._snapshot_stall_probe_overflow_next_at
    if ready_at is None or now < ready_at:
        return
    candidates = (
        store._snapshot_stall_probe_overflow_above or store._snapshot_stall_probe_overflow_wrap
    )
    if not candidates:
        store._snapshot_stall_probe_overflow_next_at = None
        store._snapshot_stall_probe_overflow_cursor = None
        return
    selected = sorted(candidates, key=candidates.__getitem__)
    store._snapshot_stall_probe_overflow_cursor = candidates[selected[-1]]
    store._snapshot_stall_probe_overflow_targets = dict.fromkeys(selected)
    store._snapshot_stall_probe_overflow_above.clear()
    store._snapshot_stall_probe_overflow_wrap.clear()
    store._snapshot_stall_probe_overflow_next_at = now + _STALL_PROBE_INTERVAL_SECONDS


def _reserve_snapshot_probe(
    store: PgReportingLedgerStore,
    scope: tuple[str | None, tuple[ReportingChangeKindV1, ...] | None],
) -> bool:
    slots = store._snapshot_stall_probe_scopes
    waiting = store._snapshot_stall_probe_waiting
    reservations = store._snapshot_stall_probe_reservations
    now = time.monotonic()
    expired = [key for key, ready_at in slots.items() if ready_at is not None and ready_at <= now]
    for key in expired:
        del slots[key]
    expired_reservations = [key for key, ready_at in reservations.items() if ready_at <= now]
    for key in expired_reservations:
        del reservations[key]
    if not store._snapshot_stall_probe_overflow_targets:
        _advance_snapshot_probe_overflow(store, now)
    for target in tuple(store._snapshot_stall_probe_overflow_targets):
        if target in slots:
            del store._snapshot_stall_probe_overflow_targets[target]
        elif target in reservations:
            reservations[target] = max(
                reservations[target],
                now + _STALL_PROBE_INTERVAL_SECONDS + _STALL_PROBE_RESERVATION_SECONDS,
            )
            del store._snapshot_stall_probe_overflow_targets[target]
        elif len(slots) + len(reservations) < _STALL_PROBE_SCOPE_LIMIT:
            reservations[target] = (
                now + _STALL_PROBE_INTERVAL_SECONDS + _STALL_PROBE_RESERVATION_SECONDS
            )
            waiting.pop(target, None)
            del store._snapshot_stall_probe_overflow_targets[target]
        else:
            break
    while waiting and len(slots) + len(reservations) < _STALL_PROBE_SCOPE_LIMIT:
        key = next(iter(waiting))
        del waiting[key]
        reservations[key] = now + _STALL_PROBE_RESERVATION_SECONDS
    if scope in reservations:
        del reservations[scope]
        slots[scope] = None
        return True
    if scope in slots:
        return False
    if len(slots) + len(reservations) < _STALL_PROBE_SCOPE_LIMIT:
        slots[scope] = None
        return True
    if scope not in waiting and len(waiting) < _STALL_PROBE_WAITING_LIMIT:
        waiting[scope] = None
    if store._snapshot_stall_probe_overflow_next_at is not None:
        _record_snapshot_probe_waiter(store, scope)
    elif scope not in waiting:
        store._snapshot_stall_probe_overflow_next_at = now + _STALL_PROBE_INTERVAL_SECONDS
        for key in waiting:
            _record_snapshot_probe_waiter(store, key)
        _record_snapshot_probe_waiter(store, scope)
    return False


def _complete_snapshot_probe(
    store: PgReportingLedgerStore,
    scope: tuple[str | None, tuple[ReportingChangeKindV1, ...] | None],
) -> None:
    store._snapshot_stall_probe_scopes[scope] = time.monotonic() + _STALL_PROBE_INTERVAL_SECONDS


@dataclass(frozen=True, slots=True)
class ReportingChangeRecordV1:
    kind: ReportingChangeKindV1
    record_id: str
    reporting_obligation_id: str
    account_id: str
    #: RFC 3339 UTC with six fractional digits, from the committing database's clock.
    recorded_at: str


@dataclass(frozen=True, slots=True)
class ReportingChangesPageV1:
    records: tuple[ReportingChangeRecordV1, ...]
    #: Pass back to resume. Always present; equal to the input when nothing new committed.
    cursor: str
    stalled_by_snapshot: ReportingSnapshotStallV1 | None = None


@dataclass(frozen=True, slots=True)
class ReportingSnapshotStallV1:
    xmin: str
    xmin_age: int
    withheld_count: int
    oldest_withheld_age_seconds: float
    withheld_count_at_least: bool = False
    holding_transaction_age_seconds: float | None = None
    backend_xid: str | None = None
    backend_xmin: str | None = None
    xact_start: str | None = None


class ReportingChangeCursorExpiredError(RuntimeError):
    """A change cursor is older than the retained change history.

    Resynchronize from ``list_current_revisions`` and resume from the cursor it returns.
    """

    code = "CURSOR_EXPIRED"

    def __init__(self) -> None:
        super().__init__(
            "Reporting change cursor is older than the retained change history; "
            "resynchronize from current revisions"
        )


_INT64_MAX = 2**63 - 1
_UINT64_MAX = 2**64 - 1


def _fits_unsigned(value: object, maximum: int) -> bool:
    """A decimal string PostgreSQL's ``bigint`` / ``xid8`` cast would accept.

    A value it would reject must fail as ``ValueError`` here, not as a raw database error
    mid-query. ASCII digits only: ``\\d`` also matches other scripts' digits, which ``int``
    accepts and the database cast does not.
    """
    return (
        isinstance(value, str)
        and re.fullmatch(r"[0-9]{1,20}", value) is not None
        and int(value) <= maximum
    )


def encode_reporting_change_cursor_v1(
    *, account: str | None, seq: str, xid: str | None = None
) -> str:
    """Encode a cursor. Every cursor carries ``xid``; only a seq-only account cursor omits it.

    Omitting ``xid`` for an account is how a cursor from before the account feed ordered by
    ``(xid, seq)`` is spelled; :func:`changes_after` maps one to a position that skips nothing.
    """
    cursor: dict[str, Any] = {"v": 1, "account": account, "seq": seq}
    if account is None or xid is not None:
        cursor["xid"] = xid
    raw = json.dumps(cursor, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def decode_reporting_change_cursor_v1(value: str, account: str | None) -> dict[str, Any]:
    """Decode and validate a cursor for the feed it names (``account`` or deployment-wide)."""
    try:
        padded = value + "=" * (-len(value) % 4)
        parsed = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except (ValueError, binascii.Error, UnicodeError):
        raise ValueError("change cursor is malformed") from None
    if (
        not isinstance(parsed, dict)
        or parsed.get("v") != 1
        or parsed.get("account") != account
        or not _fits_unsigned(parsed.get("seq"), _INT64_MAX)
        or (
            account is None
            if "xid" not in parsed
            else not _fits_unsigned(parsed["xid"], _UINT64_MAX)
        )
    ):
        raise ValueError("change cursor does not belong to this feed")
    return parsed


def is_legacy_account_change_cursor(cursor: dict[str, Any]) -> bool:
    """True for an account cursor issued before account feeds ordered by ``(xid, seq)``.

    It carries a ``seq`` and no ``xid``. :func:`changes_after` accepts it and maps it to a
    position that cannot skip a change.
    """
    return cursor.get("account") is not None and "xid" not in cursor


def _positive(value: int, name: str, maximum: int) -> None:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"{name} must be between 1 and {maximum}")


def _require_feed(store: PgReportingLedgerStore) -> None:
    if not store._change_feed:
        raise ValueError("this operation requires the store change_feed option")


def feed_consumer_behind_change(consumer: str, change: str) -> str:
    """SQL condition: the registered consumer row has not yet passed the change row.

    In the consumer's own feed order: every consumer reads ``(xid, seq)`` order, an account
    consumer only within its account. A row saved before account feeds carried an ``xid`` has
    a NULL ``cursor_xid`` and holds by ``seq`` until the consumer saves its next cursor.
    Shared by change pruning, period retirement and anything else that honours consumer holds.
    """
    return (
        f"(({consumer}.account_id IS NULL OR {consumer}.account_id = {change}.account_id)"
        f" AND CASE WHEN {consumer}.cursor_xid IS NULL"
        f" THEN {change}.seq > {consumer}.cursor_seq"
        f" ELSE ({change}.xid, {change}.seq) > ({consumer}.cursor_xid, {consumer}.cursor_seq)"
        " END)"
    )


def _page_query(*, account: bool) -> str:
    """The change page query for an account feed or the deployment feed.

    Both feeds order by ``(xid, seq)`` and stop below the reading snapshot's ``xmin``. Every
    change with a higher ``xid`` than a returned one either committed before it or is not
    returned yet, so a cursor never passes a change that commits late, with no assumption about
    the lock a writer took or the order it drew ``seq`` in. The account scan is served by the
    ``(account_id, xid, seq)`` index, in order.

    Every column is qualified with the table alias, in the projection and in ORDER BY.
    ``seq::text`` is *named* ``seq``, and PostgreSQL resolves a bare ORDER BY name to the output
    column first, so ``ORDER BY seq`` would sort 100 before 95 as text and a page boundary would
    silently skip changes. ``change.seq`` always means the bigint column.
    """
    columns = (
        "change.seq::text AS cursor_seq, change.xid::text AS cursor_xid, change.account_id,"
        " change.record_kind, change.record_id, change.obligation_id,"
        " to_char(change.recorded_at AT TIME ZONE 'UTC',"
        ' \'YYYY-MM-DD"T"HH24:MI:SS.US"Z"\')'
    )
    scope = " change.account_id = %s AND" if account else ""
    return (
        f"SELECT {columns} FROM adcp_reporting_changes change"  # noqa: S608  # nosec B608
        f" WHERE{scope} (change.xid, change.seq) > (%s::text::xid8, %s::bigint)"
        " AND change.xid < pg_snapshot_xmin(pg_current_snapshot())"
        " AND (%s::text[] IS NULL OR change.record_kind = ANY(%s::text[]))"
        " ORDER BY change.xid, change.seq LIMIT %s"
    )


class _Horizon(NamedTuple):
    xid: str
    #: The ``seq`` of the highest ``(xid, seq)`` pruned.
    seq: str
    #: The highest ``seq`` pruned whatever its ``xid``: the exact check for a seq-only cursor.
    max_seq: str


async def _read_horizon(connection: Any, account_id: str | None) -> _Horizon:
    """The pruned horizon in this feed's own order."""
    if account_id is not None:
        row = await (
            await connection.execute(
                "SELECT pruned_through_xid::text, pruned_through_xid_seq::text,"
                " pruned_through_seq::text FROM adcp_reporting_change_account_horizon"
                " WHERE account_id = %s",
                (account_id,),
            )
        ).fetchone()
    else:
        row = await (
            await connection.execute(
                "SELECT pruned_through_xid::text, pruned_through_seq::text,"
                " pruned_through_seq::text FROM adcp_reporting_change_horizon WHERE singleton"
            )
        ).fetchone()
    return _Horizon(*row) if row else _Horizon("0", "0", "0")


def _assert_retained(position: tuple[str | None, str], horizon: _Horizon) -> None:
    """Raise unless ``position`` ``(xid, seq)`` is at or past the pruned ``horizon``.

    A position without an ``xid`` is a seq-only account cursor, checked against the highest
    ``seq`` ever pruned: a tuple compare would miss a pruned change with a higher ``seq`` and
    a lower ``xid``.
    """
    xid, seq = position
    behind = (
        int(horizon.max_seq) > int(seq)
        if xid is None
        else (int(horizon.xid), int(horizon.seq)) > (int(xid), int(seq))
    )
    if behind:
        raise ReportingChangeCursorExpiredError()


async def _legacy_account_cursor_xid(connection: Any, account_id: str, seq: str) -> str:
    """Map a seq-only account cursor to a transaction id that cannot skip a change.

    Every change after the cursor's ``seq`` has an ``xid`` at or above both the oldest such
    change that is visible now and the reading snapshot's ``xmin`` (a change that is not
    visible yet belongs to a transaction that was in flight, or started after the snapshot,
    whose id is at or above ``xmin``), so the position ``(xid, seq)`` below the smaller of the
    two hands them all out.
    """
    row = await (
        await connection.execute(
            "SELECT LEAST("
            " pg_snapshot_xmin(pg_current_snapshot()),"
            " COALESCE((SELECT change.xid FROM adcp_reporting_changes change"
            "   WHERE change.account_id = %s AND change.seq > %s::bigint"
            "   ORDER BY change.xid LIMIT 1), pg_snapshot_xmin(pg_current_snapshot())))::text",
            (account_id, seq),
        )
    ).fetchone()
    return str(row[0])


async def _snapshot_stall(
    connection: Any,
    *,
    account_id: str | None,
    position_xid: str,
    position_seq: str,
    kinds: list[ReportingChangeKindV1] | None,
) -> ReportingSnapshotStallV1 | None:
    from psycopg import sql

    scope = sql.SQL("change.account_id = %s AND ") if account_id is not None else sql.SQL("")
    params: tuple[Any, ...] = (account_id,) if account_id is not None else ()
    snapshot = await (
        await connection.execute(
            "SELECT pg_snapshot_xmin(pg_current_snapshot())::text,"
            " pg_snapshot_xmax(pg_current_snapshot())::text"
        )
    ).fetchone()
    xmin = str(snapshot[0])
    oldest = await (
        await connection.execute(
            sql.SQL(
                "SELECT EXTRACT(EPOCH FROM clock_timestamp() - change.recorded_at)"
                " FROM adcp_reporting_changes change"
                " WHERE {}(change.xid, change.seq) > (%s::text::xid8, %s::bigint)"
                " AND change.xid >= %s::text::xid8"
                " AND (%s::text[] IS NULL OR change.record_kind = ANY(%s::text[]))"
                " ORDER BY change.seq LIMIT 1"
            ).format(scope),
            (*params, position_xid, position_seq, xmin, kinds, kinds),
        )
    ).fetchone()
    if oldest is None:
        return None
    counted = await (
        await connection.execute(
            sql.SQL(
                "SELECT count(*) FROM (SELECT 1 FROM adcp_reporting_changes change"
                " WHERE {}(change.xid, change.seq) > (%s::text::xid8, %s::bigint)"
                " AND change.xid >= %s::text::xid8"
                " AND (%s::text[] IS NULL OR change.record_kind = ANY(%s::text[]))"
                " LIMIT %s) bounded"
            ).format(scope),
            (*params, position_xid, position_seq, xmin, kinds, kinds, _STALL_COUNT_LIMIT),
        )
    ).fetchone()
    withheld_count = int(counted[0])
    withheld_count_at_least = withheld_count == _STALL_COUNT_LIMIT
    xmin_low = str(int(xmin) % 2**32)
    from psycopg.errors import InsufficientPrivilege

    try:
        async with connection.transaction():
            holder = await (
                await connection.execute(
                    "SELECT backend_xid::text, backend_xmin::text, xact_start,"
                    " EXTRACT(EPOCH FROM clock_timestamp() - xact_start)"
                    " FROM pg_stat_activity"
                    " WHERE pid <> pg_backend_pid()"
                    " AND (backend_xid::text = %s OR backend_xmin::text = %s)"
                    " ORDER BY xact_start NULLS LAST LIMIT 1",
                    (xmin_low, xmin_low),
                )
            ).fetchone()
    except InsufficientPrivilege:
        holder = None
    return ReportingSnapshotStallV1(
        xmin=xmin,
        xmin_age=max(0, int(snapshot[1]) - int(xmin)),
        withheld_count=withheld_count,
        withheld_count_at_least=withheld_count_at_least,
        oldest_withheld_age_seconds=max(0.0, float(oldest[0])),
        backend_xid=str(holder[0]) if holder and holder[0] is not None else None,
        backend_xmin=str(holder[1]) if holder and holder[1] is not None else None,
        xact_start=holder[2].isoformat() if holder and holder[2] is not None else None,
        holding_transaction_age_seconds=(
            float(holder[3]) if holder and holder[3] is not None else None
        ),
    )


async def _probe_snapshot_stall(
    connection: Any,
    *,
    account_id: str | None,
    position_xid: str,
    position_seq: str,
    kinds: list[ReportingChangeKindV1] | None,
) -> ReportingSnapshotStallV1 | None:
    async with connection.transaction():
        await connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        await connection.execute("SET LOCAL statement_timeout = '100ms'")
        return await _snapshot_stall(
            connection,
            account_id=account_id,
            position_xid=position_xid,
            position_seq=position_seq,
            kinds=kinds,
        )


async def _bounded_snapshot_stall(
    connection: Any,
    *,
    account_id: str | None,
    position_xid: str,
    position_seq: str,
    kinds: list[ReportingChangeKindV1] | None,
) -> ReportingSnapshotStallV1 | None:
    deadline = asyncio.get_running_loop().time() + _STALL_PROBE_DEADLINE_SECONDS
    probe = asyncio.create_task(
        _probe_snapshot_stall(
            connection,
            account_id=account_id,
            position_xid=position_xid,
            position_seq=position_seq,
            kinds=kinds,
        )
    )
    try:
        done, _ = await asyncio.wait(
            {probe},
            timeout=max(
                0.0,
                deadline - asyncio.get_running_loop().time() - _STALL_PROBE_CLEANUP_SECONDS,
            ),
        )
    except BaseException:
        probe.cancel()
        probe.add_done_callback(_consume_probe_result)
        _discard_probe_connection(connection)
        raise
    if not done:
        probe.cancel()
        probe.add_done_callback(_consume_probe_result)
        _discard_probe_connection(connection)
        raise TimeoutError("snapshot stall probe exceeded its deadline")
    try:
        return probe.result()
    except BaseException:
        _discard_probe_connection(connection)
        raise


async def changes_after(
    store: PgReportingLedgerStore,
    *,
    cursor: str | None = None,
    account_id: str | None = None,
    kinds: Sequence[ReportingChangeKindV1] | None = None,
    limit: int = 500,
) -> ReportingChangesPageV1:
    """Read the host change feed. Omit ``cursor`` to start at the oldest retained change.

    Every feed, account-scoped or deployment-wide, orders by ``(xid, seq)`` and returns only
    changes whose transaction precedes every transaction still in flight, so no commit is ever
    skipped and the order does not depend on the account lock. An empty page can therefore
    mean caught up or held back by an older open transaction (``xmin`` is cluster-wide).

    An account cursor issued before account feeds carried an ``xid`` holds only a ``seq``. It
    is accepted and mapped to a position that cannot skip a change: the lowest transaction id
    any change after its ``seq`` could have (the smaller of the oldest such change's ``xid``
    and the reading snapshot's ``xmin``). That can hand out a few changes the consumer already
    read, those with a lower ``seq`` and a higher ``xid``, so consumers must treat redelivery
    as normal. The page returns a cursor in the new format, even when it is empty. A seq-only
    cursor raises ``CURSOR_EXPIRED`` when any change with a higher ``seq`` was pruned.

    Raises :class:`ReportingChangeCursorExpiredError` (``code == "CURSOR_EXPIRED"``) when the
    starting position is older than the retained history. A read **without** a ``cursor`` can
    raise it too: the pruned horizon is read again after the page, so a prune that commits
    mid-read rejects the page instead of returning one that silently skips the pruned changes.
    Retrying starts from the new, later horizon.
    """
    _require_feed(store)
    _positive(limit, "limit", 10_000)
    if kinds is not None and any(kind not in _KINDS for kind in kinds):
        raise ValueError("unknown change kind")
    decoded = decode_reporting_change_cursor_v1(cursor, account_id) if cursor is not None else None
    legacy = decoded is not None and is_legacy_account_change_cursor(decoded)
    selected = list(kinds) if kinds else None
    async with store._pool.connection() as connection:
        # The pruned horizon in this feed's own order. A supplied cursor below it may have
        # missed a pruned change and fails closed; a consumer with no cursor begins at it.
        horizon = await _read_horizon(connection, account_id)
        checked: tuple[str | None, str] | None = None
        if decoded is not None:
            checked = (decoded.get("xid"), decoded["seq"])
            _assert_retained(checked, horizon)
            position_seq = decoded["seq"]
            position_xid = (
                await _legacy_account_cursor_xid(connection, account_id, position_seq)
                if legacy and account_id is not None
                else decoded["xid"]
            )
        else:
            position_xid, position_seq = horizon.xid, horizon.seq
        query = _page_query(account=account_id is not None)
        scope: tuple[Any, ...] = (account_id,) if account_id is not None else ()
        rows = await (
            await connection.execute(
                query, (*scope, position_xid, position_seq, selected, selected, limit)
            )
        ).fetchall()
        # Pruning can commit between the horizon read and the page read, and a prune deletes rows
        # and advances the horizon in one transaction. Read the horizon again, as a new statement
        # after the page, and compare it with the position this page started from: a page read
        # after such a prune lacks the pruned changes, and handing out a cursor past them would
        # skip them silently. This covers a read with no cursor too. Retrying starts from the
        # new, later horizon. A prune that commits after this read cannot have affected the page.
        _assert_retained(
            checked or (position_xid, position_seq), await _read_horizon(connection, account_id)
        )
        await connection.commit()
        records = tuple(
            ReportingChangeRecordV1(row[3], row[4], row[5], row[2], row[6]) for row in rows
        )
        if rows:
            last = rows[-1]
            next_cursor = encode_reporting_change_cursor_v1(
                account=account_id, seq=last[0], xid=last[1]
            )
        elif cursor is not None and not legacy:
            next_cursor = cursor
        else:
            # A seq-only cursor is replaced by its mapped position even on an empty page, so the
            # consumer saves a cursor in the new format.
            next_cursor = encode_reporting_change_cursor_v1(
                account=account_id, seq=position_seq, xid=position_xid
            )
        page = ReportingChangesPageV1(records, next_cursor)
        stall = None
        probe_scope = (account_id, tuple(sorted(set(selected))) if selected else None)
        if len(rows) < limit and _reserve_snapshot_probe(store, probe_scope):
            try:
                try:
                    stall = await _bounded_snapshot_stall(
                        connection,
                        account_id=account_id,
                        position_xid=position_xid,
                        position_seq=position_seq,
                        kinds=selected,
                    )
                finally:
                    _complete_snapshot_probe(store, probe_scope)
            except Exception:
                now = time.monotonic()
                if (
                    now - store._last_snapshot_stall_check_warning
                    >= _STALL_WARNING_INTERVAL_SECONDS
                ):
                    store._last_snapshot_stall_check_warning = now
                    _warn(_STALL_CHECK_EVENT, {}, exc_info=True)
    if stall is not None:
        now = time.monotonic()
        hold_age = (
            stall.holding_transaction_age_seconds
            if stall.holding_transaction_age_seconds is not None
            else stall.oldest_withheld_age_seconds
        )
        if (
            hold_age * 1000 >= store._snapshot_stall_threshold_milliseconds
            and now - store._last_snapshot_stall_warning
            >= max(
                store._snapshot_stall_threshold_milliseconds / 1000, _STALL_WARNING_INTERVAL_SECONDS
            )
        ):
            store._last_snapshot_stall_warning = now
            _warn(
                _STALL_EVENT,
                {
                    "xmin": stall.xmin,
                    "xmin_age": stall.xmin_age,
                    "withheld_count": stall.withheld_count,
                    "withheld_count_at_least": stall.withheld_count_at_least,
                    "oldest_withheld_age_seconds": stall.oldest_withheld_age_seconds,
                    "holding_transaction_age_seconds": stall.holding_transaction_age_seconds,
                    "backend_xid": stall.backend_xid,
                    "backend_xmin": stall.backend_xmin,
                    "xact_start": stall.xact_start,
                },
            )
            if store._on_snapshot_stall_metric is not None:
                _emit_metric(store._on_snapshot_stall_metric, _STALL_EVENT)
    return ReportingChangesPageV1(page.records, page.cursor, stall)


async def save_feed_consumer_cursor(
    store: PgReportingLedgerStore,
    name: str,
    cursor: str,
    *,
    refresh_unchanged: bool = True,
    rewind: bool = False,
) -> bool:
    """Record a named durable consumer's position in its own feed order.

    A registered consumer holds back change pruning and period retirement until it has
    passed those changes, until ``max_feed_hold_days`` after its last update.

    Checkpoints are forward-only within a feed scope: a cursor behind the saved one is
    ignored, so a delayed or repeated acknowledgment cannot pull the retention hold back or
    make the consumer reprocess changes. Every consumer compares ``(xid, seq)``. Returns
    ``True`` when the checkpoint was written and
    ``False`` when it was ignored (behind the saved position, or equal with
    ``refresh_unchanged=False``).

    To rewind a consumer deliberately, for example to replay changes, pass ``rewind=True``:
    the saved position and retention hold then move to ``cursor`` and the write always
    applies. The cursor is not checked against the retention horizon, so it must still be
    inside the retained history or the next read raises
    :class:`ReportingChangeCursorExpiredError`. Any change of ``account_id`` (account to
    deployment, deployment to account, or between accounts) replaces the position. The scope
    is read from the cursor itself, so pass only cursors your own code obtained from
    :func:`changes_after`, never ones supplied by an untrusted caller.

    ``refresh_unchanged=False`` recovers an acknowledgment without renewing the retention
    hold when its position has not advanced.

    A seq-only account cursor (from before account feeds carried an ``xid``) is mapped to the
    position :func:`changes_after` would read it from, so the hold sits below every unread
    change. A consumer row saved before that upgrade has a NULL ``cursor_xid`` and holds by
    ``seq`` until its next save; a cursor in the new format replaces it unless its ``seq`` is
    behind.
    """
    _require_feed(store)
    if not isinstance(name, str) or not _CONSUMER_NAME.match(name):
        raise ValueError("feed consumer name is invalid")
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        account = json.loads(base64.urlsafe_b64decode(padded.encode("ascii"))).get("account")
    except (ValueError, binascii.Error, UnicodeError, AttributeError):
        raise ValueError("feed consumer cursor is invalid") from None
    if account is not None and not isinstance(account, str):
        raise ValueError("feed consumer cursor is invalid")
    decoded = decode_reporting_change_cursor_v1(cursor, account)
    # One atomic upsert: the WHERE of DO UPDATE is re-evaluated against the latest committed
    # row version under the row lock, so concurrent writers cannot interleave a stale position
    # over a newer one. No row is returned when the update is skipped. Forward-only in
    # (xid, seq) order for every scope. A row saved before account feeds carried an xid (NULL
    # cursor_xid) has only a seq to compare: a cursor in the new format replaces it unless its
    # seq is behind.
    async with store._pool.connection() as connection:
        xid = (
            await _legacy_account_cursor_xid(connection, account, decoded["seq"])
            if account is not None and is_legacy_account_change_cursor(decoded)
            else decoded["xid"]
        )
        result = await connection.execute(
            "INSERT INTO adcp_reporting_feed_consumers"
            " (consumer_name, account_id, cursor_xid, cursor_seq)"
            " VALUES (%(name)s, %(account)s, %(xid)s::text::xid8, %(seq)s::bigint)"
            " ON CONFLICT (consumer_name) DO UPDATE"
            "   SET account_id = EXCLUDED.account_id, cursor_xid = EXCLUDED.cursor_xid,"
            "       cursor_seq = EXCLUDED.cursor_seq, updated_at = clock_timestamp()"
            " WHERE %(rewind)s::boolean"
            "    OR adcp_reporting_feed_consumers.account_id IS DISTINCT FROM EXCLUDED.account_id"
            "    OR (adcp_reporting_feed_consumers.cursor_xid IS NULL"
            "        AND adcp_reporting_feed_consumers.cursor_seq <= EXCLUDED.cursor_seq)"
            "    OR (adcp_reporting_feed_consumers.cursor_xid,"
            "        adcp_reporting_feed_consumers.cursor_seq)"
            "       < (EXCLUDED.cursor_xid, EXCLUDED.cursor_seq)"
            "    OR (%(refresh)s::boolean AND"
            "        (adcp_reporting_feed_consumers.cursor_xid,"
            "         adcp_reporting_feed_consumers.cursor_seq)"
            "        = (EXCLUDED.cursor_xid, EXCLUDED.cursor_seq))"
            " RETURNING consumer_name",
            {
                "name": name,
                "account": account,
                "xid": xid,
                "seq": decoded["seq"],
                "refresh": refresh_unchanged,
                "rewind": rewind,
            },
        )
        return await result.fetchone() is not None


async def remove_feed_consumer(store: PgReportingLedgerStore, name: str) -> bool:
    """Unregister a durable consumer so it stops holding back pruning and period retention.

    Returns ``True`` when a registration was removed. Saving a cursor under the same name
    registers it again.
    """
    _require_feed(store)
    if not isinstance(name, str) or not _CONSUMER_NAME.match(name):
        raise ValueError("feed consumer name is invalid")
    async with store._pool.connection() as connection:
        result = await connection.execute(
            "DELETE FROM adcp_reporting_feed_consumers WHERE consumer_name = %s"
            " RETURNING consumer_name",
            (name,),
        )
        return await result.fetchone() is not None


async def prune_changes(
    store: PgReportingLedgerStore,
    *,
    change_retention_days: int = 30,
    max_feed_hold_days: int = 7,
    limit: int = 10_000,
) -> int:
    """Delete change rows past retention that every live consumer has passed.

    A consumer updated within ``max_feed_hold_days`` holds back every change it has not
    passed, in its own feed order. The horizons advance in the same transaction, so a
    cursor that missed a pruned change always fails closed. Returns the rows deleted.
    """
    _require_feed(store)
    _positive(change_retention_days, "change_retention_days", 36_500)
    _positive(max_feed_hold_days, "max_feed_hold_days", 36_500)
    _positive(limit, "limit", 1_000_000)
    async with store._pool.connection() as connection, connection.transaction():
        victims = await (
            await connection.execute(
                "WITH victims AS ("  # noqa: S608  # nosec B608
                " SELECT change.seq FROM adcp_reporting_changes change"
                "  WHERE change.recorded_at < clock_timestamp() - (%s::integer * INTERVAL '1 day')"
                "    AND NOT EXISTS (SELECT 1 FROM adcp_reporting_feed_consumers consumer"
                "      WHERE consumer.updated_at >"
                "            clock_timestamp() - (%s::integer * INTERVAL '1 day')"
                f"        AND {feed_consumer_behind_change('consumer', 'change')})"
                # Victims in (xid, seq) order, so a batch cut by the limit leaves nothing
                # retained below the per-account (xid, seq) horizon recorded below.
                "  ORDER BY change.xid, change.seq LIMIT %s)"
                " DELETE FROM adcp_reporting_changes change USING victims"
                "  WHERE change.seq = victims.seq"
                " RETURNING change.seq::text, change.xid::text, change.account_id",
                (change_retention_days, max_feed_hold_days, limit),
            )
        ).fetchall()
        if not victims:
            return 0
        highest = max(victims, key=lambda row: (int(row[1]), int(row[0])))
        await connection.execute(
            "UPDATE adcp_reporting_change_horizon"
            " SET (pruned_through_xid, pruned_through_seq) = (%s::text::xid8, %s::bigint)"
            " WHERE singleton AND (%s::text::xid8, %s::bigint) >"
            "       (pruned_through_xid, pruned_through_seq)",
            (highest[1], highest[0], highest[1], highest[0]),
        )
        # Per account: the highest (xid, seq) pruned, which a cursor is compared with, and the
        # highest seq pruned whatever its xid, which is the exact check for a seq-only cursor.
        per_account: dict[str, tuple[int, int, int]] = {}
        for seq_text, xid_text, account in victims:
            seq, xid = int(seq_text), int(xid_text)
            top_xid, top_seq, max_seq = per_account.get(account, (xid, seq, seq))
            if (xid, seq) > (top_xid, top_seq):
                top_xid, top_seq = xid, seq
            per_account[account] = (top_xid, top_seq, max(max_seq, seq))
        for account, (top_xid, top_seq, max_seq) in per_account.items():
            await connection.execute(
                "INSERT INTO adcp_reporting_change_account_horizon AS horizon"
                " (account_id, pruned_through_seq, pruned_through_xid, pruned_through_xid_seq)"
                " VALUES (%(account)s, %(max_seq)s::bigint, %(xid)s::text::xid8,"
                " %(xid_seq)s::bigint)"
                " ON CONFLICT (account_id) DO UPDATE"
                "   SET pruned_through_seq = GREATEST(horizon.pruned_through_seq,"
                "                                     EXCLUDED.pruned_through_seq),"
                "       pruned_through_xid = CASE"
                "         WHEN (EXCLUDED.pruned_through_xid, EXCLUDED.pruned_through_xid_seq)"
                "              > (horizon.pruned_through_xid, horizon.pruned_through_xid_seq)"
                "         THEN EXCLUDED.pruned_through_xid ELSE horizon.pruned_through_xid END,"
                "       pruned_through_xid_seq = CASE"
                "         WHEN (EXCLUDED.pruned_through_xid, EXCLUDED.pruned_through_xid_seq)"
                "              > (horizon.pruned_through_xid, horizon.pruned_through_xid_seq)"
                "         THEN EXCLUDED.pruned_through_xid_seq"
                "         ELSE horizon.pruned_through_xid_seq END",
                {
                    "account": account,
                    "max_seq": str(max_seq),
                    "xid": str(top_xid),
                    "xid_seq": str(top_seq),
                },
            )
        return len(victims)
