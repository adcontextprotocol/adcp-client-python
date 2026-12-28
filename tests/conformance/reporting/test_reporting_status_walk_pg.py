"""Materialized status walks agree across memory and PostgreSQL."""

from __future__ import annotations

import asyncio
import gc
import json
import os
import time
import weakref
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Event
from typing import Any

import pytest

from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ReportingStatusHandler,
)
from adcp.reporting.ledger.status import ReportingStatusCaller
from adcp.reporting.ledger.status_snapshot import ReportingStatusWalk, ReportingStatusWalkRecord
from adcp.reporting.ledger.store import LedgerConflictError, decode_cursor
from adcp.reporting.service import ReliableReportingService
from tests.conformance.reporting._generation_support import isolated_reporting_pool
from tests.conformance.reporting._production_support import production_harness
from tests.test_reliable_reporting_service import _account_context
from tests.test_reporting_ledger import CALLER, _configuration, _obligation, _revision

psycopg_pool = pytest.importorskip("psycopg_pool")

if not os.environ.get("ADCP_PG_TEST_URL"):
    pytest.skip("ADCP_PG_TEST_URL not set", allow_module_level=True)

from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore  # noqa: E402
from adcp_reporting_storage.ledger.status_snapshot import read_snapshot_rows_on  # noqa: E402
from adcp_reporting_storage.migrations import migrate  # noqa: E402
from adcp_reporting_storage.service import postgres_reliable_reporting_service  # noqa: E402
from psycopg.errors import LockNotAvailable  # noqa: E402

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


async def test_large_status_walk_keeps_exact_records_and_bounded_snapshot_transfer() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(
            pool=pool, clock=lambda: datetime(2027, 3, 1, tzinfo=timezone.utc)
        )
        await _seed(postgres, 1)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO reporting_obligations "
                "SELECT (jsonb_populate_record(NULL::reporting_obligations, "
                "to_jsonb(t) || jsonb_build_object("
                "'reporting_obligation_id', 'rpo_' || n, "
                "'period_key', 'scale_' || n, "
                "'period_start', t.period_start + (n - 1) * interval '1 hour', "
                "'period_end', t.period_end + (n - 1) * interval '1 hour', "
                "'expected_at', t.expected_at + (n - 1) * interval '1 hour', "
                "'scope_resolved_at', t.scope_resolved_at + (n - 1) * interval '1 hour', "
                "'automated_recovery_deadline_at', "
                "t.automated_recovery_deadline_at + (n - 1) * interval '1 hour', "
                "'created_at', t.created_at + (n - 1) * interval '1 hour'))).* "
                "FROM reporting_obligations t CROSS JOIN generate_series(2, 3333) n "
                "WHERE t.reporting_obligation_id = 'rpo_1'"
            )
            await connection.execute(
                "INSERT INTO reporting_revisions "
                "SELECT (jsonb_populate_record(NULL::reporting_revisions, "
                "to_jsonb(t) || jsonb_build_object("
                "'reporting_revision_id', 'rpr_' || n, "
                "'reporting_obligation_id', 'rpo_' || n, "
                "'observed_at', t.observed_at + (n - 1) * interval '1 hour', "
                "'data_through', t.data_through + (n - 1) * interval '1 hour', "
                "'created_at', t.created_at + (n - 1) * interval '1 hour', "
                "'finalized_at', t.finalized_at + (n - 1) * interval '1 hour'))).* "
                "FROM reporting_revisions t CROSS JOIN generate_series(2, 3333) n "
                "WHERE t.reporting_revision_id = 'rpr_1'"
            )
            await connection.execute(
                "INSERT INTO reporting_consumer_statuses "
                "(reporting_status_id, account_id, consumer_id, delivery_config_id, "
                "delivery_config_version, report_definition_id, period_start, period_end, "
                "period_source_timezone, consumer_status, status_as_of, recorded_at, "
                "reporting_obligation_id, reporting_revision_id, observed_revision_content_sha256, "
                "consumer_commit_ref, content_sha256, offering_id) "
                "SELECT 'status_' || n, o.account_id, o.consumer_id, o.delivery_config_id, "
                "o.delivery_config_version, o.report_definition_id, o.period_start, o.period_end, "
                "o.source_timezone, 'received', o.period_end + interval '2 hours', "
                "o.period_end + interval '2 hours', o.reporting_obligation_id, "
                "r.reporting_revision_id, "
                "r.revision_content_sha256, 'commit_' || n, repeat('a', 64), o.offering_id "
                "FROM generate_series(1, 3333) n "
                "JOIN reporting_obligations o ON o.reporting_obligation_id = 'rpo_' || n "
                "JOIN reporting_revisions r ON r.reporting_revision_id = 'rpr_' || n"
            )
            for kind, start, prefix in (
                ("obligation", 2, "rpo_"),
                ("revision", 2, "rpr_"),
                ("consumer_status", 1, "status_"),
            ):
                await connection.execute(
                    "INSERT INTO reporting_ledger_changes "
                    "(account_id, consumer_id, record_kind, record_id) "
                    "SELECT 'acct_1', 'buyer_1', %s, %s || n "
                    "FROM generate_series(%s, 3333) n",
                    (kind, prefix, start),
                )
            _, raw = await read_snapshot_rows_on(connection, account_id=CALLER.account_id)
        assert isinstance(raw["statuses"], list)
        assert isinstance(raw["changes"], str)
        assert len(raw["statuses"]) == 3333
        assert len(json.loads(raw["changes"])) == 9999

        handler = ReportingStatusHandler(postgres, consumer_status_enabled=True)
        request: dict[str, Any] = {"view": "periods", "pagination": {"max_results": 100}}
        started = time.perf_counter()
        first = await handler.handle(request, caller=CALLER)
        first_page_elapsed = time.perf_counter() - started
        async with pool.connection() as connection:
            page_count = await (
                await connection.execute(
                    "SELECT count(*) FROM reporting_status_walk_pages WHERE walk_id = %s",
                    (decode_cursor(first["pagination"]["cursor"])["walk"],),
                )
            ).fetchone()
        assert page_count == (40,)
        pages = [first]
        while pages[-1]["pagination"]["has_more"]:
            request = {
                "view": "periods",
                "pagination": {"max_results": 100, "cursor": pages[-1]["pagination"]["cursor"]},
            }
            pages.append(await handler.handle(request, caller=CALLER))
        walk_elapsed = time.perf_counter() - started
        records = [
            (kind, record[id_key])
            for page in pages
            for kind, section, id_key in (
                ("obligation", "periods", "reporting_obligation_id"),
                ("revision", "revisions", "reporting_revision_id"),
                ("consumer_status", "consumer_statuses", "reporting_status_id"),
            )
            for record in page.get(section, ())
        ]
        assert len(records) == 9999
        assert len(set(records)) == len(records)
        assert all(page["changes_checkpoint"] == first["changes_checkpoint"] for page in pages)
        assert all(page["ledger_snapshot_id"] == first["ledger_snapshot_id"] for page in pages)
        assert all(page["ledger_as_of"] == first["ledger_as_of"] for page in pages)
        assert len(pages) == 100
        assert first_page_elapsed < 30
        assert walk_elapsed < 90
        private = await handler.handle(
            {"view": "periods", "pagination": {"max_results": 100}},
            caller=ReportingStatusCaller(CALLER.account_id, "buyer_2"),
        )
        assert private["pagination"]["total_count"] == 0
        assert not private["periods"]
        assert not private["revisions"]
        assert not private["consumer_statuses"]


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
            assert (await postgres.prune_expired_status_walks(limit=1)).swept == 0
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
            ).fetchone() == (1,)
        assert (await postgres.prune_expired_status_walks(limit=1)).swept == 1
        async with pool.connection() as observer:
            assert await (
                await observer.execute(
                    "SELECT count(*) FROM reporting_status_walks" " WHERE walk_id = 'walk_active'"
                )
            ).fetchone() == (0,)


