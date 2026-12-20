"""Optional per-buy accounting evidence on immutable reporting adjustments."""

from __future__ import annotations

import hashlib
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest
from adcp_reporting_storage import PgReportingReconciliationStore
from adcp_reporting_storage.migrations import migrate, migrations
from adcp_reporting_storage.outbox._schema import REQUIRED_OBJECTS, _digest, schema_objects

from adcp.reporting import ReportingReconciliationError
from adcp.reporting._reconcile import _validate_read_ledger
from adcp.reporting.adjustment_breakdown import (
    ReportingMediaBuyDelta,
    validate_adjustment_media_buy_deltas,
    validate_media_buy_deltas,
)
from adcp.reporting.canonical_json import canonical_json_utf8_v1
from adcp.reporting.evidence import ReportingControlTotalRecord
from adcp.reporting.ledger import (
    LedgerConflictError,
    ReportingAdjustmentReceiptRecord,
    ReportingAdjustmentRecord,
)
from adcp.reporting.ledger.coverage import ReportingCoverageRecord
from adcp.reporting.ledger.delivery import adjustment_to_wire
from tests.conformance.reporting._generation_support import END, NOW, isolated_reporting_pool
from tests.conformance.reporting._reconciliation_support import (
    Clock,
    Store,
    scenario,
)
from tests.test_reporting_reconciliation import _ledger_from, _response

pytest_plugins = ("tests.conformance.reporting._reconciliation_support",)


def _adjustment(
    revision_id: str = "revision-1",
    *,
    deltas: tuple[ReportingMediaBuyDelta, ...] | None = None,
) -> ReportingAdjustmentRecord:
    return ReportingAdjustmentRecord(
        reporting_adjustment_id="adjustment-1",
        account_id="acct_a",
        adjusts_reporting_revision_id=revision_id,
        reason_code="source_correction",
        accounting_period_start=END,
        accounting_period_end=END + timedelta(days=1),
        control_total_deltas=(("impressions", "6"), ("spend", "3.00")),
        correction_observed_at=END + timedelta(seconds=5),
        created_at=END + timedelta(seconds=6),
        managed_control_total_deltas=(
            ReportingControlTotalRecord("impressions", "6", "integer", "impressions"),
            ReportingControlTotalRecord("spend", "3.00", "decimal", "EUR"),
        ),
        media_buy_deltas=deltas,
    )


def _entry(
    buy: str,
    impressions: str,
    spend: str,
    *,
    package: str | None = None,
) -> ReportingMediaBuyDelta:
    return ReportingMediaBuyDelta(
        media_buy_id=buy,
        package_id=package,
        control_total_deltas=(
            ReportingControlTotalRecord("impressions", impressions, "integer", "impressions"),
            ReportingControlTotalRecord("spend", spend, "decimal", "EUR"),
        ),
    )


def test_absent_breakdown_preserves_canonical_adjustment_digest() -> None:
    wire = adjustment_to_wire(_adjustment())
    assert "media_buy_deltas" not in wire
    digest = wire.pop("canonical_adjustment_sha256")
    assert digest == "d89ea4d7aa2c125bbbdcdaef299e9399fdc3ebc30e05783be1da778b8baa442b"
    assert digest == hashlib.sha256(canonical_json_utf8_v1(wire)).hexdigest()


