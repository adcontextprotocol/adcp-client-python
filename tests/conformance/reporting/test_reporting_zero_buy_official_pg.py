"""Concurrent producers converge on one zero-row Official revision in PostgreSQL."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

from adcp_reporting_storage import PgReportingLedgerStore

from adcp.reporting.ledger import ReportingProducer, ReportingSourceFinalPolicy
from tests.test_reporting_source_availability import _harness

from ._generation_support import isolated_reporting_pool


async def test_two_producers_commit_one_zero_buy_official_revision(monkeypatch: Any) -> None:
    async with isolated_reporting_pool() as pool:
        producer, store, configuration, obligation, calls, clock = await _harness(
            lambda **options: PgReportingLedgerStore(pool=pool, **options),
            official=True,
            finality_policy=ReportingSourceFinalPolicy("delivery-v1", "delivery.is_final"),
            media_buy_ids=(),
            reject_source_calls=True,
            days_after_period_end=0,
            source_local_ready_time="00:00",
        )
        peer_store = PgReportingLedgerStore(pool=pool, clock=lambda: clock[0])
        peer = ReportingProducer(
            source=producer._source,
            offerings=producer._offerings,
            store=peer_store,
            object_reader=producer._object_reader,
            clock=lambda: clock[0],
        )
        entered = 0
        both_ready = asyncio.Event()
        wait_lock = asyncio.Lock()

        def pause_before_commit(original: Any) -> Any:
            async def commit(revision: Any, rows: Any) -> Any:
                nonlocal entered
                async with wait_lock:
                    entered += 1
                    if entered == 2:
                        both_ready.set()
                await both_ready.wait()
                return await original(revision, rows)

            return commit

        monkeypatch.setattr(store, "commit_revision", pause_before_commit(store.commit_revision))
        monkeypatch.setattr(
            peer_store, "commit_revision", pause_before_commit(peer_store.commit_revision)
        )
        turns = await asyncio.wait_for(
            asyncio.gather(
                producer.run_configuration(configuration, now=clock[0]),
                peer.run_configuration(configuration, now=clock[0]),
            ),
            timeout=20,
        )
        revisions = await store.list_revisions(
            account_id=configuration.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
        assert len(revisions) == 1
        assert (revisions[0].finality, revisions[0].row_count) == ("official", 0)
        assert not calls
        assert all(
            turn.revisions_committed == [revisions[0].reporting_revision_id] for turn in turns
        )

        clock[0] += timedelta(minutes=1)
        again = await peer.run_configuration(configuration, now=clock[0])
        assert not again.revisions_committed