async def test_expiry_pruning_is_bounded_and_resumable() -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        for ordinal in range(3):
            await postgres.save_status_walk(
                _empty_walk(f"walk_{ordinal}"), ttl=timedelta(minutes=1)
            )
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE reporting_status_walks SET expires_at = now() - interval '1 second'"
            )
        first = await postgres.prune_expired_status_walks(limit=2)
        second = await postgres.prune_expired_status_walks(limit=2)
        third = await postgres.prune_expired_status_walks(limit=2)
        assert (first.swept, first.row_limited, first.time_limited) == (2, 1, 0)
        assert (second.swept, second.row_limited, second.time_limited) == (1, 0, 0)
        assert (third.swept, third.row_limited, third.time_limited) == (0, 0, 0)


async def _retention_walk_count(pool: Any) -> int:
    async with pool.connection() as connection:
        row = await (
            await connection.execute(
                "SELECT count(*) FROM reporting_status_walks"
                " WHERE walk_id LIKE 'rplw2_retention_%'"
            )
        ).fetchone()
    assert row is not None
    return int(row[0])


async def _wait_for_retention_walks(pool: Any, expected: int) -> None:
    deadline = asyncio.get_running_loop().time() + 30
    while asyncio.get_running_loop().time() < deadline:
        count = await _retention_walk_count(pool)
        if count == expected:
            return
        await asyncio.sleep(0.02)
    assert count == expected


async def _seed_retention_walks(store: Any, pool: Any, count: int) -> None:
    walk_id = "rplw2_retention_seed"
    walk = replace(
        _walk_with_record_count(walk_id, 1),
        filters={"walk_format": 2},
        records=(ReportingStatusWalkRecord(0, "obligation", {"input": "{}"}, 0),),
    )
    await store.save_status_walk(walk, ttl=timedelta(minutes=1))
    async with pool.connection() as connection, connection.transaction():
        await connection.execute(
            "INSERT INTO reporting_status_walks"
            " (walk_id, account_id, consumer_id, snapshot_id, source_sequence,"
            " lower_sequence, ledger_as_of, filters, header, total_count, expires_at)"
            " SELECT 'rplw2_retention_' || n, account_id, consumer_id, snapshot_id,"
            " source_sequence, lower_sequence, ledger_as_of, filters, header, total_count,"
            " now() - interval '1 second'"
            " FROM reporting_status_walks, generate_series(1, %s) n WHERE walk_id = %s",
            (count - 1, walk_id),
        )
        await connection.execute(
            "INSERT INTO reporting_status_walk_pages (walk_id, ordinal, payload)"
            " SELECT 'rplw2_retention_' || n, p.ordinal, p.payload"
            " FROM generate_series(1, %s) n CROSS JOIN reporting_status_walk_pages p"
            " WHERE p.walk_id = %s",
            (count - 1, walk_id),
        )
        await connection.execute(
            "UPDATE reporting_status_walks SET expires_at = now() - interval '1 second'"
            " WHERE walk_id = %s",
            (walk_id,),
        )


