"""PostgreSQL checkpoint writes for a whole account's status scopes."""

import asyncio
import itertools
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from adcp_reporting_storage import PgReportingLedgerStore, PgStatusNotificationStore
from adcp_reporting_storage.ledger.status_snapshot import settle_snapshot_on
from adcp_reporting_storage.outbox import status_pg

from adcp.reporting.ledger.notification_models import ReportingNotificationError

from ._generation_support import configuration, isolated_reporting_pool, revision_for
from ._reliable_support import run_projection_in_test_interpreter
from .test_reporting_notification_outbox import statement
from .test_reporting_status_selector_epoch import mark_v1
from .test_reporting_status_transactions import _slow_checkpoint_updates, _status_backlog

_STATUS_TABLES = (
    "reporting_status_scope_checkpoints",
    "reporting_status_notification_events",
    "reporting_status_notification_expansions",
)


class _DiscardWritesError(Exception):
    pass


async def _count(ledger: PgReportingLedgerStore, table: str) -> int:
    async with ledger._pool.connection() as connection:
        row = await (await connection.execute(f"SELECT count(*) FROM {table}")).fetchone()
    return int(row[0])


async def _status_rows(connection: Any) -> dict[str, list[str]]:
    tables = {}
    for table in _STATUS_TABLES:
        found = await (
            await connection.execute(
                f"SELECT to_jsonb(t)::text FROM {table} t ORDER BY to_jsonb(t)::text"
            )
        ).fetchall()
        tables[table] = [row[0] for row in found]
    return tables


