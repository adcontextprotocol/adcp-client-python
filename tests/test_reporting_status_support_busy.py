"""Capability readiness treats a busy status store as not ready, never as a failure."""

from __future__ import annotations

import asyncio
from typing import Any, cast

import pytest

from adcp.reporting.outbox import ReportingNotificationError, ReportingStatusSupport
from adcp.reporting.outbox.status_support import ReportingStatusAccountSurface


class _Store:
    ledger: Any = None
    outbox: Any = None

    def __init__(self, error: str | None, *, managed_error: str | None = None) -> None:
        self.error, self.managed_error = error, managed_error

    async def status_queue_durable(self, worker: Any) -> bool:
        return True

    async def baseline_ready(self, *, account_id: str) -> bool:
        if self.error is not None:
            raise ReportingNotificationError(self.error)
        return True

    async def managed_delivery_recorded(self, *, account_id: str) -> bool:
        if self.managed_error is not None:
            raise ReportingNotificationError(self.managed_error)
        return True  # Ends the readiness walk before subscription probes.


def _support(store: _Store) -> ReportingStatusSupport:
    return ReportingStatusSupport(store=cast(Any, store), worker=cast(Any, object()))


_SURFACE = ReportingStatusAccountSurface(
    account_ids=("acct_a",), account_surface_complete=True, readiness_subscriptions=()
)


@pytest.mark.parametrize(
    "store",
    [_Store("status_storage_busy"), _Store(None, managed_error="status_storage_busy")],
)
async def test_busy_store_reports_not_ready(store, caplog) -> None:
    ready = await _support(store)._account_ready(
        account_id="acct_a", surface=_SURFACE, queue_ready=True
    )
    assert ready is False
    assert "status_storage_busy" in caplog.text


@pytest.mark.parametrize("code", ["status_policy_conflict", "status_schema_unready:x"])
async def test_other_store_failures_still_raise(code) -> None:
    with pytest.raises(ReportingNotificationError, match=f"^{code}$"):
        await _support(_Store(code))._account_ready(
            account_id="acct_a", surface=_SURFACE, queue_ready=True
        )


async def test_status_capability_proof_is_bounded(monkeypatch, caplog) -> None:
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def blocked_durable(_support: ReportingStatusSupport) -> bool:
        started.set()
        try:
            await asyncio.Future()
        finally:
            cancelled.set()

    monkeypatch.setattr(
        "adcp.reporting.outbox.status_support._STATUS_CAPABILITY_PROBE_SECONDS",
        0.01,
        raising=False,
    )
    monkeypatch.setattr(ReportingStatusSupport, "durable", blocked_durable)

    advertised = await asyncio.wait_for(
        _support(_Store(None)).advertised_notifications(), timeout=0.2
    )

    assert started.is_set()
    assert cancelled.is_set()
    assert advertised == {}
    assert "status_storage_busy" in caplog.text


async def test_status_capability_proof_preserves_failures(monkeypatch) -> None:
    async def failed_durable(_support: ReportingStatusSupport) -> bool:
        raise ReportingNotificationError("status_policy_conflict")

    monkeypatch.setattr(ReportingStatusSupport, "durable", failed_durable)

    with pytest.raises(ReportingNotificationError, match="^status_policy_conflict$"):
        await _support(_Store(None)).advertised_notifications()