@pytest.mark.parametrize("autocommit", [False, True])
async def test_pruning_commits_each_batch_before_a_later_failure(autocommit: bool) -> None:
    async with isolated_reporting_pool(autocommit=autocommit) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 21)
        original_connection = store._status_connection
        observed: list[int] = []
        batches = 0

        class FailingConnection:
            def __init__(self, connection: Any) -> None:
                self.connection = connection

            def transaction(self) -> Any:
                return self.connection.transaction()

            async def execute(self, query: str, params: Any = None) -> Any:
                nonlocal batches
                if "WITH expired AS" in query:
                    batches += 1
                    if batches == 2:
                        observed.append(await _retention_walk_count(pool))
                        raise RuntimeError("second batch failed")
                return await self.connection.execute(query, params)

        @asynccontextmanager
        async def failing_connection(*, bulk: bool = False) -> AsyncIterator[Any]:
            async with original_connection(bulk=bulk) as connection:
                yield FailingConnection(connection)

        store._status_connection = failing_connection  # type: ignore[method-assign]
        with pytest.raises(RuntimeError, match="second batch failed"):
            await store.prune_expired_status_walks(limit=21)
        assert observed == [1]
        assert await _retention_walk_count(pool) == 1


async def test_pruning_stops_between_batches() -> None:
    async with isolated_reporting_pool(autocommit=False) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 21)
        checks = 0

        def stopping() -> bool:
            nonlocal checks
            checks += 1
            return checks > 1

        result = await store.prune_expired_status_walks(limit=21, stopping=stopping)
        assert result.swept == 20
        assert await _retention_walk_count(pool) == 1


async def test_pruning_does_not_commit_caller_transaction() -> None:
    async with isolated_reporting_pool(autocommit=False) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 1)
        async with pool.connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT expires_at FROM reporting_status_walks WHERE walk_id = %s",
                    ("rplw2_retention_seed",),
                )
            ).fetchone()
        assert row is not None
        original_expiry = row[0]
        with pytest.raises(RuntimeError, match="roll back caller"):
            async with store.transaction():
                bound = store._bound_connection()
                assert bound is not None
                await bound.execute(
                    "UPDATE reporting_status_walks SET expires_at = now() + interval '1 hour'"
                    " WHERE walk_id = %s",
                    ("rplw2_retention_seed",),
                )
                with pytest.raises(
                    RuntimeError, match="status-walk pruning.*reporting transaction"
                ):
                    await store.prune_expired_status_walks(limit=1)
                raise RuntimeError("roll back caller")
        async with pool.connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT expires_at FROM reporting_status_walks WHERE walk_id = %s",
                    ("rplw2_retention_seed",),
                )
            ).fetchone()
        assert row is not None
        assert row[0] == original_expiry


@pytest.mark.parametrize("autocommit", [False, True])
async def test_pruning_refuses_caller_transaction_without_changing_timeouts(
    autocommit: bool,
) -> None:
    async with isolated_reporting_pool(autocommit=autocommit, max_size=1) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        async with store.transaction():
            connection = store._bound_connection()
            assert connection is not None
            before = await (
                await connection.execute(
                    "SELECT current_setting('statement_timeout'), current_setting('lock_timeout')"
                )
            ).fetchone()
            with pytest.raises(RuntimeError, match="status-walk pruning.*reporting transaction"):
                await asyncio.wait_for(store.prune_expired_status_walks(limit=1), timeout=1)
            after = await (
                await connection.execute(
                    "SELECT current_setting('statement_timeout'), current_setting('lock_timeout')"
                )
            ).fetchone()
            assert after == before
            await connection.execute("SELECT pg_sleep(3.2)")


@pytest.mark.parametrize("ending", ["commit", "rollback", "cancel"])
async def test_inherited_pruning_binding_ends_with_outer_transaction(ending: str) -> None:
    async with isolated_reporting_pool(autocommit=False, max_size=1) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 1)
        refused = asyncio.Event()
        released = asyncio.Event()
        child_task: asyncio.Task[int] | None = None

        async def inherited_prune() -> int:
            with pytest.raises(RuntimeError, match="status-walk pruning.*reporting transaction"):
                await store.prune_expired_status_walks(limit=1)
            refused.set()
            await released.wait()
            return (await store.prune_expired_status_walks(limit=1)).swept

        async def owner() -> None:
            nonlocal child_task
            async with store.transaction():
                child_task = asyncio.create_task(inherited_prune())
                await refused.wait()
                if ending == "rollback":
                    raise RuntimeError("roll back owner")
                if ending == "cancel":
                    await asyncio.Event().wait()

        if ending == "rollback":
            with pytest.raises(RuntimeError, match="roll back owner"):
                await owner()
        elif ending == "cancel":
            owner_task = asyncio.create_task(owner())
            await refused.wait()
            owner_task.cancel()
            (outcome,) = await asyncio.gather(owner_task, return_exceptions=True)
            assert isinstance(outcome, asyncio.CancelledError)
        else:
            await owner()
        assert child_task is not None
        released.set()
        assert await asyncio.wait_for(child_task, timeout=5) == 1
        assert await _retention_walk_count(pool) == 0


async def test_nested_transaction_keeps_inherited_binding_active_until_outer_exit() -> None:
    async with isolated_reporting_pool(autocommit=False, max_size=1) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 1)
        first_refusal = asyncio.Event()
        second_refusal = asyncio.Event()
        inner_ended = asyncio.Event()
        outer_ended = asyncio.Event()

        async def inherited_prune() -> int:
            with pytest.raises(RuntimeError, match="status-walk pruning.*reporting transaction"):
                await store.prune_expired_status_walks(limit=1)
            first_refusal.set()
            await inner_ended.wait()
            with pytest.raises(RuntimeError, match="status-walk pruning.*reporting transaction"):
                await store.prune_expired_status_walks(limit=1)
            second_refusal.set()
            await outer_ended.wait()
            return (await store.prune_expired_status_walks(limit=1)).swept

        async with store.transaction():
            async with store.transaction():
                child_task = asyncio.create_task(inherited_prune())
                await first_refusal.wait()
            inner_ended.set()
            await second_refusal.wait()
        outer_ended.set()
        assert await asyncio.wait_for(child_task, timeout=5) == 1


