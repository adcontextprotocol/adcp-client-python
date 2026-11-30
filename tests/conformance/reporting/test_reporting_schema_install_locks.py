"""A process can boot while others run: schema install takes no lock, or yields its locks.

Covers the startup deadlock between a booting ``create_schema()`` and a running
status baseline: the install used to run its idempotent DDL every boot, locking
the ledger tables and then the status tables, while a baseline holds its status
rows and then reads the ledger.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.resources import files
from typing import Any

import pytest

from ._generation_support import configuration, isolated_reporting_pool

pytest.importorskip("psycopg")
pytest.importorskip("psycopg_pool")

from adcp_reporting_storage import _schema_install  # noqa: E402
from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore  # noqa: E402
from adcp_reporting_storage.outbox.status_pg import PgStatusNotificationStore  # noqa: E402

BOOT_LOCK_TIMEOUT = "-clock_timeout=3000"


@asynccontextmanager
async def second_process(pool: Any, *, options: str = "") -> AsyncIterator[Any]:
    """A pool of the same schema, as a second pod would open it."""
    from psycopg_pool import AsyncConnectionPool

    kwargs = dict(pool.kwargs)
    kwargs["options"] = f"{kwargs['options']} {options}".strip()
    async with AsyncConnectionPool(
        pool.conninfo, kwargs=kwargs, min_size=1, max_size=4, open=False
    ) as other:
        await other.wait(timeout=10)
        yield other


def status_store(pool: Any) -> PgStatusNotificationStore:
    return PgStatusNotificationStore(PgReportingLedgerStore(pool=pool, notifications=True))


async def reporting_tables(connection: Any) -> list[str]:
    rows = await (
        await connection.execute(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = current_schema() AND c.relkind IN ('r', 'p')"
            " AND c.relname <> 'adcp_schema_migrations' ORDER BY c.relname"
        )
    ).fetchall()
    return [row[0] for row in rows]


async def lock_all(connection: Any, mode: str) -> None:
    from psycopg import sql

    names = await reporting_tables(connection)
    await connection.execute(
        sql.SQL("LOCK TABLE {} IN " + mode + " MODE").format(
            sql.SQL(", ").join(sql.Identifier(name) for name in names)
        )
    )


@asynccontextmanager
async def plans_run() -> AsyncIterator[list[tuple[tuple[str, ...], bool]]]:
    """Record each install_schema call: its plan, and whether DDL ran."""
    calls: list[tuple[tuple[str, ...], bool]] = []
    original = _schema_install.install_schema

    async def record(connection: Any, plan: Any, *args: Any, **kwargs: Any) -> bool:
        ran = await original(connection, plan, *args, **kwargs)
        calls.append((tuple(plan), ran))
        return ran

    _schema_install.install_schema = record  # type: ignore[assignment]
    try:
        yield calls
    finally:
        _schema_install.install_schema = original  # type: ignore[assignment]


# -- the bundled manifest ------------------------------------------------------------


def bundled() -> dict[str, dict[str, Any]]:
    text = files("adcp_reporting_storage.ledger").joinpath("install_surfaces.json").read_text()
    return {entry["name"]: entry for entry in json.loads(text)["surfaces"]}


async def catalog_objects(connection: Any) -> dict[str, set[str]]:
    """Every table, view, sequence and function in the schema, except column-owned sequences."""
    kinds = {"r": "table", "p": "table", "f": "table", "v": "view", "m": "view", "S": "sequence"}
    found: dict[str, set[str]] = {kind: set() for kind in ("table", "view", "sequence")}
    for name, kind in await (
        await connection.execute(
            "SELECT c.relname, c.relkind FROM pg_class c"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = current_schema() AND c.relkind IN ('r','p','f','v','m','S')"
            " AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass"
            " AND d.objid = c.oid AND d.deptype IN ('a', 'i'))"
        )
    ).fetchall():
        found[kinds[kind]].add(name)
    found["function"] = {
        row[0]
        for row in await (
            await connection.execute(
                "SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
                " WHERE n.nspname = current_schema()"
            )
        ).fetchall()
    }
    return found


async def test_bundled_install_surfaces_match_a_fresh_install_of_every_installer() -> None:
    """Regenerate with scripts/generate_reporting_install_surfaces.py when this fails."""
    manifest = bundled()
    seen = set()
    for installer, factory in _schema_install.installers():
        for options in _schema_install.OPTIONS:
            name = _schema_install.surface_name(installer, options)
            seen.add(name)
            async with isolated_reporting_pool() as pool:
                async with plans_run() as calls:
                    await factory(pool=pool, **options).create_schema()
                    await factory(pool=pool, **options).create_schema()
                (plan, first), (again, second) = calls
                assert plan == again and first and not second, name
                async with pool.connection() as connection:
                    record = await _schema_install.surface_record(connection, name, plan)
                    assert record == manifest[name], name
                    # Nothing the DDL creates escapes the fingerprint.
                    installed = await catalog_objects(connection)
                names = _schema_install.surface_names(plan)
                for kind, objects in installed.items():
                    assert objects <= set(names[kind]), (name, kind, objects - set(names[kind]))
    assert seen == set(manifest)


async def test_a_shorter_installer_over_a_longer_install_changes_nothing(monkeypatch: Any) -> None:
    """Why a longer install's fingerprint lets a shorter installer skip its DDL.

    Every installer's DDL is a prefix of the longer ones that cover it; running
    it, forced, over their fresh install leaves the catalog as it was.
    """
    factories = dict(_schema_install.installers())
    manifest = bundled()
    for longer in manifest.values():
        covered = [
            entry
            for entry in manifest.values()
            if entry is not longer and longer["plan"][: len(entry["plan"])] == entry["plan"]
        ]
        if not covered:
            continue
        installer, *enabled = longer["name"].split("+")
        options = {option: option in enabled for option in ("change_feed", "row_storage")}
        async with isolated_reporting_pool() as pool:
            await factories[installer](pool=pool, **options).create_schema()
            with monkeypatch.context() as patch:
                patch.setattr(_schema_install, "schema_installed", _never_installed)
                for shorter in covered:
                    name, *flags = shorter["name"].split("+")
                    shorter_options = {o: o in flags for o in ("change_feed", "row_storage")}
                    await factories[name](pool=pool, **shorter_options).create_schema()
            async with pool.connection() as connection:
                digest = await _schema_install.surface_digest(connection, tuple(longer["plan"]))
            assert digest == longer["sha256"], (longer["name"], [e["name"] for e in covered])


async def _never_installed(connection: Any, plan: Any) -> bool:
    return False


# -- an installed schema: no lock at all -----------------------------------------------


@pytest.mark.parametrize("installer", ["ledger", "status", "production"])
async def test_an_installed_schema_boots_while_writers_are_locked_out_of_every_table(
    installer: str,
) -> None:
    """EXCLUSIVE admits only ACCESS SHARE readers; a lock-free boot still completes."""
    factory = dict(_schema_install.installers())[installer]
    async with isolated_reporting_pool() as pool:
        await factory(pool=pool).create_schema()
        async with pool.connection() as blocker, blocker.transaction():
            await lock_all(blocker, "EXCLUSIVE")
            async with second_process(pool, options=BOOT_LOCK_TIMEOUT) as booting:
                async with plans_run() as calls:
                    await asyncio.wait_for(factory(pool=booting).create_schema(), 10)
        assert [ran for _, ran in calls] == [False]


async def test_a_boot_beside_a_running_baseline_neither_waits_nor_deadlocks(
    monkeypatch: Any,
) -> None:
    """The incident: a baseline holds status rows and then reads the ledger."""
    from adcp_reporting_storage.outbox import status_pg

    async with isolated_reporting_pool() as pool:
        running = status_store(pool)
        await running.create_schema()
        await running.ledger.put_configuration(configuration())
        paused, resume = asyncio.Event(), asyncio.Event()
        settle = status_pg.settle_snapshot_on

        async def settle_after_boot(*args: Any, **kwargs: Any) -> Any:
            paused.set()
            await resume.wait()
            return await settle(*args, **kwargs)

        monkeypatch.setattr(status_pg, "settle_snapshot_on", settle_after_boot)
        baseline = asyncio.create_task(running.baseline(account_id="acct_a"))
        await asyncio.wait_for(paused.wait(), 10)
        async with second_process(pool, options=BOOT_LOCK_TIMEOUT) as booting:
            booted = status_store(booting)
            await asyncio.wait_for(booted.create_schema(), 10)
            await asyncio.wait_for(booted.ledger.create_schema(), 10)
        resume.set()
        assert await asyncio.wait_for(baseline, 10) is True


# -- a schema that needs DDL: every lock first, in the lock order, bounded --------------


async def drop_status_due_index(pool: Any) -> None:
    async with pool.connection() as connection:
        await connection.execute("DROP INDEX reporting_status_scope_due")


async def index_exists(pool: Any, name: str) -> bool:
    async with pool.connection() as connection:
        row = await (
            await connection.execute(
                "SELECT to_regclass(quote_ident(current_schema()) || '.' || %s)", (name,)
            )
        ).fetchone()
    return row is not None and row[0] is not None


async def test_a_boot_that_must_run_its_ddl_waits_for_a_running_baseline(
    monkeypatch: Any,
) -> None:
    """An upgrade cannot skip its DDL; it waits for the baseline instead of deadlocking."""
    from adcp_reporting_storage.outbox import status_pg

    async with isolated_reporting_pool() as pool:
        running = status_store(pool)
        await running.create_schema()
        await running.ledger.put_configuration(configuration())
        paused, resume = asyncio.Event(), asyncio.Event()
        settle = status_pg.settle_snapshot_on

        async def settle_after_boot(*args: Any, **kwargs: Any) -> Any:
            paused.set()
            await resume.wait()
            return await settle(*args, **kwargs)

        monkeypatch.setattr(status_pg, "settle_snapshot_on", settle_after_boot)
        baseline = asyncio.create_task(running.baseline(account_id="acct_a"))
        await asyncio.wait_for(paused.wait(), 10)
        # As a release whose DDL changed would: the catalog check cannot pass.
        monkeypatch.setattr(_schema_install, "schema_installed", _never_installed)
        async with second_process(pool, options=BOOT_LOCK_TIMEOUT) as booting:
            async with plans_run() as calls:
                boot = asyncio.create_task(status_store(booting).create_schema())
                # The boot waits on the status rows the baseline holds and keeps
                # no lock while it does, so the baseline's ledger reads proceed.
                await asyncio.sleep(1.5)
                assert not boot.done()
                resume.set()
                assert await asyncio.wait_for(baseline, 10) is True
                await asyncio.wait_for(boot, 30)
        assert [ran for _, ran in calls] == [True]


async def wait_until_blocked(observer: Any, pid: int, table: str) -> None:
    """Until backend ``pid`` waits for a lock on ``table``."""
    for _ in range(1000):
        row = await (
            await observer.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_locks l JOIN pg_class c ON c.oid = l.relation"
                " WHERE l.pid = %s AND NOT l.granted AND c.relname = %s"
                " AND c.relnamespace = current_schema()::regnamespace)",
                (pid, table),
            )
        ).fetchone()
        if row is not None and row[0]:
            return
        await asyncio.sleep(0.002)
    raise AssertionError(f"backend {pid} never waited for {table}")


async def exclusive_locks(observer: Any, pid: int) -> set[str]:
    rows = await (
        await observer.execute(
            "SELECT c.relname FROM pg_locks l JOIN pg_class c ON c.oid = l.relation"
            " WHERE l.pid = %s AND l.granted AND l.mode = 'AccessExclusiveLock'"
            " AND c.relnamespace = current_schema()::regnamespace",
            (pid,),
        )
    ).fetchall()
    return {row[0] for row in rows}


async def backend_pid(connection: Any) -> int:
    row = await (await connection.execute("SELECT pg_backend_pid()")).fetchone()
    assert row is not None
    return int(row[0])


async def test_the_installer_yields_to_a_transaction_that_locks_in_the_other_order() -> None:
    """A reader holding a ledger table, then asking for a status table, is never the victim.

    The installer holds the status tables and waits for the ledger table; when
    the reader then asks for a status table, the installer's bounded
    acquisition gives up before PostgreSQL's deadlock check could pick the
    reader, releases everything, and retries after the reader commits.
    """
    async with isolated_reporting_pool() as pool, second_process(pool) as booting:
        await status_store(pool).create_schema()
        await drop_status_due_index(pool)
        async with plans_run() as calls:
            async with pool.connection() as reader, pool.connection() as observer:
                async with reader.transaction():
                    await reader.execute("SELECT count(*) FROM reporting_configurations")
                    async with booting.connection() as connection:
                        installer = await backend_pid(connection)
                    boot = asyncio.create_task(status_store(booting).create_schema())
                    await wait_until_blocked(observer, installer, "reporting_configurations")
                    # Would close a cycle with an installer that kept its locks.
                    await reader.execute("SELECT count(*) FROM reporting_status_accounts")
            await asyncio.wait_for(boot, 30)
        assert [ran for _, ran in calls] == [True]
        assert await index_exists(pool, "reporting_status_scope_due")


async def test_lock_reporting_tables_takes_status_tables_first_and_releases_on_contention() -> None:
    async with isolated_reporting_pool() as pool:
        await status_store(pool).create_schema()
        async with (
            pool.connection() as holder,
            pool.connection() as installer,
            pool.connection() as observer,
        ):
            async with holder.transaction():
                await holder.execute("LOCK TABLE reporting_configurations IN ACCESS SHARE MODE")
                pid = await backend_pid(installer)

                async def acquire() -> None:
                    async with installer.transaction():
                        await _schema_install.lock_reporting_tables(installer)

                task = asyncio.create_task(acquire())
                await wait_until_blocked(observer, pid, "reporting_configurations")
                held = await exclusive_locks(observer, pid)
                with pytest.raises(_schema_install.InstallLocksContendedError):
                    await asyncio.wait_for(task, 5)
            # Every status table, before the ledger table it waited for.
            assert held >= set(_schema_install.STATUS_TABLES)
            assert "reporting_configurations" not in held
            assert not await exclusive_locks(observer, pid)
            row = await (await installer.execute("SHOW lock_timeout")).fetchone()
            assert row is not None and row[0] == "0"


async def test_migrate_beside_a_running_transaction_retries_until_it_commits() -> None:
    from adcp_reporting_storage.migrations import migrate, pending_migrations

    async with isolated_reporting_pool() as pool:
        await PgReportingLedgerStore(pool=pool).create_schema()
        assert [m for m in await pending_migrations(pool) if not m.contract]
        async with pool.connection() as reader:
            async with reader.transaction():
                await reader.execute("SELECT count(*) FROM reporting_configurations")
                job = asyncio.create_task(migrate(pool))
                await asyncio.sleep(1.2)
                assert not job.done()
            applied = await asyncio.wait_for(job, 30)
        assert applied
        assert not [m for m in await pending_migrations(pool) if not m.contract]


@pytest.mark.parametrize(("deadlock_timeout", "budget"), [("1s", 500), ("100ms", 50), ("3ms", 1)])
async def test_the_lock_budget_stays_below_deadlock_timeout(
    deadlock_timeout: str, budget: int
) -> None:
    """The installer must give up before any deadlock check, however low it is set."""
    async with isolated_reporting_pool() as pool, pool.connection() as connection:
        # deadlock_timeout is superuser-settable; the conformance database role is one.
        await connection.execute(f"SET deadlock_timeout = '{deadlock_timeout}'")
        assert await _schema_install._budget_ms(connection) == budget


async def test_readers_never_queue_behind_a_boot_that_must_run_its_ddl(monkeypatch: Any) -> None:
    """A waiting ACCESS EXCLUSIVE request blocks every later reader; the boot never leaves one.

    A long transaction holds ACCESS SHARE on reporting_configurations, the boot
    (with no lock_timeout of its own) must run its DDL, and a third session
    keeps reading the table: each read finishes within the boot's bounded wait
    rather than queueing behind it until the long transaction ends.
    """
    async with isolated_reporting_pool() as pool:
        await status_store(pool).create_schema()
        monkeypatch.setattr(_schema_install, "schema_installed", _never_installed)
        async with (
            second_process(pool, options="-clock_timeout=0") as booting,
            pool.connection() as holder,
            pool.connection() as reader,
        ):
            async with holder.transaction():
                await holder.execute("SELECT count(*) FROM reporting_configurations")
                boot = asyncio.create_task(status_store(booting).create_schema())
                slowest = 0.0
                loop = asyncio.get_running_loop()
                for _ in range(20):
                    started = loop.time()
                    async with reader.transaction():
                        await reader.execute("SELECT count(*) FROM reporting_configurations")
                    slowest = max(slowest, loop.time() - started)
                    await asyncio.sleep(0.1)
                assert not boot.done()
            await asyncio.wait_for(boot, 30)
        # Half of the default 1 s deadlock_timeout, plus scheduling slack.
        assert slowest < 1.0, slowest
