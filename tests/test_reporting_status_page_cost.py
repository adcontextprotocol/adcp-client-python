"""A ``get_reporting_status`` page costs a linear pass over the snapshot it renders.

Every page renders one captured snapshot: the scope header (health, issues,
scope) over the whole ledger, then each record on the page. Each periods record
used to be projected with a fresh walk of the whole snapshot, and each of those
walks matched every consumer status against every obligation, so one page cost
records-on-the-page x statuses x obligations and a full walk of a large ledger
grew with the cube of its size.

These tests pin two things: the pages are byte-for-byte what they were before
the projection was indexed (digests captured on the unindexed code), and the
matching work behind one page grows linearly with the ledger.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from adcp.reporting.ledger import (
    ConsumerStatusIngest,
    InMemoryReportingLedgerStore,
    ReportingStatusHandler,
)
from adcp.reporting.ledger import status_projection as projection_module
from adcp.reporting.ledger.consumer_status import consumer_mismatch_issue_key
from adcp.reporting.ledger.models import ReportingAdjustmentRecord
from tests.test_reporting_ledger import (
    ACCOUNT,
    CALLER,
    _configuration,
    _obligation,
    _revision,
)

_NOW = datetime(2026, 9, 30, tzinfo=timezone.utc)
_PACING = "pacing_reporting"


def _period(obligation: Any) -> dict[str, str]:
    return {
        "start": obligation.period.start.isoformat().replace("+00:00", "Z"),
        "end": obligation.period.end.isoformat().replace("+00:00", "Z"),
        "source_timezone": "UTC",
    }


def _statement(obligation: Any, status_id: str, status: str, **extra: Any) -> dict[str, Any]:
    return {
        "reporting_status_id": status_id,
        "delivery_config_id": obligation.delivery_config_id,
        "delivery_config_version": obligation.delivery_config_version,
        "report_definition_id": obligation.report_definition_id,
        "period": _period(obligation),
        "consumer_status": status,
        "status_as_of": (obligation.period.end + timedelta(hours=3))
        .isoformat()
        .replace("+00:00", "Z"),
        **extra,
    }


async def _recorded(ingest: ConsumerStatusIngest, statements: list[dict[str, Any]]) -> None:
    result = await ingest.handle(
        {"statuses": statements}, account_id=ACCOUNT, consumer_id="buyer_1"
    )
    assert [item["result"] for item in result["results"]] == ["recorded"] * len(statements), result


async def _mixed_ledger() -> tuple[InMemoryReportingLedgerStore, str]:
    """Two generations with a late period, an adjustment, and agreeing and
    conflicting consumer statements, one filed before its obligation exists.

    Returns the store and a ``changes_checkpoint`` taken part way through, so
    incremental walks have records on both sides of it.
    """
    store = InMemoryReportingLedgerStore(clock=lambda: _NOW)
    analytics = _configuration(media_buy_ids=("mb_1", "mb_2"))
    pacing = _configuration(
        delivery_config_id=_PACING,
        feed_purpose="pacing",
        media_buy_ids=("mb_2", "mb_3"),
    )
    await store.put_configuration(analytics)
    await store.put_configuration(pacing)
    ingest = ConsumerStatusIngest(store, enabled=True, clock=store._clock)

    obligations: dict[str, Any] = {}
    revisions: dict[str, Any] = {}
    for ordinal in range(1, 9):
        obligation = await store.commit_obligation(_obligation(analytics, ordinal=ordinal))
        obligations[f"a{ordinal}"] = obligation
        revision, rows = _revision(obligation, reporting_revision_id=f"rpr_a{ordinal}")
        revisions[f"a{ordinal}"] = await store.commit_revision(revision, rows)
    for ordinal in range(1, 5):
        obligation = await store.commit_obligation(
            _obligation(pacing, ordinal=ordinal, reporting_obligation_id=f"rpo_p{ordinal}")
        )
        obligations[f"p{ordinal}"] = obligation
        if ordinal < 4:
            # The last pacing period has no revision: it is late.
            revision, rows = _revision(obligation, reporting_revision_id=f"rpr_p{ordinal}")
            revisions[f"p{ordinal}"] = await store.commit_revision(revision, rows)

    # An official revision is corrected by an adjustment.
    official = revisions["a2"]
    await store.commit_adjustment(
        ReportingAdjustmentRecord(
            reporting_adjustment_id="rpa_a2",
            account_id=ACCOUNT,
            adjusts_reporting_revision_id=official.reporting_revision_id,
            reason_code="source_correction",
            accounting_period_start=datetime(2026, 9, 2, tzinfo=timezone.utc),
            accounting_period_end=datetime(2026, 9, 3, tzinfo=timezone.utc),
            control_total_deltas=(("impressions", "1"),),
            correction_observed_at=datetime(2026, 9, 2, 6, tzinfo=timezone.utc),
            created_at=datetime(2026, 9, 2, 6, tzinfo=timezone.utc),
        )
    )

    statements = [
        # Agrees with the seller.
        _statement(
            obligations["a1"],
            "status_a1_received",
            "received",
            reporting_obligation_id="rpo_1",
            reporting_revision_id="rpr_a1",
            observed_revision_content_sha256=revisions["a1"].revision_content_sha256,
        ),
        # Disagrees: opens a consumer mismatch issue.
        _statement(
            obligations["a3"],
            "status_a3_mismatch",
            "content_mismatch",
            reporting_obligation_id="rpo_3",
            reporting_revision_id="rpr_a3",
            observed_revision_content_sha256=revisions["a3"].revision_content_sha256,
            mismatch_code="metric_missing",
        ),
        # Disagrees, and the seller waives it below.
        _statement(
            obligations["a5"],
            "status_a5_mismatch",
            "content_mismatch",
            reporting_obligation_id="rpo_5",
            reporting_revision_id="rpr_a5",
            observed_revision_content_sha256=revisions["a5"].revision_content_sha256,
            mismatch_code="metric_missing",
        ),
        # Names no obligation: attaches by generation and period.
        _statement(obligations["p2"], "status_p2_missing", "obligation_missing"),
        # For a period that never gets an obligation.
        _statement(_obligation(pacing, ordinal=12), "status_p12_missing", "obligation_missing"),
    ]
    await _recorded(ingest, statements)
    for name, state in (("a3", "acknowledged"), ("a5", "waived")):
        obligation = obligations[name]
        await store.set_issue_state(
            issue_key=consumer_mismatch_issue_key(
                account_id=ACCOUNT,
                consumer_id="buyer_1",
                delivery_config_id=obligation.delivery_config_id,
                delivery_config_version=obligation.delivery_config_version,
                report_definition_id=obligation.report_definition_id,
                period_start=obligation.period.start,
                period_end=obligation.period.end,
            ),
            account_id=ACCOUNT,
            state=state,  # type: ignore[arg-type]
            at=_NOW,
            external_ref=f"ticket-{name}",
        )

    checkpoint = (
        await ReportingStatusHandler(store, consumer_status_enabled=True).handle(
            {"view": "periods"}, caller=CALLER
        )
    )["changes_checkpoint"]

    # After the checkpoint: a statement for a period with no obligation yet,
    # then more obligations, one of which that statement now attaches to.
    future = _obligation(analytics, ordinal=10)
    later = [
        _statement(future, "status_a10_missing", "obligation_missing"),
        # A different diagnosis after the waiver is a new condition.
        _statement(
            obligations["a5"],
            "status_a5_restated",
            "content_mismatch",
            reporting_obligation_id="rpo_5",
            reporting_revision_id="rpr_a5",
            observed_revision_content_sha256=revisions["a5"].revision_content_sha256,
            mismatch_code="currency_mismatch",
            supersedes_reporting_status_id="status_a5_mismatch",
        ),
    ]
    await _recorded(ingest, later)
    for ordinal in (9, 10):
        obligation = await store.commit_obligation(_obligation(analytics, ordinal=ordinal))
        revision, rows = _revision(obligation, reporting_revision_id=f"rpr_a{ordinal}")
        await store.commit_revision(revision, rows)
    return store, checkpoint


async def _walk(handler: ReportingStatusHandler, request: dict[str, Any]) -> list[dict[str, Any]]:
    pages = [await handler.handle(request, caller=CALLER)]
    while pages[-1].get("pagination", {}).get("has_more"):
        pagination = {**request.get("pagination", {}), "cursor": pages[-1]["pagination"]["cursor"]}
        pages.append(await handler.handle({**request, "pagination": pagination}, caller=CALLER))
    return pages


async def _rendered() -> dict[str, list[dict[str, Any]]]:
    store, checkpoint = await _mixed_ledger()
    statuses = ReportingStatusHandler(store, consumer_status_enabled=True)
    plain = ReportingStatusHandler(store)
    small = ReportingStatusHandler(store, consumer_status_enabled=True, page_node_budget=400)
    return {
        "periods": await _walk(statuses, {"view": "periods", "pagination": {"max_results": 4}}),
        "periods_without_statuses": await _walk(
            plain, {"view": "periods", "pagination": {"max_results": 100}}
        ),
        "periods_node_budget": await _walk(
            small, {"view": "periods", "pagination": {"max_results": 10}}
        ),
        "periods_filtered": await _walk(
            statuses,
            {
                "view": "periods",
                "delivery_config_ids": [_PACING],
                "pagination": {"max_results": 2},
            },
        ),
        "periods_buy_horizon": await _walk(
            statuses,
            {
                "view": "periods",
                "media_buy_ids": ["mb_1"],
                "period": {"start": "2026-09-01T02:00:00Z", "end": "2026-09-01T07:00:00Z"},
                "pagination": {"max_results": 3},
            },
        ),
        "periods_incremental": await _walk(
            statuses,
            {"view": "periods", "changes_after": checkpoint, "pagination": {"max_results": 2}},
        ),
        "summary": await _walk(statuses, {"view": "summary"}),
        "summary_filtered": await _walk(
            statuses,
            {"view": "summary", "health": ["complete"], "finality": ["official"]},
        ),
        "revision": await _walk(statuses, {"view": "revision", "reporting_revision_id": "rpr_a2"}),
    }


def _digest(pages: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(pages, sort_keys=True).encode()).hexdigest()


# SHA-256 of each walk's pages as JSON, captured on the code before the
# projection was indexed. A digest changes only with an intended wire change.
_PAGES_BEFORE_INDEXING: dict[str, str] = {
    "periods": "2ff4960311b63eff918291212ea058253ecebe0a547b6a164cf83733c1e914b8",
    "periods_without_statuses": "584617f392be58cae1d0ab8ab39702a8057255855b752e550bcbc17062dcdbff",
    "periods_node_budget": "4b7eef957d2725e333904ea77968ce6540bc1ea1eee228f3edf60e2cf251a01b",
    "periods_filtered": "c598597cce6c63870cd457965d287be84fa614a6674625a34fb839da40c8e8c4",
    "periods_buy_horizon": "fcee240594341b570254a696c777a886952de8a1569e559b0eaf87371b89b099",
    "periods_incremental": "64b963b64eb463c125c436f8fab529436728921d7dab3108c533c81e7e88f6a1",
    "summary": "0da0365791bde455da0f9e9dfaa62eed8085e14e9d90112a95e72ea077015b22",
    "summary_filtered": "9e8718fb23e20ca07fd73eb5fb1706a57c0fe3d66de511cb85dd0001cdf524b9",
    "revision": "08c29361b8a6e1785dd49d4124210f03e83f2260098be5fb06cdbec7b37989e8",
}


async def test_pages_are_identical_to_the_unindexed_projection() -> None:
    rendered = await _rendered()
    assert {name: _digest(pages) for name, pages in rendered.items()} == _PAGES_BEFORE_INDEXING


async def _ledger_with_statuses(obligations: int) -> InMemoryReportingLedgerStore:
    """``obligations`` periods, each with a revision and the buyer's agreeing statement."""
    store = InMemoryReportingLedgerStore(clock=lambda: _NOW)
    configuration = _configuration()
    await store.put_configuration(configuration)
    statements = []
    for ordinal in range(1, obligations + 1):
        obligation = await store.commit_obligation(_obligation(configuration, ordinal=ordinal))
        revision, rows = _revision(obligation, reporting_revision_id=f"rpr_{ordinal}")
        revision = await store.commit_revision(revision, rows)
        statements.append(
            _statement(
                obligation,
                f"status_{ordinal:010d}",
                "received",
                reporting_obligation_id=obligation.reporting_obligation_id,
                reporting_revision_id=revision.reporting_revision_id,
                observed_revision_content_sha256=revision.revision_content_sha256,
            )
        )
    result = await ConsumerStatusIngest(store, enabled=True, clock=store._clock).handle(
        {"statuses": statements}, account_id=ACCOUNT, consumer_id="buyer_1"
    )
    assert {item["result"] for item in result["results"]} == {"recorded"}
    return store