@pytest.mark.parametrize("max_size", [1, 2])
async def test_cross_pool_child_pruning_finds_active_outer_transaction(max_size: int) -> None:
    async with isolated_reporting_pool(autocommit=False, max_size=max_size) as outer_pool:
        async with isolated_reporting_pool(autocommit=False, max_size=1) as inner_pool:
            await migrate(outer_pool)
            outer = PgReportingLedgerStore(pool=outer_pool)
            inner = PgReportingLedgerStore(pool=inner_pool)
            await _seed_retention_walks(outer, outer_pool, 1)
            inner_ended = asyncio.Event()
            outer_ended = asyncio.Event()
            first_result: asyncio.Future[str] = asyncio.get_running_loop().create_future()

            async def inherited_prune() -> int:
                await inner_ended.wait()
                try:
                    await asyncio.wait_for(outer.prune_expired_status_walks(limit=1), timeout=0.5)
                except RuntimeError:
                    first_result.set_result("refused")
                except asyncio.TimeoutError:
                    first_result.set_result("blocked")
                else:
                    first_result.set_result("pruned")
                await outer_ended.wait()
                return (await outer.prune_expired_status_walks(limit=1)).swept

            async with outer.transaction():
                async with inner.transaction():
                    child_task = asyncio.create_task(inherited_prune())
                inner_ended.set()
                first = await asyncio.wait_for(first_result, timeout=2)
            outer_ended.set()
            second = await asyncio.wait_for(child_task, timeout=5)
            assert first == "refused"
            assert second == 1


@pytest.mark.parametrize("max_size", [1, 2])
async def test_cross_pool_direct_pruning_finds_active_outer_transaction(max_size: int) -> None:
    async with isolated_reporting_pool(autocommit=False, max_size=max_size) as outer_pool:
        async with isolated_reporting_pool(autocommit=False, max_size=1) as inner_pool:
            await migrate(outer_pool)
            outer = PgReportingLedgerStore(pool=outer_pool)
            inner = PgReportingLedgerStore(pool=inner_pool)
            await _seed_retention_walks(outer, outer_pool, 1)
            async with outer.transaction():
                async with inner.transaction():
                    try:
                        await asyncio.wait_for(
                            outer.prune_expired_status_walks(limit=1), timeout=0.5
                        )
                    except RuntimeError:
                        first = "refused"
                    except asyncio.TimeoutError:
                        first = "blocked"
                    else:
                        first = "pruned"
            assert first == "refused"
            assert await _retention_walk_count(outer_pool) == 1
            assert (await outer.prune_expired_status_walks(limit=1)).swept == 1


async def test_interleaved_pool_savepoint_keeps_both_transactions_bound() -> None:
    async with isolated_reporting_pool(autocommit=False, max_size=1) as outer_pool:
        async with isolated_reporting_pool(autocommit=False, max_size=1) as inner_pool:
            outer = PgReportingLedgerStore(pool=outer_pool)
            inner = PgReportingLedgerStore(pool=inner_pool)

            async def interleaved() -> None:
                async with outer.transaction():
                    connection = outer._bound_connection()
                    async with inner.transaction():
                        assert outer._bound_connection() is connection
                        async with outer.transaction():
                            assert outer._bound_connection() is connection
                            with pytest.raises(
                                RuntimeError, match="status-walk pruning.*reporting transaction"
                            ):
                                await inner.prune_expired_status_walks(limit=1)
                        with pytest.raises(
                            RuntimeError, match="status-walk pruning.*reporting transaction"
                        ):
                            await outer.prune_expired_status_walks(limit=1)

            await asyncio.wait_for(interleaved(), timeout=2)


async def test_inherited_binding_releases_closed_resources_while_child_is_running() -> None:
    async def create_child() -> tuple[
        asyncio.Task[None],
        asyncio.Event,
        weakref.ReferenceType[Any],
        weakref.ReferenceType[Any],
        weakref.ReferenceType[Any],
    ]:
        released = asyncio.Event()

        async def child() -> None:
            await released.wait()

        async with isolated_reporting_pool(autocommit=False, max_size=1) as pool:
            store = PgReportingLedgerStore(pool=pool)
            pool_ref = weakref.ref(pool)

            async def owner() -> (
                tuple[asyncio.Task[None], weakref.ReferenceType[Any], weakref.ReferenceType[Any]]
            ):
                async with store.transaction():
                    connection = store._bound_connection()
                    assert connection is not None
                    task = asyncio.current_task()
                    assert task is not None
                    return asyncio.create_task(child()), weakref.ref(connection), weakref.ref(task)

            owner_task = asyncio.create_task(owner())
            inherited, connection_ref, owner_ref = await owner_task
            del owner_task
        return inherited, released, pool_ref, connection_ref, owner_ref

    inherited, released, pool_ref, connection_ref, owner_ref = await create_child()
    try:
        gc.collect()
        assert not inherited.done()
        assert pool_ref() is None
        assert connection_ref() is None
        assert owner_ref() is None
    finally:
        released.set()
        await inherited


