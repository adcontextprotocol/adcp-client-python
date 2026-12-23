from __future__ import annotations

import json
from typing import Any, get_args

import pytest

from adcp.reporting import ReliableReportingService
from adcp.reporting.feed import InMemoryReportingFeedStore
from adcp.reporting.feed.errors import FeedErrorCode, ReportingFeedError
from adcp.reporting.ledger.delivery_models import ReportingDeliveryPrincipal
from adcp.reporting.ledger.status import ReportingStatusHandler
from adcp.reporting.ledger.store import LedgerConflictError
from adcp.reporting.receipts import ReportingReceiptError, ReportingReceiptHandler
from adcp.reporting.receipts.errors import ReceiptErrorCode
from tests.conformance.reporting._production_support import production_harness
from tests.conformance.reporting._receipt_support import receipt_case, receipt_harness, request_for
from tests.test_lazy_platform_router import _SyncSalesPlatform
from tests.test_reporting_allow_partial import CALLER, FIRST_CLOSE
from tests.test_reporting_cursor_refusals import (
    ACCOUNT,
    TRANSPORTS,
    _buyer,
    _buyer_for,
    _Seller,
)

SYNC = "sync_reporting_receipts"
STATUS = "get_reporting_status"
INSTALLED = ("installed", "installed_decisioning")
EVERY_MOUNT = ("alone", *INSTALLED, "production")
FEED_MOUNTS = ("alone", "production")

RECEIPT_RECOVERY = {
    "INVALID_REQUEST": "correctable",
    "IDEMPOTENCY_CONFLICT": "correctable",
    "RECEIPT_STORAGE_UNAVAILABLE": "transient",
    "UNAUTHORIZED": "terminal",
    "RECEIPT_SCHEMA_UNREADY": "terminal",
    "RECEIPT_HISTORY_CORRUPT": "terminal",
}
FEED_RECOVERY = {
    "INVALID_REQUEST": "correctable",
    "INVALID_CHECKPOINT": "correctable",
    "REPORTING_FEED_VERSION_MISMATCH": "correctable",
    "REPORTING_FEED_STORAGE_UNAVAILABLE": "transient",
    "UNAUTHORIZED": "terminal",
    "REPORTING_FEED_SCHEMA_UNREADY": "terminal",
    "REPORTING_FEED_HISTORY_CORRUPT": "terminal",
    "REPORTING_FEED_TRANSACTION_UNAVAILABLE": "terminal",
}
LEDGER_RECOVERY = {
    "INVALID_CURSOR": "correctable",
    "CURSOR_SNAPSHOT_MISMATCH": "correctable",
    "INVALID_CHECKPOINT": "correctable",
    "INVALID_PAGE_SIZE": "correctable",
    "INVALID_PERIOD": "correctable",
    "INVALID_VIEW": "correctable",
    "MISSING_REVISION_ID": "correctable",
    "REFERENCE_NOT_FOUND": "correctable",
    "LOOKUP_UNAVAILABLE": "correctable",
    "REPORTING_STATUS_UNAVAILABLE": "transient",
    "STATUS_PROJECTION_UNAVAILABLE": "transient",
}
REFUSALS = [
    *[
        (SYNC, "batch", ReportingReceiptError, (code,), code, recovery, EVERY_MOUNT)
        for code, recovery in RECEIPT_RECOVERY.items()
    ],
    *[
        (STATUS, "periods", ReportingFeedError, (code,), code, recovery, FEED_MOUNTS)
        for code, recovery in FEED_RECOVERY.items()
    ],
    *[
        (STATUS, "summary", LedgerConflictError, (code, "refused"), code, recovery, EVERY_MOUNT)
        for code, recovery in LEDGER_RECOVERY.items()
    ],
    (SYNC, "batch", OSError, ("secret",), "RECEIPT_STORAGE_UNAVAILABLE", "transient", FEED_MOUNTS),
    (
        STATUS,
        "periods",
        OSError,
        ("secret",),
        "REPORTING_FEED_STORAGE_UNAVAILABLE",
        "transient",
        FEED_MOUNTS,
    ),
]


class _StoreReceipts:
    def __init__(self, store: Any) -> None:
        self.store = store

    async def handle(
        self, request: dict[str, Any], *, account_id: str, consumer_id: str
    ) -> dict[str, Any]:
        caller = ReportingDeliveryPrincipal(account_id, consumer_id)
        return await self.store.ingest_receipt_batch(request, caller=caller)


class _IdleMaterializer:
    async def run_once(self) -> None:
        return None


