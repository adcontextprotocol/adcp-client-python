"""The shared host change feed: ordering, visibility, consumers, pruning and cursor expiry."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import secrets
from typing import Any

import pytest
from adcp_reporting_storage import PgReportingLedgerStore
from adcp_reporting_storage.ledger.change_feed import (
    ReportingChangeCursorExpiredError,
    decode_reporting_change_cursor_v1,
    encode_reporting_change_cursor_v1,
    is_legacy_account_change_cursor,
)

from ._generation_support import configuration, isolated_reporting_pool, obligation_for
from .test_reporting_row_storage_pg import fetch_all, many_rows, typed_revision


def b64(body: dict[str, Any]) -> str:
    return base64.urlsafe_b64encode(json.dumps(body).encode()).decode()


async def feed_store(pool: Any) -> PgReportingLedgerStore:
    store = PgReportingLedgerStore(pool=pool, change_feed=True)
    await store.create_schema()
    return store


async def seed(store: PgReportingLedgerStore, account: str = "acct_a") -> Any:
    config = configuration(account)
    await store.put_configuration(config)
    return await store.commit_obligation(obligation_for(config))


def test_cursors_use_the_format_the_javascript_sdk_reads_and_writes() -> None:
    js_deployment = (
        base64.urlsafe_b64encode(b'{"v":1,"account":null,"seq":"7","xid":"42"}')
        .rstrip(b"=")
        .decode()
    )
    assert encode_reporting_change_cursor_v1(account=None, seq="7", xid="42") == js_deployment
    assert decode_reporting_change_cursor_v1(js_deployment, None) == {
        "v": 1,
        "account": None,
        "seq": "7",
        "xid": "42",
    }
    # A seq-only account cursor is what an older SDK saved; it is still accepted.
    js_account = (
        base64.urlsafe_b64encode(b'{"v":1,"account":"acct_a","seq":"9"}').rstrip(b"=").decode()
    )
    assert encode_reporting_change_cursor_v1(account="acct_a", seq="9") == js_account
    assert is_legacy_account_change_cursor(decode_reporting_change_cursor_v1(js_account, "acct_a"))
    # The current account cursor carries the xid of the last change, as the JavaScript SDK writes it.
    js_account_xid = (
        base64.urlsafe_b64encode(b'{"v":1,"account":"acct_a","seq":"9","xid":"42"}')
        .rstrip(b"=")
        .decode()
    )
    assert encode_reporting_change_cursor_v1(account="acct_a", seq="9", xid="42") == js_account_xid
    decoded_account = decode_reporting_change_cursor_v1(js_account_xid, "acct_a")
    assert decoded_account["xid"] == "42"
    assert not is_legacy_account_change_cursor(decoded_account)
    for bad, account in (
        ("not base64!", None),
        (js_account, "acct_b"),
        (js_account, None),
        (js_deployment, "acct_a"),
        (base64.urlsafe_b64encode(b'{"v":2,"account":null,"seq":"1","xid":"1"}').decode(), None),
        (base64.urlsafe_b64encode(b'{"v":1,"account":null,"seq":"x","xid":"1"}').decode(), None),
        # A deployment cursor always needs an xid; values the database cast rejects fail here.
        (base64.urlsafe_b64encode(b'{"v":1,"account":null,"seq":"1"}').decode(), None),
        (b64({"v": 1, "account": "a", "seq": "9223372036854775808"}), "a"),
        (b64({"v": 1, "account": "a", "seq": "1", "xid": "18446744073709551616"}), "a"),
        (b64({"v": 1, "account": None, "seq": "1", "xid": "99999999999999999999"}), None),
        (b64({"v": 1, "account": "a", "seq": ""}), "a"),
        (b64({"v": 1, "account": "a", "seq": "1", "xid": "x"}), "a"),
        (b64({"v": 1, "account": "a", "seq": "1", "xid": None}), "a"),
        (b64({"v": 1, "account": "a", "seq": "\u0663"}), "a"),  # a non-ASCII digit
    ):
        with pytest.raises(ValueError):
            decode_reporting_change_cursor_v1(bad, account)


async def test_each_committed_record_appends_one_change_in_account_order() -> None:
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        obligation = await seed(store)
        rows = many_rows(3)
        first = typed_revision(obligation, rows, suffix="a")
        second = typed_revision(
            obligation, rows, suffix="b", supersedes=first.reporting_revision_id
        )
        await store.commit_revision(first, rows)
        await store.commit_revision(first, rows)  # a replay appends nothing
        await store.commit_revision(second, rows)

        page = await store.changes_after(account_id="acct_a")
        assert [(r.kind, r.record_id, r.reporting_obligation_id) for r in page.records] == [
            ("obligation", obligation.reporting_obligation_id, obligation.reporting_obligation_id),
            ("revision", first.reporting_revision_id, obligation.reporting_obligation_id),
            ("revision", second.reporting_revision_id, obligation.reporting_obligation_id),
        ]
        assert all(r.account_id == "acct_a" and r.recorded_at.endswith("Z") for r in page.records)

        # A cursor resumes after exactly what it returned, and an idle poll keeps it.
        assert (await store.changes_after(account_id="acct_a", cursor=page.cursor)).records == ()
        again = await store.changes_after(account_id="acct_a", cursor=page.cursor)
        assert again.cursor == page.cursor
        third = typed_revision(
            obligation, rows, suffix="c", supersedes=second.reporting_revision_id
        )
        await store.commit_revision(third, rows)
        later = await store.changes_after(account_id="acct_a", cursor=page.cursor)
        assert [r.record_id for r in later.records] == [third.reporting_revision_id]

        only = await store.changes_after(account_id="acct_a", kinds=["obligation"])
        assert [r.kind for r in only.records] == ["obligation"]
        small = await store.changes_after(account_id="acct_a", limit=2)
        rest = await store.changes_after(account_id="acct_a", cursor=small.cursor, limit=10)
        assert len(small.records) == 2 and len(rest.records) == 2
        with pytest.raises(ValueError):
            await store.changes_after(
                account_id="acct_a",
                cursor=encode_reporting_change_cursor_v1(account="acct_b", seq="1"),
            )
        with pytest.raises(ValueError):
            await store.changes_after(limit=0)


async def test_accounts_have_independent_feeds_and_a_store_without_the_option_writes_none() -> None:
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await seed(store, "acct_a")
        await seed(store, "acct_b")
        assert {r.account_id for r in (await store.changes_after(account_id="acct_a")).records} == {
            "acct_a"
        }
        assert len((await store.changes_after()).records) == 2
    async with isolated_reporting_pool() as pool:
        plain = PgReportingLedgerStore(pool=pool)
        await plain.create_schema()
        await seed(plain)
        assert await fetch_all(
            pool, "SELECT to_regclass(current_schema() || '.adcp_reporting_changes') IS NULL"
        ) == [(True,)]
        with pytest.raises(ValueError):
            await plain.changes_after()


async def test_the_deployment_feed_never_skips_a_slow_commit() -> None:
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        obligation = await seed(store)
        baseline = await store.changes_after()
        assert len(baseline.records) == 1

        # A transaction takes a lower xid, stays open, and commits after a later record.
        slow = await pool.getconn()
        try:
            await slow.execute(
                "INSERT INTO adcp_reporting_changes (account_id, record_kind, record_id, obligation_id)"
                " VALUES ('acct_slow', 'revision', 'rpr_slow', 'robl_slow')"
            )
            rows = many_rows(2)
            await store.commit_revision(typed_revision(obligation, rows, suffix="fast"), rows)
            # The later commit is invisible while the lower transaction is in flight.
            assert (await store.changes_after(cursor=baseline.cursor)).records == ()
            # Account readers use the same guard, so ordering never relies on the account lock:
            # they wait for the in-flight transaction too, and lose nothing by it.
            during = await store.changes_after(account_id="acct_a")
            assert all(r.record_id != "rpr_acct_a_fast" for r in during.records)
            await slow.commit()
        finally:
            await pool.putconn(slow)
        resumed = await store.changes_after(cursor=baseline.cursor)
        assert [r.record_id for r in resumed.records] == ["rpr_slow", "rpr_acct_a_fast"]


async def test_consumers_hold_back_pruning_and_old_cursors_expire() -> None:
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        obligation = await seed(store)
        rows = many_rows(2)
        first = typed_revision(obligation, rows, suffix="a")
        await store.commit_revision(first, rows)
        start = await store.changes_after(account_id="acct_a", limit=1)  # after the obligation
        everything = await store.changes_after(account_id="acct_a")
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE adcp_reporting_changes SET recorded_at = recorded_at - INTERVAL '40 days'"
            )

        # A live consumer that has passed only the first change holds back the second.
        await store.save_feed_consumer_cursor("sink", start.cursor)
        assert await store.prune_changes() == 1
        assert [r.kind for r in (await store.changes_after(account_id="acct_a")).records] == [
            "revision"
        ]
        # The consumer's own cursor is still valid; an older one is not.
        assert (await store.changes_after(account_id="acct_a", cursor=start.cursor)).records
        with pytest.raises(ReportingChangeCursorExpiredError) as expired:
            await store.changes_after(
                account_id="acct_a",
                cursor=encode_reporting_change_cursor_v1(account="acct_a", seq="0"),
            )
        assert expired.value.code == "CURSOR_EXPIRED"

        # Once it passes everything, retention proceeds.
        await store.save_feed_consumer_cursor("sink", everything.cursor)
        assert await store.prune_changes() == 1
        assert (await store.changes_after(account_id="acct_a")).records == ()

        # A silent consumer stops holding after max_feed_hold_days.
        second = typed_revision(
            obligation, rows, suffix="b", supersedes=first.reporting_revision_id
        )
        await store.commit_revision(second, rows)
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE adcp_reporting_changes SET recorded_at = recorded_at - INTERVAL '40 days'"
            )
            await connection.execute(
                "UPDATE adcp_reporting_feed_consumers SET updated_at = updated_at - INTERVAL '10 days'"
            )
        assert await store.prune_changes(max_feed_hold_days=7) == 1


async def test_deployment_consumers_and_the_deployment_horizon() -> None:
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await seed(store, "acct_a")
        await seed(store, "acct_b")
        before = await store.changes_after()
        await store.save_feed_consumer_cursor(
            "global", encode_reporting_change_cursor_v1(account=None, seq="0", xid="0")
        )
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE adcp_reporting_changes SET recorded_at = recorded_at - INTERVAL '40 days'"
            )
        # The deployment consumer has passed nothing, so nothing is pruned.
        assert await store.prune_changes() == 0
        await store.save_feed_consumer_cursor("global", before.cursor)
        assert await store.prune_changes() == 2
        with pytest.raises(ReportingChangeCursorExpiredError):
            await store.changes_after(
                cursor=encode_reporting_change_cursor_v1(account=None, seq="0", xid="0")
            )
        assert (await store.changes_after(cursor=before.cursor)).records == ()
        for bad in ("", "x" * 200):
            with pytest.raises(ValueError):
                await store.save_feed_consumer_cursor("global", bad)
        with pytest.raises(ValueError):
            await store.save_feed_consumer_cursor("bad name", before.cursor)


async def test_pages_cross_99_to_100_in_numeric_order_on_both_feeds() -> None:
    """``seq::text`` is named ``seq``; a bare ORDER BY would sort 100 before 95 as text."""
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO adcp_reporting_changes (seq, account_id, record_kind, record_id,"
                " obligation_id) SELECT n, 'acct_a', 'revision', 'rev_' || n, 'obl_a'"
                " FROM generate_series(1, 130) AS n"
            )
        (xid,) = (await fetch_all(pool, "SELECT xid::text FROM adcp_reporting_changes LIMIT 1"))[0]

        for account, start in (
            ("acct_a", encode_reporting_change_cursor_v1(account="acct_a", seq="94", xid=xid)),
            # A seq-only account cursor maps to a position below every later change.
            ("acct_a", encode_reporting_change_cursor_v1(account="acct_a", seq="94")),
            (None, encode_reporting_change_cursor_v1(account=None, seq="94", xid=xid)),
        ):
            cursor = start
            seen: list[int] = []
            for _ in range(8):
                page = await store.changes_after(account_id=account, cursor=cursor, limit=5)
                seen.extend(int(r.record_id.removeprefix("rev_")) for r in page.records)
                cursor = page.cursor
            assert seen == list(range(95, 131)), (account, seen)


# -- account feed ordering by (xid, seq), ported from the JavaScript SDK (adcp-client #3289) ----

ACCOUNT = "acct_hol_feed"
INSERT_CHANGE = (
    "INSERT INTO adcp_reporting_changes (account_id, record_kind, record_id, obligation_id)"
    " VALUES (%s, 'revision', %s, 'robl_hol_feed')"
)


def ids(page: Any) -> list[str]:
    return [record.record_id for record in page.records]


async def committed(pool: Any, record_id: str, account: str = ACCOUNT) -> None:
    async with pool.connection() as connection:
        await connection.execute(INSERT_CHANGE, (account, record_id))


async def test_unrelated_transaction_surfaces_snapshot_stall_and_drains_after_release(
    caplog: Any,
) -> None:
    pytest.importorskip("psycopg")
    from psycopg import AsyncConnection

    async with isolated_reporting_pool() as pool:
        metrics: list[dict[str, str]] = []
        store = PgReportingLedgerStore(
            pool=pool,
            change_feed=True,
            snapshot_stall_threshold_milliseconds=0,
            on_snapshot_stall_metric=metrics.append,
        )
        await store.create_schema()
        async with await AsyncConnection.connect(os.environ["ADCP_PG_TEST_URL"]) as holder:
            await holder.execute("CREATE TEMP TABLE unrelated_hold (value integer)")
            await holder.execute("INSERT INTO unrelated_hold VALUES (1)")
            await committed(pool, "a1", "acct_stall_a")
            await committed(pool, "b1", "acct_stall_b")
            for account in ("acct_stall_a", "acct_stall_b"):
                page = await store.changes_after(account_id=account)
                assert page.records == ()
                assert page.stalled_by_snapshot is not None
                assert page.stalled_by_snapshot.withheld_count == 1
                assert page.stalled_by_snapshot.withheld_count_at_least is False
                assert page.stalled_by_snapshot.xmin_age >= 1
                assert page.stalled_by_snapshot.holding_transaction_age_seconds is not None
            assert metrics == [{"name": "reporting_change_feed_snapshot_stalled"}]
            warnings = [
                record
                for record in caplog.records
                if record.message == "reporting_change_feed_snapshot_stalled"
            ]
            assert len(warnings) == 1
            assert warnings[0].withheld_count == 1
        for account, expected in (("acct_stall_a", "a1"), ("acct_stall_b", "b1")):
            page = await store.changes_after(account_id=account)
            assert ids(page) == [expected]
            assert page.stalled_by_snapshot is None


async def test_snapshot_probe_does_not_starve_later_accounts(monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    pytest.importorskip("psycopg")
    from psycopg import AsyncConnection

    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        async with await AsyncConnection.connect(os.environ["ADCP_PG_TEST_URL"]) as holder:
            await holder.execute("CREATE TEMP TABLE unrelated_hold (value integer)")
            await holder.execute("INSERT INTO unrelated_hold VALUES (1)")
            await committed(pool, "a1", "acct_slot_a")
            await committed(pool, "b1", "acct_slot_b")
            for round_index in range(3):
                now[0] = float(round_index * 61)
                first = await store.changes_after(account_id="acct_slot_a")
                now[0] += 1.0
                second = await store.changes_after(account_id="acct_slot_b")
                assert first.stalled_by_snapshot is not None
                assert second.stalled_by_snapshot is not None


async def test_snapshot_probe_does_not_starve_kinds() -> None:
    pytest.importorskip("psycopg")
    from psycopg import AsyncConnection

    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        async with await AsyncConnection.connect(os.environ["ADCP_PG_TEST_URL"]) as holder:
            await holder.execute("CREATE TEMP TABLE unrelated_hold (value integer)")
            await holder.execute("INSERT INTO unrelated_hold VALUES (1)")
            await committed(pool, "revision", "acct_slot_kinds")
            async with pool.connection() as connection:
                await connection.execute(
                    "INSERT INTO adcp_reporting_changes"
                    " (account_id, record_kind, record_id, obligation_id)"
                    " VALUES ('acct_slot_kinds', 'obligation', 'obligation', 'robl_hol_feed')"
                )
            revision = await store.changes_after(account_id="acct_slot_kinds", kinds=["revision"])
            obligation = await store.changes_after(
                account_id="acct_slot_kinds", kinds=["obligation"]
            )
            assert revision.stalled_by_snapshot is not None
            assert obligation.stalled_by_snapshot is not None


async def test_snapshot_probe_normalizes_scope_kinds(monkeypatch: Any) -> None:
    from adcp_reporting_storage.ledger import change_feed

    calls = 0

    async def probe(connection: Any, **kwargs: Any) -> None:
        nonlocal calls
        calls += 1

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await store.changes_after(account_id="acct_kind_scope", kinds=["revision", "obligation"])
        await store.changes_after(
            account_id="acct_kind_scope", kinds=["obligation", "revision", "revision"]
        )
        assert calls == 1
        await store.changes_after(account_id="acct_kind_scope", kinds=["revision"])
        await store.changes_after(account_id=None, kinds=["revision"])
        assert calls == 3


async def test_snapshot_probe_waits_for_cooling_slots(monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_SCOPE_LIMIT", 3, raising=False)
    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    entered = asyncio.Event()
    release = asyncio.Event()
    calls: dict[str, int] = {}

    async def probe(connection: Any, **kwargs: Any) -> Any:
        account = kwargs["account_id"]
        calls[account] = calls.get(account, 0) + 1
        if account == "acct_full_0":
            entered.set()
            await release.wait()
        return change_feed.ReportingSnapshotStallV1(
            xmin="1", xmin_age=1, withheld_count=1, oldest_withheld_age_seconds=0.0
        )

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool(max_size=4) as pool:
        store = await feed_store(pool)
        first_task = asyncio.create_task(store.changes_after(account_id="acct_full_0"))
        try:
            await asyncio.wait_for(entered.wait(), timeout=2)
            for index in range(1, 3):
                page = await store.changes_after(account_id=f"acct_full_{index}")
                assert page.stalled_by_snapshot is not None
            waiting = await store.changes_after(account_id="acct_full_3")
            assert waiting.stalled_by_snapshot is None
            assert len(store._snapshot_stall_probe_scopes) == 4
            assert ("acct_full_0", None) in store._snapshot_stall_probe_scopes
            assert ("acct_full_1", None) in store._snapshot_stall_probe_scopes
            assert ("acct_full_2", None) in store._snapshot_stall_probe_scopes
            assert ("acct_full_3", None) in store._snapshot_stall_probe_scopes
            assert "acct_full_3" not in calls
            active = await store.changes_after(account_id="acct_full_0")
            assert active.stalled_by_snapshot is None
            assert calls["acct_full_0"] == 1
        finally:
            release.set()
            first = await first_task
        assert first.stalled_by_snapshot is not None
        now[0] = 61.0
        await store.changes_after(account_id="acct_full_1")
        admitted = await store.changes_after(account_id="acct_full_3")
        assert admitted.stalled_by_snapshot is not None
        assert calls["acct_full_3"] == 1


@pytest.mark.parametrize("outcome", ["success", "failure", "timeout"])
async def test_snapshot_probe_65_fixed_order_scopes_keep_their_cooldown(
    monkeypatch: Any, outcome: str
) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[str] = []

    async def probe(connection: Any, **kwargs: Any) -> None:
        calls.append(kwargs["account_id"])
        if outcome == "failure":
            raise RuntimeError("diagnostic failed")
        if outcome == "timeout":
            raise TimeoutError("diagnostic timed out")

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        scopes = [f"acct_queue_{index}" for index in range(65)]
        for instant in (0.0, 10.0, 20.0):
            now[0] = instant
            for scope in scopes:
                await store.changes_after(account_id=scope)
        assert len(calls) == 64
        assert len(set(calls)) == 64
        assert scopes[-1] not in calls
        now[0] = 61.0
        for scope in scopes[:-1]:
            await store.changes_after(account_id=scope)
        now[0] = 62.0
        await store.changes_after(account_id=scopes[-1])
        assert len(calls) == 128
        assert calls.count(scopes[-1]) == 0
        now[0] = 122.0
        await store.changes_after(account_id=scopes[-1])
        assert calls.count(scopes[-1]) == 1


@pytest.mark.parametrize("period", [600.001, 600.0])
async def test_snapshot_probe_sparse_fixed_order_expiry(monkeypatch: Any, period: float) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    probes: dict[str, list[float]] = {}

    async def probe(connection: Any, **kwargs: Any) -> None:
        probes.setdefault(kwargs["account_id"], []).append(now[0])

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        scopes = [f"acct_sparse_{index:02d}" for index in range(65)]
        for pass_index in range(3):
            now[0] = pass_index * period
            for scope in scopes:
                await store.changes_after(account_id=scope)
        if period > 600:
            assert {scope for scope in probes if len(probes[scope]) == 3} == set(scopes[:64])
            assert scopes[-1] not in probes
        else:
            assert probes[scopes[-1]] == [1_200.0]


async def test_snapshot_probe_scope_expires_only_after_ten_minutes(monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_SCOPE_LIMIT", 1)
    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))

    async def probe(connection: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await store.changes_after(account_id="acct_expiring_slot")
        await store.changes_after(account_id="acct_expiring_waiter")
        now[0] = 600.0
        await store.changes_after(account_id="acct_at_boundary")
        assert ("acct_expiring_slot", None) in store._snapshot_stall_probe_scopes
        assert ("acct_expiring_waiter", None) in store._snapshot_stall_probe_scopes
        now[0] = 600.001
        await store.changes_after(account_id="acct_after_boundary")
        assert ("acct_expiring_slot", None) not in store._snapshot_stall_probe_scopes
        assert ("acct_expiring_waiter", None) not in store._snapshot_stall_probe_scopes


async def test_snapshot_probe_small_slot_limit_fixed_order(monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_SCOPE_LIMIT", 2)
    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: set[str] = set()

    async def probe(connection: Any, **kwargs: Any) -> None:
        calls.add(kwargs["account_id"])

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        scopes = [f"acct_full_waitlist_{index}" for index in range(5)]
        for round_index in range(18):
            now[0] = float(round_index * 61)
            for scope in scopes:
                await store.changes_after(account_id=scope)
            if len(calls) == len(scopes):
                break
        assert calls == set(scopes)


@pytest.mark.parametrize("scope_count", [129, 300])
@pytest.mark.parametrize("outcome", ["success", "failure", "timeout"])
@pytest.mark.parametrize("reverse", [False, True])
async def test_snapshot_probe_many_scopes_fixed_order_repeat(
    monkeypatch: Any, scope_count: int, outcome: str, reverse: bool
) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: dict[str, int] = {}

    async def probe(connection: Any, **kwargs: Any) -> None:
        account = kwargs["account_id"]
        calls[account] = calls.get(account, 0) + 1
        if outcome == "failure":
            raise RuntimeError("diagnostic failed")
        if outcome == "timeout":
            raise TimeoutError("diagnostic timed out")

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        scopes = [f"acct_round_{index}" for index in range(scope_count)]
        if reverse:
            scopes.reverse()
        for round_index in range(16):
            now[0] = float(round_index * 61)
            for scope in scopes:
                await store.changes_after(account_id=scope)
            if len(calls) == len(scopes) and min(calls.values()) >= 2:
                break
        assert set(calls) == set(scopes)
        assert min(calls.values()) >= 2


@pytest.mark.parametrize(
    "scope_count,period,offsets",
    [(129, 70, (0, 10, 61)), (128, 60, (0, 10))],
)
async def test_snapshot_probe_staggered_scopes_repeat(
    monkeypatch: Any, scope_count: int, period: int, offsets: tuple[int, ...]
) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    probes: dict[str, list[float]] = {}

    async def probe(connection: Any, **kwargs: Any) -> None:
        account = kwargs["account_id"]
        probes.setdefault(account, []).append(now[0])

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        scopes = [f"acct_stagger_{index:03d}" for index in range(scope_count)]
        groups = [scopes[:64], scopes[64:128]]
        if scope_count == 129:
            groups.append(scopes[128:])
        for round_index in range(30):
            for offset, group in zip(offsets, groups, strict=True):
                now[0] = float(round_index * period + offset)
                for scope in group:
                    await store.changes_after(account_id=scope)
        assert set(probes) == set(scopes)
        assert min(len(instants) for instants in probes.values()) >= 3
        if scope_count == 129:
            assert probes[scopes[-1]][0] == 271.0
        else:
            assert {probes[scope][0] for scope in scopes[64:]} == {130.0}


async def test_snapshot_probe_steady_scope_survives_new_scopes(monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    probes: dict[str, int] = {}

    async def probe(connection: Any, **kwargs: Any) -> None:
        account = kwargs["account_id"]
        probes[account] = probes.get(account, 0) + 1

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        for round_index in range(30):
            now[0] = float(round_index * 70)
            for index in range(64):
                await store.changes_after(account_id=f"acct_arrival_{round_index:03d}_{index:02d}")
            now[0] += 10
            await store.changes_after(account_id="acct_steady")
        assert probes.get("acct_steady", 0) >= 3
        assert len(store._snapshot_stall_probe_scopes) <= 1_024


async def test_snapshot_probe_full_page_leaves_scope_order_unchanged(monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[str] = []

    async def probe(connection: Any, **kwargs: Any) -> None:
        calls.append(kwargs["account_id"])

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await store.changes_after(account_id="acct_short_page")
        await store.changes_after(account_id="acct_other_short_page")
        before = tuple(
            (scope, entry.last_polled_at, entry.active, entry.ready_at)
            for scope, entry in store._snapshot_stall_probe_scopes.items()
        )
        now[0] = 20.0
        await seed(store, "acct_full_page")
        await seed(store, "acct_short_page")
        page = await store.changes_after(account_id="acct_full_page", limit=1)
        tracked_page = await store.changes_after(account_id="acct_short_page", limit=1)
        assert len(page.records) == 1
        assert len(tracked_page.records) == 1
        assert calls == ["acct_short_page", "acct_other_short_page"]
        assert (
            tuple(
                (scope, entry.last_polled_at, entry.active, entry.ready_at)
                for scope, entry in store._snapshot_stall_probe_scopes.items()
            )
            == before
        )


async def test_snapshot_probe_refusal_refreshes_last_poll_without_reordering(
    monkeypatch: Any,
) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_SCOPE_LIMIT", 1)
    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[str] = []

    async def probe(connection: Any, **kwargs: Any) -> None:
        calls.append(kwargs["account_id"])

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await store.changes_after(account_id="acct_slot")
        now[0] = 1.0
        await store.changes_after(account_id="acct_refused")
        order = tuple(store._snapshot_stall_probe_scopes)
        now[0] = 20.0
        await store.changes_after(account_id="acct_refused")
        assert tuple(store._snapshot_stall_probe_scopes) == order
        assert store._snapshot_stall_probe_scopes[("acct_refused", None)].last_polled_at == 20.0
        assert calls == ["acct_slot"]


async def test_snapshot_probe_forgets_inactive_scopes_after_ten_minutes(
    monkeypatch: Any,
) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_SCOPE_LIMIT", 1)
    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[str] = []

    async def probe(connection: Any, **kwargs: Any) -> None:
        calls.append(kwargs["account_id"])

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await store.changes_after(account_id="acct_holder")
        now[0] = 1.0
        await store.changes_after(account_id="acct_stopped")
        now[0] = 2.0
        await store.changes_after(account_id="acct_delayed")
        now[0] = 61.0
        await store.changes_after(account_id="acct_holder")
        now[0] = 122.0
        await store.changes_after(account_id="acct_delayed")
        assert "acct_delayed" not in calls
        now[0] = 602.0
        await store.changes_after(account_id="acct_delayed")
        assert ("acct_stopped", None) not in store._snapshot_stall_probe_scopes
        assert calls.count("acct_delayed") == 1


async def test_snapshot_probe_tracks_at_most_1024_scopes(monkeypatch: Any) -> None:
    from adcp_reporting_storage.ledger import change_feed

    calls: list[str] = []
    metrics: list[dict[str, str]] = []

    async def probe(connection: Any, **kwargs: Any) -> None:
        calls.append(kwargs["account_id"])

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool() as pool:
        store = PgReportingLedgerStore(
            pool=pool, change_feed=True, on_snapshot_stall_metric=metrics.append
        )
        await store.create_schema()
        for index in range(1_024):
            await store.changes_after(account_id=f"acct_cap_{index:04d}")
        await store.changes_after(account_id="acct_cap_overflow")
        assert len(store._snapshot_stall_probe_scopes) == 1_024
        assert ("acct_cap_overflow", None) not in store._snapshot_stall_probe_scopes
        assert "acct_cap_overflow" not in calls
        assert metrics == [{"name": "reporting_change_feed_snapshot_scope_untracked"}]


@pytest.mark.parametrize("outcome", ["failure", "timeout"])
async def test_snapshot_probe_failed_scope_moves_behind_waiter(
    monkeypatch: Any, outcome: str
) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_SCOPE_LIMIT", 1)
    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[str] = []
    entered = asyncio.Event()
    release = asyncio.Event()

    async def probe(connection: Any, **kwargs: Any) -> None:
        account = kwargs["account_id"]
        calls.append(account)
        if account == "acct_failed":
            entered.set()
            await release.wait()
        if outcome == "failure":
            raise RuntimeError("diagnostic failed")
        raise TimeoutError("diagnostic timed out")

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool(max_size=3) as pool:
        store = await feed_store(pool)
        task = asyncio.create_task(store.changes_after(account_id="acct_failed"))
        await asyncio.wait_for(entered.wait(), 2)
        now[0] = 1.0
        await store.changes_after(account_id="acct_waiter")
        release.set()
        await task
        now[0] = 61.0
        await store.changes_after(account_id="acct_failed")
        await store.changes_after(account_id="acct_waiter")
        assert calls == ["acct_failed", "acct_waiter"]


async def test_snapshot_probe_cancelled_scope_moves_behind_waiter(monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_SCOPE_LIMIT", 1)
    now = [0.0]
    monkeypatch.setattr(change_feed, "time", SimpleNamespace(monotonic=lambda: now[0]))
    entered = asyncio.Event()
    blocked = asyncio.Event()
    calls: list[str] = []

    async def probe(connection: Any, **kwargs: Any) -> None:
        account = kwargs["account_id"]
        calls.append(account)
        if account == "acct_cancelled":
            entered.set()
            await blocked.wait()

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", probe)
    async with isolated_reporting_pool(max_size=3) as pool:
        store = await feed_store(pool)
        task = asyncio.create_task(store.changes_after(account_id="acct_cancelled"))
        await asyncio.wait_for(entered.wait(), 2)
        now[0] = 1.0
        await store.changes_after(account_id="acct_waiter")
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        now[0] = 61.0
        await store.changes_after(account_id="acct_cancelled")
        await store.changes_after(account_id="acct_waiter")
        assert calls == ["acct_cancelled", "acct_waiter"]


async def test_snapshot_probe_cooldown_starts_after_completion(monkeypatch: Any) -> None:
    from adcp_reporting_storage.ledger import change_feed

    monkeypatch.setattr(change_feed, "_STALL_PROBE_INTERVAL_SECONDS", 0.1, raising=False)
    monkeypatch.setattr(change_feed, "_STALL_WARNING_INTERVAL_SECONDS", 0.1)
    calls = 0

    async def slow_probe(connection: Any, **kwargs: Any) -> None:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.12)

    monkeypatch.setattr(change_feed, "_bounded_snapshot_stall", slow_probe)
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await store.changes_after(account_id="acct_completion")
        await store.changes_after(account_id="acct_completion")
        assert calls == 1
        await asyncio.sleep(0.11)
        await store.changes_after(account_id="acct_completion")
        assert calls == 2


async def test_snapshot_probe_uses_one_snapshot_when_writer_commits(
    monkeypatch: Any, caplog: Any
) -> None:
    pytest.importorskip("psycopg")
    from psycopg import AsyncConnection

    async with isolated_reporting_pool(max_size=3) as pool:
        store = PgReportingLedgerStore(
            pool=pool, change_feed=True, snapshot_stall_threshold_milliseconds=0
        )
        await store.create_schema()
        async with pool.connection() as writer:
            await writer.execute(INSERT_CHANGE, ("acct_interleave", "late"))
            original_execute = AsyncConnection.execute
            committed_during_probe = False

            async def commit_after_snapshot(
                connection: Any, query: Any, *args: Any, **kwargs: Any
            ) -> Any:
                nonlocal committed_during_probe
                result = await original_execute(connection, query, *args, **kwargs)
                if (
                    not committed_during_probe
                    and "SELECT pg_snapshot_xmin(pg_current_snapshot())::text," in str(query)
                ):
                    await writer.commit()
                    committed_during_probe = True
                return result

            monkeypatch.setattr(AsyncConnection, "execute", commit_after_snapshot)
            page = await store.changes_after(account_id="acct_interleave")
            assert committed_during_probe
            assert page.records == ()
            assert page.stalled_by_snapshot is None
            assert not any(
                record.message == "reporting_change_feed_snapshot_stalled"
                for record in caplog.records
            )
            delivered = await store.changes_after(account_id="acct_interleave")
            assert ids(delivered) == ["late"]


async def test_snapshot_diagnostic_reuses_page_connection_when_pool_is_saturated() -> None:
    pytest.importorskip("psycopg")
    from psycopg import AsyncConnection

    async with isolated_reporting_pool(max_size=1) as pool:
        store = await feed_store(pool)
        await committed(pool, "visible", "acct_saturated")
        async with await AsyncConnection.connect(os.environ["ADCP_PG_TEST_URL"]) as holder:
            await holder.execute("CREATE TEMP TABLE unrelated_hold (value integer)")
            await holder.execute("INSERT INTO unrelated_hold VALUES (1)")
            await committed(pool, "withheld", "acct_saturated")
            started = asyncio.get_running_loop().time()
            page = await asyncio.wait_for(
                store.changes_after(account_id="acct_saturated", limit=3), timeout=2
            )
            elapsed = asyncio.get_running_loop().time() - started
            assert elapsed < 2
            assert ids(page) == ["visible"]
            assert page.stalled_by_snapshot is not None
        drained = await store.changes_after(
            account_id="acct_saturated", cursor=page.cursor, limit=3
        )
        assert ids(drained) == ["withheld"]
        assert drained.stalled_by_snapshot is None


async def test_snapshot_probe_error_preserves_records_and_cursor(
    monkeypatch: Any, caplog: Any
) -> None:
    from adcp_reporting_storage.ledger import change_feed

    pytest.importorskip("psycopg")
    from psycopg.pq import TransactionStatus

    async with isolated_reporting_pool(max_size=1) as pool:
        store = await feed_store(pool)
        await committed(pool, "visible", "acct_probe_error")
        transaction_states: list[TransactionStatus] = []

        async def fail_probe(connection: Any, **kwargs: Any) -> None:
            transaction_states.append(connection.info.transaction_status)
            async with connection.transaction():
                await connection.execute("SELECT 1 / 0")

        monkeypatch.setattr(change_feed, "_probe_snapshot_stall", fail_probe)
        page = await store.changes_after(account_id="acct_probe_error", limit=2)
        assert transaction_states == [TransactionStatus.IDLE]
        assert ids(page) == ["visible"]
        assert page.stalled_by_snapshot is None
        assert decode_reporting_change_cursor_v1(page.cursor, "acct_probe_error")["seq"] != "0"
        assert (
            sum(
                record.message == "reporting_change_feed_snapshot_check_failed"
                for record in caplog.records
            )
            == 1
        )
        await committed(pool, "later", "acct_probe_error")
        later = await store.changes_after(
            account_id="acct_probe_error", cursor=page.cursor, limit=2
        )
        assert ids(later) == ["later"]


async def test_snapshot_probe_total_deadline_covers_slow_statements(
    monkeypatch: Any, caplog: Any
) -> None:
    from adcp_reporting_storage.ledger import change_feed

    async with isolated_reporting_pool(max_size=1) as pool:
        store = await feed_store(pool)
        await committed(pool, "visible", "acct_probe_deadline")
        completed = 0

        async def slow_probe(connection: Any, **kwargs: Any) -> None:
            nonlocal completed
            for _ in range(10):
                await connection.execute("SELECT pg_sleep(0.03)")
                completed += 1

        monkeypatch.setattr(change_feed, "_snapshot_stall", slow_probe)
        started = asyncio.get_running_loop().time()
        page = await store.changes_after(account_id="acct_probe_deadline", limit=2)
        elapsed = asyncio.get_running_loop().time() - started
        assert elapsed < 0.75
        assert 0 < completed < 10
        assert ids(page) == ["visible"]
        assert page.stalled_by_snapshot is None
        assert (
            sum(
                record.message == "reporting_change_feed_snapshot_check_failed"
                for record in caplog.records
            )
            == 1
        )


async def test_snapshot_probe_cooldown_skips_all_statements(
    monkeypatch: Any,
) -> None:
    from adcp_reporting_storage.ledger import change_feed

    pytest.importorskip("psycopg")
    from psycopg import AsyncConnection

    active: set[int] = set()
    statements: list[str] = []
    probes = 0
    original_probe = change_feed._probe_snapshot_stall
    original_execute = AsyncConnection.execute
    original_command = AsyncConnection._exec_command

    async def trace_probe(connection: Any, **kwargs: Any) -> Any:
        nonlocal probes
        probes += 1
        active.add(id(connection))
        try:
            return await original_probe(connection, **kwargs)
        finally:
            active.discard(id(connection))

    async def trace_execute(connection: Any, query: Any, *args: Any, **kwargs: Any) -> Any:
        if id(connection) in active:
            statements.append(str(query))
        return await original_execute(connection, query, *args, **kwargs)

    def trace_command(connection: Any, command: Any, *args: Any, **kwargs: Any) -> Any:
        if id(connection) in active:
            statements.append(str(command))
        return original_command(connection, command, *args, **kwargs)

    monkeypatch.setattr(change_feed, "_probe_snapshot_stall", trace_probe)
    monkeypatch.setattr(AsyncConnection, "execute", trace_execute)
    monkeypatch.setattr(AsyncConnection, "_exec_command", trace_command)

    async with isolated_reporting_pool(max_size=4) as pool:
        store = await feed_store(pool)
        first = await store.changes_after(account_id="acct_probe_repeat", limit=2)
        baseline_count = len(statements)
        assert probes == 1
        assert any("BEGIN" in statement for statement in statements)
        assert any("SET LOCAL statement_timeout" in statement for statement in statements)
        assert any("pg_snapshot_xmin" in statement for statement in statements)
        assert any("COMMIT" in statement for statement in statements)
        for _ in range(5):
            page = await store.changes_after(
                account_id="acct_probe_repeat", cursor=first.cursor, limit=2
            )
            assert page.stalled_by_snapshot is None
        assert probes == 1
        assert len(statements) == baseline_count

        parallel_store = PgReportingLedgerStore(pool=pool, change_feed=True)
        original_snapshot = change_feed._snapshot_stall
        entered = asyncio.Event()
        release = asyncio.Event()

        async def wait_snapshot(connection: Any, **kwargs: Any) -> Any:
            entered.set()
            await release.wait()
            return await original_snapshot(connection, **kwargs)

        monkeypatch.setattr(change_feed, "_snapshot_stall", wait_snapshot)
        first_parallel = asyncio.create_task(
            parallel_store.changes_after(account_id="acct_probe_parallel")
        )
        await asyncio.wait_for(entered.wait(), timeout=2)
        later_parallel = [
            asyncio.create_task(parallel_store.changes_after(account_id="acct_probe_parallel"))
            for _ in range(7)
        ]
        await asyncio.sleep(0.01)
        probes_during_hold = probes
        release.set()
        parallel = await asyncio.gather(first_parallel, *later_parallel)
        assert all(page.stalled_by_snapshot is None for page in parallel)
        assert probes_during_hold == 2
        assert probes == 2
        assert len(statements) - baseline_count == baseline_count

        async def slow_snapshot(connection: Any, **kwargs: Any) -> None:
            for _ in range(10):
                await connection.execute("SELECT pg_sleep(0.03)")

        monkeypatch.setattr(change_feed, "_snapshot_stall", slow_snapshot)
        timeout_store = PgReportingLedgerStore(pool=pool, change_feed=True)
        await timeout_store.changes_after(account_id="acct_probe_timeout")
        timeout_count = len(statements)
        assert probes == 3
        assert timeout_count > baseline_count * 2
        for _ in range(5):
            page = await timeout_store.changes_after(account_id="acct_probe_timeout")
            assert page.stalled_by_snapshot is None
        assert probes == 3
        assert len(statements) == timeout_count


async def test_snapshot_probe_restores_custom_statement_timeout() -> None:
    async with isolated_reporting_pool(max_size=1) as pool:
        store = await feed_store(pool)
        async with pool.connection() as connection:
            await connection.execute("SET statement_timeout = '2s'")
            original = await (
                await connection.execute("SELECT current_setting('statement_timeout')")
            ).fetchone()
        await store.changes_after(account_id="acct_probe_timeout", limit=2)
        async with pool.connection() as connection:
            restored = await (
                await connection.execute("SELECT current_setting('statement_timeout')")
            ).fetchone()
        assert restored == original


async def test_snapshot_probe_discards_dirty_connection(monkeypatch: Any) -> None:
    from adcp_reporting_storage.ledger import change_feed

    async with isolated_reporting_pool(max_size=1) as pool:
        store = await feed_store(pool)
        await committed(pool, "visible", "acct_probe_discard")
        used_pids: list[int] = []

        async def fail_probe(connection: Any, **kwargs: Any) -> None:
            pid = await (await connection.execute("SELECT pg_backend_pid()")).fetchone()
            used_pids.append(pid[0])
            await connection.execute("SELECT 1 / 0")

        monkeypatch.setattr(change_feed, "_snapshot_stall", fail_probe)
        page = await store.changes_after(account_id="acct_probe_discard", limit=2)
        assert ids(page) == ["visible"]
        await pool.wait(timeout=5)
        async with pool.connection() as connection:
            replacement = await (await connection.execute("SELECT pg_backend_pid()")).fetchone()
        assert used_pids
        assert replacement[0] != used_pids[0]


async def test_snapshot_stall_without_activity_visibility_uses_xmin_age() -> None:
    pytest.importorskip("psycopg")
    pytest.importorskip("psycopg_pool")
    from psycopg import AsyncConnection, errors, sql
    from psycopg.conninfo import make_conninfo
    from psycopg_pool import AsyncConnectionPool

    async with isolated_reporting_pool() as pool:
        await feed_store(pool)
        async with pool.connection() as connection:
            schema = (await (await connection.execute("SELECT current_schema()")).fetchone())[0]
        role = f"adcp_snapshot_reader_{secrets.token_hex(6)}"
        password = secrets.token_urlsafe(24)
        url = os.environ["ADCP_PG_TEST_URL"]
        async with await AsyncConnection.connect(url, autocommit=True) as admin:
            try:
                await admin.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier(role), sql.Literal(password)
                    )
                )
            except errors.InsufficientPrivilege:
                pytest.skip("creating a restricted Postgres role requires CREATEROLE")
            try:
                await admin.execute(
                    sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                        sql.Identifier(schema), sql.Identifier(role)
                    )
                )
                await admin.execute(
                    sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(
                        sql.Identifier(schema), sql.Identifier(role)
                    )
                )
                async with AsyncConnectionPool(
                    make_conninfo(url, user=role, password=password),
                    kwargs={"options": f"-csearch_path={schema}"},
                    min_size=2,
                    max_size=3,
                    open=False,
                ) as reader_pool:
                    reader = PgReportingLedgerStore(
                        pool=reader_pool,
                        change_feed=True,
                        snapshot_stall_threshold_milliseconds=0,
                    )
                    async with await AsyncConnection.connect(url) as holder:
                        await holder.execute("CREATE TEMP TABLE unrelated_hold (value integer)")
                        await holder.execute("INSERT INTO unrelated_hold VALUES (1)")
                        holder_pid = (
                            await (await holder.execute("SELECT pg_backend_pid()")).fetchone()
                        )[0]
                        async with reader_pool.connection() as reader_connection:
                            activity = await (
                                await reader_connection.execute(
                                    "SELECT backend_xid, xact_start FROM pg_stat_activity"
                                    " WHERE pid = %s",
                                    (holder_pid,),
                                )
                            ).fetchone()
                            assert activity is not None
                            assert activity[1] is None
                        await committed(pool, "held", "acct_masked")
                        page = await reader.changes_after(account_id="acct_masked")
                        assert page.records == ()
                        assert page.stalled_by_snapshot is not None
                        assert page.stalled_by_snapshot.xmin_age >= 1
                        assert page.stalled_by_snapshot.holding_transaction_age_seconds is None
                    page = await reader.changes_after(account_id="acct_masked")
                    assert ids(page) == ["held"]
            finally:
                await admin.execute(
                    sql.SQL("REVOKE SELECT ON ALL TABLES IN SCHEMA {} FROM {}").format(
                        sql.Identifier(schema), sql.Identifier(role)
                    )
                )
                await admin.execute(
                    sql.SQL("REVOKE USAGE ON SCHEMA {} FROM {}").format(
                        sql.Identifier(schema), sql.Identifier(role)
                    )
                )
                await admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))


async def test_snapshot_diagnostic_failure_preserves_records_and_limits_warnings(
    monkeypatch: Any, caplog: Any
) -> None:
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    from adcp_reporting_storage.ledger import change_feed

    class Connection:
        def __init__(self) -> None:
            self.closed = False
            self.pgconn = SimpleNamespace(finish=self.finish)

        async def execute(self, *args: Any) -> Connection:
            return self

        async def fetchall(self) -> list[tuple[str, ...]]:
            return [("1", "2", "acct", "revision", "record", "obligation", "2026-01-01T00:00:00Z")]

        async def commit(self) -> None:
            return None

        def finish(self) -> None:
            self.closed = True

        @asynccontextmanager
        async def transaction(self) -> Any:
            yield self

    class Pool:
        @asynccontextmanager
        async def connection(self) -> Any:
            yield Connection()

    async def read_horizon(*args: Any) -> Any:
        return change_feed._Horizon("0", "0", "0")

    probe_calls = 0

    async def fail_diagnostic(*args: Any, **kwargs: Any) -> None:
        nonlocal probe_calls
        probe_calls += 1
        raise RuntimeError("diagnostic failed")

    monkeypatch.setattr(change_feed, "_read_horizon", read_horizon)
    monkeypatch.setattr(change_feed, "_snapshot_stall", fail_diagnostic)
    store = SimpleNamespace(
        _change_feed=True,
        _pool=Pool(),
        _last_snapshot_stall_check_warning=float("-inf"),
        _snapshot_stall_probe_scopes={},
    )
    for _ in range(2):
        page = await change_feed.changes_after(store, account_id="acct", limit=2)
        assert ids(page) == ["record"]
        assert decode_reporting_change_cursor_v1(page.cursor, "acct") == {
            "v": 1,
            "account": "acct",
            "seq": "1",
            "xid": "2",
        }
        assert page.stalled_by_snapshot is None
    warnings = [
        record
        for record in caplog.records
        if record.message == "reporting_change_feed_snapshot_check_failed"
    ]
    assert probe_calls == 1
    assert len(warnings) == 1

    async def stalled(*args: Any, **kwargs: Any) -> Any:
        return change_feed.ReportingSnapshotStallV1(
            xmin="1",
            xmin_age=2,
            withheld_count=1,
            oldest_withheld_age_seconds=120.0,
        )

    def fail_warning(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("logging failed")

    metrics: list[dict[str, str]] = []

    def fail_metric(event: dict[str, str]) -> None:
        metrics.append(event)
        raise RuntimeError("metric failed")

    monkeypatch.setattr(change_feed, "_snapshot_stall", stalled)
    monkeypatch.setattr(change_feed._LOGGER, "warning", fail_warning)
    store._snapshot_stall_threshold_milliseconds = 0
    store._snapshot_stall_probe_scopes.clear()
    store._last_snapshot_stall_warning = float("-inf")
    store._on_snapshot_stall_metric = fail_metric
    page = await change_feed.changes_after(store, account_id="acct", limit=2)
    assert ids(page) == ["record"]
    assert decode_reporting_change_cursor_v1(page.cursor, "acct")["seq"] == "1"
    assert page.stalled_by_snapshot is not None
    assert metrics == [{"name": "reporting_change_feed_snapshot_stalled"}]


async def insert_at(
    pool: Any, account: str, record_id: str, xid: int, *, age_days: int = 0
) -> None:
    """A committed change with a chosen (historical, so always below the snapshot's xmin)
    transaction id, and optionally an old ``recorded_at``, for ordering and pruning cases that
    need exact values."""
    async with pool.connection() as connection:
        await connection.execute(
            "INSERT INTO adcp_reporting_changes (xid, account_id, record_kind, record_id,"
            " obligation_id, recorded_at) VALUES (%s::text::xid8, %s, 'revision', %s,"
            " 'robl_hol_feed', clock_timestamp() - (%s::integer * INTERVAL '1 day'))",
            (str(xid), account, record_id, age_days),
        )


async def seq_of(pool: Any, record_id: str) -> str:
    rows = await fetch_all(
        pool, "SELECT seq::text FROM adcp_reporting_changes WHERE record_id = %s", (record_id,)
    )
    return str(rows[0][0])


async def remaining(pool: Any, account: str) -> list[str]:
    rows = await fetch_all(
        pool,
        "SELECT record_id FROM adcp_reporting_changes WHERE account_id = %s ORDER BY seq",
        (account,),
    )
    return [row[0] for row in rows]


def legacy_cursor(account: str, seq: str) -> str:
    """The cursor an older SDK saved: a ``seq`` and no ``xid``."""
    return encode_reporting_change_cursor_v1(account=account, seq=seq)


async def until(read: Any, expected: list[str]) -> Any:
    """Other tests share the cluster, so an unrelated older transaction can briefly hold a page
    back: positive reads poll. The assertions that a page is held back do not need it."""
    for _ in range(200):
        page = await read()
        if ids(page) == expected:
            return page
        await asyncio.sleep(0.05)
    return page


async def test_a_lower_seq_that_commits_after_a_higher_one_is_never_passed_over() -> None:
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        start = await store.changes_after(account_id=ACCOUNT)
        slow = await pool.getconn()
        try:
            await slow.execute(INSERT_CHANGE, (ACCOUNT, "rrev_low"))  # the lower seq, commits last
            await committed(pool, "rrev_high")  # a higher seq, committed already
            during = await store.changes_after(account_id=ACCOUNT, cursor=start.cursor)
            assert ids(during) == [], "the page stops before the unfinished transaction"
            assert during.cursor == start.cursor, "the cursor does not move past it"
            await slow.commit()
        finally:
            await pool.putconn(slow)
        after = await until(
            lambda: store.changes_after(account_id=ACCOUNT, cursor=start.cursor),
            ["rrev_low", "rrev_high"],
        )
        assert ids(after) == ["rrev_low", "rrev_high"]


async def test_a_lower_xid_with_a_higher_seq_is_returned_first_and_the_held_back_one_after_it() -> (
    None
):
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        start = await store.changes_after(account_id=ACCOUNT)
        early = await pool.getconn()
        blocker = await pool.getconn()
        try:
            # xid order: early < blocker < the change inserted next.
            await early.execute("SELECT pg_current_xact_id()")
            await blocker.execute("SELECT pg_current_xact_id()")
            await committed(pool, "rrev_first")  # lower seq, but a transaction after `blocker`
            await early.execute(
                INSERT_CHANGE, (ACCOUNT, "rrev_second")
            )  # higher seq, xid < blocker
            await early.commit()
            # `blocker` is the oldest transaction in flight, so rrev_first (a later xid) is held
            # back while rrev_second sits below it. The feed orders by (xid, seq), so rrev_second
            # comes first and the cursor stops at it, before rrev_first.
            during = await until(
                lambda: store.changes_after(account_id=ACCOUNT, cursor=start.cursor),
                ["rrev_second"],
            )
            assert ids(during) == ["rrev_second"]
            assert during.cursor != start.cursor
            await blocker.commit()
            rest = await until(
                lambda: store.changes_after(account_id=ACCOUNT, cursor=during.cursor),
                ["rrev_first"],
            )
            assert ids(rest) == ["rrev_first"], "the held-back change is delivered once, after it"
        finally:
            await pool.putconn(early)
            await pool.putconn(blocker)
        everything = await until(
            lambda: store.changes_after(account_id=ACCOUNT, cursor=start.cursor),
            ["rrev_second", "rrev_first"],
        )
        assert ids(everything) == ["rrev_second", "rrev_first"], "a fresh reader sees the order"


async def test_a_lower_seq_with_a_higher_xid_that_commits_late_is_delivered_after_the_cursor() -> (
    None
):
    """No account lock is taken anywhere here: two writers under different lock keys."""
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        start = await store.changes_after(account_id=ACCOUNT)
        quick = await pool.getconn()
        slow = await pool.getconn()
        try:
            await quick.execute("SELECT pg_current_xact_id()")  # xid Q
            await slow.execute("SELECT pg_current_xact_id()")  # xid S > Q
            await slow.execute(INSERT_CHANGE, (ACCOUNT, "rrev_late"))  # lower seq, higher xid
            await quick.execute(INSERT_CHANGE, (ACCOUNT, "rrev_quick"))  # higher seq, lower xid
            await quick.commit()
            during = await until(
                lambda: store.changes_after(account_id=ACCOUNT, cursor=start.cursor),
                ["rrev_quick"],
            )
            assert ids(during) == ["rrev_quick"], "the late transaction is still open"
            await slow.commit()
            rest = await until(
                lambda: store.changes_after(account_id=ACCOUNT, cursor=during.cursor),
                ["rrev_late"],
            )
            assert ids(rest) == ["rrev_late"]
            assert (
                ids(await store.changes_after(account_id=ACCOUNT, cursor=rest.cursor)) == []
            ), "and nothing is delivered twice"
        finally:
            await pool.putconn(quick)
            await pool.putconn(slow)


async def test_an_open_transaction_on_another_account_holds_a_later_change_back() -> None:
    other = "acct_hol_feed_other"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        start = await store.changes_after(account_id=ACCOUNT)
        opened = await pool.getconn()
        try:
            await opened.execute(INSERT_CHANGE, (other, "rrev_other_inflight"))  # in flight
            await committed(pool, "rrev_after_other")
            # xmin is cluster-wide, so a later xid is held back whichever account the open one wrote.
            assert ids(await store.changes_after(account_id=ACCOUNT, cursor=start.cursor)) == []
            await opened.commit()
        finally:
            await pool.putconn(opened)
        after = await until(
            lambda: store.changes_after(account_id=ACCOUNT, cursor=start.cursor),
            ["rrev_after_other"],
        )
        assert ids(after) == ["rrev_after_other"]


async def test_a_committed_prefix_is_returned_and_the_cursor_stops_before_the_first_in_flight() -> (
    None
):
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        start = await store.changes_after(account_id=ACCOUNT)
        await committed(pool, "rrev_prefix_a")
        opened = await pool.getconn()
        try:
            await opened.execute(INSERT_CHANGE, (ACCOUNT, "rrev_prefix_b"))  # in flight
            await committed(pool, "rrev_prefix_c")  # committed after it
            during = await until(
                lambda: store.changes_after(account_id=ACCOUNT, cursor=start.cursor),
                ["rrev_prefix_a"],
            )
            assert ids(during) == ["rrev_prefix_a"], "c is not handed out past b"
            await opened.commit()
            rest = await until(
                lambda: store.changes_after(account_id=ACCOUNT, cursor=during.cursor),
                ["rrev_prefix_b", "rrev_prefix_c"],
            )
            assert ids(rest) == ["rrev_prefix_b", "rrev_prefix_c"]
        finally:
            await pool.putconn(opened)


async def test_the_account_cursor_carries_the_xid_of_the_last_change_and_is_bound_to_its_account() -> (
    None
):
    scoped = "acct_hol_feed_cursor"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await insert_at(pool, scoped, "rrev_cursor_a", 20)
        page = await store.changes_after(account_id=scoped)
        decoded = decode_reporting_change_cursor_v1(page.cursor, scoped)
        assert decoded["xid"] == "20"
        assert not is_legacy_account_change_cursor(decoded)
        with pytest.raises(ValueError):
            decode_reporting_change_cursor_v1(page.cursor, "acct_hol_feed_elsewhere")
        with pytest.raises(ValueError, match="does not belong to this feed"):
            await store.changes_after(cursor=page.cursor)


async def test_cursor_values_the_database_would_reject_fail_as_value_error() -> None:
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        for body, account in (
            ({"v": 1, "account": "a", "seq": "9223372036854775808"}, "a"),
            ({"v": 1, "account": "a", "seq": "1", "xid": "18446744073709551616"}, "a"),
            ({"v": 1, "account": None, "seq": "1", "xid": "99999999999999999999"}, None),
            ({"v": 1, "account": None, "seq": "1"}, None),
            ({"v": 1, "account": "a", "seq": ""}, "a"),
            ({"v": 1, "account": "a", "seq": "1", "xid": "x"}, "a"),
        ):
            with pytest.raises(ValueError):
                await store.changes_after(account_id=account, cursor=b64(body))
        decode_reporting_change_cursor_v1(
            b64(
                {
                    "v": 1,
                    "account": "a",
                    "seq": "9223372036854775807",
                    "xid": "18446744073709551615",
                }
            ),
            "a",
        )


# -- account cursors issued before the (xid, seq) order --------------------------------------


async def test_a_seq_only_cursor_maps_to_a_position_that_skips_nothing_and_upgrades() -> None:
    scoped = "acct_hol_legacy_map"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        # r2 took a higher seq but a lower xid than r1: the late commit the old order could skip.
        await insert_at(pool, scoped, "r0", 5)  # read long ago, older than any unread change
        await insert_at(pool, scoped, "r1", 20)
        await insert_at(pool, scoped, "r2", 10)
        await insert_at(pool, scoped, "r3", 30)
        page = await store.changes_after(
            account_id=scoped, cursor=legacy_cursor(scoped, await seq_of(pool, "r1"))
        )
        # r2 is delivered; r1 is redelivered because its xid is above r2's; r0 is not, so the
        # position is not simply xid 0.
        assert ids(page) == ["r2", "r1", "r3"]
        upgraded = decode_reporting_change_cursor_v1(page.cursor, scoped)
        assert upgraded["xid"] == "30"
        assert ids(await store.changes_after(account_id=scoped, cursor=page.cursor)) == []

        # A seq-only cursor at the end of the feed has nothing unread: it maps to the snapshot's
        # xmin, and an empty page still upgrades the cursor.
        end = await store.changes_after(
            account_id=scoped, cursor=legacy_cursor(scoped, await seq_of(pool, "r3"))
        )
        assert ids(end) == []
        mapped = decode_reporting_change_cursor_v1(end.cursor, scoped)
        assert mapped["seq"] == await seq_of(pool, "r3")
        assert int(mapped["xid"]) > 30
        assert not is_legacy_account_change_cursor(mapped)


async def test_a_caught_up_seq_only_cursor_does_not_skip_a_change_from_an_in_flight_transaction() -> (
    None
):
    scoped = "acct_hol_legacy_inflight"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await insert_at(pool, scoped, "caught_up", 10)
        head = await seq_of(pool, "caught_up")
        opened = await pool.getconn()
        try:
            await opened.execute(INSERT_CHANGE, (scoped, "inflight"))  # at or above xmin
            during = await store.changes_after(
                account_id=scoped, cursor=legacy_cursor(scoped, head)
            )
            assert ids(during) == []
            await opened.commit()
            rest = await until(
                lambda: store.changes_after(account_id=scoped, cursor=during.cursor), ["inflight"]
            )
            assert ids(rest) == ["inflight"], "the mapped position is below the open transaction"
        finally:
            await pool.putconn(opened)


async def test_a_seq_only_cursor_expires_when_any_change_with_a_higher_seq_was_pruned() -> None:
    scoped = "acct_hol_legacy_pruned"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        # Pruned: (xid 20, seq s1) and (xid 10, seq s2). The highest (xid, seq) is s1's, but s2 > s1.
        await insert_at(pool, scoped, "p1", 20, age_days=40)
        await insert_at(pool, scoped, "p2", 10, age_days=40)
        await insert_at(pool, scoped, "p3", 30)
        s1, s2 = await seq_of(pool, "p1"), await seq_of(pool, "p2")
        assert await store.prune_changes(change_retention_days=30) >= 2

        async def expired(cursor: str) -> bool:
            try:
                await store.changes_after(account_id=scoped, cursor=cursor)
            except ReportingChangeCursorExpiredError as error:
                assert error.code == "CURSOR_EXPIRED"
                return True
            return False

        # p2 was pruned after seq s1: a tuple compare would miss it.
        assert await expired(legacy_cursor(scoped, s1)) is True
        assert await expired(legacy_cursor(scoped, "0")) is True
        assert await expired(legacy_cursor(scoped, s2)) is False
        # A cursor at the horizon has passed everything pruned; one below it in (xid, seq) order
        # may have missed a pruned change.
        at_horizon = encode_reporting_change_cursor_v1(account=scoped, seq=s1, xid="20")
        assert await expired(at_horizon) is False
        below = encode_reporting_change_cursor_v1(account=scoped, seq=s2, xid="10")
        assert await expired(below) is True
        assert ids(await store.changes_after(account_id=scoped)) == ["p3"], "no cursor: horizon"


async def test_a_seq_only_consumer_registration_holds_by_seq_until_it_saves_a_new_cursor() -> None:
    scoped = "acct_hol_legacy_consumer"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await insert_at(pool, scoped, "c1", 10, age_days=40)
        await insert_at(pool, scoped, "c2", 20, age_days=40)
        await insert_at(pool, scoped, "c3", 30, age_days=40)
        s1 = await seq_of(pool, "c1")
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO adcp_reporting_feed_consumers"
                " (consumer_name, account_id, cursor_xid, cursor_seq)"
                " VALUES ('legacy-sink', %s, NULL, %s::bigint)",
                (scoped, s1),
            )

        async def registered() -> tuple[Any, ...]:
            return (
                await fetch_all(
                    pool,
                    "SELECT cursor_xid::text, cursor_seq::text FROM adcp_reporting_feed_consumers"
                    " WHERE consumer_name = 'legacy-sink'",
                )
            )[0]

        await store.prune_changes(change_retention_days=30)
        assert await remaining(pool, scoped) == ["c2", "c3"], "c1 was passed; c2 and c3 are held"
        # Saving a seq-only cursor registers a mapped position, below every unread change.
        assert await store.save_feed_consumer_cursor("legacy-sink", legacy_cursor(scoped, s1))
        assert (await registered())[0] == "20", "the oldest unread change is c2, at xid 20"
        # A cursor in the new format replaces it, forward only.
        page = await store.changes_after(account_id=scoped, cursor=legacy_cursor(scoped, s1))
        assert ids(page) == ["c2", "c3"]
        assert await store.save_feed_consumer_cursor("legacy-sink", page.cursor) is True
        assert await registered() == ("30", await seq_of(pool, "c3"))


# -- pruning in (xid, seq) order -------------------------------------------------------------


async def test_an_account_consumer_holds_every_change_after_its_cursor_in_xid_seq_order() -> None:
    scoped = "acct_hol_prune_order"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await insert_at(pool, scoped, "o1", 10, age_days=40)
        await insert_at(pool, scoped, "o2", 30, age_days=40)
        await insert_at(pool, scoped, "o3", 20, age_days=40)  # higher seq than o2, lower xid
        o1, o3 = await seq_of(pool, "o1"), await seq_of(pool, "o3")
        cursor = encode_reporting_change_cursor_v1(account=scoped, seq=o3, xid="20")
        await store.save_feed_consumer_cursor("prune-order", cursor)
        await store.prune_changes(change_retention_days=30)
        assert await remaining(pool, scoped) == ["o2"], "o2 follows the cursor in xid order"
        horizon = await fetch_all(
            pool,
            "SELECT pruned_through_xid::text, pruned_through_xid_seq::text,"
            " pruned_through_seq::text FROM adcp_reporting_change_account_horizon"
            " WHERE account_id = %s",
            (scoped,),
        )
        assert horizon == [("20", o3, o3)]
        # The consumer reads on from where it was and is not told it missed anything.
        assert ids(await store.changes_after(account_id=scoped, cursor=cursor)) == ["o2"]
        # A consumer that had only passed o1 has missed o3 (pruned): expired.
        behind = encode_reporting_change_cursor_v1(account=scoped, seq=o1, xid="10")
        with pytest.raises(ReportingChangeCursorExpiredError):
            await store.changes_after(account_id=scoped, cursor=behind)


async def test_the_horizon_only_moves_forward_and_another_accounts_consumer_holds_nothing() -> None:
    scoped = "acct_hol_prune_forward"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await insert_at(pool, scoped, "f1", 50, age_days=40)
        await store.save_feed_consumer_cursor(
            "prune-elsewhere",
            encode_reporting_change_cursor_v1(account="acct_hol_prune_elsewhere", seq="1", xid="1"),
        )
        await store.prune_changes(change_retention_days=30)
        assert await remaining(pool, scoped) == []

        async def horizon_xid() -> str:
            rows = await fetch_all(
                pool,
                "SELECT pruned_through_xid::text FROM adcp_reporting_change_account_horizon"
                " WHERE account_id = %s",
                (scoped,),
            )
            return str(rows[0][0])

        assert await horizon_xid() == "50"
        await insert_at(pool, scoped, "f2", 40, age_days=40)  # lower xid than the horizon
        await store.prune_changes(change_retention_days=30)
        assert await horizon_xid() == "50", "a lower (xid, seq) never lowers the horizon"


async def test_a_pruning_batch_cut_by_its_limit_leaves_nothing_retained_below_the_horizon() -> None:
    scoped = "acct_hol_prune_batch"
    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        await insert_at(pool, scoped, "a", 20, age_days=40)
        await insert_at(pool, scoped, "b", 30, age_days=40)
        await insert_at(pool, scoped, "c", 10, age_days=40)  # the highest seq, the lowest xid
        await store.prune_changes(change_retention_days=30, limit=2)
        kept = await remaining(pool, scoped)
        assert kept == ["b"], "victims are taken in (xid, seq) order: c then a"
        assert (
            ids(await store.changes_after(account_id=scoped)) == kept
        ), "a cold start loses nothing"


async def test_period_retirement_holds_a_period_in_xid_seq_order_for_account_consumers() -> None:
    from adcp_reporting_storage.ledger.change_feed import feed_consumer_behind_change

    async with isolated_reporting_pool() as pool:
        store = await feed_store(pool)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO adcp_reporting_changes (xid, account_id, record_kind, record_id,"
                " obligation_id) VALUES ('30'::xid8, 'acct_a', 'revision', 'k1', 'o'),"
                " ('20'::xid8, 'acct_a', 'revision', 'k2', 'o')"
            )
        k1, k2 = await seq_of(pool, "k1"), await seq_of(pool, "k2")
        sql = (
            "SELECT change.record_id FROM adcp_reporting_changes change"
            " JOIN adcp_reporting_feed_consumers consumer ON TRUE WHERE "
            + feed_consumer_behind_change("consumer", "change")
            + " ORDER BY change.xid, change.seq"
        )
        # The consumer passed (xid 20, seq k2): k1 (xid 30, a lower seq) is still ahead of it.
        await store.save_feed_consumer_cursor(
            "hold", encode_reporting_change_cursor_v1(account="acct_a", seq=k2, xid="20")
        )
        assert [row[0] for row in await fetch_all(pool, sql)] == ["k1"]
        # A seq-only registration holds by seq alone.
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE adcp_reporting_feed_consumers SET cursor_xid = NULL, cursor_seq = %s::bigint",
                (k1,),
            )
        assert [row[0] for row in await fetch_all(pool, sql)] == ["k2"]


# -- the migration -----------------------------------------------------------------------------

#: The change tables as the previous release created them.
PREVIOUS_CHANGES_DDL = """
CREATE TABLE adcp_reporting_changes (
  seq BIGSERIAL PRIMARY KEY, xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
  account_id TEXT NOT NULL,
  record_kind TEXT NOT NULL
    CHECK (record_kind IN ('obligation', 'revision', 'adjustment', 'retirement')),
  record_id TEXT NOT NULL, obligation_id TEXT NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp());
CREATE INDEX adcp_reporting_changes_account ON adcp_reporting_changes (account_id, seq);
CREATE TABLE adcp_reporting_change_account_horizon (
  account_id TEXT PRIMARY KEY, pruned_through_seq BIGINT NOT NULL);
INSERT INTO adcp_reporting_change_account_horizon VALUES ('acct_upgrade', 77);
CREATE TABLE adcp_reporting_feed_consumers (
  consumer_name TEXT PRIMARY KEY CHECK (consumer_name ~ '^[A-Za-z0-9_.:-]{1,128}$'),
  account_id TEXT, cursor_xid xid8, cursor_seq BIGINT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  CHECK ((account_id IS NULL) = (cursor_xid IS NOT NULL)));
INSERT INTO adcp_reporting_feed_consumers (consumer_name, account_id, cursor_xid, cursor_seq)
  VALUES ('old-account-sink', 'acct_upgrade', NULL, 5);
"""


async def test_concurrent_appliers_of_the_changes_migration_all_succeed() -> None:
    from adcp_reporting_storage.ledger.change_feed import REPORTING_CHANGES_DDL_PATH

    async with isolated_reporting_pool() as pool:
        await PgReportingLedgerStore(pool=pool).create_schema()  # the ledger the index needs
        ddl = REPORTING_CHANGES_DDL_PATH.read_text()

        async def apply() -> None:
            async with pool.connection() as connection:
                await connection.execute(ddl)

        results = await asyncio.gather(*(apply() for _ in range(8)), return_exceptions=True)
        assert [r for r in results if isinstance(r, BaseException)] == []


async def test_reapplying_the_changes_migration_upgrades_an_older_install_in_place() -> None:
    from adcp_reporting_storage.ledger.change_feed import REPORTING_CHANGES_DDL_PATH

    psycopg = pytest.importorskip("psycopg")

    async with isolated_reporting_pool() as pool:
        await PgReportingLedgerStore(pool=pool).create_schema()
        async with pool.connection() as connection:
            await connection.execute(PREVIOUS_CHANGES_DDL)
        with pytest.raises(psycopg.errors.CheckViolation):
            async with pool.connection() as connection:
                await connection.execute(
                    "INSERT INTO adcp_reporting_feed_consumers"
                    " (consumer_name, account_id, cursor_xid, cursor_seq)"
                    " VALUES ('old-deployment-sink', NULL, NULL, 5)"
                )
        ddl = REPORTING_CHANGES_DDL_PATH.read_text()
        for _ in range(2):  # idempotent
            async with pool.connection() as connection:
                await connection.execute(ddl)

        assert await fetch_all(
            pool,
            "SELECT account_id, pruned_through_seq::text, pruned_through_xid::text,"
            " pruned_through_xid_seq::text FROM adcp_reporting_change_account_horizon",
        ) == [("acct_upgrade", "77", "0", "0")], "the existing seq horizon is kept"
        assert await fetch_all(
            pool,
            "SELECT consumer_name, cursor_xid::text, cursor_seq::text FROM"
            " adcp_reporting_feed_consumers",
        ) == [("old-account-sink", None, "5")], "a seq-only account consumer is kept"
        # The deployment feed still needs an xid; the old check is gone, the new one stays.
        with pytest.raises(psycopg.errors.CheckViolation):
            async with pool.connection() as connection:
                await connection.execute(
                    "INSERT INTO adcp_reporting_feed_consumers"
                    " (consumer_name, account_id, cursor_xid, cursor_seq)"
                    " VALUES ('bad-deployment', NULL, NULL, 1)"
                )
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO adcp_reporting_feed_consumers"
                " (consumer_name, account_id, cursor_xid, cursor_seq)"
                " VALUES ('new-account-sink', 'acct_upgrade', '9'::xid8, 1)"
            )
        checks = await fetch_all(
            pool,
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint"
            " WHERE conrelid = 'adcp_reporting_feed_consumers'::regclass AND contype = 'c'"
            " ORDER BY conname",
        )
        assert [name for name, _ in checks if "account_id IS NULL) =" in _] == []
        assert [name for name, _ in checks].count("adcp_reporting_feed_consumers_cursor_scope") == 1
        indexes = {
            row[0]
            for row in await fetch_all(
                pool,
                "SELECT indexname FROM pg_indexes WHERE schemaname = current_schema()"
                " AND tablename = 'adcp_reporting_changes'",
            )
        }
        assert "adcp_reporting_changes_account_xid" in indexes
        assert "adcp_reporting_changes_account" in indexes, "re-applying never drops an index"


async def test_the_account_feed_query_is_served_by_the_account_xid_seq_index_in_order() -> None:
    from adcp_reporting_storage.ledger.change_feed import _page_query

    # Autocommit: rows written inside one open transaction carry that transaction's own xid, at or
    # above the snapshot's xmin, and the planner would see a histogram nothing satisfies.
    async with isolated_reporting_pool(autocommit=True) as pool:
        await feed_store(pool)
        async with pool.connection() as connection:
            await connection.execute(
                "INSERT INTO adcp_reporting_changes (account_id, record_kind, record_id,"
                " obligation_id) SELECT 'acct_filler_' || (n % 2000), 'revision',"
                " 'rrev_filler_' || n, 'robl_filler' FROM generate_series(1, 100000) AS n"
            )
            # Enough history for the account that a page of 500 is a small slice of it.
            await connection.execute(
                "INSERT INTO adcp_reporting_changes (account_id, record_kind, record_id,"
                " obligation_id) SELECT %s, 'revision', 'rrev_history_' || n, 'robl_history'"
                " FROM generate_series(1, 3000) AS n",
                (ACCOUNT,),
            )
            await connection.execute("ANALYZE adcp_reporting_changes")
            # The very query the store runs for an account page, planned with its parameters.
            plan = "\n".join(
                row[0]
                for row in await (
                    await connection.execute(
                        "EXPLAIN " + _page_query(account=True),
                        (ACCOUNT, "0", 0, None, None, 500),
                    )
                ).fetchall()
            )
        assert "adcp_reporting_changes_account_xid" in plan, plan
        assert "Sort" not in plan, "the index already yields (xid, seq) order"