@pytest.mark.parametrize("ending", ["commit", "rollback"])
async def test_inherited_pruning_binding_ends_after_exit_cancellation(
    ending: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from psycopg import AsyncConnection
    from psycopg.transaction import AsyncTransaction

    async with isolated_reporting_pool(autocommit=False, max_size=1) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 1)
        target_connection: list[Any] = [None]
        released = asyncio.Event()
        owner_pid: asyncio.Future[int] = asyncio.get_running_loop().create_future()
        child_task: asyncio.Task[int] | None = None
        command_name = f"_get_{ending}_commands"
        original_commands = getattr(AsyncTransaction, command_name)

        def delayed_commands(transaction: Any) -> Any:
            if transaction._conn is target_connection[0]:
                yield b"SELECT pg_sleep(10)"
            yield from original_commands(transaction)

        monkeypatch.setattr(AsyncTransaction, command_name, delayed_commands)

        async def inherited_prune() -> int:
            await released.wait()
            return (await store.prune_expired_status_walks(limit=1)).swept

        async def owner() -> None:
            nonlocal child_task
            async with store.transaction():
                connection = store._bound_connection()
                target_connection[0] = connection
                row = await (await connection.execute("SELECT pg_backend_pid()")).fetchone()
                assert row is not None
                child_task = asyncio.create_task(inherited_prune())
                owner_pid.set_result(int(row[0]))
                if ending == "rollback":
                    raise RuntimeError("roll back owner")

        owner_task = asyncio.create_task(owner())
        pid = await asyncio.wait_for(owner_pid, timeout=5)
        async with await AsyncConnection.connect(
            os.environ["ADCP_PG_TEST_URL"], autocommit=True
        ) as observer:

            async def wait_for_exit_sql() -> None:
                while True:
                    row = await (
                        await observer.execute(
                            "SELECT query FROM pg_stat_activity WHERE pid = %s", (pid,)
                        )
                    ).fetchone()
                    if row is not None and "pg_sleep" in row[0]:
                        return
                    await asyncio.sleep(0.01)

            await asyncio.wait_for(wait_for_exit_sql(), timeout=5)
            owner_task.cancel()
            (outcome,) = await asyncio.wait_for(
                asyncio.gather(owner_task, return_exceptions=True), timeout=5
            )
            assert isinstance(outcome, asyncio.CancelledError)
        target_connection[0] = None
        assert child_task is not None
        released.set()
        assert await asyncio.wait_for(child_task, timeout=5) == 1


async def test_ordinary_worker_inherits_ended_transaction_binding() -> None:
    async with isolated_reporting_pool(autocommit=False, max_size=1) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 1)
        service = ReliableReportingService(
            store=store,
            account_context=_account_context,
            worker_interval=timedelta(seconds=1),
            maintenance_seconds=0.05,
        )
        try:
            async with store.transaction():
                start_task = asyncio.create_task(service.start())
            await asyncio.wait_for(start_task, timeout=10)
            await asyncio.wait_for(_wait_for_retention_walks(pool, 0), timeout=5)
            assert "status_walk_pruning" in service.maintenance_report
        finally:
            await service.close()


async def test_pruning_reports_pass_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with isolated_reporting_pool(autocommit=False) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 1)
        monkeypatch.setattr(
            "adcp_reporting_storage.ledger.pg._STATUS_WALK_PRUNE_PASS_SECONDS", 0.05
        )
        async with pool.connection() as holder, holder.transaction():
            await holder.execute("LOCK TABLE reporting_status_walks IN ACCESS EXCLUSIVE MODE")
            result = await store.prune_expired_status_walks(limit=1)
            assert (result.swept, result.row_limited, result.time_limited) == (0, 0, 1)
        assert await _retention_walk_count(pool) == 1


async def test_pruning_ends_promptly_behind_a_table_lock() -> None:
    async with isolated_reporting_pool(autocommit=False) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool)
        await _seed_retention_walks(store, pool, 1)
        task: asyncio.Task[Any] | None = None
        try:
            async with pool.connection() as holder, holder.transaction():
                await holder.execute("LOCK TABLE reporting_status_walks IN ACCESS EXCLUSIVE MODE")
                task = asyncio.create_task(store.prune_expired_status_walks(limit=1))
                with pytest.raises(LockNotAvailable):
                    await asyncio.wait_for(asyncio.shield(task), timeout=2)
                assert task.done()
        finally:
            if task is not None:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        assert await _retention_walk_count(pool) == 1


async def test_production_shutdown_does_not_wait_for_blocked_pruning(tmp_path: Any) -> None:
    async with production_harness(
        "postgres", tmp_path / "blocked-retention.sqlite", poll_seconds=0.05, count=1
    ) as h:
        await migrate(h.pool)
        await _seed_retention_walks(h.store, h.pool, 1)
        entered = asyncio.Event()
        release = asyncio.Event()
        original_prune = h.store.prune_expired_status_walks

        async def observed_prune(**kwargs: Any) -> Any:
            entered.set()
            await release.wait()
            return await original_prune(**kwargs)

        h.store.prune_expired_status_walks = observed_prune  # type: ignore[method-assign]
        h.production.maintenance_seconds = 0.05
        h.production._next_maintenance = 0.0
        await asyncio.wait_for(entered.wait(), timeout=5)
        async with h.pool.connection() as holder, holder.transaction():
            await holder.execute("LOCK TABLE reporting_status_walks IN ACCESS EXCLUSIVE MODE")
            release.set()
            await asyncio.wait_for(h.production.aclose(), timeout=2)


@pytest.mark.parametrize("construction", ["direct", "factory"])
async def test_ordinary_worker_prunes_expired_walks(construction: str) -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        service = (
            postgres_reliable_reporting_service(
                pool=pool,
                account_context=_account_context,
                worker_interval=timedelta(seconds=1),
                maintenance_seconds=0.05,
            )
            if construction == "factory"
            else ReliableReportingService(
                store=PgReportingLedgerStore(pool=pool, clock=lambda: NOW),
                account_context=_account_context,
                worker_interval=timedelta(seconds=1),
                maintenance_seconds=0.05,
            )
        )
        store = service.store
        await _seed_retention_walks(store, pool, 3)
        try:
            await service.start()
            await _wait_for_retention_walks(pool, 0)
            assert "status_walk_pruning" in service.maintenance_report
            assert "row_limited" in service.maintenance_report["status_walk_pruning"]
            assert "time_limited" in service.maintenance_report["status_walk_pruning"]
            async with pool.connection() as connection:
                row = await (
                    await connection.execute("SELECT count(*) FROM reporting_status_walk_pages")
                ).fetchone()
            assert row == (0,)
        finally:
            await service.close()


