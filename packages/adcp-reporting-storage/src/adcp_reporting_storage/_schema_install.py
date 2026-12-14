"""Boot-time schema installation that takes no relation lock when nothing is missing.

Every ``create_schema()`` of the ledger family runs the same idempotent DDL
files on each boot. On PostgreSQL even a no-op ``CREATE INDEX IF NOT EXISTS``
or ``ALTER TABLE ... ADD COLUMN IF NOT EXISTS`` locks its table first (SHARE
and ACCESS EXCLUSIVE). A boot beside running workers therefore joined their
lock graph, and since the DDL reached the ledger tables before the status
tables, it deadlocked with any worker that holds status rows and then reads the
ledger.

**Lock order.** Every reporting transaction takes its locks in this order, and
the code that takes them says so:

1. the schema advisory lock ``adcp.reporting.schema`` (installers, ``python -m
   adcp migrate``, empty-ledger replacement);
2. the account advisory lock ``adcp.reporting:{account_id}`` (account writers,
   ``PgReportingLedgerStore._lock_account``);
3. the status tables (:data:`STATUS_TABLES`): ``_lock_account`` locks the
   account's status rows ``FOR UPDATE`` before it touches anything else, and a
   status baseline or projection then writes them;
4. every other reporting table, by name: the ledger evidence those
   transactions read and write after the status rows.

Installers keep it in two steps:

* **Nothing missing, no DDL lock.** Under the schema lock in SHARE mode (which
  no worker takes, so it never waits on or blocks one, but which waits out an
  installer, migration or replacement in progress), :func:`schema_installed`
  reads the catalog. It compares an exact fingerprint of every object the installer's
  DDL defines (each table with all its columns, constraints, indexes and
  triggers, each function, view and sequence) with the fingerprint a fresh
  install of the same DDL produces, bundled in ``ledger/install_surfaces.json``.
  When they are equal the DDL would change nothing, so it does not run and no
  table lock beyond the ACCESS SHARE of reading definitions is requested. Any
  difference (a missing or altered object, an extra index on an owned table, an
  expanded ledger, an older release's catalog) takes the second step, which is
  what every boot did before.
* **Something missing: all locks first, bounded.** Under the schema lock,
  :func:`lock_reporting_tables` takes ACCESS EXCLUSIVE on every existing
  reporting table, status tables first, before any DDL runs, so the DDL never
  waits while it holds a lock. The whole acquisition is bounded to half of
  ``deadlock_timeout``: any session that waits on the installer starts waiting
  after the acquisition began, so the installer gives up before PostgreSQL's
  deadlock check could choose that session. It then releases everything and
  retries with jittered backoff (:func:`install_schema`). The DDL itself then
  runs under a ``lock_timeout`` of at most :data:`DDL_LOCK_TIMEOUT_MS`, so it
  never sits in a lock queue that readers would form behind. A worker never
  fails because a pod booted.

Regenerate the manifest after changing any DDL file an installer runs::

    ADCP_PG_TEST_URL=postgresql://... python scripts/generate_reporting_install_surfaces.py
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import re
import time
from collections.abc import Awaitable, Callable, Sequence
from functools import cache
from importlib.resources import files
from typing import Any, TypeVar

__all__ = [
    "LEDGER_OWNED_DDL",
    "STATUS_TABLES",
    "install_schema",
    "lock_rank",
    "lock_reporting_tables",
    "retry_contended",
    "schema_installed",
    "surface_digest",
    "surface_names",
]

logger = logging.getLogger(__name__)

_T = TypeVar("_T")

_SHARED_LOCK = (
    "SELECT pg_advisory_xact_lock_shared(hashtext('adcp.reporting.schema'),"
    " hashtext(current_schema()))"
)

#: The DDL files the ledger store owns, in the order it runs them; the
#: versioned migrations made of them (``0001``-``0003``) are applied first.
LEDGER_OWNED_DDL: tuple[str, ...] = (
    "ledger/reporting_ledger.sql",
    "ledger/reporting_ledger_account_generations.sql",
    "ledger/reporting_ledger_obligation_currency.sql",
    "ledger/reporting_ledger_data_through_precision.sql",
    "ledger/reporting_ledger_revision_coverage.sql",
    "ledger/reporting_ledger_reconciliation.sql",
    "ledger/reporting_notification_outbox.sql",
    "ledger/reporting_webhook_activity.sql",
    "ledger/reporting_provisional_observations.sql",
    "ledger/reporting_provisional_reuse.sql",
    "ledger/reporting_caller_ownership.sql",
)
CHANGE_FEED_DDL: tuple[str, ...] = ("ledger/reporting_changes.sql",)
RETIREMENT_DDL: tuple[str, ...] = ("ledger/reporting_period_retirement.sql",)
ROW_STORAGE_DDL: tuple[str, ...] = (
    "ledger/reporting_row_storage.sql",
    "ledger/reporting_row_migration.sql",
)
#: Created by ``apply_pending`` on every ledger install, beside the owned DDL.
_MIGRATIONS_TABLE = "adcp_schema_migrations"


def ledger_plan(*, change_feed: bool, row_storage: bool) -> tuple[str, ...]:
    """The DDL files ``PgReportingLedgerStore.create_schema`` runs, in order."""
    plan = LEDGER_OWNED_DDL
    if change_feed:
        plan += CHANGE_FEED_DDL
    if change_feed or row_storage:
        plan += RETIREMENT_DDL
    if row_storage:
        plan += ROW_STORAGE_DDL
    return plan


@cache
def _status_tables() -> frozenset[str]:
    from adcp_reporting_storage.outbox.status_schema import REQUIRED_STATUS_OBJECTS

    return frozenset(
        key.split(":", 1)[1] for key in REQUIRED_STATUS_OBJECTS if key.startswith("table:")
    )


class _StatusTables:
    """Lazy view of the status tables, so importing this module reads no manifest."""

    def __contains__(self, name: object) -> bool:
        return name in _status_tables()

    def __iter__(self) -> Any:
        return iter(sorted(_status_tables()))


#: The status tables, locked before every other reporting table (lock order step 3).
STATUS_TABLES = _StatusTables()


def lock_rank(table: str) -> tuple[int, str]:
    """A table's place in the lock order: status tables first, then by name."""
    return (0 if table in STATUS_TABLES else 1, table)


