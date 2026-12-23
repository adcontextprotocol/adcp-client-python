from __future__ import annotations

import json
from functools import partial
from typing import Any, get_args

import pytest

from adcp.decisioning import AdcpError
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
from tests.conformance.reporting.test_reliable_reporting_production_admission import account_task
from tests.conformance.reporting.test_reporting_production_configuration import wire_configuration
from tests.test_lazy_platform_router import _SyncSalesPlatform
from tests.test_reporting_allow_partial import CALLER, FIRST_CLOSE
from tests.test_reporting_cursor_refusals import (
    ACCOUNT,
    TRANSPORTS,
    _buyer,
    _buyer_for,
    _Seller,
)
from tests.test_reporting_ledger import _statement

SYNC = "sync_reporting_receipts"
STATUS = "get_reporting_status"
DELIVERY = "get_media_buy_delivery"
CONSUMER_STATUS = "sync_reporting_status"
ACCOUNTS = "sync_accounts"
GRANTS = "production_with_grants"
INSTALLED = ("installed", "installed_decisioning")
FEED_MOUNTS = ("alone", "production", GRANTS)
EVERY_MOUNT = (*FEED_MOUNTS, *INSTALLED)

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
STORE_REFUSALS = [
    *[
        (SYNC, "batch", partial(ReportingReceiptError, code), code, recovery, EVERY_MOUNT)
        for code, recovery in RECEIPT_RECOVERY.items()
    ],
    *[
        (STATUS, "periods", partial(ReportingFeedError, code), code, recovery, FEED_MOUNTS)
        for code, recovery in FEED_RECOVERY.items()
    ],
    *[
        (STATUS, "summary", partial(LedgerConflictError, code, "no"), code, recovery, EVERY_MOUNT)
        for code, recovery in LEDGER_RECOVERY.items()
    ],
    (
        SYNC,
        "batch",
        partial(OSError, "secret"),
        "RECEIPT_STORAGE_UNAVAILABLE",
        "transient",
        FEED_MOUNTS,
    ),
    (
        STATUS,
        "periods",
        partial(OSError, "secret"),
        "REPORTING_FEED_STORAGE_UNAVAILABLE",
        "transient",
        FEED_MOUNTS,
    ),
]


class _DriverError(Exception):
    pass


ACCOUNT_OUTAGES = [
    partial(OSError, "secret"),
    partial(ConnectionError, "secret"),
    partial(TimeoutError, "secret"),
    partial(PermissionError, 13, "secret"),
    partial(RuntimeError, "secret"),
    partial(_DriverError, "secret"),
    partial(LedgerConflictError, "LOOKUP_UNAVAILABLE", "secret"),
    partial(ReportingReceiptError, "RECEIPT_STORAGE_UNAVAILABLE"),
    partial(AdcpError, "SERVICE_UNAVAILABLE", message="secret", recovery="transient"),
]
ACCOUNT_DENIALS = [
    partial(ReportingReceiptError, "UNAUTHORIZED"),
    partial(KeyError, "secret"),
    partial(PermissionError, "secret"),
    partial(ValueError, "secret"),
    partial(AdcpError, "ACCOUNT_NOT_FOUND", message="secret"),
]
ACCOUNT_CHECKS = [
    (SYNC, "batch", "RECEIPT_STORAGE_UNAVAILABLE", FEED_MOUNTS),
    (STATUS, "periods", "REPORTING_FEED_STORAGE_UNAVAILABLE", FEED_MOUNTS),
    (STATUS, "summary", "REPORTING_FEED_STORAGE_UNAVAILABLE", FEED_MOUNTS),
    (DELIVERY, "revision", "REPORTING_CONTENT_UNAVAILABLE", ("production", GRANTS)),
    (CONSUMER_STATUS, "statement", "REPORTING_STATUS_UNAVAILABLE", ("production", GRANTS)),
    (ACCOUNTS, "configure", "REPORTING_CONFIGURATION_UNAVAILABLE", ("production",)),
]
ACCOUNT_REFUSALS = [
    *[
        (task, view, failure, unavailable, "transient", names)
        for task, view, unavailable, names in ACCOUNT_CHECKS
        for failure in ACCOUNT_OUTAGES
    ],
    *[
        (task, view, failure, "UNAUTHORIZED", "terminal", names)
        for task, view, _, names in ACCOUNT_CHECKS
        for failure in ACCOUNT_DENIALS
    ],
]
REFUSALS = [
    *[("store", *row) for row in STORE_REFUSALS],
    *[("account", *row) for row in ACCOUNT_REFUSALS],
]