async def test_ordinary_and_production_workers_prune_backlog_while_reading(tmp_path: Any) -> None:
    async with production_harness(
        "postgres", tmp_path / "retention.sqlite", poll_seconds=0.05, count=1
    ) as h:
        store = h.store
        pool = h.pool
        await migrate(pool)
        await _seed_retention_walks(store, pool, 2_001)
        ordinary = ReliableReportingService(
            store=PgReportingLedgerStore(pool=pool),
            account_context=_account_context,
            worker_interval=timedelta(seconds=1),
            maintenance_seconds=1.0,
        )
        h.production.maintenance_seconds = 1.0
        h.production._next_maintenance = 0.0
        caller = ReportingStatusCaller(h.item.config.account_id, h.item.config.consumer_id)
        handler = ReportingStatusHandler(store, page_size=1)
        try:
            async with pool.connection() as reader, reader.transaction():
                await reader.execute(
                    "SELECT walk_id FROM reporting_status_walks"
                    " WHERE walk_id = 'rplw2_retention_seed' FOR SHARE"
                )
                await ordinary.start()
                assert h.production._task is not None and not h.production._task.done()
                assert await _retention_walk_count(pool) > 1
                pages_read = 0
                while await _retention_walk_count(pool) > 1 and pages_read < 10:
                    page = await asyncio.wait_for(
                        handler.handle({"view": "periods"}, caller=caller), timeout=10
                    )
                    assert page["status"] == "completed"
                    pages_read += 1
                assert pages_read > 0
                await _wait_for_retention_walks(pool, 1)
                async with pool.connection() as connection:
                    row = await (
                        await connection.execute(
                            "SELECT count(*) FROM reporting_status_walk_pages"
                            " WHERE walk_id = 'rplw2_retention_seed'"
                        )
                    ).fetchone()
                assert row == (1,)
            await _wait_for_retention_walks(pool, 0)
            assert "status_walk_pruning" in ordinary.maintenance_report
            assert "status_walk_pruning" in h.production.maintenance_report
            assert "row_limited" in ordinary.maintenance_report["status_walk_pruning"]
            assert "time_limited" in ordinary.maintenance_report["status_walk_pruning"]
            assert "row_limited" in h.production.maintenance_report["status_walk_pruning"]
            assert "time_limited" in h.production.maintenance_report["status_walk_pruning"]
            async with pool.connection() as connection:
                row = await (
                    await connection.execute(
                        "SELECT count(*) FROM reporting_status_walk_pages"
                        " WHERE walk_id LIKE 'rplw2_retention_%'"
                    )
                ).fetchone()
            assert row == (0,)
        finally:
            await ordinary.close()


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
                "DELETE FROM reporting_status_walk_pages WHERE walk_id = %s AND ordinal = %s",
                (decoded["walk"], 0),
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


async def test_exact_revision_progresses_while_full_snapshots_compete_for_two_connections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with isolated_reporting_pool(autocommit=True, max_size=2) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        other = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(store, 1)
        service = ReliableReportingService(
            store=store,
            account_context=_account_context,
            caller_resolver=lambda *_: CALLER,
            clock=lambda: NOW,
        )
        started = asyncio.Event()
        release = asyncio.Event()
        original = status_snapshot.read_snapshot_rows_on

        async def hold_snapshot(*args: Any, **kwargs: Any) -> Any:
            started.set()
            await asyncio.wait_for(release.wait(), timeout=8)
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_snapshot, "read_snapshot_rows_on", hold_snapshot)
        reads = [asyncio.create_task(store.read_status_snapshot(caller=CALLER))]
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            reads.append(
                asyncio.create_task(
                    other.read_status_snapshot(caller=ReportingStatusCaller("another", "buyer"))
                )
            )
            await asyncio.sleep(0)
            content = await asyncio.wait_for(
                service._get_revision_content({"reporting_revision_id": "rpr_1"}, None),
                timeout=5,
            )
            assert content["reporting_revision"]["reporting_revision_id"] == "rpr_1"
            assert all(not task.done() for task in reads)
        finally:
            release.set()
            await asyncio.gather(*reads)


