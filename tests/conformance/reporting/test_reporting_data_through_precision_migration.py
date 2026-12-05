"""Upgrade retained revision watermarks without inventing partial-source evidence."""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

import pytest

from ._generation_support import isolated_reporting_pool, require_rolling_database

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
MIGRATION = files("adcp_reporting_storage.ledger").joinpath(
    "reporting_ledger_data_through_precision.sql"
)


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

            await connection.execute(MIGRATION.read_text())
            await connection.execute(MIGRATION.read_text())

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
            await connection.execute(MIGRATION.read_text())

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
            await connection.execute(MIGRATION.read_text())
            assert await (
                await connection.execute("SELECT data_through_precision FROM reporting_revisions")
            ).fetchone() == ("exact",)