class _OpenGrants:
    async def require(self, *arguments: Any) -> None:
        return None

    async def coverage(self, response: dict[str, Any], *arguments: Any) -> dict[str, Any]:
        return response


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
    selected: dict[str, Any] = {}
    observed: dict[tuple[str, ...], tuple[str, str]] = {}
    expected: dict[tuple[str, ...], tuple[str, str]] = {}

    async def configure(request, context, admit):
        return await account_task(selected, request, context, admit)

    try:
        async with production_harness(
            "memory",
            tmp_path / "destination.sqlite",
            reconciled=True,
            feedback=True,
            account_handler=configure,
        ) as h:
            selected["h"] = h
            buyer = h.item.binding.consumer_id
            async with (
                _buyer(alone) as alone_client,
                _buyer_for(service.install(_Seller())) as installed_client,
                _buyer_for(service.install(_SyncSalesPlatform("reporting"))) as decisioning_client,
                _buyer(h.production.handler, buyer) as production_client,
            ):
                account = {"account_id": h.item.config.account_id}
                mounts = {
                    "alone": (alone_client, ACCOUNT),
                    "installed": (installed_client, ACCOUNT),
                    "installed_decisioning": (decisioning_client, ACCOUNT),
                    "production": (production_client, account),
                    GRANTS: (production_client, account),
                }
                requests = {
                    SYNC: lambda view: batch,
                    STATUS: lambda view: {"view": view},
                    DELIVERY: lambda view: {"reporting_revision_id": "reporting_revision_1"},
                    CONSUMER_STATUS: lambda view: {
                        "idempotency_key": "recovery-statement-0001",
                        "statuses": [_statement()],
                    },
                }
                for seam, task, view, failure, code, recovery, names in REFUSALS:

                    async def refuse(*_, failure=failure, **__):
                        raise failure()

                    for name in names:
                        client, account = mounts[name]
                        if task == ACCOUNTS:
                            request = {
                                "idempotency_key": "recovery-configuration-0001",
                                "accounts": [
                                    {
                                        "account": account,
                                        "reporting_delivery_configs": [wire_configuration(h)],
                                    }
                                ],
                            }
                        else:
                            request = {**requests[task](view), "account": account}
                        with monkeypatch.context() as patch:
                            if name == GRANTS:
                                patch.setattr(h.production, "subscription_hooks", _OpenGrants())
                            if seam == "account":
                                patch.setattr(alone, "_receipt_account_resolver", refuse)
                                patch.setattr(
                                    h.production.handler, "_receipt_account_resolver", refuse
                                )
                            elif task == SYNC:
                                patch.setattr(store, "ingest_receipt_batch", refuse)
                                patch.setattr(h.store, "ingest_receipt_batch", refuse)
                            elif view == "periods":
                                patch.setattr(store, "read_reporting_feed", refuse)
                                patch.setattr(h.store, "read_reporting_feed", refuse)
                            else:
                                patch.setattr(ReportingStatusHandler, "handle", refuse)
                                patch.setattr(h.store, "read_tier_status", refuse)
                            response = await call(client, task, request)
                        row = (name, seam, task, view, repr(failure()), code)
                        refusal = response.get("adcp_error")
                        if refusal is None:
                            observed[row] = ("served", json.dumps(response)[:200])
                        else:
                            observed[row] = (refusal["code"], refusal["recovery"])
                        if "secret" in json.dumps(response):
                            observed[row] = ("leaked", observed[row][0])
                        remapped = name in INSTALLED and code == "LOOKUP_UNAVAILABLE"
                        expected[row] = ("REFERENCE_NOT_FOUND" if remapped else code, recovery)
    finally:
        await service.close()

    assert {row: seen for row, seen in observed.items() if seen != expected[row]} == {}
    assert observed == expected


@TRANSPORTS
@pytest.mark.parametrize("view", ["periods", "summary"])
async def test_a_failing_account_recheck_reads_as_unavailable_storage(view, call):
    checks: list[Any] = []

    async def resolve(reference: Any, context: Any, consumer: str) -> str:
        checks.append(reference)
        if len(checks) > 1:
            raise LedgerConflictError("LOOKUP_UNAVAILABLE", "secret")
        return reference["account_id"]

    store = InMemoryReportingFeedStore(clock=lambda: FIRST_CLOSE)
    handler = ReportingReceiptHandler(store, resolve_account=resolve)
    handler.get_adcp_capabilities = _Seller().get_adcp_capabilities
    async with _buyer(handler) as client:
        response = await call(client, STATUS, {"account": ACCOUNT, "view": view})

    assert len(checks) == 2
    assert "secret" not in json.dumps(response)
    assert response["adcp_error"]["code"] == "REPORTING_FEED_STORAGE_UNAVAILABLE"
    assert response["adcp_error"]["recovery"] == "transient"


@TRANSPORTS
async def test_an_unchecked_requested_account_is_not_reported_as_a_mismatch(call, tmp_path):
    selected: dict[str, Any] = {}
    checks: list[Any] = []

    async def configure(request, context, admit):
        return await account_task(selected, request, context, admit)

    async with production_harness(
        "memory",
        tmp_path / "destination.sqlite",
        reconciled=True,
        account_handler=configure,
    ) as h:
        selected["h"] = h
        resolve = h.production.handler._receipt_account_resolver

        async def fail_on_recheck(reference: Any, context: Any, consumer: str) -> str:
            checks.append(reference)
            if len(checks) > 1:
                raise ConnectionError("secret")
            return await resolve(reference, context, consumer)

        h.production.handler._receipt_account_resolver = fail_on_recheck
        request = {
            "idempotency_key": "recovery-configuration-0002",
            "accounts": [
                {
                    "account": {"account_id": h.item.config.account_id},
                    "reporting_delivery_configs": [wire_configuration(h)],
                }
            ],
        }
        async with _buyer(h.production.handler, h.item.binding.consumer_id) as client:
            response = await call(client, ACCOUNTS, request)

    assert len(checks) == 2
    assert "secret" not in json.dumps(response)
    assert response["adcp_error"]["code"] == "REPORTING_CONFIGURATION_UNAVAILABLE"
    assert response["adcp_error"]["recovery"] == "transient"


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
