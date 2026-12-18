"""Materialized status walks agree across memory and PostgreSQL."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from threading import Event
from typing import Any

import pytest

from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ReportingStatusHandler,
)
from adcp.reporting.ledger.status_snapshot import ReportingStatusWalk, ReportingStatusWalkRecord
from adcp.reporting.ledger.store import LedgerConflictError, decode_cursor
from adcp.reporting.service import ReliableReportingService
from tests.conformance.reporting._generation_support import isolated_reporting_pool
from tests.test_reliable_reporting_service import _account_context
from tests.test_reporting_ledger import CALLER, _configuration, _obligation, _revision

psycopg_pool = pytest.importorskip("psycopg_pool")

if not os.environ.get("ADCP_PG_TEST_URL"):
    pytest.skip("ADCP_PG_TEST_URL not set", allow_module_level=True)

from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore  # noqa: E402
from adcp_reporting_storage.migrations import migrate  # noqa: E402

NOW = datetime(2026, 9, 30, tzinfo=timezone.utc)


async def _seed(store: Any, count: int) -> None:
    configuration = _configuration()
    await store.put_configuration(configuration)
    for ordinal in range(1, count + 1):
        obligation = await store.commit_obligation(_obligation(configuration, ordinal=ordinal))
        revision, rows = _revision(obligation, reporting_revision_id=f"rpr_{ordinal}")
        await store.commit_revision(revision, rows)


async def _walk(handler: ReportingStatusHandler) -> list[dict[str, Any]]:
    request: dict[str, Any] = {"view": "periods", "pagination": {"max_results": 100}}
    pages = []
    while True:
        page = await handler.handle(request, caller=CALLER)
        pages.append(page)
        if not page["pagination"]["has_more"]:
            return pages
        request = {
            "view": "periods",
            "pagination": {"max_results": 100, "cursor": page["pagination"]["cursor"]},
        }


async def test_postgres_exact_revision_read_skips_the_unpaged_status_snapshot() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(postgres, 1)
        snapshot_reads = 0
        read_status_snapshot = postgres.read_status_snapshot

        async def counted_status_snapshot(*, caller):
            nonlocal snapshot_reads
            snapshot_reads += 1
            return await read_status_snapshot(caller=caller)

        postgres.read_status_snapshot = counted_status_snapshot  # type: ignore[method-assign]
        service = ReliableReportingService(
            store=postgres,
            account_context=_account_context,
            caller_resolver=lambda *_: CALLER,
            clock=lambda: NOW,
        )
        content = await service._get_revision_content({"reporting_revision_id": "rpr_1"}, None)

    assert content["reporting_revision"]["reporting_revision_id"] == "rpr_1"
    assert snapshot_reads == 0


async def test_memory_and_postgres_status_walks_are_byte_for_byte_equal() -> None:
    memory = InMemoryReportingLedgerStore(clock=lambda: NOW)
    await _seed(memory, 55)

    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(postgres, 55)

        for node_budget in (None, 500):
            memory_pages = await _walk(ReportingStatusHandler(memory, page_node_budget=node_budget))
            postgres_pages = await _walk(
                ReportingStatusHandler(postgres, page_node_budget=node_budget)
            )

            assert memory_pages == postgres_pages
            assert len(memory_pages) > 1
            assert memory_pages[0]["scope"]["scope_closed"] is False
            assert [issue["code"] for issue in memory_pages[0]["issues"]] == ["PRODUCTION_FAILED"]
            assert all(page["issues"] == memory_pages[0]["issues"] for page in memory_pages)


def _empty_walk(walk_id: str) -> ReportingStatusWalk:
    return ReportingStatusWalk(
        walk_id,
        CALLER.account_id,
        CALLER.consumer_id,
        f"snapshot_{walk_id}",
        0,
        0,
        NOW,
        {},
        {},
        (),
    )


def _large_walk(*, payload_suffix: str) -> ReportingStatusWalk:
    return ReportingStatusWalk(
        "walk_large",
        CALLER.account_id,
        CALLER.consumer_id,
        "snapshot_large",
        500,
        0,
        NOW,
        {"view": "periods"},
        {"scope": {"scope_closed": False}},
        tuple(
            ReportingStatusWalkRecord(
                ordinal,
                "obligation" if ordinal % 2 == 0 else "revision",
                {
                    "id": f"record_{ordinal}",
                    "metrics": [
                        {"name": "impressions", "value": str(ordinal * 1000)},
                        {"name": "media_cost", "value": f"{ordinal * 1.25:.2f}"},
                    ],
                    "payload_suffix": payload_suffix,
                },
                ordinal + 1,
            )
            for ordinal in range(500)
        ),
    )


def _walk_with_record_count(walk_id: str, count: int) -> ReportingStatusWalk:
    return ReportingStatusWalk(
        walk_id,
        CALLER.account_id,
        CALLER.consumer_id,
        f"snapshot_{walk_id}",
        count,
        0,
        NOW,
        {},
        {},
        tuple(
            ReportingStatusWalkRecord(ordinal, "obligation", {"id": ordinal}, 1)
            for ordinal in range(count)
        ),
    )


@asynccontextmanager
async def _record_write_statements(
    postgres: PgReportingLedgerStore,
) -> AsyncIterator[list[str]]:
    record_writes: list[str] = []
    original_connection = postgres._connection

    class TracedCursor:
        def __init__(self, cursor: Any) -> None:
            self._cursor = cursor

        async def executemany(self, query: str, params: Any) -> Any:
            if "INSERT INTO reporting_status_walk_records" in query:
                record_writes.append("executemany")
            return await self._cursor.executemany(query, params)

    class TracedConnection:
        def __init__(self, connection: Any) -> None:
            self._connection = connection

        def transaction(self) -> Any:
            return self._connection.transaction()

        async def execute(self, query: str, params: Any = None) -> Any:
            if "INSERT INTO reporting_status_walk_records" in query:
                record_writes.append(query)
            return await self._connection.execute(query, params)

        def cursor(self) -> TracedCursor:
            return TracedCursor(self._connection.cursor())

    @asynccontextmanager
    async def traced_connection(*, timeout: float | None = None):
        async with original_connection(timeout=timeout) as connection:
            yield TracedConnection(connection)

    postgres._connection = traced_connection  # type: ignore[method-assign]
    try:
        yield record_writes
    finally:
        postgres._connection = original_connection  # type: ignore[method-assign]


async def test_a_large_status_walk_uses_one_record_statement_and_keeps_first_rows() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        original = _large_walk(payload_suffix="original")
        async with _record_write_statements(postgres) as record_writes:
            await postgres.save_status_walk(original, ttl=timedelta(minutes=1))
            await postgres.save_status_walk(
                _large_walk(payload_suffix="conflict"), ttl=timedelta(minutes=2)
            )

        async with pool.connection() as connection:
            stored = await (
                await connection.execute(
                    "SELECT ordinal, record_kind, payload, node_count"
                    " FROM reporting_status_walk_records WHERE walk_id = %s ORDER BY ordinal",
                    (original.walk_id,),
                )
            ).fetchall()

    assert len(record_writes) == 2
    assert all("VALUES" in query for query in record_writes)
    assert stored == [
        (record.ordinal, record.kind, record.payload, record.node_count)
        for record in original.records
    ]


async def test_status_walk_switches_to_unnest_at_the_postgres_bind_limit() -> None:
    largest_values_walk = _walk_with_record_count("walk_values_boundary", 16_383)
    first_unnest_walk = _walk_with_record_count("walk_unnest_boundary", 16_384)
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        async with _record_write_statements(postgres) as record_writes:
            await postgres.save_status_walk(largest_values_walk, ttl=timedelta(minutes=1))
            await postgres.save_status_walk(first_unnest_walk, ttl=timedelta(minutes=1))
        async with pool.connection() as connection:
            counts = await (
                await connection.execute(
                    "SELECT walk_id, count(*) FROM reporting_status_walk_records"
                    " WHERE walk_id = ANY(%s) GROUP BY walk_id ORDER BY walk_id",
                    ([largest_values_walk.walk_id, first_unnest_walk.walk_id],),
                )
            ).fetchall()

    assert len(record_writes) == 2
    assert "VALUES" in record_writes[0]
    assert "unnest" in record_writes[1]
    assert counts == [
        (first_unnest_walk.walk_id, len(first_unnest_walk.records)),
        (largest_values_walk.walk_id, len(largest_values_walk.records)),
    ]


async def test_expiry_cleanup_skips_a_walk_with_an_active_page_reader() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await postgres.save_status_walk(_empty_walk("walk_active"), ttl=timedelta(minutes=1))
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE reporting_status_walks SET expires_at = now() - interval '1 second'"
                " WHERE walk_id = 'walk_active'"
            )
        async with pool.connection() as reader, reader.transaction():
            await reader.execute(
                "SELECT walk_id FROM reporting_status_walks"
                " WHERE walk_id = 'walk_active' FOR SHARE"
            )
            await asyncio.wait_for(
                postgres.save_status_walk(_empty_walk("walk_other"), ttl=timedelta(minutes=1)),
                timeout=1,
            )
            async with pool.connection() as observer:
                assert await (
                    await observer.execute(
                        "SELECT count(*) FROM reporting_status_walks"
                        " WHERE walk_id = 'walk_active'"
                    )
                ).fetchone() == (1,)
        await postgres.save_status_walk(_empty_walk("walk_cleanup"), ttl=timedelta(minutes=1))
        async with pool.connection() as observer:
            assert await (
                await observer.execute(
                    "SELECT count(*) FROM reporting_status_walks" " WHERE walk_id = 'walk_active'"
                )
            ).fetchone() == (0,)


async def test_a_missing_postgres_walk_record_rebuilds_from_the_unchanged_ledger() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(postgres, 3)
        handler = ReportingStatusHandler(postgres, page_size=1)
        first = await handler.handle({"view": "periods"}, caller=CALLER)
        cursor = first["pagination"]["cursor"]
        decoded = decode_cursor(cursor)
        async with pool.connection() as connection:
            await connection.execute(
                "DELETE FROM reporting_status_walk_records" " WHERE walk_id = %s AND ordinal = %s",
                (decoded["walk"], decoded["offset"]),
            )
        snapshot_reads = 0
        original = postgres.read_status_snapshot

        async def counted_snapshot(*, caller):
            nonlocal snapshot_reads
            snapshot_reads += 1
            return await original(caller=caller)

        postgres.read_status_snapshot = counted_snapshot  # type: ignore[method-assign]
        second = await handler.handle(
            {"view": "periods", "pagination": {"cursor": cursor}}, caller=CALLER
        )

    assert snapshot_reads == 1
    assert sum(len(second.get(key, ())) for key in ("periods", "revisions")) == 1


async def test_a_postgres_walk_keeps_its_snapshot_after_an_intervening_ledger_write() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(postgres, 2)
        handler = ReportingStatusHandler(postgres, page_size=1)
        first = await handler.handle({"view": "periods"}, caller=CALLER)
        await postgres.commit_obligation(_obligation(_configuration(), ordinal=3))
        pages = [first]
        while pages[-1]["pagination"]["has_more"]:
            pages.append(
                await handler.handle(
                    {
                        "view": "periods",
                        "pagination": {"cursor": pages[-1]["pagination"]["cursor"]},
                    },
                    caller=CALLER,
                )
            )
        current = await ReportingStatusHandler(postgres).handle({"view": "periods"}, caller=CALLER)

    assert len(pages) == 4
    assert all(page["ledger_snapshot_id"] == first["ledger_snapshot_id"] for page in pages)
    assert all(page["ledger_as_of"] == first["ledger_as_of"] for page in pages)
    assert all(page["pagination"]["total_count"] == 4 for page in pages)
    assert "rpo_3" not in {
        period["reporting_obligation_id"] for page in pages for period in page["periods"]
    }
    assert current["ledger_snapshot_id"] != first["ledger_snapshot_id"]
    assert current["pagination"]["total_count"] == 5
    assert "rpo_3" in {period["reporting_obligation_id"] for period in current["periods"]}


async def test_status_snapshot_releases_its_connection_before_decode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with isolated_reporting_pool(autocommit=True, max_size=1) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        started = Event()
        release = Event()
        original = status_snapshot._snapshot_from_text_rows

        def held_decode(*args: Any) -> Any:
            started.set()
            assert release.wait(5)
            return original(*args)

        monkeypatch.setattr(status_snapshot, "_snapshot_from_text_rows", held_decode)
        read = asyncio.create_task(postgres.read_status_snapshot(caller=CALLER))
        try:
            assert await asyncio.wait_for(asyncio.to_thread(started.wait, 2), 3)
            async with pool.connection(timeout=0.25) as connection:
                assert await (await connection.execute("SELECT 1")).fetchone() == (1,)
        finally:
            release.set()
            await read


async def test_status_walk_releases_its_connection_during_serialization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import pg as storage_pg

    async with isolated_reporting_pool(autocommit=True, max_size=1) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        started = Event()
        release = Event()
        original = storage_pg._json

        def held_serialize(value: object) -> str:
            if not started.is_set():
                started.set()
                assert release.wait(5)
            return original(value)

        monkeypatch.setattr(storage_pg, "_json", held_serialize)
        save = asyncio.create_task(
            postgres.save_status_walk(
                _walk_with_record_count("walk_pool", 1), ttl=timedelta(minutes=1)
            )
        )
        try:
            assert await asyncio.wait_for(asyncio.to_thread(started.wait, 2), 3)
            async with pool.connection(timeout=0.25) as connection:
                assert await (await connection.execute("SELECT 1")).fetchone() == (1,)
        finally:
            release.set()
            await save


@pytest.mark.parametrize("operation", ("snapshot", "page", "save", "exact"))
async def test_status_pool_checkout_fails_before_the_buyer_deadline(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    from adcp_reporting_storage.ledger import pg as storage_pg

    async with isolated_reporting_pool(autocommit=True, max_size=1) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        monkeypatch.setattr(storage_pg, "_STATUS_CHECKOUT_SECONDS", 0.15, raising=False)
        async with pool.connection():
            if operation == "snapshot":
                read = postgres.read_status_snapshot(caller=CALLER)
            elif operation == "page":
                read = postgres.read_status_walk_page(
                    caller=CALLER, walk_id="walk_missing", offset=0, limit=1
                )
            elif operation == "exact":
                read = postgres.read_exact_revision(
                    caller=CALLER,
                    reporting_revision_id="rpr_missing",
                    period_close_grace=timedelta(0),
                )
            else:
                read = postgres.save_status_walk(
                    _walk_with_record_count("walk_checkout", 1), ttl=timedelta(minutes=1)
                )
            with pytest.raises(LedgerConflictError) as error:
                await asyncio.wait_for(read, timeout=1)
            assert error.value.code == "REPORTING_STATUS_UNAVAILABLE"


async def test_status_pool_checkout_respects_a_shorter_pool_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import pg as storage_pg

    async with isolated_reporting_pool(autocommit=True, max_size=1) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        monkeypatch.setattr(storage_pg, "_STATUS_CHECKOUT_SECONDS", 0.5)
        monkeypatch.setattr(pool, "timeout", 0.05)
        async with pool.connection():
            with pytest.raises(LedgerConflictError) as error:
                await asyncio.wait_for(
                    postgres.read_status_walk_page(
                        caller=CALLER, walk_id="walk_missing", offset=0, limit=1
                    ),
                    timeout=0.3,
                )
            assert error.value.code == "REPORTING_STATUS_UNAVAILABLE"


@pytest.mark.slow
async def test_a_740_record_postgres_walk_reads_only_one_snapshot_and_bounded_pages() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(postgres, 370)
        snapshot_reads = 0
        page_sizes: list[int] = []
        continuation_queries: list[tuple[str, Any]] = []
        original_snapshot = postgres.read_status_snapshot
        original_page = postgres.read_status_walk_page

        async def counted_snapshot(*, caller):
            nonlocal snapshot_reads
            snapshot_reads += 1
            return await original_snapshot(caller=caller)

        async def counted_page(**kwargs):
            page = await original_page(**kwargs)
            if page is not None:
                page_sizes.append(len(page.walk.records))
            return page

        postgres.read_status_snapshot = counted_snapshot  # type: ignore[method-assign]
        postgres.read_status_walk_page = counted_page  # type: ignore[method-assign]
        handler = ReportingStatusHandler(postgres)
        request: dict[str, Any] = {"view": "periods", "pagination": {"max_results": 100}}
        pages = [await handler.handle(request, caller=CALLER)]

        original_connection = postgres._connection

        class TracedConnection:
            def __init__(self, connection: Any) -> None:
                self._connection = connection

            def transaction(self) -> Any:
                return self._connection.transaction()

            async def execute(self, query: str, params: Any = None) -> Any:
                continuation_queries.append((query, params))
                return await self._connection.execute(query, params)

        @asynccontextmanager
        async def traced_connection(*, timeout: float | None = None):
            async with original_connection(timeout=timeout) as connection:
                yield TracedConnection(connection)

        postgres._connection = traced_connection  # type: ignore[method-assign]
        while pages[-1]["pagination"]["has_more"]:
            request = {
                "view": "periods",
                "pagination": {
                    "max_results": 100,
                    "cursor": pages[-1]["pagination"]["cursor"],
                },
            }
            pages.append(await handler.handle(request, caller=CALLER))

    assert len(pages) == 8
    assert snapshot_reads == 1
    assert page_sizes == [100, 100, 100, 100, 100, 100, 40]
    record_queries = [
        (query, params)
        for query, params in continuation_queries
        if "FROM reporting_status_walk_records" in query
    ]
    assert len(record_queries) == 7
    assert all("LIMIT %s" in query and params[2] == 100 for query, params in record_queries)
    assert not any(
        "SELECT to_jsonb(r) FROM reporting_" in query for query, _ in continuation_queries
    )