async def test_exact_buy_deltas_round_trip_and_keep_official_unchanged(
    reconciliation_store: tuple[Store, Clock],
) -> None:
    store, _ = reconciliation_store
    state = await scenario(store)
    adjustment = _adjustment(
        state.revision.reporting_revision_id,
        deltas=(_entry(state.obligation.media_buy_ids[0], "6", "3.00"),),
    )
    original = await store.get_revision(
        account_id=state.obligation.account_id,
        reporting_revision_id=state.revision.reporting_revision_id,
    )
    await store.commit_adjustment(adjustment)
    assert await store.commit_adjustment(adjustment) == adjustment
    with pytest.raises(LedgerConflictError) as conflict:
        await store.commit_adjustment(replace(adjustment, media_buy_deltas=None))
    assert conflict.value.code == "ADJUSTMENT_IMMUTABLE"
    retained = await store.list_adjustments(
        account_id=state.obligation.account_id,
        reporting_revision_ids=[state.revision.reporting_revision_id],
    )
    assert retained == (adjustment,)
    wire = adjustment_to_wire(retained[0])
    assert wire["media_buy_deltas"] == [entry.to_wire() for entry in adjustment.media_buy_deltas]
    digest = wire.pop("canonical_adjustment_sha256")
    assert digest == hashlib.sha256(canonical_json_utf8_v1(wire)).hexdigest()
    assert (
        await store.get_revision(
            account_id=state.obligation.account_id,
            reporting_revision_id=state.revision.reporting_revision_id,
        )
        == original
    )
    receipt = ReportingAdjustmentReceiptRecord(
        state.attempt.scope,
        "receipt-breakdown-1",
        adjustment.reporting_adjustment_id,
        state.revision.reporting_revision_id,
        "accepted",
        digest,
        END + timedelta(seconds=7),
    )
    await store.record_adjustment_receipt(receipt)


async def test_incorrect_sum_and_grain_are_refused_before_commit(
    reconciliation_store: tuple[Store, Clock],
) -> None:
    store, _ = reconciliation_store
    state = await scenario(store)
    buy = state.obligation.media_buy_ids[0]
    with pytest.raises(ValueError, match="sum"):
        await store.commit_adjustment(
            _adjustment(state.revision.reporting_revision_id, deltas=(_entry(buy, "6", "3.01"),))
        )
    with pytest.raises(ValueError, match="package"):
        await store.commit_adjustment(
            _adjustment(
                state.revision.reporting_revision_id,
                deltas=(_entry(buy, "6", "3.00", package="pkg-1"),),
            )
        )


def test_package_entries_validate_exact_decimal_sums() -> None:
    from tests.conformance.reporting._generation_support import configuration, obligation_for

    obligation = obligation_for(configuration())
    obligation = replace(
        obligation,
        media_buy_ids=("buy-a", "buy-b"),
        package_ids=("pkg-a", "pkg-b"),
    )
    adjustment = _adjustment(
        deltas=(
            _entry("buy-a", "10", "4.25", package="pkg-a"),
            _entry("buy-b", "-4", "-1.25", package="pkg-b"),
        )
    )
    validate_adjustment_media_buy_deltas(adjustment, obligation)
    with pytest.raises(ValueError, match="sum"):
        validate_adjustment_media_buy_deltas(
            replace(
                adjustment,
                media_buy_deltas=(
                    adjustment.media_buy_deltas[0],
                    _entry("buy-b", "-4", "-1.24", package="pkg-b"),
                ),
            ),
            obligation,
        )
    with pytest.raises(ValueError, match="duplicate"):
        validate_adjustment_media_buy_deltas(
            replace(adjustment, media_buy_deltas=(adjustment.media_buy_deltas[0],) * 2),
            obligation,
        )


def test_decimal_sums_do_not_round_and_scope_ids_follow_the_schema() -> None:
    name = "buy-" + "x" * 496
    aggregate = (
        ReportingControlTotalRecord("spend", "100000000000000000000000000000.01", "decimal"),
    )
    deltas = (
        ReportingMediaBuyDelta(
            name,
            (ReportingControlTotalRecord("spend", "100000000000000000000000000000.00", "decimal"),),
        ),
        ReportingMediaBuyDelta("buy-b", (ReportingControlTotalRecord("spend", "0.01", "decimal"),)),
    )
    validate_media_buy_deltas(
        deltas, aggregate, media_buy_ids=(name, "buy-b"), package_ids=(), package_grain=False
    )
    with pytest.raises(ValueError, match="sum"):
        validate_media_buy_deltas(
            deltas,
            (ReportingControlTotalRecord("spend", "100000000000000000000000000000.02", "decimal"),),
            media_buy_ids=(name, "buy-b"),
            package_ids=(),
            package_grain=False,
        )


