import asyncio
import hashlib
import json
import logging
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from adcp_reporting_storage.ledger import pg, status_snapshot

from adcp.reporting.ledger import ReportingStatusHandler
from adcp.reporting.ledger.status_snapshot import (
    ReportingStatusWalkPage,
    _start_status_page_timing,
)
from adcp.reporting.ledger.store import decode_cursor
from adcp.reporting.outbox.status import settled_replay
from tests.test_reporting_status_page_cost import ACCOUNT, CALLER, _staging_sized_account_snapshot

_PHASES = (
    "status_raw_db_read_ms",
    "status_json_decode_ms",
    "status_lifecycle_projection_ms",
    "status_compact_walk_serialize_ms",
    "status_render_wall_ms",
    "status_render_thread_cpu_ms",
)


def _timing_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.msg == "Reporting status page timing"]


def _status_store(snapshot: object) -> SimpleNamespace:
    return SimpleNamespace(
        _compact_status_walks=True,
        read_status_snapshot=AsyncMock(return_value=snapshot),
        record_consumer_status_with_lifecycle=AsyncMock(),
        read_status_walk_page=AsyncMock(return_value=None),
        save_status_walk=AsyncMock(),
    )


@pytest.mark.asyncio
async def test_first_page_timing_preserves_response_bytes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    snapshot = settled_replay(_staging_sized_account_snapshot())
    store = _status_store(snapshot)
    handler = ReportingStatusHandler(store, consumer_status_enabled=True, page_node_budget=None)
    request = {"view": "periods", "pagination": {"max_results": 100}}

    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        response = await handler.handle(request, caller=CALLER)

    records = _timing_records(caplog)
    assert len(records) == 1
    fields = records[0].__dict__
    assert fields["account_id"] == ACCOUNT
    assert fields["consumer_id"] == CALLER.consumer_id
    assert len(fields["status_request_id"]) == 32
    assert fields["status_outcome"] == "ok"
    assert all(isinstance(fields[name], float) and fields[name] >= 0 for name in _PHASES)
    assert fields["status_compact_walk_serialize_ms"] > 0
    assert fields["status_render_wall_ms"] > 0
    assert fields["status_render_thread_cpu_ms"] > 0
    assert (
        hashlib.sha256(
            json.dumps(response, sort_keys=True, separators=(",", ":"), default=str).encode()
        ).hexdigest()
        == "04e83dafab36d8002c146c1c64988df3c6b52d370ed7c4018e8ec9d57129e99c"
    )
    assert decode_cursor(response["pagination"]["cursor"])["walk"] == (
        "rplw2_59d88cf9d1aefb6005a30954d54f009c"
    )
    store.save_status_walk.assert_awaited_once()


@pytest.mark.asyncio
async def test_load_failure_emits_one_timing_record(caplog: pytest.LogCaptureFixture) -> None:
    store = _status_store(settled_replay(_staging_sized_account_snapshot()))
    store.read_status_snapshot.side_effect = RuntimeError("snapshot read failed")

    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        with pytest.raises(RuntimeError, match="snapshot read failed"):
            await ReportingStatusHandler(store).handle({"view": "periods"}, caller=CALLER)

    records = _timing_records(caplog)
    assert len(records) == 1
    assert records[0].status_outcome == "RuntimeError"
    assert all(isinstance(getattr(records[0], name), float) for name in _PHASES)
    assert records[0].status_render_wall_ms == 0


@pytest.mark.asyncio
async def test_external_load_failure_emits_one_timing_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    store = _status_store(settled_replay(_staging_sized_account_snapshot()))
    store.read_status_snapshot.side_effect = TimeoutError("snapshot read failed")

    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        with pytest.raises(TimeoutError, match="snapshot read failed"):
            await ReportingStatusHandler(store)._load(CALLER)

    records = _timing_records(caplog)
    assert len(records) == 1
    assert records[0].account_id == ACCOUNT
    assert records[0].consumer_id == CALLER.consumer_id
    assert records[0].status_outcome == "TimeoutError"
    assert all(isinstance(getattr(records[0], name), float) for name in _PHASES)


@pytest.mark.asyncio
async def test_walk_save_failure_emits_one_timing_record(caplog: pytest.LogCaptureFixture) -> None:
    store = _status_store(settled_replay(_staging_sized_account_snapshot()))
    store.save_status_walk.side_effect = RuntimeError("walk save failed")

    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        with pytest.raises(RuntimeError, match="walk save failed"):
            await ReportingStatusHandler(store).handle(
                {"view": "periods", "pagination": {"max_results": 100}}, caller=CALLER
            )

    records = _timing_records(caplog)
    assert len(records) == 1
    assert records[0].status_outcome == "RuntimeError"
    assert all(isinstance(getattr(records[0], name), float) for name in _PHASES)
    assert records[0].status_render_wall_ms > 0


@pytest.mark.asyncio
async def test_continuation_read_failure_emits_one_timing_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    store = _status_store(settled_replay(_staging_sized_account_snapshot()))
    handler = ReportingStatusHandler(store)
    first = await handler.handle(
        {"view": "periods", "pagination": {"max_results": 100}}, caller=CALLER
    )
    store.read_status_walk_page.side_effect = TimeoutError("walk read failed")
    caplog.clear()

    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        with pytest.raises(TimeoutError, match="walk read failed"):
            await handler.handle(
                {
                    "view": "periods",
                    "pagination": {"max_results": 100, "cursor": first["pagination"]["cursor"]},
                },
                caller=CALLER,
            )

    records = _timing_records(caplog)
    assert len(records) == 1
    assert records[0].status_outcome == "TimeoutError"
    assert all(isinstance(getattr(records[0], name), float) for name in _PHASES)