@pytest.mark.parametrize("bulk", ["snapshot", "save"])
@pytest.mark.parametrize("producer_first", [True, False])
async def test_latest_close_and_bulk_status_leave_capacity_for_exact_reads(
    bulk: str, producer_first: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from adcp_reporting_storage.ledger import pg as storage_pg
    from psycopg import AsyncConnection

    async with isolated_reporting_pool(autocommit=True, max_size=2) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(store, 1)
        obligation = _obligation(_configuration(), ordinal=2)
        queued = asyncio.Event()

        class ObservedSlots(asyncio.BoundedSemaphore):
            async def acquire(self) -> bool:
                if self.locked():
                    queued.set()
                return await super().acquire()

        slots = ObservedSlots(1)
        monkeypatch.setitem(storage_pg._BULK_POOL_SLOTS, id(pool), slots)

        async def status() -> None:
            if bulk == "snapshot":
                await store.read_status_snapshot(caller=CALLER)
            else:
                await store.save_status_walk(
                    _walk_with_record_count("walk_latest", 1), ttl=timedelta(minutes=1)
                )

        async def close() -> None:
            assert await store.commit_obligation_with_status(obligation) == (obligation, True)

        first, second = (close, status) if producer_first else (status, close)
        tasks = []
        try:
            async with await AsyncConnection.connect(pool.conninfo, **pool.kwargs) as blocker:
                async with blocker.transaction():
                    if producer_first:
                        await blocker.execute(
                            "SELECT pg_advisory_xact_lock(hashtext('adcp.reporting:' || %s))",
                            (obligation.account_id,),
                        )
                    elif bulk == "snapshot":
                        await blocker.execute(
                            "LOCK TABLE reporting_consumer_statuses IN ACCESS EXCLUSIVE MODE"
                        )
                    else:
                        await blocker.execute(
                            "LOCK TABLE reporting_status_walks IN ACCESS EXCLUSIVE MODE"
                        )
                    tasks.append(asyncio.create_task(first()))
                    for _ in range(300):
                        waiting = await (
                            await blocker.execute(
                                "SELECT EXISTS (SELECT FROM pg_locks WHERE NOT granted"
                                " AND pg_backend_pid()=ANY(pg_blocking_pids(pid)))"
                            )
                        ).fetchone()
                        if waiting == (True,):
                            break
                        await asyncio.sleep(0.01)
                    else:
                        pytest.fail("first operation did not reach its PostgreSQL lock")
                    tasks.append(asyncio.create_task(second()))
                    await asyncio.wait_for(queued.wait(), timeout=2)
                    if not producer_first:
                        await asyncio.sleep(3.1)
                    exact = await store.read_exact_revision(
                        caller=CALLER,
                        reporting_revision_id="rpr_1",
                        period_close_grace=timedelta(0),
                    )
                    assert exact is not None and exact.visible
                    assert all(not task.done() for task in tasks)
        finally:
            await asyncio.wait_for(asyncio.gather(*tasks), timeout=3)
        assert await store.commit_obligation_with_status(obligation) == (obligation, False)


async def test_bulk_status_cancellation_at_grant_returns_exactly_one_permit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import pg as storage_pg

    pool = psycopg_pool.AsyncConnectionPool(min_size=0, max_size=2, open=False)
    store = PgReportingLedgerStore(pool=pool)
    slots = asyncio.BoundedSemaphore(1)
    monkeypatch.setitem(storage_pg._BULK_POOL_SLOTS, id(pool), slots)
    acquire = slots.acquire

    async def cancel_at_grant() -> bool:
        granted = await acquire()
        asyncio.get_running_loop().call_soon(owner.cancel)
        return granted

    async def checkout() -> None:
        async with store._checkout_budget(bulk=True):
            await asyncio.sleep(0)
            pytest.fail("cancellation was swallowed")

    monkeypatch.setattr(slots, "acquire", cancel_at_grant)
    owner = asyncio.create_task(checkout())
    with pytest.raises(asyncio.CancelledError):
        await owner
    assert not slots.locked()
    await acquire()
    assert slots.locked()
    slots.release()


async def test_consumer_status_admission_is_shared_and_retryable() -> None:
    pool = psycopg_pool.AsyncConnectionPool(min_size=0, max_size=2, open=False)
    first = PgReportingLedgerStore(pool=pool, consumer_status_admission_timeout=0.05)
    second = PgReportingLedgerStore(pool=pool, consumer_status_admission_timeout=0.05)
    async with first.consumer_status_admission():
        with pytest.raises(LedgerConflictError) as error:
            async with second.consumer_status_admission():
                pytest.fail("a second ingest entered the pool")
        assert error.value.code == "REPORTING_STATUS_UNAVAILABLE"
    async with second.consumer_status_admission():
        assert pool.get_stats().get("requests_num", 0) == 0


async def test_consumer_status_admission_accepts_nonweakref_pool_double() -> None:
    pool = object()
    first = PgReportingLedgerStore(pool=pool)
    second = PgReportingLedgerStore(pool=pool)
    assert first._consumer_status_admission is second._consumer_status_admission
    async with first.consumer_status_admission():
        pass


async def test_consumer_status_deadline_expires_while_waiting_for_admission() -> None:
    from adcp.reporting.ledger import ConsumerStatusIngest

    pool = psycopg_pool.AsyncConnectionPool(min_size=0, max_size=2, open=False)
    store = PgReportingLedgerStore(pool=pool, consumer_status_admission_timeout=1)
    async with store.consumer_status_admission():
        result = await ConsumerStatusIngest(store, enabled=True, time_budget_seconds=0.05).handle(
            {"statuses": [{"reporting_status_id": "queued"}]},
            account_id="account",
            consumer_id="buyer",
        )
    assert result["results"][0]["errors"][0]["code"] == "PROCESSING_DEADLINE_EXCEEDED"
    assert pool.get_stats().get("requests_num", 0) == 0


async def test_status_walk_save_shares_snapshot_slots_and_respects_shorter_pool_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with isolated_reporting_pool(autocommit=True, max_size=2) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        started = asyncio.Event()
        release = asyncio.Event()
        original = status_snapshot.read_snapshot_rows_on

        async def hold_snapshot(*args: Any, **kwargs: Any) -> Any:
            started.set()
            await release.wait()
            return await original(*args, **kwargs)

        monkeypatch.setattr(status_snapshot, "read_snapshot_rows_on", hold_snapshot)
        snapshot = asyncio.create_task(store.read_status_snapshot(caller=CALLER))
        walk = _walk_with_record_count("walk_snapshot", 1)
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            monkeypatch.setattr(pool, "timeout", 0.1)
            with pytest.raises(LedgerConflictError) as error:
                await asyncio.wait_for(
                    store.save_status_walk(walk, ttl=timedelta(minutes=1)), timeout=1
                )
            assert error.value.code == "REPORTING_STATUS_UNAVAILABLE"
            assert pool.get_stats()["pool_available"] == 1
        finally:
            release.set()
            await snapshot
        await store.save_status_walk(walk, ttl=timedelta(minutes=1))


async def test_status_snapshot_releases_its_connection_before_decode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    async with isolated_reporting_pool(autocommit=True, max_size=1) as pool:
        await migrate(pool)
        postgres = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        started = Event()
        release = Event()
        original = status_snapshot._snapshot_from_rows

        def held_decode(*args: Any) -> Any:
            started.set()
            assert release.wait(5)
            return original(*args)

        monkeypatch.setattr(status_snapshot, "_snapshot_from_rows", held_decode)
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

            async def execute(self, query: str, params: Any = None, **kwargs: Any) -> Any:
                continuation_queries.append((query, params))
                return await self._connection.execute(query, params, **kwargs)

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
        if "FROM reporting_status_walk_pages" in query
    ]
    assert len(record_queries) == 7
    assert all("ordinal >= %s AND ordinal <= %s" in query for query, _ in record_queries)
    assert not any(
        "SELECT to_jsonb(r) FROM reporting_" in query for query, _ in continuation_queries
    )