# -- what an installer's DDL defines ---------------------------------------------

_IDENTIFIER = r"([a-z_][a-z0-9_]*)"
_DEFINITIONS = {
    "table": re.compile(
        r"\bCREATE\s+(?:UNLOGGED\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?" + _IDENTIFIER, re.I
    ),
    "view": re.compile(r"\bCREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+" + _IDENTIFIER, re.I),
    "sequence": re.compile(r"\bCREATE\s+SEQUENCE\s+(?:IF\s+NOT\s+EXISTS\s+)?" + _IDENTIFIER, re.I),
    "function": re.compile(
        r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:FUNCTION|PROCEDURE)\s+" + _IDENTIFIER, re.I
    ),
}
_COMMENT = re.compile(r"--[^\n]*")


def _package_text(path: str) -> str:
    return files("adcp_reporting_storage").joinpath(path).read_text()


@cache
def surface_names(plan: tuple[str, ...]) -> dict[str, tuple[str, ...]]:
    """Every table, view, sequence and function the plan's DDL defines, by kind.

    A conformance test proves these are exactly the objects a fresh install of
    the plan creates, so nothing an installer owns escapes the fingerprint.
    """
    found: dict[str, set[str]] = {kind: set() for kind in _DEFINITIONS}
    found["table"].add(_MIGRATIONS_TABLE)
    for path in plan:
        text = _COMMENT.sub("", _package_text(path))
        for kind, pattern in _DEFINITIONS.items():
            found[kind].update(name.lower() for name in pattern.findall(text))
    return {kind: tuple(sorted(names)) for kind, names in found.items()}


# -- the catalog fingerprint ---------------------------------------------------------

_STRIP = "quote_ident(current_schema()) || '.'"


