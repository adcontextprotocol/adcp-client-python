"""Conformance tests for :class:`PgReportingLedgerStore` against real Postgres.

The in-memory store and the Postgres store must agree, because an adopter who
develops against the first and deploys against the second will discover any
divergence in production, on retained evidence, at the worst possible moment.
So these tests assert the *same* invariants
``tests/test_reporting_ledger.py`` asserts in memory -- plus the ones that only
exist at the SQL layer: partial unique indexes, concurrent period closes, and
the ordered change feed.

Requires a real PostgreSQL instance::

    docker run --rm -d -p 5432:5432 -e POSTGRES_PASSWORD=pg postgres:16
    export ADCP_PG_TEST_URL=postgresql://postgres:pg@localhost:5432/postgres
    pytest tests/conformance/reporting -v

The module skips when ``ADCP_PG_TEST_URL`` is unset, so the default matrix
stays green without a database dependency.  Each test runs against a freshly
created schema so parallel runs cannot collide.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import secrets
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest

from adcp.reporting.ledger import ReportingStatusCaller as OwnershipCaller
from adcp.reporting.ledger.store import decode_cursor
from tests.conformance.reporting._generation_support import (
    isolated_reporting_pool,
    require_rolling_database,
)

psycopg = pytest.importorskip("psycopg")
psycopg_pool = pytest.importorskip("psycopg_pool")

TEST_URL = os.environ.get("ADCP_PG_TEST_URL")
if not TEST_URL:
    pytest.skip(
        "ADCP_PG_TEST_URL not set — skipping reporting ledger conformance tests",
        allow_module_level=True,
    )

from adcp_reporting_storage.ledger.pg import PgReportingLedgerStore  # noqa: E402

from adcp.reporting._errors import reporting_error  # noqa: E402
from adcp.reporting.canonical_json import canonical_json_utf8_v1  # noqa: E402
from adcp.reporting.ledger import (  # noqa: E402
    ConsumerStatusIngest,
    ConsumerStatusRecord,
    LedgerConflictError,
    ReportingAdjustmentRecord,
    ReportingConfiguration,
    ReportingObligationRecord,
    ReportingRevisionRecord,
    ReportingScheduleSpec,
    ReportingStatusCaller,
    ReportingStatusHandler,
    RestatementCheckpoint,
    RetryScheduleEntry,
    derive_period,
    revision_content_sha256,
)
from adcp.reporting.ledger.coverage import build_reporting_coverage  # noqa: E402
from adcp.reporting.ledger.status import _revision_to_wire  # noqa: E402

ACCOUNT = "acct_pg"
CALLER = ReportingStatusCaller(account_id=ACCOUNT, consumer_id="buyer_pg")
HOURLY = ReportingScheduleSpec(period_duration="PT1H", delivery_sla="PT1H", alignment="utc")
FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
DATA_THROUGH_PRECISION_MIGRATION = files("adcp_reporting_storage.ledger").joinpath(
    "reporting_ledger_data_through_precision.sql"
)

_TABLES = (
    "adcp_reporting_producer_retry_schedules",
    "reporting_ledger_changes",
    "reporting_consumer_statuses",
    "reporting_adjustments",
    "reporting_revision_rows",
    "reporting_restatement_checkpoints",
    "reporting_revisions",
    "reporting_obligations",
    "reporting_configurations",
)


async def test_retry_schedule_is_shared_in_postgres(store: PgReportingLedgerStore) -> None:
    first = RetryScheduleEntry("source:test", datetime(2026, 11, 1, tzinfo=timezone.utc), 1)
    assert await store.record_retry_schedule(first) == first
    assert await store.get_retry_schedule(scope_key=first.scope_key) == first

    later = RetryScheduleEntry("source:test", first.retry_not_before + timedelta(minutes=2), 2)
    assert await store.record_retry_schedule(later) == later
    # A late worker cannot move the shared cooldown backwards.
    assert await store.record_retry_schedule(first) == later
    assert await store.get_retry_schedule(scope_key=first.scope_key) == later

    parked = RetryScheduleEntry(
        "source:parked",
        first.retry_not_before,
        1,
        True,
        recorded_at=first.retry_not_before,
    )
    cleared = RetryScheduleEntry(
        "source:parked",
        first.retry_not_before + timedelta(minutes=2),
        0,
        recorded_at=first.retry_not_before + timedelta(minutes=2),
    )
    assert await store.record_retry_schedule(parked) == parked
    assert await store.record_retry_schedule(cleared) == cleared
    assert await store.record_retry_schedule(parked) == cleared
    newer_parked = RetryScheduleEntry(
        "source:parked",
        first.retry_not_before + timedelta(minutes=3),
        1,
        True,
        recorded_at=first.retry_not_before + timedelta(minutes=3),
    )
    assert await store.record_retry_schedule(newer_parked) == newer_parked
    assert await store.record_retry_schedule(cleared) == newer_parked


@pytest.fixture()
async def store() -> AsyncIterator[PgReportingLedgerStore]:
    """A ledger in its own schema, dropped on exit."""
    schema = f"adcp_rpt_{secrets.token_hex(6)}"
    async with psycopg_pool.AsyncConnectionPool(
        TEST_URL, min_size=2, max_size=8, open=False
    ) as pool:
        await pool.open()
        async with pool.connection() as connection:
            await connection.execute(f"CREATE SCHEMA {schema}")
        await pool.close()

    async with psycopg_pool.AsyncConnectionPool(
        f"{TEST_URL}?options=-csearch_path%3D{schema}", min_size=2, max_size=8, open=False
    ) as scoped:
        await scoped.open()
        ledger = PgReportingLedgerStore(pool=scoped)
        await ledger.create_schema()
        try:
            yield ledger
        finally:
            async with scoped.connection() as connection:
                for table in _TABLES:
                    await connection.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    async with psycopg_pool.AsyncConnectionPool(
        TEST_URL, min_size=1, max_size=2, open=False
    ) as cleanup:
        await cleanup.open()
        async with cleanup.connection() as connection:
            await connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")


def _configuration(**overrides) -> ReportingConfiguration:
    defaults = dict(
        delivery_config_id="daily_reporting",
        delivery_config_version=1,
        account_id=ACCOUNT,
        consumer_id="buyer_pg",
        report_definition_id="daily_delivery_v1",
        reporting_profile="paid_media_delivery",
        feed_purpose="analytics",
        schedule=HOURLY,
        required_finality="official",
        activated_at=datetime(2026, 9, 1, 0, 20, tzinfo=timezone.utc),
        media_buy_ids=("mb_1",),
    )
    defaults.update(overrides)
    return ReportingConfiguration(**defaults)  # type: ignore[arg-type]


def _boundary(ordinal: int = 0):
    from adcp.reporting.ledger.models import first_ordinal_after

    base = first_ordinal_after(
        HOURLY,
        account_timezone="UTC",
        activated_at=datetime(2026, 9, 1, 0, 20, tzinfo=timezone.utc),
    )
    return derive_period(HOURLY, account_timezone="UTC", ordinal=base + ordinal)


def _obligation(configuration: ReportingConfiguration, ordinal: int = 0, **overrides):
    boundary = _boundary(ordinal)
    defaults = dict(
        reporting_obligation_id=f"rpo_pg_{ordinal}",
        account_id=configuration.account_id,
        consumer_id=configuration.consumer_id,
        delivery_config_id=configuration.delivery_config_id,
        delivery_config_version=configuration.delivery_config_version,
        report_definition_id=configuration.report_definition_id,
        reporting_profile=configuration.reporting_profile,
        feed_purpose=configuration.feed_purpose,
        period=boundary,
        scope_resolved_at=boundary.end,
        media_buy_ids=configuration.media_buy_ids,
        required_finality=configuration.required_finality,
        automated_recovery_deadline_at=boundary.expected_at + timedelta(hours=6),
        schedule=configuration.schedule,
        created_at=boundary.end,
        currency="USD",
    )
    defaults.update(overrides)
    return ReportingObligationRecord(**defaults)  # type: ignore[arg-type]


def _revision(obligation, *, revision_id="rpr_pg_1", finality="official", rows=None, **overrides):
    rows = [{"media_buy_id": "mb_1", "impressions": 5}] if rows is None else rows
    totals = (("impressions", str(sum(int(r.get("impressions", 0)) for r in rows))),)
    defaults = dict(
        reporting_revision_id=revision_id,
        account_id=obligation.account_id,
        reporting_obligation_id=obligation.reporting_obligation_id,
        finality=finality,
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id=revision_id,
            row_count=len(rows),
            control_totals=totals,
            reporting_rows=rows,
        ),
        row_count=len(rows),
        control_totals=totals,
        observed_at=obligation.period.end,
        data_through=obligation.period.end,
        created_at=obligation.period.expected_at,
    )
    if finality == "official":
        defaults.update(
            finality_basis="source_final",
            finality_policy_id="policy_1",
            finalized_at=obligation.period.end,
        )
    defaults.update(overrides)
    return ReportingRevisionRecord(**defaults), rows  # type: ignore[arg-type]


async def test_revision_not_owed_coverage_persists_without_changing_obligation(
    store: PgReportingLedgerStore,
) -> None:
    configuration = _configuration()
    await store.put_configuration(configuration)
    obligation = _obligation(configuration)
    frozen = build_reporting_coverage(obligation.media_buy_ids, None, obligation.scope_resolved_at)
    obligation = replace(obligation, coverage=frozen)
    await store.commit_obligation(obligation)
    revised = replace(
        frozen,
        fully_covered_media_buy_ids=(),
        not_owed_media_buy_ids=obligation.media_buy_ids,
        evaluated_at=obligation.period.end,
    )
    revision, rows = _revision(
        obligation,
        revision_id="rpr_pg_not_owed",
        rows=[],
        control_totals=(),
        revision_content_sha256=revision_content_sha256(
            reporting_revision_id="rpr_pg_not_owed",
            row_count=0,
            control_totals=(),
            reporting_rows=[],
        ),
        coverage=revised,
    )
    committed = await store.commit_revision(revision, rows)
    assert committed.coverage == revised
    assert await store.commit_revision(revision, rows) == committed
    retained = (
        await store.list_revisions(
            account_id=obligation.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
    )[0]
    assert retained.coverage == revised
    assert _revision_to_wire(retained, obligation)["coverage"]["not_owed_media_buy_ids"] == ["mb_1"]
    assert "not_owed_media_buy_ids" not in frozen.to_wire()


async def test_period_close_cursor_persists_the_latest_obligation_end(
    store: PgReportingLedgerStore,
) -> None:
    configuration = _configuration()
    await store.put_configuration(configuration)
    first = await store.commit_obligation(_obligation(configuration, 0))
    second = await store.commit_obligation(_obligation(configuration, 1))

    assert await store.producer_closed_through(configuration) == second.period.end
    assert second.period.end > first.period.end


# -- schema and round trips -------------------------------------------------


async def test_create_schema_is_idempotent(store: PgReportingLedgerStore) -> None:
    await store.create_schema()
    await store.create_schema()


async def test_configuration_round_trips(store: PgReportingLedgerStore) -> None:
    configuration = _configuration()
    await store.put_configuration(configuration)
    loaded = await store.list_configurations(caller=OwnershipCaller(ACCOUNT, "buyer_pg"))
    assert len(loaded) == 1
    assert loaded[0].schedule.period_duration == "PT1H"
    assert loaded[0].media_buy_ids == ("mb_1",)
    assert loaded[0].activated_at == configuration.activated_at


async def test_all_media_buys_scope_round_trips_and_is_its_own_generation_content(
    store: PgReportingLedgerStore,
) -> None:
    configuration = _configuration(
        media_buy_ids=(), media_buy_scope="all_media_buys", required_finality="snapshot"
    )
    await store.put_configuration(configuration)
    await store.put_configuration(configuration)  # exact replay is fine
    assert await store.list_configurations(caller=OwnershipCaller(ACCOUNT, "buyer_pg")) == (
        configuration,
    )
    # () never means "all": the explicit empty scope is different content.
    with pytest.raises(LedgerConflictError, match="publish a new version"):
        await store.put_configuration(replace(configuration, media_buy_scope="media_buy_ids"))
    with pytest.raises(LedgerConflictError) as fixed:
        await store.put_configuration(
            replace(configuration, delivery_config_version=2, media_buy_ids=("mb_1",))
        )
    assert fixed.value.code == "INVALID_REQUEST"


async def test_allow_partial_rides_in_the_stored_schedule_without_a_contract_change(
    store: PgReportingLedgerStore,
) -> None:
    full = _configuration(
        media_buy_ids=(), media_buy_scope="all_media_buys", required_finality="snapshot"
    )
    partial = replace(full, delivery_config_version=2, coverage_requirement="allow_partial")
    await store.put_configuration(full)
    await store.put_configuration(partial)
    await store.put_configuration(partial)  # exact replay is fine
    assert await store.list_configurations(caller=OwnershipCaller(ACCOUNT, "buyer_pg")) == (
        full,
        partial,
    )
    async with store._pool.connection() as connection:  # noqa: SLF001
        rows = await (
            await connection.execute(
                "SELECT delivery_config_version, schedule FROM reporting_configurations"
                " WHERE account_id = %s ORDER BY delivery_config_version",
                (ACCOUNT,),
            )
        ).fetchall()
    # A full generation's stored bytes are unchanged; only allow_partial is written.
    assert "coverage_requirement" not in rows[0][1]
    assert rows[1][1]["coverage_requirement"] == "allow_partial"
    with pytest.raises(LedgerConflictError, match="publish a new version"):
        await store.put_configuration(replace(partial, coverage_requirement="full"))


async def test_per_buy_coverage_round_trips_with_its_obligation(
    store: PgReportingLedgerStore,
) -> None:
    from adcp.reporting.ledger import (
        CompletePackageRoster,
        MissingHistoricalPackageRoster,
        PerMediaBuyPackageRoster,
        UnsupportedMediaBuyRoster,
        build_reporting_coverage,
    )

    configuration = _configuration(
        media_buy_ids=(), media_buy_scope="all_media_buys", required_finality="snapshot"
    )
    await store.put_configuration(configuration)
    boundary = _boundary()
    coverage = build_reporting_coverage(
        ("mb_a", "mb_b", "mb_c"),
        PerMediaBuyPackageRoster(
            {
                "mb_a": CompletePackageRoster(("pkg_a",)),
                "mb_b": MissingHistoricalPackageRoster(),
                "mb_c": UnsupportedMediaBuyRoster("provider_limitation", ("pkg_c",)),
            }
        ),
        boundary.end,
    )
    obligation = _obligation(
        configuration,
        media_buy_ids=coverage.media_buy_ids,
        package_ids=coverage.package_ids,
        coverage_status=coverage.status,
        coverage=coverage,
    )
    await store.commit_obligation(obligation)
    loaded = await store.get_obligation(
        account_id=ACCOUNT, reporting_obligation_id=obligation.reporting_obligation_id
    )
    assert loaded == obligation and loaded.coverage == coverage
    assert loaded.coverage_status == "partial"


async def test_a_configuration_generation_is_immutable(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    await store.put_configuration(_configuration())  # exact replay is fine
    with pytest.raises(LedgerConflictError, match="publish a new version"):
        await store.put_configuration(_configuration(reporting_profile="changed"))


async def test_obligation_round_trips_with_its_period(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    obligation = _obligation(_configuration())
    stored = await store.commit_obligation(obligation)
    loaded = await store.get_obligation(
        account_id=ACCOUNT, reporting_obligation_id=stored.reporting_obligation_id
    )
    assert loaded is not None
    assert loaded.period.start == obligation.period.start
    assert loaded.period.expected_at == obligation.period.expected_at
    assert loaded.scope_resolved_at == obligation.period.end


@pytest.mark.parametrize(
    ("precision", "data_through"),
    [
        ("exact", _boundary().end),
        ("lower_bound", _boundary().start + timedelta(minutes=30)),
        ("unknown", None),
    ],
)
async def test_revision_data_through_precision_round_trips(
    store: PgReportingLedgerStore,
    precision: str,
    data_through: datetime | None,
) -> None:
    configuration = _configuration()
    await store.put_configuration(configuration)
    obligation = await store.commit_obligation(_obligation(configuration))
    revision, rows = _revision(
        obligation,
        data_through=data_through,
        data_through_precision=precision,
    )

    committed = await store.commit_revision(revision, rows)
    loaded = await store.get_revision(
        account_id=ACCOUNT,
        reporting_revision_id=committed.reporting_revision_id,
    )

    assert loaded == revision
    assert loaded.data_through_precision == precision


async def test_revision_rejects_changed_lower_bound_on_replay(
    store: PgReportingLedgerStore,
) -> None:
    configuration = _configuration()
    await store.put_configuration(configuration)
    obligation = await store.commit_obligation(_obligation(configuration))
    revision, rows = _revision(
        obligation,
        data_through=obligation.period.start,
        data_through_precision="lower_bound",
    )
    await store.commit_revision(revision, rows)
    with pytest.raises(LedgerConflictError, match="different (content|data-through evidence)"):
        await store.commit_revision(
            replace(revision, data_through=obligation.period.start + timedelta(minutes=1)), rows
        )


async def test_obligations_are_account_scoped(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    assert (
        await store.get_obligation(
            account_id="someone-else",
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
        is None
    )


async def test_restatement_checkpoint_round_trips_and_advances_monotonically(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    first = RestatementCheckpoint(
        account_id=ACCOUNT,
        reporting_obligation_id=obligation.reporting_obligation_id,
        checked_at=obligation.period.end,
        next_observation=1,
        provisional_until=obligation.period.end + timedelta(days=3),
    )
    assert await store.record_restatement_checkpoint(first) == first

    stale = RestatementCheckpoint(
        account_id=ACCOUNT,
        reporting_obligation_id=obligation.reporting_obligation_id,
        checked_at=obligation.period.end - timedelta(minutes=1),
        next_observation=1,
    )
    assert await store.record_restatement_checkpoint(stale) == first

    second = RestatementCheckpoint(
        account_id=ACCOUNT,
        reporting_obligation_id=obligation.reporting_obligation_id,
        checked_at=obligation.period.end + timedelta(hours=1),
        next_observation=2,
    )
    assert await store.record_restatement_checkpoint(second) == second
    assert (
        await store.get_restatement_checkpoint(
            account_id=ACCOUNT,
            reporting_obligation_id=obligation.reporting_obligation_id,
        )
        == second
    )


# -- SQL-level invariants ---------------------------------------------------


async def test_concurrent_period_closes_converge_on_one_obligation(
    store: PgReportingLedgerStore,
) -> None:
    # Two workers racing a period close must not produce two obligations, or a
    # seller could publish twice and pick a winner.
    await store.put_configuration(_configuration())
    configuration = _configuration()
    racers = [
        store.commit_obligation(
            _obligation(configuration, reporting_obligation_id=f"rpo_race_{index}")
        )
        for index in range(4)
    ]
    results = await asyncio.gather(*racers)
    assert len({item.reporting_obligation_id for item in results}) == 1


async def test_one_official_revision_per_obligation(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    first, rows = _revision(obligation, revision_id="rpr_a")
    await store.commit_revision(first, rows)
    second, rows2 = _revision(obligation, revision_id="rpr_b")
    with pytest.raises(LedgerConflictError) as error:
        await store.commit_revision(second, rows2)
    assert error.value.code == "OFFICIAL_REVISION_TERMINAL"


async def test_concurrent_official_commits_leave_exactly_one(
    store: PgReportingLedgerStore,
) -> None:
    # The partial unique index, not the Python check, is what holds here.
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    attempts = [
        store.commit_revision(*_revision(obligation, revision_id=f"rpr_race_{index}"))
        for index in range(4)
    ]
    outcomes = await asyncio.gather(*attempts, return_exceptions=True)
    succeeded = [item for item in outcomes if not isinstance(item, BaseException)]
    assert len(succeeded) == 1
    assert all(
        isinstance(item, LedgerConflictError)
        for item in outcomes
        if isinstance(item, BaseException)
    )


async def test_recommitting_a_revision_with_changed_content_conflicts(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    revision, rows = _revision(obligation)
    await store.commit_revision(revision, rows)
    replayed = await store.commit_revision(revision, rows)
    assert replayed.reporting_revision_id == revision.reporting_revision_id

    changed, changed_rows = _revision(
        obligation, rows=[{"media_buy_id": "mb_1", "impressions": 99}]
    )
    with pytest.raises(LedgerConflictError, match="different content"):
        await store.commit_revision(changed, changed_rows)


async def test_generation_cutover_refuses_late_revisions_but_preserves_replays(
    store: PgReportingLedgerStore,
) -> None:
    configuration = _configuration(deactivated_at=None)
    await store.put_configuration(configuration)
    retained = await store.commit_obligation(_obligation(configuration, ordinal=0))
    superseded = await store.commit_obligation(_obligation(configuration, ordinal=1))
    committed = await store.commit_obligation(_obligation(configuration, ordinal=2))
    official, official_rows = _revision(committed, revision_id="rpr_committed_before_cutover")
    assert await store.commit_revision(official, official_rows) == official

    cutover = superseded.period.start
    await store.put_configuration(replace(configuration, deactivated_at=cutover))

    retained_revision, retained_rows = _revision(
        retained, revision_id="rpr_retained_before_cutover"
    )
    assert await store.commit_revision(retained_revision, retained_rows) == retained_revision
    refused, refused_rows = _revision(superseded, revision_id="rpr_refused_after_cutover")
    with pytest.raises(LedgerConflictError) as caught:
        await store.commit_revision(refused, refused_rows)
    assert caught.value.code == "INVALID_PERIOD"
    assert await store.commit_revision(official, official_rows) == official

    async with store._pool.connection() as connection:  # noqa: SLF001
        await connection.execute(
            "UPDATE reporting_configurations SET quarantined=true"
            " WHERE account_id=%s AND consumer_id=%s AND delivery_config_id=%s"
            " AND delivery_config_version=%s",
            (
                configuration.account_id,
                configuration.consumer_id,
                configuration.delivery_config_id,
                configuration.delivery_config_version,
            ),
        )
    quarantined, quarantined_rows = _revision(
        superseded, revision_id="rpr_quarantined_after_cutover"
    )
    with pytest.raises(LedgerConflictError) as caught:
        await store.commit_revision(quarantined, quarantined_rows)
    assert caught.value.code == "REPORTING_GENERATION_QUARANTINED"


async def test_supersession_cannot_fork_the_chain(store: PgReportingLedgerStore) -> None:
    configuration = _configuration(required_finality="snapshot")
    await store.put_configuration(configuration)
    obligation = await store.commit_obligation(_obligation(configuration))
    first, rows = _revision(obligation, revision_id="rpr_s1", finality="snapshot")
    await store.commit_revision(first, rows)
    second, rows2 = _revision(
        obligation,
        revision_id="rpr_s2",
        finality="snapshot",
        supersedes_reporting_revision_id="rpr_s1",
    )
    await store.commit_revision(second, rows2)
    third, rows3 = _revision(
        obligation,
        revision_id="rpr_s3",
        finality="snapshot",
        supersedes_reporting_revision_id="rpr_s1",
    )
    with pytest.raises(LedgerConflictError) as error:
        await store.commit_revision(third, rows3)
    assert error.value.code == "SUPERSEDES_STALE"


async def test_an_adjustment_requires_an_official_predecessor(
    store: PgReportingLedgerStore,
) -> None:
    configuration = _configuration(required_finality="snapshot")
    await store.put_configuration(configuration)
    obligation = await store.commit_obligation(_obligation(configuration))
    snapshot, rows = _revision(obligation, revision_id="rpr_snap", finality="snapshot")
    await store.commit_revision(snapshot, rows)
    with pytest.raises(LedgerConflictError) as error:
        await store.commit_adjustment(
            ReportingAdjustmentRecord(
                reporting_adjustment_id="rpa_1",
                account_id=ACCOUNT,
                adjusts_reporting_revision_id="rpr_snap",
                reason_code="source_correction",
                accounting_period_start=obligation.period.start,
                accounting_period_end=obligation.period.end,
                control_total_deltas=(("impressions", "-1"),),
                correction_observed_at=obligation.period.end,
                created_at=obligation.period.end,
            )
        )
    assert error.value.code == "ADJUSTMENT_REQUIRES_OFFICIAL"


# -- rows and the binding ---------------------------------------------------


async def test_an_exact_read_reproduces_the_revision_binding(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    rows = [{"media_buy_id": "mb_1", "day": index, "impressions": index} for index in range(7)]
    revision, _ = _revision(obligation, rows=rows)
    await store.commit_revision(revision, rows)

    walked: list[dict[str, object]] = []
    cursor = None
    while True:
        page = await store.read_revision_rows(
            account_id=ACCOUNT,
            reporting_revision_id=revision.reporting_revision_id,
            cursor=cursor,
            limit=3,
        )
        assert page.total_count == 7
        walked.extend(page.rows)
        if not page.has_more:
            break
        cursor = page.cursor
    assert walked == rows
    assert (
        revision_content_sha256(
            reporting_revision_id=revision.reporting_revision_id,
            row_count=len(walked),
            control_totals=revision.control_totals,
            reporting_rows=walked,
        )
        == revision.revision_content_sha256
    )


async def test_a_zero_row_revision_commits_and_reads_as_zero(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    revision, rows = _revision(obligation, rows=[])
    await store.commit_revision(revision, rows)
    page = await store.read_revision_rows(
        account_id=ACCOUNT, reporting_revision_id=revision.reporting_revision_id
    )
    assert page.total_count == 0
    assert page.rows == ()


async def test_row_reads_are_account_scoped(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    revision, rows = _revision(obligation)
    await store.commit_revision(revision, rows)
    with pytest.raises(LedgerConflictError, match="no such revision"):
        await store.read_revision_rows(
            account_id="someone-else", reporting_revision_id=revision.reporting_revision_id
        )


# -- the change feed --------------------------------------------------------


async def test_the_change_feed_orders_every_record_kind(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    revision, rows = _revision(obligation)
    await store.commit_revision(revision, rows)
    await store.commit_adjustment(
        ReportingAdjustmentRecord(
            reporting_adjustment_id="rpa_feed",
            account_id=ACCOUNT,
            adjusts_reporting_revision_id=revision.reporting_revision_id,
            reason_code="late_attribution",
            accounting_period_start=obligation.period.start,
            accounting_period_end=obligation.period.end,
            control_total_deltas=(("impressions", "1"),),
            correction_observed_at=obligation.period.end,
            created_at=obligation.period.end,
        )
    )
    snapshot = await store.open_snapshot(
        caller=OwnershipCaller(ACCOUNT, "buyer_pg"), filters_fingerprint="x"
    )
    page = await store.read_page(
        snapshot=snapshot,
        consumer_id=None,
        delivery_config_ids=None,
        media_buy_ids=None,
        offset=0,
        limit=50,
        changes_after_sequence=None,
    )
    assert page.total_count == 3
    assert len(page.obligations) == len(page.revisions) == len(page.adjustments) == 1


async def test_changes_after_returns_only_later_records(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    first = await store.open_snapshot(
        caller=OwnershipCaller(ACCOUNT, "buyer_pg"), filters_fingerprint="x"
    )

    revision, rows = _revision(obligation)
    await store.commit_revision(revision, rows)
    later = await store.open_snapshot(
        caller=OwnershipCaller(ACCOUNT, "buyer_pg"), filters_fingerprint="x"
    )
    page = await store.read_page(
        snapshot=later,
        consumer_id=None,
        delivery_config_ids=None,
        media_buy_ids=None,
        offset=0,
        limit=50,
        changes_after_sequence=first.max_sequence,
    )
    assert [item.reporting_revision_id for item in page.revisions] == [
        revision.reporting_revision_id
    ]
    assert page.obligations == ()


async def test_scoped_page_skips_unrelated_changes_and_keeps_snapshot_cursor(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = _configuration()
    unrelated = _configuration(delivery_config_id="unrelated_reporting")
    await store.put_configuration(target)
    await store.put_configuration(unrelated)
    for ordinal in range(300):
        await store.commit_obligation(
            _obligation(
                unrelated,
                ordinal,
                reporting_obligation_id=f"rpo_unrelated_{ordinal}",
            )
        )

    first_obligation = await store.commit_obligation(
        _obligation(target, 0, reporting_obligation_id="rpo_target_0")
    )
    revision, rows = _revision(first_obligation, revision_id="rpr_target_0")
    await store.commit_revision(revision, rows)
    adjustment = await store.commit_adjustment(
        ReportingAdjustmentRecord(
            reporting_adjustment_id="rpa_target_0",
            account_id=ACCOUNT,
            adjusts_reporting_revision_id=revision.reporting_revision_id,
            reason_code="late_attribution",
            accounting_period_start=first_obligation.period.start,
            accounting_period_end=first_obligation.period.end,
            control_total_deltas=(("impressions", "1"),),
            correction_observed_at=first_obligation.period.end,
            created_at=first_obligation.period.end,
        )
    )
    status = ConsumerStatusRecord(
        reporting_status_id="rps_target_0",
        account_id=ACCOUNT,
        consumer_id="buyer_pg",
        delivery_config_id=target.delivery_config_id,
        delivery_config_version=target.delivery_config_version,
        report_definition_id=target.report_definition_id,
        period_start=first_obligation.period.start,
        period_end=first_obligation.period.end,
        period_source_timezone="UTC",
        consumer_status="received",
        status_as_of=first_obligation.period.expected_at,
        recorded_at=first_obligation.period.expected_at,
        reporting_obligation_id=first_obligation.reporting_obligation_id,
        reporting_revision_id=revision.reporting_revision_id,
        observed_revision_content_sha256=revision.revision_content_sha256,
    )
    await store.record_consumer_status(status)
    second_obligation = await store.commit_obligation(
        _obligation(target, 1, reporting_obligation_id="rpo_target_1")
    )
    await store.commit_obligation(_obligation(target, 10, reporting_obligation_id="rpo_outside"))
    snapshot = await store.open_snapshot(caller=CALLER, filters_fingerprint="target-window")

    original_resolve = store._resolve

    async def resolve_relevant(*args: Any, **kwargs: Any) -> Any:
        record_id = args[3]
        assert not record_id.startswith("rpo_unrelated_")
        assert record_id != "rpo_outside"
        return await original_resolve(*args, **kwargs)

    async def page(offset: int) -> Any:
        return await asyncio.wait_for(
            store.read_page(
                snapshot=snapshot,
                consumer_id=None,
                delivery_config_ids=(target.delivery_config_id,),
                media_buy_ids=None,
                offset=offset,
                limit=2,
                changes_after_sequence=None,
                period_start=first_obligation.period.start,
                period_end=_boundary(3).end,
            ),
            timeout=10,
        )

    with monkeypatch.context() as patch:
        patch.setattr(store, "_resolve", resolve_relevant)
        first = await page(0)
        assert first.total_count == 5
        assert first.obligations == (first_obligation,)
        assert first.revisions == (revision,)
        assert first.adjustments == ()
        assert first.cursor is not None
        assert decode_cursor(first.cursor) == {"snapshot": snapshot.snapshot_id, "offset": 2}

        second = await page(2)
        assert second.total_count == 5
        assert second.obligations == ()
        assert second.adjustments == (adjustment,)
        assert second.consumer_statuses == (status,)
        assert second.cursor is not None
        assert decode_cursor(second.cursor) == {"snapshot": snapshot.snapshot_id, "offset": 4}

        third = await page(4)
        assert third.total_count == 5
        assert third.obligations == (second_obligation,)
        assert third.cursor is None

    await store.commit_obligation(_obligation(target, 2, reporting_obligation_id="rpo_target_2"))
    with monkeypatch.context() as patch:
        patch.setattr(store, "_resolve", resolve_relevant)
        assert (await page(0)).cursor == first.cursor
        assert await page(2) == second
        assert await page(4) == third


async def test_the_feed_is_account_isolated(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    await store.commit_obligation(_obligation(_configuration()))
    snapshot = await store.open_snapshot(
        caller=OwnershipCaller("other_account", "buyer_pg"), filters_fingerprint="x"
    )
    page = await store.read_page(
        snapshot=snapshot,
        consumer_id=None,
        delivery_config_ids=None,
        media_buy_ids=None,
        offset=0,
        limit=50,
        changes_after_sequence=None,
    )
    assert page.total_count == 0


# -- leasing ----------------------------------------------------------------


async def test_a_lease_excludes_a_second_worker(store: PgReportingLedgerStore) -> None:
    await store.put_configuration(_configuration())
    now = datetime.now(timezone.utc)
    first = await store.lease_period_close(worker_id="w1", now=now, lease_seconds=60)
    assert first is not None and first.account_id == ACCOUNT
    assert await store.lease_period_close(worker_id="w2", now=now, lease_seconds=60) is None

    await store.release_period_close(first, worker_id="w1")
    assert await store.lease_period_close(worker_id="w2", now=now, lease_seconds=60) is not None


async def test_an_expired_lease_is_reclaimable(store: PgReportingLedgerStore) -> None:
    # A worker that dies mid-close must not wedge the period forever.
    await store.put_configuration(_configuration())
    now = datetime.now(timezone.utc)
    assert await store.lease_period_close(worker_id="w1", now=now, lease_seconds=1) is not None
    assert (
        await store.lease_period_close(
            worker_id="w2", now=now + timedelta(seconds=5), lease_seconds=60
        )
        is not None
    )


# -- status projection over Postgres ----------------------------------------


async def test_the_status_handler_projects_a_postgres_ledger(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    revision, rows = _revision(obligation)
    await store.commit_revision(revision, rows)
    handler = ReportingStatusHandler(store)
    period = {
        "start": obligation.period.start.isoformat(),
        "end": obligation.period.end.isoformat(),
    }

    summary = await handler.handle({"view": "summary", "period": period}, caller=CALLER)
    assert summary["obligation_counts"] == {
        "total": 1,
        "waiting": 0,
        "healthy": 0,
        "delayed": 0,
        "action_required": 0,
        "complete": 1,
    }
    assert summary["health"] == "complete"

    periods = await handler.handle({"view": "periods", "period": period}, caller=CALLER)
    assert periods["periods"][0]["reporting_obligation_id"] == obligation.reporting_obligation_id
    assert periods["revisions"][0]["revision_content_sha256"] == revision.revision_content_sha256

    exact = await handler.handle(
        {"view": "revision", "reporting_revision_id": revision.reporting_revision_id},
        caller=CALLER,
    )
    assert exact["revision"]["row_count"] == 1


async def test_a_missing_report_is_visible_over_postgres(store: PgReportingLedgerStore) -> None:
    # The whole point of committing obligations before reports.
    await store.put_configuration(_configuration())
    await store.commit_obligation(_obligation(_configuration()))
    summary = await ReportingStatusHandler(store).handle({"view": "summary"}, caller=CALLER)
    assert summary["health"] == "action_required"
    assert summary["issues"][0]["code"] == "REPORT_OVERDUE"


# -- consumer status over Postgres ------------------------------------------


def _statement(**overrides) -> dict[str, object]:
    boundary = _boundary(0)
    payload: dict[str, object] = {
        "reporting_status_id": "status_pg_000000000001",
        "delivery_config_id": "daily_reporting",
        "delivery_config_version": 1,
        "report_definition_id": "daily_delivery_v1",
        "period": {
            "start": boundary.start.isoformat().replace("+00:00", "Z"),
            "end": boundary.end.isoformat().replace("+00:00", "Z"),
            "source_timezone": "UTC",
        },
        "consumer_status": "obligation_missing",
        "status_as_of": boundary.expected_at.isoformat().replace("+00:00", "Z"),
    }
    payload.update(overrides)
    return payload


def _statement_for_period(ordinal: int) -> dict[str, object]:
    boundary = _boundary(ordinal)
    return _statement(
        reporting_status_id=f"status_pg_{ordinal + 1:012d}",
        period={
            "start": boundary.start.isoformat().replace("+00:00", "Z"),
            "end": boundary.end.isoformat().replace("+00:00", "Z"),
            "source_timezone": "UTC",
        },
        status_as_of=boundary.expected_at.isoformat().replace("+00:00", "Z"),
    )


async def test_consumer_ingests_leave_capacity_for_status_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import asynccontextmanager

    async with isolated_reporting_pool(max_size=2) as pool:
        store = PgReportingLedgerStore(pool=pool, consumer_status_admission_timeout=30)
        await store.create_schema()
        accounts = ("ingest_a", "ingest_b")
        for account_id in accounts:
            await store.put_configuration(_configuration(account_id=account_id))
        entered = asyncio.Event()
        original = PgReportingLedgerStore.transaction_with_status_plan

        @asynccontextmanager
        async def slow_commit(self, plan):
            async with original(self, plan):
                entered.set()
                connection = self._bound_connection()
                assert connection is not None
                await connection.execute("SELECT pg_sleep(3.7)")
                yield self

        monkeypatch.setattr(PgReportingLedgerStore, "transaction_with_status_plan", slow_commit)
        request = {"statuses": [_statement_for_period(i) for i in range(16)]}
        started = time.perf_counter()
        ingests = [
            asyncio.create_task(
                ConsumerStatusIngest(store, enabled=True, time_budget_seconds=60).handle(
                    request, account_id=account_id, consumer_id="buyer_pg"
                )
            )
            for account_id in accounts
        ]
        try:
            await asyncio.wait_for(entered.wait(), timeout=3)
            await asyncio.sleep(0.3)
            read_started = time.perf_counter()
            snapshot = await store.read_status_snapshot(
                caller=ReportingStatusCaller(account_id=accounts[0], consumer_id="buyer_pg")
            )
            read_elapsed = time.perf_counter() - read_started
            assert snapshot.account_id == accounts[0]
            assert read_elapsed < 3
            results = await asyncio.wait_for(asyncio.gather(*ingests), timeout=60)
            assert all(
                all(item["result"] == "recorded" for item in result["results"])
                for result in results
            )
            assert time.perf_counter() - started >= 3.7
        finally:
            for ingest in ingests:
                if not ingest.done():
                    ingest.cancel()
            await asyncio.gather(*ingests, return_exceptions=True)


async def test_consumer_status_chunks_preserve_results_and_duplicate_chains(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    first = _statement_for_period(0)
    second = _statement_for_period(1)
    prior = _statement_for_period(3)
    await ConsumerStatusIngest(store, enabled=True).handle(
        {"statuses": [prior]}, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    result = await ConsumerStatusIngest(store, enabled=True, chunk_size=2).handle(
        {
            "statuses": [
                first,
                _statement_for_period(2) | {"consumer_status": "received"},
                first | {"reporting_status_id": "status_pg_duplicate"},
                second,
                prior | {"reporting_status_id": "status_pg_without_supersession"},
                _statement_for_period(4),
            ]
        },
        account_id=ACCOUNT,
        consumer_id="buyer_pg",
    )
    assert [item["result"] for item in result["results"]] == [
        "recorded",
        "failed",
        "failed",
        "recorded",
        "failed",
        "recorded",
    ]
    assert result["results"][1]["errors"][0]["code"] == "INVALID_CONSUMER_STATUS"
    assert result["results"][2]["errors"][0]["code"] == "DUPLICATE_CHAIN_IN_BATCH"
    assert result["results"][4]["errors"][0]["code"] == "STATUS_SUPERSEDES_REQUIRED"
    assert sorted(
        item.reporting_status_id
        for item in await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
        )
    ) == sorted(
        [
            first["reporting_status_id"],
            second["reporting_status_id"],
            prior["reporting_status_id"],
            _statement_for_period(4)["reporting_status_id"],
        ]
    )


async def test_consumer_status_chunk_rolls_back_and_retries(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    ingest = ConsumerStatusIngest(store, enabled=True, chunk_size=2)
    request = {"statuses": [_statement_for_period(0), _statement_for_period(1)]}
    original = ConsumerStatusIngest._validate_against_configuration
    calls = 0

    async def fail_second(self, record):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("interrupted chunk")
        return await original(self, record)

    with monkeypatch.context() as patch:
        patch.setattr(ConsumerStatusIngest, "_validate_against_configuration", fail_second)
        with pytest.raises(RuntimeError, match="interrupted chunk"):
            await ingest.handle(request, account_id=ACCOUNT, consumer_id="buyer_pg")
    assert (
        await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
        )
        == ()
    )
    retry = await ingest.handle(request, account_id=ACCOUNT, consumer_id="buyer_pg")
    assert [item["result"] for item in retry["results"]] == ["recorded", "recorded"]


async def test_consumer_status_task_cancellation_rolls_back_chunk(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    ingest = ConsumerStatusIngest(store, enabled=True, chunk_size=2)
    request = {"statuses": [_statement_for_period(0), _statement_for_period(1)]}
    first_recorded = asyncio.Event()
    original = ConsumerStatusIngest._ingest_chunk

    async def pause_after_first(self, statements, **kwargs):
        await original(self, statements[:1], **kwargs)
        first_recorded.set()
        await asyncio.Event().wait()

    with monkeypatch.context() as patch:
        patch.setattr(ConsumerStatusIngest, "_ingest_chunk", pause_after_first)
        task = asyncio.create_task(
            ingest.handle(request, account_id=ACCOUNT, consumer_id="buyer_pg")
        )
        await asyncio.wait_for(first_recorded.wait(), timeout=5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert (
        await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
        )
        == ()
    )
    retry = await ingest.handle(request, account_id=ACCOUNT, consumer_id="buyer_pg")
    assert [item["result"] for item in retry["results"]] == ["recorded", "recorded"]


async def test_consumer_status_signal_interrupts_projection_and_releases_lock(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    await store.put_configuration(_configuration())
    request = {"statuses": [_statement_for_period(0), _statement_for_period(1)]}
    projecting = asyncio.Event()
    cancelled = asyncio.Event()
    original = status_snapshot.apply_intents_on

    async def pause_projection(*args: Any, **kwargs: Any) -> Any:
        await original(*args, **kwargs)
        projecting.set()
        await args[1].execute("SELECT pg_sleep(5)")

    with monkeypatch.context() as patch:
        patch.setattr(status_snapshot, "apply_intents_on", pause_projection)
        task = asyncio.create_task(
            ConsumerStatusIngest(store, enabled=True, chunk_size=2).handle(
                request,
                account_id=ACCOUNT,
                consumer_id="buyer_pg",
                cancelled=cancelled.is_set,
            )
        )
        await asyncio.wait_for(projecting.wait(), timeout=5)
        started = time.perf_counter()
        cancelled.set()
        result = await asyncio.wait_for(task, timeout=2)
        async with store._pool.connection() as connection, connection.transaction():
            await asyncio.wait_for(store._lock_account(connection, ACCOUNT), timeout=1)
        assert time.perf_counter() - started < 1

    assert [item["result"] for item in result["results"]] == ["failed", "failed"]
    assert [item["errors"][0]["code"] for item in result["results"]] == [
        "PROCESSING_CANCELLED",
        "PROCESSING_CANCELLED",
    ]
    assert (
        await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
        )
        == ()
    )
    retry = await ConsumerStatusIngest(store, enabled=True).handle(
        request, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    assert [item["result"] for item in retry["results"]] == ["recorded", "recorded"]


async def test_consumer_status_replans_after_concurrent_input_change(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    original = PgReportingLedgerStore.plan_consumer_statuses
    calls = 0
    planned = asyncio.Event()
    mutated = asyncio.Event()

    async def mutate_input():
        await planned.wait()
        async with store._pool.connection() as connection:
            await connection.execute(
                "UPDATE reporting_configurations"
                " SET activated_at=activated_at + interval '1 minute'"
                " WHERE account_id=%s",
                (ACCOUNT,),
            )
            await connection.commit()
        mutated.set()

    async def mutate_after_plan(self, account_id, statuses):
        nonlocal calls
        plan = await original(self, account_id, statuses)
        calls += 1
        if calls == 1:
            planned.set()
            await mutated.wait()
        return plan

    with monkeypatch.context() as patch:
        patch.setattr(PgReportingLedgerStore, "plan_consumer_statuses", mutate_after_plan)
        mutation = asyncio.create_task(mutate_input())
        try:
            result = await ConsumerStatusIngest(store, enabled=True).handle(
                {"statuses": [_statement_for_period(0)]},
                account_id=ACCOUNT,
                consumer_id="buyer_pg",
            )
        finally:
            if not mutation.done():
                mutation.cancel()
            await asyncio.gather(mutation, return_exceptions=True)
    assert calls == 2
    assert result["results"][0]["result"] == "recorded"


async def test_consumer_status_exhausted_fingerprint_conflicts_release_lock_and_replay(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    request = {"statuses": [_statement_for_period(0), _statement_for_period(1)]}
    original = PgReportingLedgerStore.plan_consumer_statuses
    plans = 0

    async def change_after_plan(self, account_id, statuses):
        nonlocal plans
        plan = await original(self, account_id, statuses)
        plans += 1
        async with self._pool.connection() as connection:
            changed = await connection.execute(
                "UPDATE reporting_configurations"
                " SET activated_at=activated_at + interval '1 minute'"
                " WHERE account_id=%s",
                (account_id,),
            )
            assert changed.rowcount == 1
            await connection.commit()
        return plan

    with monkeypatch.context() as patch:
        patch.setattr(PgReportingLedgerStore, "plan_consumer_statuses", change_after_plan)
        with pytest.raises(LedgerConflictError) as caught:
            await ConsumerStatusIngest(store, enabled=True, chunk_size=2).handle(
                request, account_id=ACCOUNT, consumer_id="buyer_pg"
            )

    assert plans == 3
    assert caught.value.code == "REPORTING_STATUS_UNAVAILABLE"
    assert reporting_error(caught.value.code, str(caught.value)).recovery == "transient"
    assert (
        await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
        )
        == ()
    )
    async with store._pool.connection() as connection, connection.transaction():
        lifecycle_count = await connection.execute(
            "SELECT count(*) FROM reporting_issue_lifecycle WHERE account_id=%s",
            (ACCOUNT,),
        )
        assert (await lifecycle_count.fetchone())[0] == 0
        await asyncio.wait_for(store._lock_account(connection, ACCOUNT), timeout=2)

    retry = await ConsumerStatusIngest(store, enabled=True, chunk_size=2).handle(
        request, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    assert [item["result"] for item in retry["results"]] == ["recorded", "recorded"]
    replay = await ConsumerStatusIngest(store, enabled=True, chunk_size=2).handle(
        request, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    assert [item["result"] for item in replay["results"]] == ["unchanged", "unchanged"]


async def test_consumer_status_signal_interrupts_off_lock_plan(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    await store.put_configuration(_configuration())
    original = status_snapshot.read_snapshot_on
    planning = asyncio.Event()
    cancelled = asyncio.Event()

    async def pause_plan(connection, **kwargs):
        snapshot = await original(connection, **kwargs)
        planning.set()
        await connection.execute("SELECT pg_sleep(5)")
        return snapshot

    with monkeypatch.context() as patch:
        patch.setattr(status_snapshot, "read_snapshot_on", pause_plan)
        task = asyncio.create_task(
            ConsumerStatusIngest(store, enabled=True).handle(
                {"statuses": [_statement_for_period(0)]},
                account_id=ACCOUNT,
                consumer_id="buyer_pg",
                cancelled=cancelled.is_set,
            )
        )
        await asyncio.wait_for(planning.wait(), timeout=5)
        started = time.perf_counter()
        cancelled.set()
        result = await asyncio.wait_for(task, timeout=2)
        async with store._pool.connection() as connection, connection.transaction():
            await asyncio.wait_for(store._lock_account(connection, ACCOUNT), timeout=1)
        assert time.perf_counter() - started < 1

    assert result["results"][0]["errors"][0]["code"] == "PROCESSING_CANCELLED"
    assert (
        await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
        )
        == ()
    )


async def test_consumer_status_replans_after_concurrent_chain_change(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    original = PgReportingLedgerStore.plan_consumer_statuses
    planned = asyncio.Event()
    mutated = asyncio.Event()
    calls = 0

    async def record_rival():
        await planned.wait()
        result = await ConsumerStatusIngest(store, enabled=True).handle(
            {"statuses": [_statement_for_period(0)]},
            account_id=ACCOUNT,
            consumer_id="buyer_pg",
        )
        assert result["results"][0]["result"] == "recorded"
        mutated.set()

    async def pause_after_plan(self, account_id, statuses):
        nonlocal calls
        plan = await original(self, account_id, statuses)
        calls += 1
        if calls == 1:
            planned.set()
            await mutated.wait()
        return plan

    with monkeypatch.context() as patch:
        patch.setattr(PgReportingLedgerStore, "plan_consumer_statuses", pause_after_plan)
        mutation = asyncio.create_task(record_rival())
        try:
            result = await ConsumerStatusIngest(store, enabled=True).handle(
                {
                    "statuses": [
                        _statement_for_period(0) | {"reporting_status_id": "status_pg_000000000099"}
                    ]
                },
                account_id=ACCOUNT,
                consumer_id="buyer_pg",
            )
        finally:
            if not mutation.done():
                mutation.cancel()
            await asyncio.gather(mutation, return_exceptions=True)
    assert calls >= 3
    assert result["results"][0]["errors"][0]["code"] == "STATUS_SUPERSEDES_REQUIRED"
    statuses = await store.list_consumer_statuses(
        account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
    )
    assert [status.reporting_status_id for status in statuses] == [
        _statement_for_period(0)["reporting_status_id"]
    ]


async def test_consumer_status_cursor_replans_after_input_mutation(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    original = PgReportingLedgerStore.plan_consumer_statuses
    cursor_states: list[bool] = []

    async def mutate_after_plan(self, account_id, statuses, cursor=None):
        plan = await original(self, account_id, statuses, cursor)
        cursor_states.append(cursor is not None)
        if cursor_states == [False, True]:
            await store.put_configuration(_configuration(delivery_config_id="cursor_other"))
        return plan

    with monkeypatch.context() as patch:
        patch.setattr(PgReportingLedgerStore, "plan_consumer_statuses", mutate_after_plan)
        result = await ConsumerStatusIngest(store, enabled=True, chunk_size=1).handle(
            {"statuses": [_statement_for_period(0), _statement_for_period(1)]},
            account_id=ACCOUNT,
            consumer_id="buyer_pg",
        )

    assert cursor_states == [False, True, False]
    assert [item["result"] for item in result["results"]] == ["recorded", "recorded"]
    stored = await store.list_consumer_statuses(
        account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
    )
    assert {status.reporting_status_id for status in stored} == {
        _statement_for_period(index)["reporting_status_id"] for index in range(2)
    }


async def test_consumer_status_deadline_interrupts_projection(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    from adcp_reporting_storage.ledger import status_snapshot

    await store.put_configuration(_configuration())
    original = status_snapshot.apply_intents_on

    async def pause_projection(*args: Any, **kwargs: Any) -> Any:
        await original(*args, **kwargs)
        await args[1].execute("SELECT pg_sleep(5)")

    with monkeypatch.context() as patch:
        patch.setattr(status_snapshot, "apply_intents_on", pause_projection)
        started = time.perf_counter()
        result = await ConsumerStatusIngest(store, enabled=True, time_budget_seconds=0.2).handle(
            {"statuses": [_statement_for_period(0)]},
            account_id=ACCOUNT,
            consumer_id="buyer_pg",
        )
        assert time.perf_counter() - started < 1

    assert result["results"][0]["errors"][0]["code"] == "PROCESSING_DEADLINE_EXCEEDED"
    assert (
        await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="buyer_pg", reporting_obligation_ids=None
        )
        == ()
    )


async def test_consumer_status_cancellation_replays_committed_chunks(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    ingest = ConsumerStatusIngest(store, enabled=True, chunk_size=1)
    request = {"statuses": [_statement_for_period(0), _statement_for_period(1)]}
    cancelled = asyncio.Event()
    original = ConsumerStatusIngest._process_chunk

    async def stop_after_chunk(
        self: ConsumerStatusIngest, statements: Sequence[dict[str, Any]], **kwargs: Any
    ) -> None:
        await original(self, statements, **kwargs)
        cancelled.set()

    with monkeypatch.context() as patch:
        patch.setattr(ConsumerStatusIngest, "_process_chunk", stop_after_chunk)
        partial = await ingest.handle(
            request, account_id=ACCOUNT, consumer_id="buyer_pg", cancelled=cancelled.is_set
        )
    assert [item["result"] for item in partial["results"]] == ["recorded", "failed"]
    assert partial["results"][1]["errors"][0]["code"] == "PROCESSING_CANCELLED"
    retry = await ingest.handle(request, account_id=ACCOUNT, consumer_id="buyer_pg")
    assert [item["result"] for item in retry["results"]] == ["unchanged", "recorded"]


async def test_consumer_status_budget_rolls_back_inflight_chunk(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    ingest = ConsumerStatusIngest(store, enabled=True, chunk_size=1, time_budget_seconds=0.01)
    request = {"statuses": [_statement_for_period(0), _statement_for_period(1)]}
    original = ConsumerStatusIngest._ingest_chunk

    async def slow_chunk(self, *args, **kwargs):
        await original(self, *args, **kwargs)
        await asyncio.sleep(0.02)

    with monkeypatch.context() as patch:
        patch.setattr(ConsumerStatusIngest, "_ingest_chunk", slow_chunk)
        partial = await ingest.handle(request, account_id=ACCOUNT, consumer_id="buyer_pg")
    assert [item["result"] for item in partial["results"]] == ["failed", "failed"]
    assert partial["results"][0]["errors"][0]["code"] == "PROCESSING_DEADLINE_EXCEEDED"
    retry = await ConsumerStatusIngest(store, enabled=True).handle(
        request, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    assert [item["result"] for item in retry["results"]] == ["recorded", "recorded"]


async def test_consumer_status_cancellation_advances_across_retries(
    store: PgReportingLedgerStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store.put_configuration(_configuration())
    ingest = ConsumerStatusIngest(store, enabled=True, chunk_size=2)
    request = {"statuses": [_statement_for_period(index) for index in range(6)]}
    original = ConsumerStatusIngest._process_chunk
    cancelled = asyncio.Event()

    async def stop_after_changed_chunk(
        self: ConsumerStatusIngest, statements: Sequence[dict[str, Any]], **kwargs: Any
    ) -> None:
        await original(self, statements, **kwargs)
        if any(item["result"] == "recorded" for item in kwargs["results"]):
            cancelled.set()

    with monkeypatch.context() as patch:
        patch.setattr(ConsumerStatusIngest, "_process_chunk", stop_after_changed_chunk)
        attempts = []
        for _ in range(3):
            cancelled.clear()
            attempts.append(
                await ingest.handle(
                    request,
                    account_id=ACCOUNT,
                    consumer_id="buyer_pg",
                    cancelled=cancelled.is_set,
                )
            )
    assert [[item["result"] for item in attempt["results"]] for attempt in attempts] == [
        ["recorded", "recorded", "failed", "failed", "failed", "failed"],
        ["unchanged", "unchanged", "recorded", "recorded", "failed", "failed"],
        ["unchanged", "unchanged", "unchanged", "unchanged", "recorded", "recorded"],
    ]


async def test_consumer_status_creates_one_boundary_per_changed_chunk(
    store: PgReportingLedgerStore,
) -> None:
    from adcp_reporting_storage import PgStatusNotificationStore

    ledger = PgReportingLedgerStore(pool=store._pool, notifications=True)
    await PgStatusNotificationStore(ledger).create_schema()
    await ledger.put_configuration(_configuration())
    async with store._pool.connection() as connection:
        before = (
            await (
                await connection.execute(
                    "SELECT count(*) FROM reporting_status_boundaries WHERE account_id = %s",
                    (ACCOUNT,),
                )
            ).fetchone()
        )[0]
    result = await ConsumerStatusIngest(ledger, enabled=True, chunk_size=2).handle(
        {"statuses": [_statement_for_period(index) for index in range(4)]},
        account_id=ACCOUNT,
        consumer_id="buyer_pg",
    )
    assert [item["result"] for item in result["results"]] == ["recorded"] * 4
    async with store._pool.connection() as connection:
        after = (
            await (
                await connection.execute(
                    "SELECT count(*) FROM reporting_status_boundaries WHERE account_id = %s",
                    (ACCOUNT,),
                )
            ).fetchone()
        )[0]
    assert after - before == 2


async def test_consumer_status_records_and_supersedes_atomically(
    store: PgReportingLedgerStore,
) -> None:
    configuration = _configuration()
    await store.put_configuration(configuration)
    ingest = ConsumerStatusIngest(store, enabled=True)
    first = await ingest.handle(
        {"statuses": [_statement()]}, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    assert first["results"][0]["result"] == "recorded"
    replay = await ingest.handle(
        {"statuses": [_statement()]}, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    assert replay["results"][0]["result"] == "unchanged"

    # The seller repairs the omission by committing the obligation the buyer
    # said was missing. The chain attaches to it by the logical key -- it is
    # never lost, forked, or reset. Committing it here is also what lets the
    # superseding statement name a *resolvable* obligation id: an id that does
    # not resolve for this caller and account is refused, so this step is the
    # repair rather than test scaffolding.
    obligation = await store.commit_obligation(_obligation(configuration))

    repaired = await ingest.handle(
        {
            "statuses": [
                _statement(
                    reporting_status_id="status_pg_000000000002",
                    supersedes_reporting_status_id="status_pg_000000000001",
                    consumer_status="revision_missing",
                    reporting_obligation_id=obligation.reporting_obligation_id,
                )
            ]
        },
        account_id=ACCOUNT,
        consumer_id="buyer_pg",
    )
    assert repaired["results"][0]["result"] == "recorded"

    stale = await ingest.handle(
        {
            "statuses": [
                _statement(
                    reporting_status_id="status_pg_000000000003",
                    supersedes_reporting_status_id="status_pg_000000000001",
                )
            ]
        },
        account_id=ACCOUNT,
        consumer_id="buyer_pg",
    )
    assert stale["results"][0]["errors"][0]["code"] == "STATUS_SUPERSEDES_STALE"


async def test_concurrent_status_updates_cannot_fork_a_chain(
    store: PgReportingLedgerStore,
) -> None:
    # The partial unique index on the unsuperseded leaf is the enforcement.
    await store.put_configuration(_configuration())
    ingest = ConsumerStatusIngest(store, enabled=True)
    attempts = [
        ingest.handle(
            {"statuses": [_statement(reporting_status_id=f"status_pg_00000000000{index}")]},
            account_id=ACCOUNT,
            consumer_id="buyer_pg",
        )
        for index in range(1, 5)
    ]
    outcomes = await asyncio.gather(*attempts, return_exceptions=True)
    recorded = [
        item
        for item in outcomes
        if not isinstance(item, BaseException) and item["results"][0]["result"] == "recorded"
    ]
    assert len(recorded) == 1


async def test_a_chain_filed_before_the_obligation_attaches_after_repair(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    ingest = ConsumerStatusIngest(store, enabled=True)
    await ingest.handle({"statuses": [_statement()]}, account_id=ACCOUNT, consumer_id="buyer_pg")
    obligation = await store.commit_obligation(_obligation(_configuration()))
    attached = await store.list_consumer_statuses(
        account_id=ACCOUNT,
        consumer_id="buyer_pg",
        reporting_obligation_ids=[obligation.reporting_obligation_id],
    )
    assert [item.reporting_status_id for item in attached] == ["status_pg_000000000001"]


async def test_consumer_statuses_are_not_disclosed_across_callers(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    await ConsumerStatusIngest(store, enabled=True).handle(
        {"statuses": [_statement()]}, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    assert (
        await store.list_consumer_statuses(
            account_id=ACCOUNT, consumer_id="another_buyer", reporting_obligation_ids=None
        )
        == ()
    )


async def test_a_conflicting_statement_degrades_only_its_own_caller(
    store: PgReportingLedgerStore,
) -> None:
    await store.put_configuration(_configuration())
    obligation = await store.commit_obligation(_obligation(_configuration()))
    revision, rows = _revision(obligation)
    await store.commit_revision(revision, rows)
    await ConsumerStatusIngest(store, enabled=True).handle(
        {"statuses": [_statement()]}, account_id=ACCOUNT, consumer_id="buyer_pg"
    )
    handler = ReportingStatusHandler(store, consumer_status_enabled=True)

    mine = await handler.handle({"view": "periods"}, caller=CALLER)
    assert mine["periods"][0]["health"] == "action_required"
    assert mine["periods"][0]["issues"][0]["code"] == "CONSUMER_STATUS_MISMATCH"
    assert mine["periods"][0]["consumer_status_count"] == 1

    theirs = await handler.handle(
        {"view": "periods"},
        caller=ReportingStatusCaller(account_id=ACCOUNT, consumer_id="another_buyer"),
    )
    assert theirs["periods"] == []
    assert theirs["consumer_statuses"] == []


# -- review fixes, over real Postgres ---------------------------------------


async def test_an_rc2_era_row_replays_as_unchanged_after_the_upgrade(
    store: PgReportingLedgerStore,
) -> None:
    """The BLOCKING regression: an rc.2 digest must still match.

    ``canonical_json_utf8_v1`` encodes ``None`` as ``null``, so carrying
    ``mismatch_code`` in the identity payload unconditionally changed the digest
    of every statement an rc.2 SDK wrote. After an in-place upgrade a buyer's
    exact retry would then hit ``existing[0] != digest`` and get
    ``STATUS_IDENTITY_CONFLICT`` instead of ``unchanged`` -- the one thing an
    idempotent append-only surface must never do.

    This inserts a row carrying the digest an rc.2 SDK computed (no
    ``mismatch_code`` key at all, and the column NULL, exactly as the upgrade
    leaves it) and then replays the statement through the current code.
    """
    account = f"acct_{secrets.token_hex(4)}"
    configuration = _configuration(
        account_id=account, delivery_config_id=f"cfg_{secrets.token_hex(4)}"
    )
    await store.put_configuration(configuration)
    obligation = await store.commit_obligation(_obligation(configuration))
    revision, rows = _revision(obligation, revision_id=f"rpr_{secrets.token_hex(4)}")
    await store.commit_revision(revision, rows)

    record = ConsumerStatusRecord(
        reporting_status_id=f"status_{secrets.token_hex(8)}",
        account_id=account,
        consumer_id="buyer_pg",
        delivery_config_id=configuration.delivery_config_id,
        delivery_config_version=configuration.delivery_config_version,
        report_definition_id=configuration.report_definition_id,
        period_start=obligation.period.start,
        period_end=obligation.period.end,
        period_source_timezone="UTC",
        consumer_status="received",
        status_as_of=obligation.period.expected_at,
        recorded_at=obligation.period.expected_at,
        reporting_obligation_id=obligation.reporting_obligation_id,
        reporting_revision_id=revision.reporting_revision_id,
        observed_revision_content_sha256=revision.revision_content_sha256,
    )

    # The digest an rc.2 SDK stored: the payload with no mismatch_code key.
    rc2_payload = {
        "chain": list(record.chain_key),
        "consumer_status": record.consumer_status,
        "status_as_of": record.status_as_of.astimezone(timezone.utc).isoformat(),
        "supersedes": None,
        "obligation": record.reporting_obligation_id,
        "revision": record.reporting_revision_id,
        "digest": record.observed_revision_content_sha256,
        "failure_code": None,
    }
    rc2_digest = hashlib.sha256(canonical_json_utf8_v1(rc2_payload)).hexdigest()

    async with store._pool.connection() as connection:  # noqa: SLF001
        await connection.execute(
            "INSERT INTO reporting_consumer_statuses"
            " (reporting_status_id, account_id, consumer_id, delivery_config_id,"
            "  delivery_config_version, report_definition_id, period_start, period_end,"
            "  period_source_timezone, consumer_status, status_as_of, recorded_at,"
            "  reporting_obligation_id, reporting_revision_id,"
            "  observed_revision_content_sha256, mismatch_code, superseded, content_sha256)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL,"
            "         FALSE, %s)",
            (
                record.reporting_status_id,
                record.account_id,
                record.consumer_id,
                record.delivery_config_id,
                record.delivery_config_version,
                record.report_definition_id,
                record.period_start,
                record.period_end,
                record.period_source_timezone,
                record.consumer_status,
                record.status_as_of,
                record.recorded_at,
                record.reporting_obligation_id,
                record.reporting_revision_id,
                record.observed_revision_content_sha256,
                rc2_digest,
            ),
        )

    # The current code must recompute the same digest and replay, not conflict.
    stored, recorded = await store.record_consumer_status(record)
    assert recorded is False
    assert stored.reporting_status_id == record.reporting_status_id
    assert stored.mismatch_code is None


async def test_issue_lifecycle_transitions_over_postgres(
    store: PgReportingLedgerStore,
) -> None:
    """The waive/acknowledge SQL, exercised against the real database.

    The partial unique index, the ``COALESCE`` on ``external_ref``, and the
    ``retired_at`` CASE only run here -- the in-memory store shares none of
    that code.
    """
    account = f"acct_{secrets.token_hex(4)}"
    key = f"rpik_{secrets.token_hex(8)}"

    opened = await store.ensure_issue_opened(
        issue_key=key,
        account_id=account,
        consumer_id="buyer_pg",
        observed_at=datetime(2026, 9, 1, 3, tzinfo=timezone.utc),
    )
    assert opened.issue_state == "open"
    assert opened.generation == 1
    assert opened.retired_at is None

    # Idempotent: a second observation reuses the occurrence and its opened_at,
    # which is what keeps the escalation clock from resetting on every poll.
    again = await store.ensure_issue_opened(
        issue_key=key,
        account_id=account,
        consumer_id="buyer_pg",
        observed_at=datetime(2026, 9, 1, 9, tzinfo=timezone.utc),
    )
    assert again.issue_id == opened.issue_id
    assert again.opened_at == opened.opened_at

    acknowledged = await store.set_issue_state(
        issue_key=key,
        account_id=account,
        state="acknowledged",
        at=datetime(2026, 9, 1, 4, tzinfo=timezone.utc),
        external_ref="OPS-9001",
    )
    assert acknowledged.issue_state == "acknowledged"
    assert acknowledged.external_ref == "OPS-9001"
    assert acknowledged.opened_at == opened.opened_at
    # Acknowledged is not retired, so it still appears in issues[].
    assert acknowledged.published is True
    assert acknowledged.retired_at is None

    # COALESCE keeps an existing external_ref when the caller omits one.
    reacknowledged = await store.set_issue_state(
        issue_key=key,
        account_id=account,
        state="acknowledged",
        at=datetime(2026, 9, 1, 5, tzinfo=timezone.utc),
    )
    assert reacknowledged.external_ref == "OPS-9001"

    waived = await store.set_issue_state(
        issue_key=key,
        account_id=account,
        state="waived",
        at=datetime(2026, 9, 1, 6, tzinfo=timezone.utc),
    )
    assert waived.issue_state == "waived"
    assert waived.retired_at == datetime(2026, 9, 1, 6, tzinfo=timezone.utc)
    # Waived is live-for-blocking but not published: the caller's view stays
    # degraded while the issue leaves issues[].
    assert waived.live is True
    assert waived.published is False

    # Forward-only: un-waiving would republish the same issue_id and opened_at,
    # resurrecting a work item both parties agreed to stop acting on.
    with pytest.raises(LedgerConflictError) as caught:
        await store.set_issue_state(
            issue_key=key,
            account_id=account,
            state="acknowledged",
            at=datetime(2026, 9, 1, 7, tzinfo=timezone.utc),
        )
    assert caught.value.code == "ISSUE_STATE_TRANSITION_INVALID"

    # A waived occurrence still blocks a new one, so the waiver means something.
    blocked = await store.ensure_issue_opened(
        issue_key=key,
        account_id=account,
        consumer_id="buyer_pg",
        observed_at=datetime(2026, 9, 1, 8, tzinfo=timezone.utc),
    )
    assert blocked.issue_id == opened.issue_id
    assert blocked.issue_state == "waived"


async def test_a_recurrence_after_retirement_gets_a_new_generation_over_postgres(
    store: PgReportingLedgerStore,
) -> None:
    account = f"acct_{secrets.token_hex(4)}"
    key = f"rpik_{secrets.token_hex(8)}"
    first = await store.ensure_issue_opened(
        issue_key=key,
        account_id=account,
        consumer_id="buyer_pg",
        observed_at=datetime(2026, 9, 1, 3, tzinfo=timezone.utc),
    )
    retired = await store.retire_issue(
        issue_key=key, account_id=account, at=datetime(2026, 9, 1, 4, tzinfo=timezone.utc)
    )
    assert retired is not None
    assert retired.issue_state == "resolved"
    # get_issue returns only live occurrences, matching the Protocol.
    assert await store.get_issue(issue_key=key, account_id=account) is None
    # Convergent: retiring twice is not an error.
    assert (
        await store.retire_issue(
            issue_key=key, account_id=account, at=datetime(2026, 9, 1, 5, tzinfo=timezone.utc)
        )
        is None
    )

    recurrence = await store.ensure_issue_opened(
        issue_key=key,
        account_id=account,
        consumer_id="buyer_pg",
        observed_at=datetime(2026, 9, 1, 6, tzinfo=timezone.utc),
    )
    assert recurrence.generation == first.generation + 1
    assert recurrence.issue_id != first.issue_id
    assert recurrence.opened_at != first.opened_at


async def test_an_exact_retry_survives_a_restatement_over_postgres(
    store: PgReportingLedgerStore,
) -> None:
    """The retry short-circuit, against the real digest column.

    The in-memory store compares an in-process identity map; Postgres compares
    ``content_sha256`` in the row. Only this exercises the SQL path that a
    deployment actually runs.
    """
    account = f"acct_{secrets.token_hex(4)}"
    configuration = _configuration(
        account_id=account,
        delivery_config_id=f"cfg_{secrets.token_hex(4)}",
        required_finality="snapshot",
    )
    await store.put_configuration(configuration)
    obligation = await store.commit_obligation(_obligation(configuration))
    first, rows = _revision(
        obligation, revision_id=f"rpr_{secrets.token_hex(4)}", finality="snapshot"
    )
    await store.commit_revision(first, rows)

    ingest = ConsumerStatusIngest(store, enabled=True)
    statement = {
        "statuses": [
            {
                "reporting_status_id": f"status_{secrets.token_hex(8)}",
                "delivery_config_id": configuration.delivery_config_id,
                "delivery_config_version": configuration.delivery_config_version,
                "report_definition_id": configuration.report_definition_id,
                "period": {
                    "start": obligation.period.start.isoformat().replace("+00:00", "Z"),
                    "end": obligation.period.end.isoformat().replace("+00:00", "Z"),
                    "source_timezone": "UTC",
                },
                "consumer_status": "content_mismatch",
                "status_as_of": obligation.period.expected_at.isoformat().replace("+00:00", "Z"),
                "reporting_obligation_id": obligation.reporting_obligation_id,
                "reporting_revision_id": first.reporting_revision_id,
                "observed_revision_content_sha256": first.revision_content_sha256,
                "mismatch_code": "coverage_short",
            }
        ]
    }
    accepted = await ingest.handle(statement, account_id=account, consumer_id="buyer_pg")
    assert accepted["results"][0]["result"] == "recorded", accepted

    second, second_rows = _revision(
        obligation,
        revision_id=f"rpr_{secrets.token_hex(4)}",
        finality="snapshot",
        supersedes_reporting_revision_id=first.reporting_revision_id,
    )
    await store.commit_revision(second, second_rows)

    retry = await ingest.handle(statement, account_id=account, consumer_id="buyer_pg")
    assert retry["results"][0]["result"] == "unchanged", retry
    assert retry["results"][0]["consumer_status"]["mismatch_code"] == "coverage_short"


async def test_retire_issue_leaves_a_waiver_alone_over_postgres(
    store: PgReportingLedgerStore,
) -> None:
    account = f"acct_{secrets.token_hex(4)}"
    key = f"rpik_{secrets.token_hex(8)}"
    await store.ensure_issue_opened(
        issue_key=key,
        account_id=account,
        consumer_id="buyer_pg",
        observed_at=datetime(2026, 9, 1, 3, tzinfo=timezone.utc),
    )
    waived = await store.set_issue_state(
        issue_key=key,
        account_id=account,
        state="waived",
        at=datetime(2026, 9, 1, 4, tzinfo=timezone.utc),
    )
    assert (
        await store.retire_issue(
            issue_key=key, account_id=account, at=datetime(2026, 9, 1, 5, tzinfo=timezone.utc)
        )
        is None
    )
    # Still waived, and still carrying the instant it was waived.
    async with store._pool.connection() as connection:  # noqa: SLF001
        row = await (
            await connection.execute(
                "SELECT issue_state, retired_at FROM reporting_issue_lifecycle"
                " WHERE account_id = %s AND issue_key = %s",
                (account, key),
            )
        ).fetchone()
    assert row is not None
    assert row[0] == "waived"
    assert row[1] == waived.retired_at


@pytest.mark.parametrize(
    ("clear_data_through", "expected_precision"),
    [(False, "exact"), (True, "unknown")],
)
@pytest.mark.parametrize("autocommit", [False, True])
async def test_migration_backfills_existing_revision_precision(
    autocommit: bool,
    clear_data_through: bool,
    expected_precision: str,
) -> None:
    require_rolling_database()
    async with isolated_reporting_pool(autocommit=autocommit) as pool:
        async with pool.connection() as connection:
            await connection.execute((FIXTURES / "reporting_ledger_beta15.sql").read_text())
            await connection.execute((FIXTURES / "reporting_ledger_beta15_data.sql").read_text())
            if clear_data_through:
                await connection.execute("UPDATE reporting_revisions SET data_through = NULL")
            before = await (
                await connection.execute(
                    "SELECT reporting_revision_id, data_through, content_sha256 "
                    "FROM reporting_revisions"
                )
            ).fetchall()

            await connection.execute(DATA_THROUGH_PRECISION_MIGRATION.read_text())
            await connection.execute(DATA_THROUGH_PRECISION_MIGRATION.read_text())

            after = await (
                await connection.execute(
                    "SELECT reporting_revision_id, data_through, content_sha256, "
                    "data_through_precision FROM reporting_revisions"
                )
            ).fetchall()
            assert [row[:3] for row in after] == before
            assert {row[3] for row in after} == {expected_precision}


async def test_database_rejects_invalid_revision_precision_pairings() -> None:
    require_rolling_database()
    from psycopg.errors import CheckViolation

    async with isolated_reporting_pool() as pool:
        async with pool.connection() as connection:
            await connection.execute((FIXTURES / "reporting_ledger_beta15.sql").read_text())
            await connection.execute((FIXTURES / "reporting_ledger_beta15_data.sql").read_text())
            await connection.execute(DATA_THROUGH_PRECISION_MIGRATION.read_text())

        for precision, data_through in (
            ("unknown", "2026-09-01 01:00:00+00"),
            ("exact", None),
            ("lower_bound", None),
            ("unsupported", "2026-09-01 01:00:00+00"),
        ):
            with pytest.raises(CheckViolation):
                async with pool.connection() as connection:
                    await connection.execute(
                        "UPDATE reporting_revisions "
                        "SET data_through_precision = %s, data_through = %s",
                        (precision, data_through),
                    )


async def test_migration_backfill_does_not_fire_revision_update_triggers() -> None:
    require_rolling_database()
    async with isolated_reporting_pool() as pool:
        async with pool.connection() as connection:
            await connection.execute((FIXTURES / "reporting_ledger_beta15.sql").read_text())
            await connection.execute((FIXTURES / "reporting_ledger_beta15_data.sql").read_text())
            await connection.execute(
                """
                CREATE FUNCTION reject_retained_revision_update() RETURNS trigger
                LANGUAGE plpgsql AS $$ BEGIN
                    RAISE EXCEPTION 'retained revision is immutable' USING ERRCODE = '23514';
                END $$;
                CREATE TRIGGER reporting_reconciliation_reference_immutable
                BEFORE UPDATE ON reporting_revisions FOR EACH ROW
                EXECUTE FUNCTION reject_retained_revision_update()
                """
            )
            await connection.execute(DATA_THROUGH_PRECISION_MIGRATION.read_text())
            assert await (
                await connection.execute("SELECT data_through_precision FROM reporting_revisions")
            ).fetchone() == ("exact",)
