from __future__ import annotations

import asyncio
import struct
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import pytest

psycopg_pool = pytest.importorskip("psycopg_pool")

from adcp_reporting_storage.ledger import status_snapshot
from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore

from adcp.reporting.ledger.consumer_status import ConsumerStatusIngest
from adcp.reporting.ledger.models import ConsumerStatusRecord

ACCOUNT = "account_1"
CONSUMER = "buyer_1"
_CANCEL_REQUEST = struct.pack("!i", 80877102)


def _message(kind: bytes, body: bytes = b"") -> bytes:
    return kind + struct.pack("!i", len(body) + 4) + body


_NO_ROWS_OF_ONE_TEXT_COLUMN = _message(
    b"T", struct.pack("!h", 1) + b"column\0" + struct.pack("!ihihih", 0, 0, 25, -1, -1, 0)
)


async def _read_body(reader: asyncio.StreamReader) -> bytes:
    (length,) = struct.unpack("!i", await reader.readexactly(4))
    return await reader.readexactly(length - 4)


class _ScriptedPostgres:
    def __init__(self, *, stall_on: str) -> None:
        self.stall_on = stall_on
        self.stalled = asyncio.Event()
        self.cancel_requested = asyncio.Event()
        self.commands: list[str] = []
        self.on_commit: Callable[[], None] = lambda: None

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            await self._serve(reader, writer)
        except asyncio.IncompleteReadError:
            pass
        finally:
            writer.close()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if (await _read_body(reader)).startswith(_CANCEL_REQUEST):
            self.cancel_requested.set()
            return
        writer.write(
            _message(b"R", struct.pack("!i", 0))
            + _message(b"S", b"client_encoding\0UTF8\0")
            + _message(b"K", struct.pack("!ii", 1, 1))
            + _message(b"Z", b"I")
        )
        sql, status = "", b"I"
        while (kind := await reader.readexactly(1)) != b"X":
            body = await _read_body(reader)
            if kind == b"P":
                sql = body.split(b"\0")[1].decode()
                writer.write(_message(b"1"))
            elif kind == b"B":
                writer.write(_message(b"2"))
            elif kind == b"D":
                selects = sql.startswith("SELECT")
                writer.write(_NO_ROWS_OF_ONE_TEXT_COLUMN if selects else _message(b"n"))
            elif kind == b"E":
                status = await self._execute(writer, sql, status)
            elif kind == b"S":
                writer.write(_message(b"Z", status))
            elif kind == b"Q":
                sql = body[:-1].decode()
                if sql.startswith("SELECT"):
                    writer.write(_NO_ROWS_OF_ONE_TEXT_COLUMN)
                status = await self._execute(writer, sql, status)
                writer.write(_message(b"Z", status))

    async def _execute(self, writer: asyncio.StreamWriter, sql: str, status: bytes) -> bytes:
        verb = sql.split()[0]
        self.commands.append(verb if verb == "SELECT" else sql)
        if sql == "COMMIT":
            self.on_commit()
        if verb == self.stall_on and not self.stalled.is_set():
            self.stalled.set()
            await asyncio.wait_for(self.cancel_requested.wait(), timeout=30)
        writer.write(_message(b"C", (b"SELECT 0" if verb == "SELECT" else verb.encode()) + b"\0"))
        if sql in ("COMMIT", "ROLLBACK"):
            return b"I"
        return b"T" if verb == "BEGIN" else status


class _StoreWithoutRows(PgReportingLedgerStore):
    def __init__(self, pool: Any) -> None:
        super().__init__(pool=pool)
        self.stored: dict[str, ConsumerStatusRecord] = {}

    async def plan_consumer_statuses(
        self, account_id: str, statuses: Any, cursor: Any = None
    ) -> Any:
        return SimpleNamespace(
            account_id=account_id,
            fingerprint=(),
            statuses=(),
            intents=(),
            cursor=SimpleNamespace(),
            next_snapshot=None,
            evidence={},
            leaf_ids={},
        )

    async def resolve_consumer_status_replay(
        self, status: ConsumerStatusRecord
    ) -> ConsumerStatusRecord | None:
        return self.stored.get(status.reporting_status_id)

    async def _issue_scope_storage_on(self, connection: Any) -> bool:
        return False