async def test_durable_pages_match_the_original_snapshot_during_a_concurrent_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from adcp.reporting.ledger.store import encode_cursor

    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        writer = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        reader = PgReportingLedgerStore(pool=pool, clock=lambda: NOW + timedelta(days=1))
        await _seed(writer, 12)
        snapshot = await writer.read_status_snapshot(caller=CALLER)
        first = ReportingStatusHandler(writer, page_node_budget=300)
        other = ReportingStatusHandler(reader, page_node_budget=300)
        request: dict[str, Any] = {"view": "periods", "pagination": {"max_results": 3}}
        page = await first.handle(request, caller=CALLER)
        assert page["pagination"]["total_count"] == 24

        async def no_reload(**kwargs: Any) -> None:
            raise AssertionError("a saved cursor must not reload the live account")

        monkeypatch.setattr(reader, "read_status_snapshot", no_reload)
        saved = []
        first_cursor = page["pagination"]["cursor"]
        reference_request = request
        while True:
            expected = first.render_snapshot(reference_request, caller=CALLER, snapshot=snapshot)
            pagination = page["pagination"]
            if pagination["has_more"]:
                decoded = decode_cursor(pagination["cursor"])
                assert decoded.pop("walk")
                pagination = {**pagination, "cursor": encode_cursor(decoded)}
            assert {**page, "pagination": pagination} == expected
            saved.extend(row["reporting_revision_id"] for row in page["revisions"])
            if not pagination["has_more"]:
                break
            request = {
                "view": "periods",
                "pagination": {"max_results": 7, "cursor": page["pagination"]["cursor"]},
            }
            reference_request = {
                "view": "periods",
                "pagination": {"max_results": 7, "cursor": pagination["cursor"]},
            }
            if request["pagination"]["cursor"] == first_cursor:
                page, _ = await asyncio.gather(
                    other.handle(request, caller=CALLER),
                    writer.commit_obligation(_obligation(_configuration(), ordinal=13)),
                )
                assert await other.handle(request, caller=CALLER) == page
            else:
                page = await other.handle(request, caller=CALLER)
        assert saved == [f"rpr_{n}" for n in range(1, 13)]


async def test_multi_page_walk_fails_if_storage_disappears_during_save(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    availability = iter((True, False))

    async def unavailable(connection: Any) -> bool:
        return next(availability)

    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        store = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(store, 2)
        monkeypatch.setattr(store, "_status_walks_ready", unavailable)
        handler = ReportingStatusHandler(store, page_size=1)
        with pytest.raises(LedgerConflictError) as error:
            await handler.handle({"view": "periods"}, caller=CALLER)
        assert error.value.code == "REPORTING_STATUS_UNAVAILABLE"


@pytest.mark.parametrize("durable", [False, True])
async def test_cursor_replay_after_revision_readability_changes(durable: bool) -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        store = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        if durable:
            await migrate(pool)
        else:
            await store.create_schema()
        await _seed(store, 2)
        complete = await ReportingStatusHandler(store).handle({"view": "periods"}, caller=CALLER)
        assert complete["pagination"] == {"total_count": 4, "has_more": False}
        handler = ReportingStatusHandler(store, page_size=2)
        first = await handler.handle({"view": "periods"}, caller=CALLER)
        cursor = first["pagination"]["cursor"]
        request = {"view": "periods", "pagination": {"cursor": cursor}}
        second = await handler.handle(request, caller=CALLER)
        assert second["periods"][0]["health"] == "complete"
        await store.set_revision_readable(
            account_id=CALLER.account_id, reporting_revision_id="rpr_2", readable=False
        )
        if durable:
            assert await handler.handle(request, caller=CALLER) == second
        else:
            with pytest.raises(LedgerConflictError) as error:
                await handler.handle(request, caller=CALLER)
            assert error.value.code == "CURSOR_SNAPSHOT_MISMATCH"
        assert decode_cursor(cursor)["walk"]
        fresh = await ReportingStatusHandler(store).handle({"view": "periods"}, caller=CALLER)
        assert fresh["ledger_snapshot_id"] == first["ledger_snapshot_id"]
        assert fresh["periods"][1]["health"] == "action_required"


async def test_saved_wire_pages_remain_readable_after_the_storage_upgrade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        await migrate(pool)
        old = PgReportingLedgerStore(pool=pool, clock=lambda: NOW)
        await _seed(old, 2)
        monkeypatch.setattr(old, "_compact_status_walks", False)
        first = await ReportingStatusHandler(old, page_size=1).handle(
            {"view": "periods"}, caller=CALLER
        )
        cursor = first["pagination"]["cursor"]
        assert decode_cursor(cursor)["walk"].startswith("rplw_")
        await old.commit_obligation(_obligation(_configuration(), ordinal=3))

        current = PgReportingLedgerStore(pool=pool, clock=lambda: NOW + timedelta(days=1))
        second = await ReportingStatusHandler(current, page_size=1).handle(
            {"view": "periods", "pagination": {"cursor": cursor}}, caller=CALLER
        )
        assert second["pagination"]["total_count"] == 4
        assert second["ledger_snapshot_id"] == first["ledger_snapshot_id"]
        assert second["revisions"][0]["reporting_revision_id"] == "rpr_1"
