from __future__ import annotations

from collections.abc import Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ConsumerStatusTiming:
    account_id: str
    consumer_id: str
    item_count: int
    item_validation_ns: list[int] = field(init=False)
    item_replay_ns: list[int] = field(init=False)
    item_write_ns: list[int] = field(init=False)
    snapshot_sql_ns: dict[str, int] = field(default_factory=dict)
    freshness_sql_ns: dict[str, int] = field(default_factory=dict)
    lock_wait_ns: int = 0
    lock_hold_ns: int = 0
    lock_wait_samples_ns: list[int] = field(default_factory=list)
    lock_hold_samples_ns: list[int] = field(default_factory=list)
    decode_ns: int = 0
    plan_ns: int = 0
    intents_ns: int = 0
    dirty_ns: int = 0
    commit_ns: int = 0
    chunks: int = 0
    replans: int = 0

    def __post_init__(self) -> None:
        self.item_validation_ns = [0] * self.item_count
        self.item_replay_ns = [0] * self.item_count
        self.item_write_ns = [0] * self.item_count

    def add_snapshot_sql(self, table: str, elapsed_ns: int) -> None:
        self.snapshot_sql_ns[table] = self.snapshot_sql_ns.get(table, 0) + elapsed_ns

    def add_freshness_sql(self, table: str, elapsed_ns: int) -> None:
        self.freshness_sql_ns[table] = self.freshness_sql_ns.get(table, 0) + elapsed_ns

    def fields(
        self,
        *,
        elapsed_ns: int,
        outcome: str,
        results: Sequence[dict[str, Any]] | None,
    ) -> dict[str, Any]:
        scale = 1_000_000
        return {
            "account_id": self.account_id,
            "consumer_id": self.consumer_id,
            "status_sync_outcome": outcome,
            "status_sync_items": self.item_count,
            "status_sync_chunks": self.chunks,
            "status_sync_replans": self.replans,
            "status_sync_recorded": sum(item["result"] == "recorded" for item in results or ()),
            "status_sync_unchanged": sum(item["result"] == "unchanged" for item in results or ()),
            "status_sync_failed": sum(item["result"] == "failed" for item in results or ()),
            "status_sync_elapsed_ms": elapsed_ns / scale,
            "status_sync_item_validation_ms": [value / scale for value in self.item_validation_ns],
            "status_sync_item_replay_ms": [value / scale for value in self.item_replay_ns],
            "status_sync_item_write_ms": [value / scale for value in self.item_write_ns],
            "status_sync_lock_wait_ms": self.lock_wait_ns / scale,
            "status_sync_lock_hold_ms": self.lock_hold_ns / scale,
            "status_sync_lock_wait_samples_ms": [
                value / scale for value in self.lock_wait_samples_ns
            ],
            "status_sync_lock_hold_samples_ms": [
                value / scale for value in self.lock_hold_samples_ns
            ],
            "status_sync_snapshot_sql_ms": {
                table: elapsed / scale for table, elapsed in self.snapshot_sql_ns.items()
            },
            "status_sync_freshness_sql_ms": {
                table: elapsed / scale for table, elapsed in self.freshness_sql_ns.items()
            },
            "status_sync_decode_ms": self.decode_ns / scale,
            "status_sync_plan_ms": self.plan_ns / scale,
            "status_sync_intents_ms": self.intents_ns / scale,
            "status_sync_dirty_ms": self.dirty_ns / scale,
            "status_sync_commit_ms": self.commit_ns / scale,
        }


CONSUMER_STATUS_TIMING: ContextVar[ConsumerStatusTiming | None] = ContextVar(
    "consumer_status_timing", default=None
)