@pytest.mark.asyncio
async def test_external_walk_save_failure_emits_one_timing_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    snapshot = settled_replay(_staging_sized_account_snapshot())
    handler = ReportingStatusHandler(None, consumer_status_enabled=True, page_node_budget=None)
    _start_status_page_timing(ACCOUNT, CALLER.consumer_id)
    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        _, walk = await asyncio.to_thread(
            handler._render_snapshot_result,
            {"view": "periods", "pagination": {"max_results": 100}},
            caller=CALLER,
            snapshot=snapshot,
            materialize_walk=True,
        )
        assert _timing_records(caplog) == []
        assert walk is not None
        store = SimpleNamespace(_persist_status_walk=AsyncMock(side_effect=RuntimeError("save")))
        with pytest.raises(RuntimeError, match="save"):
            await pg.PgReportingLedgerStore.save_status_walk(store, walk, ttl=timedelta(minutes=1))

    records = _timing_records(caplog)
    assert len(records) == 1
    assert records[0].status_outcome == "RuntimeError"
    assert all(isinstance(getattr(records[0], name), float) for name in _PHASES)


@pytest.mark.asyncio
async def test_external_walk_save_success_emits_one_timing_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    snapshot = settled_replay(_staging_sized_account_snapshot())
    handler = ReportingStatusHandler(None, consumer_status_enabled=True, page_node_budget=None)
    _start_status_page_timing(ACCOUNT, CALLER.consumer_id)
    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        _, walk = await asyncio.to_thread(
            handler._render_snapshot_result,
            {"view": "periods", "pagination": {"max_results": 100}},
            caller=CALLER,
            snapshot=snapshot,
            materialize_walk=True,
        )
        assert _timing_records(caplog) == []
        assert walk is not None
        store = SimpleNamespace(_persist_status_walk=AsyncMock())
        await pg.PgReportingLedgerStore.save_status_walk(store, walk, ttl=timedelta(minutes=1))

    records = _timing_records(caplog)
    assert len(records) == 1
    assert records[0].account_id == ACCOUNT
    assert records[0].consumer_id == CALLER.consumer_id
    assert records[0].status_outcome == "ok"
    assert all(isinstance(getattr(records[0], name), float) for name in _PHASES)


def test_continuation_timing_preserves_response_bytes(caplog: pytest.LogCaptureFixture) -> None:
    snapshot = settled_replay(_staging_sized_account_snapshot())
    handler = ReportingStatusHandler(None, consumer_status_enabled=True, page_node_budget=None)
    first, walk = handler._render_snapshot_result(
        {"view": "periods", "pagination": {"max_results": 100}},
        caller=CALLER,
        snapshot=snapshot,
        materialize_walk=True,
    )
    assert walk is not None
    page = ReportingStatusWalkPage(replace(walk, records=walk.records[100:200]), len(walk.records))
    request = {
        "view": "periods",
        "pagination": {"max_results": 100, "cursor": first["pagination"]["cursor"]},
    }
    _start_status_page_timing(ACCOUNT)

    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        response = handler._render_status_walk_page(request, caller=CALLER, page=page, offset=100)

    records = _timing_records(caplog)
    assert len(records) == 1
    fields = records[0].__dict__
    assert fields["account_id"] == ACCOUNT
    assert len(fields["status_request_id"]) == 32
    assert all(isinstance(fields[name], float) and fields[name] >= 0 for name in _PHASES)
    assert fields["status_render_wall_ms"] > 0
    assert (
        hashlib.sha256(
            json.dumps(response, sort_keys=True, separators=(",", ":"), default=str).encode()
        ).hexdigest()
        == "2140da86a9e89b26b875d29edcac888cc92def4531cf8612daaf83a073008201"
    )


@pytest.mark.asyncio
async def test_snapshot_phases_use_existing_database_reads(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = MagicMock()
    result.fetchone = AsyncMock(return_value=("[]",))
    result.fetchall = AsyncMock(return_value=[])
    connection = MagicMock()
    connection.execute = AsyncMock(return_value=result)
    monkeypatch.setattr(pg, "_waiver_storage_on", AsyncMock(return_value=False))
    _start_status_page_timing(ACCOUNT)
    as_of = datetime(2026, 9, 30, tzinfo=timezone.utc)
    _, rows = await status_snapshot.read_snapshot_rows_on(
        connection, account_id=ACCOUNT, as_of=as_of
    )
    snapshot = status_snapshot.project_snapshot_rows(ACCOUNT, as_of, rows)

    with caplog.at_level(logging.INFO, logger="adcp.reporting.ledger.status"):
        response, _ = ReportingStatusHandler(None)._render_snapshot_result(
            {"view": "periods"}, caller=CALLER, snapshot=snapshot, materialize_walk=True
        )

    assert connection.execute.await_count == 10
    assert response["pagination"]["total_count"] == 0
    records = _timing_records(caplog)
    assert len(records) == 1
    fields = records[0].__dict__
    assert fields["status_raw_db_read_ms"] > 0
    assert fields["status_json_decode_ms"] > 0
    assert fields["status_lifecycle_projection_ms"] > 0