async def _second_page_work(obligations: int, monkeypatch: pytest.MonkeyPatch) -> tuple[int, int]:
    """Generation keys derived, and snapshot indexes built, serving page two.

    A generation key is derived for every status-to-obligation comparison, so
    it counts the matching work. Page two of ten records is the same slice
    whatever the ledger size, and is reached through a cursor.
    """
    store = await _ledger_with_statuses(obligations)
    handler = ReportingStatusHandler(store, consumer_status_enabled=True)
    request: dict[str, Any] = {"view": "periods", "pagination": {"max_results": 10}}
    first = await handler.handle(request, caller=CALLER)
    cursor = first["pagination"]["cursor"]

    counts = {"keys": 0, "indexes": 0}
    key_init = projection_module.ReportingConfigurationGenerationKey.__post_init__
    index_init = projection_module._SnapshotIndex.__init__

    def counted_key(self: Any) -> None:
        counts["keys"] += 1
        key_init(self)

    def counted_index(self: Any, snapshot: Any) -> None:
        counts["indexes"] += 1
        index_init(self, snapshot)

    with monkeypatch.context() as patch:
        patch.setattr(
            projection_module.ReportingConfigurationGenerationKey, "__post_init__", counted_key
        )
        patch.setattr(projection_module._SnapshotIndex, "__init__", counted_index)
        page = await handler.handle(
            {**request, "pagination": {"max_results": 10, "cursor": cursor}}, caller=CALLER
        )
    assert sum(len(page[key]) for key in ("periods", "revisions", "consumer_statuses")) == 10
    return counts["keys"], counts["indexes"]


async def test_a_page_costs_a_linear_pass_over_its_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    small_keys, small_indexes = await _second_page_work(20, monkeypatch)
    large_keys, large_indexes = await _second_page_work(40, monkeypatch)

    # The snapshot the store reads and the private view the page renders: each
    # is indexed once, however many records the page projects.
    assert small_indexes == large_indexes <= 2
    # Twice the ledger is about twice the work for the same ten-record page.
    # Rescanning per record made it four times (statuses x obligations).
    assert large_keys <= 2.25 * small_keys