async def _resolve_account(reference: Any, context: Any, consumer: str) -> str:
    return reference["account_id"]


def test_the_table_names_every_refusal_the_receipt_handler_declares() -> None:
    assert set(RECEIPT_RECOVERY) == set(get_args(ReceiptErrorCode))
    assert set(FEED_RECOVERY) == set(get_args(FeedErrorCode))


@TRANSPORTS
async def test_every_mount_sends_the_same_recovery_hint(call, tmp_path, monkeypatch):
    async with receipt_harness("memory") as receipts:
        batch = request_for(await receipt_case(receipts))
    store = InMemoryReportingFeedStore(clock=lambda: FIRST_CLOSE)
    alone = ReportingReceiptHandler(store, resolve_account=_resolve_account)
    alone.get_adcp_capabilities = _Seller().get_adcp_capabilities
    service = ReliableReportingService(
        store=store,
        account_context=lambda configuration: None,
        caller_resolver=lambda request, context: CALLER,
        materialization_worker=_IdleMaterializer(),
        receipt_handler=_StoreReceipts(store),
        clock=lambda: FIRST_CLOSE,
    )
    await service.start()
    observed: dict[tuple[str, ...], tuple[str, str]] = {}
    expected: dict[tuple[str, ...], tuple[str, str]] = {}
    try:
        async with production_harness(
            "memory", tmp_path / "destination.sqlite", reconciled=True
        ) as h:
            buyer = h.item.binding.consumer_id
            async with (
                _buyer(alone) as alone_client,
                _buyer_for(service.install(_Seller())) as installed_client,
                _buyer_for(service.install(_SyncSalesPlatform("reporting"))) as decisioning_client,
                _buyer(h.production.handler, buyer) as production_client,
            ):
                mounts = {
                    "alone": (alone_client, ACCOUNT),
                    "installed": (installed_client, ACCOUNT),
                    "installed_decisioning": (decisioning_client, ACCOUNT),
                    "production": (production_client, {"account_id": h.item.config.account_id}),
                }
                for task, view, error, arguments, code, recovery, names in REFUSALS:

                    async def refuse(*_, error=error, arguments=arguments, **__):
                        raise error(*arguments)

                    with monkeypatch.context() as patch:
                        if task == SYNC:
                            patch.setattr(store, "ingest_receipt_batch", refuse)
                            patch.setattr(h.store, "ingest_receipt_batch", refuse)
                        elif view == "periods":
                            patch.setattr(store, "read_reporting_feed", refuse)
                            patch.setattr(h.store, "read_reporting_feed", refuse)
                        else:
                            patch.setattr(ReportingStatusHandler, "handle", refuse)
                            patch.setattr(h.store, "read_tier_status", refuse)
                        for name in names:
                            client, account = mounts[name]
                            request = (
                                {**batch, "account": account}
                                if task == SYNC
                                else {"account": account, "view": view}
                            )
                            response = await call(client, task, request)
                            assert "secret" not in json.dumps(response)
                            refusal = response["adcp_error"]
                            row = (name, task, view, error.__name__, code)
                            observed[row] = (refusal["code"], refusal["recovery"])
                            remapped = name in INSTALLED and code == "LOOKUP_UNAVAILABLE"
                            expected[row] = (
                                "REFERENCE_NOT_FOUND" if remapped else code,
                                recovery,
                            )
    finally:
        await service.close()

    assert observed == expected


@TRANSPORTS
@pytest.mark.parametrize(
    "platform",
    [lambda: _SyncSalesPlatform("reporting"), _Seller],
    ids=["decisioning", "handler"],
)
async def test_an_installed_seller_serves_a_receipt_batch(platform, call):
    async with receipt_harness("memory") as receipts:
        batch = request_for(await receipt_case(receipts), account=ACCOUNT)
    store = InMemoryReportingFeedStore(clock=lambda: FIRST_CLOSE)
    service = ReliableReportingService(
        store=store,
        account_context=lambda configuration: None,
        caller_resolver=lambda request, context: CALLER,
        materialization_worker=_IdleMaterializer(),
        receipt_handler=_StoreReceipts(store),
        clock=lambda: FIRST_CLOSE,
    )
    await service.start()
    try:
        async with _buyer_for(service.install(platform())) as client:
            response = await call(client, SYNC, batch)
    finally:
        await service.close()

    assert [item["reporting_receipt_id"] for item in response["results"]] == [
        item["reporting_receipt_id"] for item in batch["receipts"]
    ]