@asynccontextmanager
async def _store_on(
    database: _ScriptedPostgres, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[_StoreWithoutRows]:
    async def unchanged_fingerprint(*args: Any, **kwargs: Any) -> tuple[()]:
        return ()

    async def accept(self: ConsumerStatusIngest, record: Any) -> Any:
        return record

    monkeypatch.setattr(status_snapshot, "read_snapshot_fingerprint_on", unchanged_fingerprint)
    monkeypatch.setattr(ConsumerStatusIngest, "_validate_against_configuration", accept)
    server = await asyncio.start_server(database.serve, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    pool = psycopg_pool.AsyncConnectionPool(
        f"host=127.0.0.1 port={port} user=adcp dbname=adcp sslmode=disable gssencmode=disable",
        kwargs={"prepare_threshold": None},
        min_size=1,
        max_size=2,
        open=False,
    )
    async with server, pool:
        await pool.wait()
        yield _StoreWithoutRows(pool)


def _statement(hour: int) -> dict[str, Any]:
    return {
        "reporting_status_id": f"status_2026_09_01_{hour:02d}00",
        "delivery_config_id": "daily_reporting",
        "delivery_config_version": 1,
        "report_definition_id": "daily_delivery_v1",
        "period": {
            "start": f"2026-09-01T{hour:02d}:00:00Z",
            "end": f"2026-09-01T{hour + 1:02d}:00:00Z",
            "source_timezone": "UTC",
        },
        "consumer_status": "obligation_missing",
        "status_as_of": "2026-09-01T12:00:00Z",
    }


async def test_deadline_while_a_savepoint_opens_fails_only_the_unfinished_statements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = _ScriptedPostgres(stall_on="SAVEPOINT")
    async with _store_on(database, monkeypatch) as store:
        ingest = ConsumerStatusIngest(store, enabled=True, chunk_size=1, time_budget_seconds=1)
        earlier = ingest._to_record(
            _statement(1),
            account_id=ACCOUNT,
            consumer_id=CONSUMER,
            recorded_at=datetime.now(timezone.utc),
        )
        store.stored[earlier.reporting_status_id] = earlier
        result = await ingest.handle(
            {"statuses": [_statement(1), _statement(2), _statement(3)]},
            account_id=ACCOUNT,
            consumer_id=CONSUMER,
        )

    assert database.stalled.is_set()
    assert database.commands[-1] == "ROLLBACK"
    assert [item["result"] for item in result["results"]] == ["unchanged", "failed", "failed"]
    assert [item["errors"][0]["code"] for item in result["results"][1:]] == [
        "PROCESSING_DEADLINE_EXCEEDED",
        "PROCESSING_DEADLINE_EXCEEDED",
    ]


async def test_deadline_while_a_chunk_commits_replays_as_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = _ScriptedPostgres(stall_on="COMMIT")
    async with _store_on(database, monkeypatch) as store:
        written: dict[str, ConsumerStatusRecord] = {}

        async def write(status: ConsumerStatusRecord) -> tuple[ConsumerStatusRecord, bool]:
            written[status.reporting_status_id] = status
            return status, True

        monkeypatch.setattr(store, "record_consumer_status_with_lifecycle", write)
        database.on_commit = lambda: store.stored.update(written)
        ingest = ConsumerStatusIngest(store, enabled=True, time_budget_seconds=1)
        request = {"statuses": [_statement(1)]}
        first = await ingest.handle(request, account_id=ACCOUNT, consumer_id=CONSUMER)
        resent = await ingest.handle(request, account_id=ACCOUNT, consumer_id=CONSUMER)

    assert database.stalled.is_set()
    assert first["results"][0]["errors"][0]["code"] == "PROCESSING_DEADLINE_EXCEEDED"
    assert first["results"][0]["errors"][0].get("recovery", "transient") == "transient"
    assert resent["results"][0]["result"] == "unchanged"
