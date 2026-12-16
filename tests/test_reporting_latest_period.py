"""The bounded producer lane writes the latest closed reporting period."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from adcp.reporting.fixtures import OFFICIAL_OFFERING_ID
from adcp.reporting.ledger import (
    InMemoryReportingLedgerStore,
    ProducerOfferings,
    ReportingProducer,
    ReportingScheduleSpec,
)
from adcp.reporting.ledger.models import ReportingConfiguration, ReportingObligationRecord
from adcp.reporting.source import (
    MediaBuyConstituentV1,
    ReportingConstituent,
    ReportingSourceCapabilitiesV1,
    reporting_source_capabilities_sha256_v1,
)
from tests.test_reporting_producer_retry import FailingSource, configuration, producer

UTC = timezone.utc


def _subday_source(
    source: FailingSource | None = None, *, source_timezone: str = "UTC"
) -> FailingSource:
    source = source or FailingSource(code="PARTIAL_RESULT")
    payload = source.capabilities.model_dump(mode="json")
    for offering in payload["offerings"]:
        if offering["offering_id"] == OFFICIAL_OFFERING_ID:
            offering["source_timezone"] = source_timezone
            offering["windowing"]["minimum_window"] = "PT5M"
    payload["capabilities_sha256"] = reporting_source_capabilities_sha256_v1(payload)
    source.capabilities = ReportingSourceCapabilitiesV1.model_validate(payload)
    return source


@pytest.mark.parametrize(
    ("now", "expected_start", "expected_end"),
    [
        (
            datetime(2026, 11, 1, 4, 9, 59, tzinfo=UTC),
            datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
            datetime(2026, 11, 1, 4, 5, tzinfo=UTC),
        ),
        (
            datetime(2026, 11, 1, 4, 10, tzinfo=UTC),
            datetime(2026, 11, 1, 4, 5, tzinfo=UTC),
            datetime(2026, 11, 1, 4, 10, tzinfo=UTC),
        ),
    ],
)
async def test_latest_period_selects_the_last_closed_utc_boundary(
    now: datetime, expected_start: datetime, expected_end: datetime
) -> None:
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    source = _subday_source()
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))

    await worker.run_latest_closed_period(config, now=now)

    assert len(source.requests) == 1
    assert source.requests[0].period.start == expected_start
    assert source.requests[0].period.end == expected_end


async def test_latest_period_rejects_daily_configurations() -> None:
    config = replace(configuration(), schedule=ReportingScheduleSpec("P1D", "PT1H", "utc"))
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    worker = producer(FailingSource(), store)

    with pytest.raises(ValueError, match="sub-day"):
        await worker.run_latest_closed_period(config, now=datetime(2026, 11, 2, tzinfo=UTC))


async def test_latest_period_has_no_outcome_before_the_first_full_close() -> None:
    now = datetime(2026, 11, 1, 4, 4, 59, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    source = FailingSource(code="PARTIAL_RESULT")

    turn = await producer(source, store).run_latest_closed_period(config, now=now)

    assert turn.latest_period is None
    assert turn.obligations_committed == []
    assert source.calls == 0


async def test_latest_period_outcome_uses_the_source_timezone_hourly_boundary() -> None:
    now = datetime(2026, 11, 1, 7, tzinfo=UTC)
    config = replace(
        configuration(),
        account_timezone="America/New_York",
        schedule=ReportingScheduleSpec(
            "PT1H", "PT1M", "custom_timezone", period_timezone="America/New_York"
        ),
        activated_at=datetime(2026, 10, 31, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    worker = producer(
        _subday_source(source_timezone="America/New_York"),
        store,
        clock=lambda: now,
        read_jitter_window=timedelta(0),
    )

    turn = await worker.run_latest_closed_period(config, now=now)

    assert turn.latest_period is not None
    assert turn.latest_period.period_start == datetime(2026, 11, 1, 6, tzinfo=UTC)
    assert turn.latest_period.period_end == now
    assert turn.latest_period.report_definition_id == config.report_definition_id


async def test_latest_period_keeps_the_last_close_across_a_spring_forward_gap() -> None:
    now = datetime(2026, 3, 8, 7, 1, tzinfo=UTC)
    config = replace(
        configuration(),
        account_timezone="America/New_York",
        schedule=ReportingScheduleSpec(
            "PT5M", "PT1M", "custom_timezone", period_timezone="America/New_York"
        ),
        activated_at=datetime(2026, 3, 7, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    source = _subday_source(source_timezone="America/New_York")
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))

    turn = await worker.run_latest_closed_period(config, now=now)

    assert turn.latest_period is not None
    assert turn.latest_period.period_start == datetime(2026, 3, 8, 6, 55, tzinfo=UTC)
    assert turn.latest_period.period_end == datetime(2026, 3, 8, 7, tzinfo=UTC)
    assert len(source.requests) == 1
    assert source.requests[0].period.end == turn.latest_period.period_end


async def test_latest_period_does_not_traverse_history(monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime(2026, 11, 1, 4, 12, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=now - timedelta(days=2),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    source = _subday_source()
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))
    monkeypatch.setattr(
        worker,
        "_elapsed_periods",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("historical walk")),
    )

    turn = await worker.run_latest_closed_period(config, now=now)

    assert len(turn.obligations_committed) == 1
    assert turn.latest_period is not None
    assert turn.latest_period.state == "not_ready"
    assert turn.latest_period.report_definition_id == config.report_definition_id
    assert turn.latest_period.period_end == datetime(2026, 11, 1, 4, 10, tzinfo=UTC)
    assert turn.latest_period.obligation_created_at == now
    assert turn.latest_period.revision_committed_at is None
    assert len(source.requests) == 1
    assert source.requests[0].period.start == datetime(2026, 11, 1, 4, 5, tzinfo=UTC)
    assert source.requests[0].period.end == datetime(2026, 11, 1, 4, 10, tzinfo=UTC)


async def test_latest_period_recovers_obligations_past_the_recovery_deadline() -> None:
    class ProgressStore(InMemoryReportingLedgerStore):
        def __init__(self) -> None:
            super().__init__()
            self.closed_through: datetime | None = None

        async def producer_closed_through(
            self, configuration: ReportingConfiguration
        ) -> datetime | None:
            return self.closed_through

        async def producer_constituents(
            self,
            configuration: ReportingConfiguration,
            obligation: ReportingObligationRecord,
        ) -> tuple[ReportingConstituent, ...]:
            return tuple(
                MediaBuyConstituentV1(
                    constituent_id=media_buy_id,
                    product_id=configuration.report_definition_id,
                    media_buy_id=media_buy_id,
                )
                for media_buy_id in obligation.media_buy_ids
            )

        async def commit_producer_period(
            self,
            configuration: ReportingConfiguration,
            obligation: ReportingObligationRecord,
            *,
            previous_end: datetime | None,
        ) -> ReportingObligationRecord:
            assert previous_end == self.closed_through
            stored = await self.commit_obligation(obligation)
            self.closed_through = obligation.period.end
            return stored

        async def next_producer_obligations(
            self, configuration: ReportingConfiguration, *, now: datetime, limit: int
        ) -> tuple[str, ...]:
            return ()

        async def finish_producer_acquisition(
            self,
            configuration: ReportingConfiguration,
            *,
            reporting_obligation_id: str,
        ) -> None:
            raise AssertionError("latest-period recovery only closes obligations")

    now = datetime(2026, 12, 16, 12, 35, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 12, 16, 4, 0, tzinfo=UTC),
    )
    missing_starts = (
        datetime(2026, 12, 16, 4, 5, tzinfo=UTC),
        datetime(2026, 12, 16, 5, 0, tzinfo=UTC),
        datetime(2026, 12, 16, 5, 15, tzinfo=UTC),
    )
    seed_store = InMemoryReportingLedgerStore()
    await seed_store.put_configuration(config)
    all_obligations = await producer(
        _subday_source(), seed_store, max_periods_per_turn=200
    ).close_elapsed_periods(config, now=now)
    missing = tuple(
        obligation for obligation in all_obligations if obligation.period.start in missing_starts
    )
    assert tuple(obligation.period.start for obligation in missing) == missing_starts

    store = ProgressStore()
    await store.put_configuration(config)
    for obligation in all_obligations:
        if obligation not in missing:
            await store.commit_obligation(obligation)
    store.closed_through = missing_starts[0]
    source = _subday_source()
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))

    turns = tuple([await worker.run_latest_closed_period(config, now=now) for _ in missing])

    assert tuple(turn.obligations_committed for turn in turns) == tuple(
        [obligation.reporting_obligation_id] for obligation in missing
    )
    assert all(obligation.automated_recovery_deadline_at < now for obligation in missing)
    assert all(turn.latest_period is not None for turn in turns)
    assert {turn.latest_period.period_end for turn in turns if turn.latest_period is not None} == {
        now
    }
    assert store.closed_through == datetime(2026, 12, 16, 5, 20, tzinfo=UTC)
    assert len(await store.list_generation_obligations(config.generation_key)) == len(
        all_obligations
    )
    assert [request.period.end for request in source.requests] == [now]


async def test_latest_period_keeps_fresh_outcome_when_gap_recovery_fails(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    class ProgressStore(InMemoryReportingLedgerStore):
        async def producer_closed_through(
            self, configuration: ReportingConfiguration
        ) -> datetime | None:
            raise AssertionError("recovery fails before reading progress")

        async def producer_constituents(
            self,
            configuration: ReportingConfiguration,
            obligation: ReportingObligationRecord,
        ) -> tuple[ReportingConstituent, ...]:
            return tuple(
                MediaBuyConstituentV1(
                    constituent_id=media_buy_id,
                    product_id=configuration.report_definition_id,
                    media_buy_id=media_buy_id,
                )
                for media_buy_id in obligation.media_buy_ids
            )

        async def commit_producer_period(
            self,
            configuration: ReportingConfiguration,
            obligation: ReportingObligationRecord,
            *,
            previous_end: datetime | None,
        ) -> ReportingObligationRecord:
            raise AssertionError("recovery fails before committing a period")

        async def next_producer_obligations(
            self, configuration: ReportingConfiguration, *, now: datetime, limit: int
        ) -> tuple[str, ...]:
            raise AssertionError("recovery only closes obligations")

        async def finish_producer_acquisition(
            self,
            configuration: ReportingConfiguration,
            *,
            reporting_obligation_id: str,
        ) -> None:
            raise AssertionError("recovery only closes obligations")

    now = datetime(2026, 12, 16, 12, 35, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=now - timedelta(hours=8),
    )
    store = ProgressStore()
    await store.put_configuration(config)
    source = _subday_source()
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))
    original_close = worker._close_elapsed_periods
    close_calls = 0

    async def close_with_failed_recovery(*args, **kwargs):
        nonlocal close_calls
        close_calls += 1
        if close_calls == 2:
            raise RuntimeError("recovery failed")
        return await original_close(*args, **kwargs)

    monkeypatch.setattr(worker, "_close_elapsed_periods", close_with_failed_recovery)

    with caplog.at_level("ERROR", logger="adcp.reporting.ledger.producer"):
        turn = await worker.run_latest_closed_period(config, now=now)

    assert turn.latest_period is not None
    assert turn.latest_period.period_end == now
    assert len(source.requests) == 1
    assert "Reporting obligation gap recovery failed" in caplog.text


async def test_latest_period_keeps_not_ready_without_publishing_an_estimate() -> None:
    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    source = _subday_source()
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))

    first = await worker.run_latest_closed_period(config, now=now)
    second = await worker.run_latest_closed_period(config, now=now + timedelta(seconds=10))

    assert len(first.obligations_committed) == 1
    assert first.revisions_committed == []
    assert first.slices_failed == first.obligations_committed
    assert first.latest_period is not None
    assert first.latest_period.state == "not_ready"
    assert first.latest_period.failure_code is None
    assert second.obligations_committed == []
    assert second.revisions_committed == []
    assert source.calls == 1
    assert (
        await store.list_revisions(
            account_id=config.account_id,
            reporting_obligation_id=first.obligations_committed[0],
        )
        == ()
    )


async def test_latest_period_does_not_report_an_existing_obligation_as_new() -> None:
    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    worker = producer(
        _subday_source(),
        store,
        clock=lambda: now,
        read_jitter_window=timedelta(0),
    )
    assert len(await worker.close_elapsed_periods(config, now=now)) == 1

    turn = await worker.run_latest_closed_period(config, now=now)

    assert turn.obligations_committed == []
    assert turn.latest_period is not None
    assert turn.latest_period.obligation_created_at is None


@pytest.mark.parametrize("code", ["PROVIDER_PERMANENT", "PARTIAL_RESULT"])
async def test_latest_period_reports_terminal_source_failure_separately(code: str) -> None:
    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    source = _subday_source(FailingSource(code=code, retry="terminal"))
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))

    turn = await worker.run_latest_closed_period(config, now=now)

    assert turn.slices_failed == turn.obligations_committed
    assert turn.latest_period is not None
    assert turn.latest_period.state == "failed"
    assert turn.latest_period.failure_code == code
    assert turn.latest_period.revision_committed_at is None


async def test_latest_period_reports_source_timeout_as_failure() -> None:
    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)

    class TimeoutSource(FailingSource):
        async def execute(self, request, *, cancel):
            await cancel.wait()
            return await super().execute(request, cancel=cancel)

    source = _subday_source(TimeoutSource())
    worker = ReportingProducer(
        source=source,
        offerings=ProducerOfferings(
            official_offering_id=OFFICIAL_OFFERING_ID,
            publication_namespace=source.capabilities.offering(
                OFFICIAL_OFFERING_ID
            ).publication_namespace,
            source_scope=dict(source.capabilities.source_scope),
            slice_timeout=timedelta(milliseconds=20),
        ),
        store=store,
        clock=lambda: now,
        read_jitter_window=timedelta(0),
    )

    turn = await worker.run_latest_closed_period(config, now=now)

    assert turn.slices_failed == turn.obligations_committed
    assert turn.latest_period is not None
    assert turn.latest_period.state == "failed"
    assert turn.latest_period.failure_code == "DEADLINE_EXCEEDED"


async def test_latest_period_claim_is_shared_with_the_slow_worker() -> None:
    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    entered = asyncio.Event()
    release = asyncio.Event()

    class BlockedSource(FailingSource):
        async def execute(self, request, *, cancel):
            entered.set()
            await release.wait()
            return await super().execute(request, cancel=cancel)

    source = _subday_source(BlockedSource(code="PARTIAL_RESULT"))
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))
    fast = asyncio.create_task(worker.run_latest_closed_period(config, now=now))
    await entered.wait()
    try:
        slow = await asyncio.wait_for(worker.run_configuration(config, now=now), timeout=1)
        assert slow.revisions_committed == []
        assert source.calls == 0
    finally:
        release.set()
    await fast
    assert source.calls == 1


async def test_latest_period_claim_releases_after_cancelled_source() -> None:
    now = datetime(2026, 11, 1, 4, 5, 1, tzinfo=UTC)
    config = replace(
        configuration(),
        schedule=ReportingScheduleSpec("PT5M", "PT1M", "utc"),
        activated_at=datetime(2026, 11, 1, 4, 0, tzinfo=UTC),
    )
    store = InMemoryReportingLedgerStore()
    await store.put_configuration(config)
    entered = asyncio.Event()
    release = asyncio.Event()

    class BlockedSource(FailingSource):
        async def execute(self, request, *, cancel):
            entered.set()
            await release.wait()
            return await super().execute(request, cancel=cancel)

    source = _subday_source(BlockedSource(code="PARTIAL_RESULT"))
    worker = producer(source, store, clock=lambda: now, read_jitter_window=timedelta(0))
    attempt = asyncio.create_task(worker.run_latest_closed_period(config, now=now))
    await entered.wait()
    attempt.cancel()
    with pytest.raises(asyncio.CancelledError):
        await attempt
    release.set()

    retry = await worker.run_latest_closed_period(config, now=now)
    assert retry.revisions_committed == []
    assert len(retry.slices_failed) == 1
    assert source.calls == 1