def test_breakdown_rejects_uncovered_buy_and_zero_entry() -> None:
    total = ReportingControlTotalRecord("impressions", "0", "integer", "impressions")
    positive = ReportingMediaBuyDelta(
        "buy-a", (ReportingControlTotalRecord("impressions", "5", "integer", "impressions"),)
    )
    negative = ReportingMediaBuyDelta(
        "buy-b", (ReportingControlTotalRecord("impressions", "-5", "integer", "impressions"),)
    )
    validate_media_buy_deltas(
        (positive, negative),
        (total,),
        media_buy_ids=("buy-a", "buy-b"),
        package_ids=(),
        package_grain=False,
    )
    with pytest.raises(ValueError, match="scope"):
        validate_media_buy_deltas(
            (positive, negative),
            (total,),
            media_buy_ids=("buy-a",),
            package_ids=(),
            package_grain=False,
        )
    with pytest.raises(ValueError, match="nonzero"):
        ReportingMediaBuyDelta("buy-b", (total,))


def test_zero_aggregate_name_may_have_no_entry() -> None:
    validate_media_buy_deltas(
        (
            ReportingMediaBuyDelta(
                "buy-a", (ReportingControlTotalRecord("spend", "3", "integer", "USD"),)
            ),
        ),
        (
            ReportingControlTotalRecord("impressions", "0", "integer", "impressions"),
            ReportingControlTotalRecord("spend", "3", "integer", "USD"),
        ),
        media_buy_ids=("buy-a",),
        package_ids=(),
        package_grain=False,
    )


def test_package_cannot_be_attributed_to_two_buys() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        validate_media_buy_deltas(
            (
                ReportingMediaBuyDelta(
                    "buy-a",
                    (ReportingControlTotalRecord("impressions", "3", "integer"),),
                    "pkg-one",
                ),
                ReportingMediaBuyDelta(
                    "buy-b",
                    (ReportingControlTotalRecord("impressions", "3", "integer"),),
                    "pkg-one",
                ),
            ),
            (ReportingControlTotalRecord("impressions", "6", "integer"),),
            media_buy_ids=("buy-a", "buy-b"),
            package_ids=("pkg-one",),
            package_grain=True,
        )


def test_obligation_coverage_refuses_unsupported_buy() -> None:
    from tests.conformance.reporting._generation_support import configuration, obligation_for

    obligation = obligation_for(configuration())
    covered = obligation.media_buy_ids[0]
    unsupported = "unsupported-buy"
    obligation = replace(
        obligation,
        media_buy_ids=tuple(sorted((covered, unsupported))),
        coverage_status="partial",
        coverage=ReportingCoverageRecord(
            status="partial",
            evaluated_at=obligation.scope_resolved_at,
            media_buy_ids=tuple(sorted((covered, unsupported))),
            fully_covered_media_buy_ids=(covered,),
            unsupported_media_buy_ids=(unsupported,),
        ),
    )
    with pytest.raises(ValueError, match="scope"):
        validate_adjustment_media_buy_deltas(
            _adjustment(deltas=(_entry(unsupported, "6", "3.00"),)), obligation
        )


