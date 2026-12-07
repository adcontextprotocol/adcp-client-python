"""Adopter pattern: DecisioningPlatform.create_media_buy with all three return paths.

The SalesResult[T] alias expands to:
  Awaitable[T] | T | TaskHandoff[T] | Awaitable[TaskHandoff[T]]

Verifies that all three adoption branches (sync value, async value, TaskHandoff) are
accepted by mypy --strict with zero type: ignore lines.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from adcp.decisioning import (
    DecisioningCapabilities,
    DecisioningPlatform,
    RequestContext,
    SingletonAccounts,
)
from adcp.decisioning.specialisms.sales import SalesPlatform
from adcp.decisioning.types import SalesResult
from adcp.types import (
    CreateMediaBuyRequest,
    CreateMediaBuySuccessResponse,
    GeneratedTaskStatus,
    GetProductsRequest,
    GetProductsResponse,
    MediaBuyStatus,
)

CONFIRMED_AT = datetime(2026, 5, 28, 12, 0, tzinfo=timezone.utc)


class SyncSeller(DecisioningPlatform, SalesPlatform[dict[str, Any]]):
    capabilities = DecisioningCapabilities(
        specialisms=["sales-non-guaranteed"],
        channels=["display"],
        pricing_models=["cpm"],
    )
    accounts = SingletonAccounts(account_id="sync-seller")

    def get_products(
        self,
        req: GetProductsRequest,
        ctx: RequestContext[dict[str, Any]],
    ) -> GetProductsResponse:
        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        return GetProductsResponse(status="completed", products=[], cache_scope="public")

    def create_media_buy(
        self,
        req: CreateMediaBuyRequest,
        ctx: RequestContext[dict[str, Any]],
    ) -> SalesResult[CreateMediaBuySuccessResponse]:
        return CreateMediaBuySuccessResponse(
            media_buy_id="mb_sync_1",
            status=GeneratedTaskStatus.completed,
            confirmed_at=CONFIRMED_AT,
            revision=1,
            media_buy_status=MediaBuyStatus.active,
            packages=[],
        )


class TaskHandoffSeller(DecisioningPlatform, SalesPlatform[dict[str, Any]]):
    capabilities = DecisioningCapabilities(
        specialisms=["sales-guaranteed"],
        channels=["display"],
        pricing_models=["cpd"],
    )
    accounts = SingletonAccounts(account_id="handoff-seller")

    def get_products(
        self,
        req: GetProductsRequest,
        ctx: RequestContext[dict[str, Any]],
    ) -> GetProductsResponse:
        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        return GetProductsResponse(status="completed", products=[], cache_scope="public")

    def create_media_buy(
        self,
        req: CreateMediaBuyRequest,
        ctx: RequestContext[dict[str, Any]],
    ) -> SalesResult[CreateMediaBuySuccessResponse]:
        return ctx.handoff_to_task(self._approve)

    async def _approve(self, task_ctx: Any) -> CreateMediaBuySuccessResponse:
        return CreateMediaBuySuccessResponse(
            media_buy_id="mb_handoff_1",
            status=GeneratedTaskStatus.completed,
            confirmed_at=CONFIRMED_AT,
            revision=1,
            media_buy_status=MediaBuyStatus.pending_start,
            packages=[],
        )


class AsyncSeller(DecisioningPlatform, SalesPlatform[dict[str, Any]]):
    capabilities = DecisioningCapabilities(
        specialisms=["sales-non-guaranteed"],
        channels=["display"],
        pricing_models=["cpm"],
    )
    accounts = SingletonAccounts(account_id="async-seller")

    def get_products(
        self,
        req: GetProductsRequest,
        ctx: RequestContext[dict[str, Any]],
    ) -> GetProductsResponse:
        # `status` is required by core/protocol-envelope.json, which this
        # document composes via allOf. Upstream's generator dropped
        # allOf-composed required fields, so their fixtures omit it.
        return GetProductsResponse(status="completed", products=[], cache_scope="public")

    async def create_media_buy(
        self,
        req: CreateMediaBuyRequest,
        ctx: RequestContext[dict[str, Any]],
    ) -> CreateMediaBuySuccessResponse:
        return CreateMediaBuySuccessResponse(
            media_buy_id="mb_async_1",
            status=GeneratedTaskStatus.completed,
            confirmed_at=CONFIRMED_AT,
            revision=1,
            media_buy_status=MediaBuyStatus.active,
            packages=[],
        )