async def _surface_rows(connection: Any, names: dict[str, tuple[str, ...]]) -> list[Any]:
    """Catalog rows of every named object, normalized; reads only system catalogs."""

    async def rows(query: str, params: tuple[Any, ...]) -> list[Any]:
        return list(await (await connection.execute(query, params)).fetchall())

    namespace = "(SELECT oid FROM pg_catalog.pg_namespace WHERE nspname = current_schema())"
    relations = [*names["table"], *names["view"], *names["sequence"]]
    result: list[Any] = [
        ["relation", *row]
        for row in await rows(
            # A comment can be DDL state: reporting_changes.sql marks the account
            # horizon's (xid, seq) upgrade with one, and repairs rows without it.
            "SELECT c.relname, c.relkind, c.relpersistence, obj_description(c.oid, 'pg_class')"
            " FROM pg_catalog.pg_class c"  # nosec B608 - module constants only
            f" WHERE c.relnamespace = {namespace} AND c.relname = ANY(%s::text[])",
            (relations,),
        )
    ]
    tables = (list(names["table"]),)
    owner = (
        f" JOIN pg_catalog.pg_class t ON t.oid = {{}} AND t.relnamespace = {namespace}"
        " AND t.relname = ANY(%s::text[])"
    )
    result += [
        ["column", *row]
        for row in await rows(
            "SELECT t.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,"  # nosec B608 - module constants only
            f" co.collname, replace(pg_get_expr(d.adbin, d.adrelid), {_STRIP}, ''),"
            " a.attidentity, a.attgenerated FROM pg_catalog.pg_attribute a"
            + owner.format("a.attrelid")
            + " LEFT JOIN pg_catalog.pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum"
            " LEFT JOIN pg_catalog.pg_collation co ON co.oid = a.attcollation"
            " WHERE a.attnum > 0 AND NOT a.attisdropped",
            tables,
        )
    ]
    # PostgreSQL 18 catalogs NOT NULL as constraints too; attnotnull already
    # carries it, so the fingerprint is the same on every supported version.
    result += [
        ["constraint", *row]
        for row in await rows(
            "SELECT t.relname, c.conname, c.contype,"  # nosec B608 - module constants only
            f" replace(pg_get_constraintdef(c.oid), {_STRIP}, ''),"
            " c.convalidated, c.condeferrable, c.condeferred FROM pg_catalog.pg_constraint c"
            + owner.format("c.conrelid")
            + " WHERE c.contype <> 'n'",
            tables,
        )
    ]
    result += [
        ["index", *row]
        for row in await rows(
            "SELECT t.relname, ic.relname, i.indisunique, i.indisvalid, i.indisready,"  # nosec B608 - module constants only
            f" i.indislive, replace(pg_get_indexdef(i.indexrelid), {_STRIP}, '')"
            " FROM pg_catalog.pg_index i JOIN pg_catalog.pg_class ic ON ic.oid = i.indexrelid"
            + owner.format("i.indrelid"),
            tables,
        )
    ]
    result += [
        ["trigger", *row]
        for row in await rows(
            "SELECT t.relname, g.tgname, g.tgenabled,"  # nosec B608 - module constants only
            f" replace(pg_get_triggerdef(g.oid), {_STRIP}, '') FROM pg_catalog.pg_trigger g"
            + owner.format("g.tgrelid")
            + " WHERE NOT g.tgisinternal",
            tables,
        )
    ]
    result += [
        ["view", *row]
        for row in await rows(
            f"SELECT c.relname, replace(pg_get_viewdef(c.oid), {_STRIP}, '')"  # nosec B608 - module constants only
            f" FROM pg_catalog.pg_class c WHERE c.relnamespace = {namespace}"
            " AND c.relkind IN ('v', 'm') AND c.relname = ANY(%s::text[])",
            (list(names["view"]),),
        )
    ]
    result += [
        ["sequence", *row]
        for row in await rows(
            "SELECT c.relname, format_type(s.seqtypid, NULL), s.seqstart, s.seqincrement,"  # nosec B608 - module constants only
            " s.seqmax, s.seqmin, s.seqcache, s.seqcycle FROM pg_catalog.pg_sequence s"
            " JOIN pg_catalog.pg_class c ON c.oid = s.seqrelid"
            f" WHERE c.relnamespace = {namespace} AND c.relname = ANY(%s::text[])",
            (list(names["sequence"]),),
        )
    ]
    result += [
        ["function", *row]
        for row in await rows(
            "SELECT p.proname, pg_get_function_identity_arguments(p.oid), p.prosrc, l.lanname,"  # nosec B608 - module constants only
            " p.provolatile, p.proisstrict, p.prosecdef, p.proconfig,"
            " pg_get_function_result(p.oid), p.proparallel, p.proleakproof"
            " FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_language l ON l.oid = p.prolang"
            f" WHERE p.pronamespace = {namespace} AND p.proname = ANY(%s::text[])",
            (list(names["function"]),),
        )
    ]
    return result