async def test_additive_upgrade_preserves_existing_adjustment_row() -> None:
    migration = next(item for item in migrations() if item.version == "0013")
    assert migration.additive and not migration.stopped_worker and not migration.contract
    assert migration.includes == ("ledger/reporting_ledger_reconciliation.sql",)
    async with isolated_reporting_pool() as pool:
        store = PgReportingReconciliationStore(pool=pool, clock=lambda: NOW)
        await store.create_schema()
        state = await scenario(store)
        adjustment = _adjustment(state.revision.reporting_revision_id)
        await store.commit_adjustment(adjustment)
        async with pool.connection() as connection, connection.transaction():
            await connection.execute("DELETE FROM adcp_schema_migrations WHERE version = '0013'")
            await connection.execute(
                "DROP TRIGGER reporting_adjustment_media_buy_deltas_immutable"
                " ON reporting_adjustments"
            )
            await connection.execute(
                "ALTER TABLE reporting_adjustments DROP COLUMN media_buy_deltas"
            )
            before: Any = await (
                await connection.execute(
                    "SELECT ctid::text, xmin::text FROM reporting_adjustments"
                    " WHERE reporting_adjustment_id = %s",
                    (adjustment.reporting_adjustment_id,),
                )
            ).fetchone()
        applied = await migrate(pool)
        assert "0013" in [item.version for item in applied]
        async with pool.connection() as connection:
            after = await (
                await connection.execute(
                    "SELECT ctid::text, xmin::text, media_buy_deltas"
                    " FROM reporting_adjustments WHERE reporting_adjustment_id = %s",
                    (adjustment.reporting_adjustment_id,),
                )
            ).fetchone()
        assert after == (*before, None)
        assert await store.list_adjustments(
            account_id=adjustment.account_id,
            reporting_revision_ids=[adjustment.adjusts_reporting_revision_id],
        ) == (adjustment,)
        await store.record_adjustment_receipt(
            ReportingAdjustmentReceiptRecord(
                state.attempt.scope,
                "receipt-without-breakdown-1",
                adjustment.reporting_adjustment_id,
                state.revision.reporting_revision_id,
                "accepted",
                adjustment_to_wire(adjustment)["canonical_adjustment_sha256"],
                END + timedelta(seconds=7),
            )
        )
        from psycopg.errors import CheckViolation

        async with pool.connection() as connection:
            with pytest.raises(CheckViolation, match="reporting adjustment evidence is immutable"):
                await connection.execute(
                    "UPDATE reporting_adjustments SET media_buy_deltas = '[]'::jsonb"
                    " WHERE reporting_adjustment_id = %s",
                    (adjustment.reporting_adjustment_id,),
                )


async def test_delta_receipt_keeps_published_guard_and_full_digest() -> None:
    async with isolated_reporting_pool() as pool:
        store = PgReportingReconciliationStore(pool=pool, clock=lambda: NOW)
        await store.create_schema()
        state = await scenario(store)
        adjustment = _adjustment(
            state.revision.reporting_revision_id,
            deltas=(_entry(state.obligation.media_buy_ids[0], "6", "3.00"),),
        )
        await store.commit_adjustment(adjustment)
        async with pool.connection() as connection:
            objects = await schema_objects(connection)
            trigger_names = [
                row[0]
                for row in await (
                    await connection.execute(
                        "SELECT tgname FROM pg_trigger"
                        " WHERE tgrelid = 'reporting_reconciliation_records'::regclass"
                        " AND NOT tgisinternal AND tgname IN"
                        " ('reporting_adjustment_digest_prepare_v2',"
                        " 'reporting_reconciliation_guard',"
                        " 'reporting_z_adjustment_digest_restore_v2')"
                        " ORDER BY tgname"
                    )
                ).fetchall()
            ]
        assert (
            objects[
                "function:reporting_reconciliation_evidence(r reporting_reconciliation_records)"
            ]["fingerprint"]
            == "a4da1979850b457d288924c30e1b8c6494d88a0fbc872c421d3aee7916159971"
        )
        added_objects = {
            "column:reporting_adjustments.media_buy_deltas",
            "function:reporting_adjustment_digest_prepare_v2()",
            "function:reporting_adjustment_digest_restore_v2()",
            "function:reporting_adjustment_digest_v2(adjustment reporting_adjustments,"
            " include_media_buy_deltas boolean)",
            "function:reporting_adjustment_media_buy_deltas_immutable()",
            "trigger:reporting_adjustments.reporting_adjustment_media_buy_deltas_immutable",
            "trigger:reporting_reconciliation_records.reporting_adjustment_digest_prepare_v2",
            "trigger:reporting_reconciliation_records.reporting_z_adjustment_digest_restore_v2",
        }
        assert added_objects <= REQUIRED_OBJECTS.keys()
        published_objects = {
            key: value for key, value in REQUIRED_OBJECTS.items() if key not in added_objects
        }
        assert _digest(published_objects) == (
            "84b39abcb30b4867dd80ce39f1dc7d9e02d7ea951e54f3c449d2cab54785f95a"
        )
        assert all(objects[key] == expected for key, expected in published_objects.items())
        assert trigger_names == [
            "reporting_adjustment_digest_prepare_v2",
            "reporting_reconciliation_guard",
            "reporting_z_adjustment_digest_restore_v2",
        ]

        digest = adjustment_to_wire(adjustment)["canonical_adjustment_sha256"]
        await store.record_adjustment_receipt(
            ReportingAdjustmentReceiptRecord(
                state.attempt.scope,
                "receipt-versioned-digest",
                adjustment.reporting_adjustment_id,
                state.revision.reporting_revision_id,
                "accepted",
                digest,
                END + timedelta(seconds=7),
            )
        )
        async with pool.connection() as connection:
            row = await (
                await connection.execute(
                    "SELECT payload, content_sha256 FROM reporting_reconciliation_records"
                    " WHERE account_id = %s AND record_kind = 'adjustment_receipt'",
                    (adjustment.account_id,),
                )
            ).fetchone()
        assert row is not None
        assert row[0]["observed_adjustment_sha256"] == digest
        assert row[1] == hashlib.sha256(canonical_json_utf8_v1(row[0])).hexdigest()