@pytest.mark.parametrize("operation", ["baseline", "selector_rebuild"])
async def test_full_checkpoint_writes_do_not_starve_account_writer(
    operation: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(status_pg, "run_status_projection", run_projection_in_test_interpreter)
    async with _status_backlog(baseline=operation != "baseline") as backlog:
        ledger, status, clock, _, obligations = backlog
        if operation == "selector_rebuild":
            await mark_v1(SimpleNamespace(ledger=ledger, status=status))
            assert (await status.rebuild_one()).did_work

        async def turn() -> bool:
            if operation == "baseline":
                return await status.baseline(account_id="acct_a")
            return (await status.rebuild_one()).did_work

        clock.live = True
        await _slow_checkpoint_updates(ledger)
        locked = asyncio.Event()
        method = "_apply_on" if operation == "baseline" else "_commit_prepared_status_on"
        write_checkpoints = getattr(status, method)

        async def writing(*args: Any, **kwargs: Any) -> Any:
            locked.set()
            return await write_checkpoints(*args, **kwargs)

        monkeypatch.setattr(status, method, writing)
        record = statement(obligations[0])
        working = asyncio.create_task(turn())
        try:
            await asyncio.wait_for(locked.wait(), 5)
            async with ledger.transaction(), ledger._connection() as writer:
                await writer.execute("SET LOCAL lock_timeout = '600ms'")
                assert await ledger.record_consumer_status(record) == (record, True)
        finally:
            assert await asyncio.wait_for(working, 5)
        assert await ledger.record_consumer_status(record) == (record, False)


async def test_batched_checkpoint_writes_match_one_by_one_writes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _status_backlog(count=3) as (ledger, status, clock, _, obligations):
        revision, rows = revision_for(obligations[0])
        await ledger.commit_revision(revision, rows)
        clock.frozen = max(
            obligation.automated_recovery_deadline_at for obligation in obligations
        ) + timedelta(hours=1)
        monkeypatch.setattr(status_pg, "_CHECKPOINT_BATCH_SIZE", 2)
        sent: list[Any] = []
        enqueue = status._enqueue_status_on

        async def recording(connection: Any, event: Any) -> None:
            sent.append(event)
            await enqueue(connection, event)

        monkeypatch.setattr(status, "_enqueue_status_on", recording)

        async def one_by_one(connection: Any, snapshot: Any, through: int) -> int:
            await status._lock_scopes_on(connection, snapshot)
            prepared = status_pg._prepare_status_updates(
                snapshot,
                await status._checkpoint_input_on(connection, snapshot),
                status.escalation,
                fired_at=clock(),
                source_sequence=through,
                baseline=False,
                reconciliation=None,
                consumer_status_enabled=True,
                revision_transition=None,
            )
            count = 0
            for checkpoint, event in zip(prepared.checkpoints, prepared.events, strict=True):
                await status._write_on(connection, checkpoint)
                if event is not None:
                    await status._enqueue_status_on(connection, event)
                    count += 1
            return count

        async def batched(connection: Any, snapshot: Any, through: int) -> int:
            return await status._apply_on(connection, snapshot, through=through)

        outcomes = []
        async with status._transaction("acct_a") as connection:
            snapshot = await settle_snapshot_on(ledger, connection, account_id="acct_a")
            through = await status._account_on(connection, "acct_a") + 1
            for write in (one_by_one, batched):
                numbers = itertools.count(1)
                monkeypatch.setattr(
                    "adcp.reporting.outbox.status.uuid4",
                    lambda: UUID(int=next(numbers), version=4),
                )
                sent.clear()
                with pytest.raises(_DiscardWritesError):
                    async with connection.transaction():
                        count = await write(connection, snapshot, through)
                        outcomes.append((count, list(sent), await _status_rows(connection)))
                        raise _DiscardWritesError
        expected, actual = outcomes
        assert expected[0] > 1
        assert len(expected[2]["reporting_status_scope_checkpoints"]) == 6
        assert actual == expected


@pytest.mark.parametrize(("scopes", "batches"), [(0, []), (256, [256]), (257, [256, 1])])
async def test_baseline_writes_checkpoints_in_bounded_batches(
    scopes: int, batches: list[int]
) -> None:
    async with isolated_reporting_pool(autocommit=True) as pool:
        ledger = PgReportingLedgerStore(pool=pool, notifications=True)
        status = PgStatusNotificationStore(ledger)
        await status.create_schema()
        for ordinal in range(scopes):
            await ledger.put_configuration(
                replace(
                    configuration(),
                    delivery_config_id=f"daily-{ordinal}",
                    media_buy_ids=(f"mb-{ordinal}",),
                )
            )
        async with pool.connection() as connection:
            await connection.execute(
                "CREATE TABLE checkpoint_batches (position SERIAL, size BIGINT)"
            )
            await connection.execute(
                "CREATE FUNCTION log_checkpoint_batch() RETURNS trigger LANGUAGE plpgsql AS $$"
                " BEGIN INSERT INTO checkpoint_batches (size) SELECT count(*) FROM changed;"
                " RETURN NULL; END $$"
            )
            await connection.execute(
                "CREATE TRIGGER log_checkpoint_batch AFTER UPDATE"
                " ON reporting_status_scope_checkpoints REFERENCING NEW TABLE AS changed"
                " FOR EACH STATEMENT EXECUTE FUNCTION log_checkpoint_batch()"
            )
        assert await status.baseline(account_id="acct_a")
        async with pool.connection() as connection:
            logged = await (
                await connection.execute("SELECT size FROM checkpoint_batches ORDER BY position")
            ).fetchall()
        assert [row[0] for row in logged] == batches
        checkpoints = await status.checkpoints(account_id="acct_a")
        assert len(checkpoints) == scopes
        assert len({checkpoint.scope.checkpoint_key for checkpoint in checkpoints}) == scopes
        assert await status.baseline_ready(account_id="acct_a")


@pytest.mark.parametrize("failure", ["skipped_row", "refused_row"])
async def test_failed_checkpoint_batch_rolls_back_the_whole_baseline(
    failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _status_backlog(count=3, baseline=False) as (ledger, status, _, _, _):
        from psycopg.errors import CheckViolation

        monkeypatch.setattr(status_pg, "_CHECKPOINT_BATCH_SIZE", 3)
        body = (
            "RETURN NULL"
            if failure == "skipped_row"
            else "RAISE EXCEPTION 'status_projection_writer_fenced' USING ERRCODE='23514'"
        )
        async with ledger._pool.connection() as connection:
            await connection.execute(
                "CREATE FUNCTION fail_checkpoint() RETURNS trigger LANGUAGE plpgsql AS $$"
                f" BEGIN {body}; END $$"
            )
            await connection.execute(
                "CREATE TRIGGER fail_checkpoint BEFORE UPDATE ON reporting_status_scope_checkpoints"
                " FOR EACH ROW WHEN (NEW.delivery_config_id='daily-2'"
                " AND NEW.scope_kind='configuration') EXECUTE FUNCTION fail_checkpoint()"
            )
        error, message = (
            (ReportingNotificationError, "status_projection_fence_lost")
            if failure == "skipped_row"
            else (CheckViolation, "status_projection_writer_fenced")
        )
        with pytest.raises(error, match=message):
            await status.baseline(account_id="acct_a")
        for table in (*_STATUS_TABLES, "reporting_status_accounts"):
            assert await _count(ledger, table) == 0, table
        async with ledger._pool.connection() as connection:
            await connection.execute(
                "DROP TRIGGER fail_checkpoint ON reporting_status_scope_checkpoints"
            )
        assert await status.baseline(account_id="acct_a")
        assert len(await status.checkpoints(account_id="acct_a")) == 6
