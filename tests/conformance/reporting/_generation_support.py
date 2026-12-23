"""Shared account-isolation scenarios and an isolated, real PostgreSQL schema."""

from __future__ import annotations

import asyncio
import hashlib
import os
import secrets
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import fields
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

import pytest

from adcp.reporting.ledger import (
    ReportingConfiguration,
    ReportingDefinitionBinding,
    ReportingObligationRecord,
    ReportingRevisionRecord,
    ReportingScheduleSpec,
    derive_period,
    revision_content_sha256,
)
from adcp.reporting.source import (
    ReportingSourceCapabilitiesV1,
    ReportingSourceExecutorResult,
    ReportingSourceSliceRequestV1,
)

if TYPE_CHECKING:
    from psycopg_pool import AsyncConnectionPool

START = datetime(2026, 9, 1, tzinfo=timezone.utc)
END = START + timedelta(hours=1)
NOW = START + timedelta(hours=3)


@asynccontextmanager
async def isolated_reporting_pool(
    *, autocommit: bool = False, max_size: int = 8, session_timezone: str | None = None
) -> AsyncIterator[AsyncConnectionPool]:
    """Never touch an adopter's tables; each invocation owns one random schema."""
    url = os.environ.get("ADCP_PG_TEST_URL")
    if not url:
        pytest.skip("ADCP_PG_TEST_URL not set — requires real PostgreSQL")
    pytest.importorskip("psycopg")
    pytest.importorskip("psycopg_pool")
    from psycopg import AsyncConnection, sql
    from psycopg_pool import AsyncConnectionPool

    schema = f"adcp_reporting_identity_{secrets.token_hex(6)}"
    options = f"-csearch_path={schema} -cstatement_timeout=15000"
    if session_timezone:
        options += f" -ctimezone={session_timezone}"
    async with await AsyncConnection.connect(url, autocommit=True) as admin:
        await admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            async with AsyncConnectionPool(
                url,
                kwargs={
                    "options": options,
                    "autocommit": autocommit,
                },
                min_size=min(2, max_size),
                max_size=max_size,
                open=False,
            ) as pool:
                await pool.wait(timeout=10)
                yield pool
        finally:
            await admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def require_rolling_database() -> None:
    """Skip optional binary controls before checkout when PostgreSQL is unavailable.

    The integrated A/B artifacts validate their catalogs independently of the
    database locale. A locale pin would hide portability regressions here.
    """
    if not os.environ.get("ADCP_PG_TEST_URL"):
        pytest.skip("actual A/B compatibility requires real PostgreSQL")
    pytest.importorskip("psycopg")
    pytest.importorskip("psycopg_pool")


def fixture_owner_fields(model, consumer_id):
    """Bind new models to fixture auth; old installed binaries run in fresh databases."""
    return (
        {"consumer_id": consumer_id} if any(f.name == "consumer_id" for f in fields(model)) else {}
    )


def configuration(
    account_id: str = "acct_a", *, consumer_id: str = "buyer"
) -> ReportingConfiguration:
    return ReportingConfiguration(
        delivery_config_id="daily",
        delivery_config_version=1,
        account_id=account_id,
        **fixture_owner_fields(ReportingConfiguration, consumer_id),
        report_definition_id="hourly_delivery",
        reporting_profile="paid_media_delivery",
        feed_purpose="analytics",
        schedule=ReportingScheduleSpec("PT1H", "PT1H", period_anchor=START),
        required_finality="snapshot",
        activated_at=START,
        deactivated_at=END,
        media_buy_ids=(f"mb_{account_id}",),
        definition=ReportingDefinitionBinding(
            report_definition_uri=f"https://contracts.example.test/{account_id}/hourly",
            report_definition_sha256="a" * 64,
            schema_version="1.0.0",
            schema_uri=f"https://contracts.example.test/{account_id}/rows.json",
            schema_sha256="b" * 64,
        ),
    )


def obligation_for(config: ReportingConfiguration) -> ReportingObligationRecord:
    period = derive_period(config.schedule, account_timezone=config.account_timezone, ordinal=0)
    consumer_id = getattr(config, "consumer_id", "buyer")
    return ReportingObligationRecord(
        reporting_obligation_id=f"rpo_{config.account_id}"
        + (
            ""
            if consumer_id == "buyer"
            else "_" + hashlib.sha256(consumer_id.encode()).hexdigest()[:12]
        ),
        account_id=config.account_id,
        **fixture_owner_fields(ReportingObligationRecord, consumer_id),
        delivery_config_id=config.delivery_config_id,
        delivery_config_version=config.delivery_config_version,
        report_definition_id=config.report_definition_id,
        reporting_profile=config.reporting_profile,
        feed_purpose=config.feed_purpose,
        period=period,
        scope_resolved_at=period.end,
        media_buy_ids=config.media_buy_ids,
        required_finality=config.required_finality,
        automated_recovery_deadline_at=period.expected_at + config.automated_recovery_window,
        schedule=config.schedule,
        definition=config.definition,
        created_at=END,
        currency="USD",
    )


def revision_for(
    obligation: ReportingObligationRecord, *, suffix: str = "first"
) -> tuple[ReportingRevisionRecord, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = [{"media_buy_id": obligation.media_buy_ids[0], "impressions": 5}]
    consumer_id = getattr(obligation, "consumer_id", "buyer")
    revision_id = (
        f"rpr_{obligation.account_id}_"
        + (
            ""
            if consumer_id == "buyer"
            else hashlib.sha256(consumer_id.encode()).hexdigest()[:12] + "_"
        )
        + suffix
    )
    totals = (("impressions", "5"),)
    return (
        ReportingRevisionRecord(
            reporting_revision_id=revision_id,
            account_id=obligation.account_id,
            reporting_obligation_id=obligation.reporting_obligation_id,
            finality="snapshot",
            revision_content_sha256=revision_content_sha256(
                reporting_revision_id=revision_id,
                row_count=1,
                control_totals=totals,
                reporting_rows=rows,
            ),
            row_count=1,
            control_totals=totals,
            observed_at=END,
            data_through=obligation.period.end,
            created_at=END,
        ),
        rows,
    )


class UncalledSource:
    @property
    def capabilities(self) -> ReportingSourceCapabilitiesV1:
        raise AssertionError("period close must not acquire source data")

    async def execute(
        self,
        request: ReportingSourceSliceRequestV1,
        *,
        cancel: asyncio.Event,
        heartbeat: Callable[[], None] | None = None,
    ) -> ReportingSourceExecutorResult:
        raise AssertionError("period close must not acquire source data")