async def test_reconciliation_reads_breakdown_and_refuses_wrong_sum() -> None:
    raw = _response()
    revision = raw["revisions"][0]
    raw["periods"][0]["adjustment_count"] = 1
    raw["adjustments"] = [
        {
            "reporting_adjustment_id": "adjustment-1",
            "adjusts_reporting_revision_id": revision["reporting_revision_id"],
            "reason_code": "source_correction",
            "accounting_period": {
                "start": "2026-09-02T00:00:00Z",
                "end": "2026-10-02T00:00:00Z",
            },
            "control_total_deltas": [
                {
                    "name": "impressions",
                    "value": "6",
                    "value_type": "integer",
                    "unit": "impressions",
                },
                {"name": "spend", "value": "3.00", "value_type": "decimal", "unit": "USD"},
            ],
            "media_buy_deltas": [
                {
                    "media_buy_id": "buy-1",
                    "control_total_deltas": [
                        {
                            "name": "impressions",
                            "value": "10",
                            "value_type": "integer",
                            "unit": "impressions",
                        },
                        {"name": "spend", "value": "4.25", "value_type": "decimal", "unit": "USD"},
                    ],
                },
                {
                    "media_buy_id": "buy-2",
                    "control_total_deltas": [
                        {
                            "name": "impressions",
                            "value": "-4",
                            "value_type": "integer",
                            "unit": "impressions",
                        },
                        {"name": "spend", "value": "-1.25", "value_type": "decimal", "unit": "USD"},
                    ],
                },
            ],
            "correction_observed_at": "2026-09-02T00:00:03Z",
            "created_at": "2026-09-02T00:00:04Z",
        }
    ]
    ledger = await _ledger_from(raw)
    assert (
        ledger.adjustments[0].model_extra["media_buy_deltas"]
        == raw["adjustments"][0]["media_buy_deltas"]
    )
    _validate_read_ledger(ledger)
    wrong = deepcopy(raw)
    wrong["adjustments"][0]["media_buy_deltas"][1]["control_total_deltas"][1]["value"] = "-1.24"
    with pytest.raises(ReportingReconciliationError) as refused:
        _validate_read_ledger(await _ledger_from(wrong))
    assert refused.value.code == "INVALID_LEDGER_DEPENDENCY"