def _digest(rows: list[Any], names: dict[str, tuple[str, ...]]) -> str:
    """Fingerprint the rows that belong to ``names``' objects; ignore the rest."""
    owners = {
        "relation": {*names["table"], *names["view"], *names["sequence"]},
        "column": set(names["table"]),
        "constraint": set(names["table"]),
        "index": set(names["table"]),
        "trigger": set(names["table"]),
        "view": set(names["view"]),
        "sequence": set(names["sequence"]),
        "function": set(names["function"]),
    }
    canonical = sorted(
        json.dumps(row, default=str, separators=(",", ":"))
        for row in rows
        if row[1] in owners[row[0]]
    )
    return hashlib.sha256("\n".join(canonical).encode()).hexdigest()


def _union(plans: list[tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    merged: dict[str, set[str]] = {}
    for plan in plans:
        for kind, names in surface_names(plan).items():
            merged.setdefault(kind, set()).update(names)
    return {kind: tuple(sorted(names)) for kind, names in merged.items()}


async def surface_digest(connection: Any, plan: tuple[str, ...]) -> str:
    """The exact fingerprint of every object ``plan`` defines, as installed now."""
    names = surface_names(plan)
    return _digest(await _surface_rows(connection, names), names)


@cache
def _manifest() -> tuple[dict[str, Any], ...]:
    text = files("adcp_reporting_storage.ledger").joinpath("install_surfaces.json").read_text()
    return tuple(json.loads(text)["surfaces"])


def _covering(plan: tuple[str, ...]) -> list[dict[str, Any]]:
    """Recorded installs whose DDL starts with ``plan``'s: running ``plan`` there is a no-op.

    A conformance test runs every such shorter plan over each longer plan's
    fresh install and proves the catalog does not change.
    """
    return [entry for entry in _manifest() if tuple(entry["plan"][: len(plan)]) == plan]


async def schema_installed(connection: Any, plan: Sequence[str]) -> bool:
    """Whether running ``plan`` would change nothing; ``False`` whenever in doubt.

    Reads the system catalogs and ``adcp_schema_migrations``. Reading object
    definitions takes ACCESS SHARE on the tables they belong to, held to the
    end of the transaction; that conflicts only with ACCESS EXCLUSIVE, which
    only schema-lock holders take. Call it under the schema lock (SHARE mode is
    enough) so it never interleaves with one.
    """
    from adcp_reporting_storage.migrations import applied_migrations

    plan = tuple(plan)
    recorded = set(await applied_migrations(connection))
    candidates = [entry for entry in _covering(plan) if set(entry["migrations"]) <= recorded]
    if not candidates:
        return False
    # One read of the catalog for every candidate's objects, then each
    # candidate's fingerprint from that same snapshot.
    plans = [tuple(entry["plan"]) for entry in candidates]
    rows = await _surface_rows(connection, _union(plans))
    return any(
        _digest(rows, surface_names(entry_plan)) == entry["sha256"]
        for entry_plan, entry in zip(plans, candidates)
    )


# -- the bounded, ordered lock acquisition -------------------------------------------


class InstallLocksContendedError(Exception):
    """The installer could not take every table lock within its budget; nothing was held."""


async def _budget_ms(connection: Any) -> int:
    """Half of ``deadlock_timeout``, never more: the installer must give up first.

    No floor above that: with ``deadlock_timeout`` lowered to a few
    milliseconds the acquisition gets less time and retries more often, but
    it still ends before any session's deadlock check could pick a victim.
    """
    row = await (
        await connection.execute(
            "SELECT setting::integer FROM pg_catalog.pg_settings WHERE name = 'deadlock_timeout'"
        )
    ).fetchone()
    deadlock_ms = int(row[0]) if row is not None and row[0] else 1000
    return max(1, deadlock_ms // 2)


async def lock_reporting_tables(connection: Any) -> None:
    """Take ACCESS EXCLUSIVE on every existing reporting table, in the lock order.

    Call it under the schema lock, before any DDL. The whole acquisition gets
    half of ``deadlock_timeout``; when it runs out this raises
    :class:`InstallLocksContendedError` and the caller rolls back, so the installer
    never keeps a lock while it waits for another (see the module docstring).
    """
    from psycopg import sql
    from psycopg.errors import LockNotAvailable

    budget = await _budget_ms(connection)
    names = [
        row[0]
        for row in await (
            await connection.execute(
                "SELECT c.relname FROM pg_catalog.pg_class c"
                " JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace"
                " WHERE n.nspname = current_schema() AND c.relkind IN ('r', 'p')"
                " AND (c.relname LIKE 'reporting\\_%' ESCAPE '\\'"
                " OR c.relname LIKE 'adcp\\_%' ESCAPE '\\')"
                # Only installers write it, under the schema lock; the
                # catalog check reads it, and must never queue behind this.
                " AND c.relname <> 'adcp_schema_migrations'"
            )
        ).fetchall()
    ]
    deadline = time.monotonic() + budget / 1000
    try:
        for name in sorted(names, key=lock_rank):
            remaining = int((deadline - time.monotonic()) * 1000)
            if remaining < 1:
                raise InstallLocksContendedError(name)
            await connection.execute(
                sql.SQL("SELECT set_config('lock_timeout', {}, true)").format(
                    sql.Literal(f"{remaining}ms")
                )
            )
            await connection.execute(
                sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(sql.Identifier(name))
            )
    except LockNotAvailable as error:
        raise InstallLocksContendedError(str(error)) from None
    await cap_lock_timeout(connection)


#: The longest any SDK DDL statement may wait for a lock. Every existing table
#: is already locked, so the DDL should never wait; if it does, it gives up
#: (and the install retries) instead of queueing an ACCESS EXCLUSIVE request
#: that every reader of the table would then queue behind.
DDL_LOCK_TIMEOUT_MS = 5000


async def cap_lock_timeout(connection: Any) -> None:
    """``SET LOCAL lock_timeout`` to the adopter's value, at most :data:`DDL_LOCK_TIMEOUT_MS`."""
    await connection.execute(
        "SELECT set_config('lock_timeout',"
        " LEAST(COALESCE(NULLIF(setting::integer, 0), %s), %s)::text, true)"
        " FROM pg_catalog.pg_settings WHERE name = 'lock_timeout'",
        (DDL_LOCK_TIMEOUT_MS, DDL_LOCK_TIMEOUT_MS),
    )


#: How long an installer keeps retrying before it raises the contention.
INSTALL_RETRY_SECONDS = 60.0


async def retry_contended(
    connection: Any,
    attempt: Callable[[], Awaitable[_T]],
    *,
    retry_seconds: float | None = None,
) -> _T:
    """Run ``attempt`` in its own transaction, again while its table locks are contended.

    ``attempt`` runs inside ``connection.transaction()`` (a savepoint inside a
    caller's transaction); contention rolls it back, releasing every lock it
    took, and it is retried after a jittered backoff until ``retry_seconds``
    (default :data:`INSTALL_RETRY_SECONDS`) pass. Then the last contention is
    raised as ``psycopg.errors.LockNotAvailable``.
    """
    from psycopg.errors import LockNotAvailable

    limit = INSTALL_RETRY_SECONDS if retry_seconds is None else retry_seconds
    deadline = time.monotonic() + limit
    delay = 0.05
    while True:
        try:
            async with connection.transaction():
                return await attempt()
        except InstallLocksContendedError as contended:
            if time.monotonic() + delay > deadline:
                raise LockNotAvailable(
                    "reporting schema install could not lock its tables while other"
                    f" transactions held them (last: {contended}); retried for {limit:g}s"
                ) from None
            logger.info("Reporting schema install waits for running transactions; retrying")
            await asyncio.sleep(random.uniform(delay / 2, delay))  # nosec B311 - jitter only
            delay = min(delay * 2, 1.0)


async def install_schema(
    connection: Any,
    plan: Sequence[str],
    install: Callable[[Any], Awaitable[None]],
    verify: Callable[[Any], Awaitable[None]] | None = None,
) -> bool:
    """Install ``plan`` unless the catalog shows it installed; ``True`` when DDL ran.

    ``install`` runs the DDL on the connection (the caller's own steps, in
    order); ``verify`` validates the result and runs on both paths. When the
    catalog already matches, only the schema lock in SHARE mode is taken, no
    DDL runs and no table lock is requested. Otherwise the schema lock, then a
    second catalog check (another process may have just installed it), then
    every table lock (bounded, in the lock order), and only then the DDL, each
    statement under :func:`cap_lock_timeout`.
    """
    from psycopg.errors import LockNotAvailable

    from adcp_reporting_storage.migrations import _LOCK

    plan = tuple(plan)

    # The check holds the schema lock in SHARE mode, in its own transaction.
    # No worker takes that lock, so the check never waits on or blocks one;
    # an installer, migration or replacement holds it exclusively, so the
    # check waits for one in progress (holding nothing) and then sees its
    # committed result instead of a catalog that is about to change.
    async with connection.transaction():
        await connection.execute(_SHARED_LOCK)
        if await schema_installed(connection, plan):
            if verify is not None:
                await verify(connection)
            return False

    async def attempt() -> bool:
        await connection.execute(_LOCK)
        if not await schema_installed(connection, plan):
            await lock_reporting_tables(connection)
            try:
                await install(connection)
            except LockNotAvailable as error:
                # Bounded by cap_lock_timeout: give up, release, retry.
                raise InstallLocksContendedError(str(error)) from None
            if verify is not None:
                await verify(connection)
            return True
        if verify is not None:
            await verify(connection)
        return False

    return await retry_contended(connection, attempt)


# -- the bundled manifest: what a fresh install of each installer produces ----------


def installers() -> list[tuple[str, Callable[..., Any]]]:
    """``(name, factory(pool, change_feed=..., row_storage=...))`` for each installer.

    The manifest records each of them under every option that changes its DDL.
    """
    from adcp_reporting_storage.feed.pg import PgReportingFeedStore
    from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore
    from adcp_reporting_storage.materializer.pg import PgReportingMaterializerStore
    from adcp_reporting_storage.outbox.status_pg import PgStatusNotificationStore
    from adcp_reporting_storage.production.pg import PgReportingProductionStore
    from adcp_reporting_storage.projection.pg import PgReportingProjectionStore
    from adcp_reporting_storage.receipts.pg import PgReportingReceiptStore

    def status(pool: Any, **options: Any) -> Any:
        return PgStatusNotificationStore(
            PgReportingLedgerStore(pool=pool, notifications=True, **options)
        )

    return [
        ("ledger", PgReportingLedgerStore),
        ("status", status),
        ("materializer", PgReportingMaterializerStore),
        ("receipts", PgReportingReceiptStore),
        ("feed", PgReportingFeedStore),
        ("projection", PgReportingProjectionStore),
        ("production", PgReportingProductionStore),
    ]


OPTIONS: tuple[dict[str, bool], ...] = tuple(
    {"change_feed": change_feed, "row_storage": row_storage}
    for change_feed in (False, True)
    for row_storage in (False, True)
)


def surface_name(installer: str, options: dict[str, bool]) -> str:
    return "+".join([installer, *(name for name, enabled in options.items() if enabled)])


async def surface_record(connection: Any, name: str, plan: Sequence[str]) -> dict[str, Any]:
    """The manifest entry for ``plan`` as installed on ``connection``."""
    from adcp_reporting_storage.migrations import applied_migrations

    plan = tuple(plan)
    return {
        "name": name,
        "plan": list(plan),
        "migrations": sorted(await applied_migrations(connection)),
        "sha256": await surface_digest(connection, plan),
    }
