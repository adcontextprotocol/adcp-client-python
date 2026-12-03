"""Tests for adcp.decisioning.time_budget deadline wrapper.

Covers:
- resolve_time_budget unit conversion (seconds / minutes / hours / days)
- resolve_time_budget campaign→None and absent→None
- project_incomplete_response wire shape (min_length=1, scope='products')
- get_products shim: short budget against slow adapter → incomplete[]
- get_products shim: within-budget adapter → unchanged response
- get_products shim: absent time_budget → no deadline
- get_products shim: campaign unit → no deadline
- IncrementalGetProducts / ProductsCheckpoint importable from adcp.decisioning
"""

from __future__ import annotations

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from adcp.decisioning import (
    DecisioningCapabilities,
    DecisioningPlatform,
    IncrementalGetProducts,
    InMemoryTaskRegistry,
    LazyPlatformRouter,
    PlatformRouter,
    ProductsCheckpoint,
    SingletonAccounts,
)
from adcp.decisioning.handler import PlatformHandler
from adcp.decisioning.time_budget import (
    SyncExecutorAdmission,
    project_incomplete_response,
    resolve_time_budget,
)
from adcp.server.base import ToolContext
from adcp.types import GetProductsRequest

# ---------------------------------------------------------------------------
# resolve_time_budget
# ---------------------------------------------------------------------------


def test_resolve_time_budget_none_input():
    assert resolve_time_budget(None) is None


@pytest.mark.parametrize(
    "unit, interval, expected",
    [
        ("seconds", 5, 5.0),
        ("minutes", 2, 120.0),
        ("hours", 1, 3600.0),
        ("days", 1, 86400.0),
    ],
)
def test_resolve_time_budget_unit_conversion(unit, interval, expected):
    tb = _make_time_budget(interval=interval, unit=unit)
    assert resolve_time_budget(tb) == expected


def test_resolve_time_budget_campaign_returns_none():
    """unit='campaign' must produce None (no SDK-managed deadline)."""
    tb = _make_time_budget(interval=1, unit="campaign")
    assert resolve_time_budget(tb) is None


def test_resolve_time_budget_enum_unit():
    """Enum-valued unit is normalised to string via .value."""

    class FakeUnit:
        value = "minutes"

    class FakeTB:
        unit = FakeUnit()
        interval = 3

    assert resolve_time_budget(FakeTB()) == 180.0


def test_resolve_time_budget_plain_dict():
    tb = {"interval": 10, "unit": "seconds"}
    assert resolve_time_budget(tb) == 10.0


def test_resolve_time_budget_unknown_unit_returns_none(caplog):
    tb = _make_time_budget(interval=1, unit="lightyears")
    result = resolve_time_budget(tb)
    assert result is None
    assert "Unrecognised time_budget unit" in caplog.text


# ---------------------------------------------------------------------------
# project_incomplete_response
# ---------------------------------------------------------------------------


def test_project_incomplete_response_shape():
    resp = project_incomplete_response(interval=5, unit="seconds")
    assert resp["products"] == []
    # min_length=1 on the wire schema — must have at least one entry
    assert len(resp["incomplete"]) >= 1
    item = resp["incomplete"][0]
    assert item["scope"] == "products"
    assert isinstance(item["description"], str) and item["description"]
    # ABSENT, not present-and-null.  ``incomplete[].estimated_wait`` is an object in
    # ``media-buy/get-products-response.json`` with no null arm, and this dict is handed
    # to ``model_validate`` -- where a key set to ``None`` is a stated null the document
    # refuses, not a missing key.  The old assertion was ``"estimated_wait" in item``,
    # which passed on the null and is what let the refusal reach a caller.
    assert "estimated_wait" not in item


def test_project_incomplete_response_contains_budget_info():
    resp = project_incomplete_response(interval=30, unit="minutes")
    description = resp["incomplete"][0]["description"]
    assert "30" in description
    assert "minutes" in description


@pytest.mark.parametrize("limit", [0, -1, True])
def test_sync_executor_admission_rejects_invalid_limits(limit) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        SyncExecutorAdmission(limit)


def test_sync_executor_admission_release_is_bounded() -> None:
    admission = SyncExecutorAdmission(1)
    with pytest.raises(ValueError, match="released too many times"):
        admission.release()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def executor():
    pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="test-tb-")
    yield pool
    pool.shutdown(wait=True)


def _make_platform_with_delay(delay: float):
    """Return a DecisioningPlatform whose get_products sleeps for delay seconds."""

    class _SlowSeller(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="test")

        async def get_products(self, req, ctx):
            await asyncio.sleep(delay)
            return {"products": [{"product_id": "p1", "name": "Product 1"}]}

    return _SlowSeller()


def _make_time_budget(*, interval: int, unit: str):
    """Create a minimal time_budget-like object."""

    class TB:
        pass

    tb = TB()
    tb.interval = interval  # type: ignore[attr-defined]
    tb.unit = unit  # type: ignore[attr-defined]
    return tb


# ---------------------------------------------------------------------------
# get_products shim integration
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_products_timeout_returns_incomplete(executor):
    """1s budget against a 10s adapter returns the incomplete[] shape."""
    handler = PlatformHandler(
        _make_platform_with_delay(10.0),
        executor=executor,
        registry=InMemoryTaskRegistry(),
    )
    req = GetProductsRequest.model_construct(
        account=None,
        time_budget=_make_time_budget(interval=1, unit="seconds"),
    )
    result = await handler.get_products(req, context=ToolContext())

    # Must be dict or model with products=[] and incomplete list
    if hasattr(result, "incomplete"):
        # Pydantic model path
        assert result.incomplete is not None and len(result.incomplete) >= 1
        assert result.products == [] or result.products is None or list(result.products) == []  # type: ignore[union-attr]
    else:
        assert isinstance(result, dict)
        assert result["products"] == []
        assert len(result["incomplete"]) >= 1
        assert result["incomplete"][0]["scope"] == "products"


@pytest.mark.asyncio
async def test_get_products_within_budget_passes_through(executor):
    """Adopter that returns within budget passes response through unchanged."""

    class _FastSeller(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="test")

        async def get_products(self, req, ctx):
            return {"products": [{"product_id": "p1", "name": "Fast Product"}]}

    handler = PlatformHandler(
        _FastSeller(),
        executor=executor,
        registry=InMemoryTaskRegistry(),
    )
    req = GetProductsRequest.model_construct(
        account=None,
        time_budget=_make_time_budget(interval=10, unit="seconds"),
    )
    result = await handler.get_products(req, context=ToolContext())

    products = (
        result.get("products")
        if isinstance(result, dict)
        else list(getattr(result, "products", []))
    )  # type: ignore[union-attr]
    assert len(products) == 1
    pid = products[0].get("product_id") if isinstance(products[0], dict) else products[0].product_id  # type: ignore[union-attr]
    assert pid == "p1"
    # No incomplete key / field when fully resolved
    incomplete = (
        result.get("incomplete")
        if isinstance(result, dict)
        else getattr(result, "incomplete", None)
    )
    assert not incomplete


@pytest.mark.asyncio
async def test_get_products_absent_time_budget_no_deadline(executor):
    """When time_budget is absent, the platform runs to completion with no deadline."""

    class _SlowButUnlimited(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="test")

        async def get_products(self, req, ctx):
            await asyncio.sleep(0.05)  # brief delay — no deadline should fire
            return {"products": [{"product_id": "p2", "name": "Unlimited"}]}

    handler = PlatformHandler(
        _SlowButUnlimited(),
        executor=executor,
        registry=InMemoryTaskRegistry(),
    )
    req = GetProductsRequest.model_construct(account=None, time_budget=None)
    result = await handler.get_products(req, context=ToolContext())
    products = (
        result.get("products")
        if isinstance(result, dict)
        else list(getattr(result, "products", []))
    )  # type: ignore[union-attr]
    assert len(products) == 1


@pytest.mark.asyncio
async def test_get_products_campaign_unit_no_deadline(executor):
    """unit='campaign' must not install a deadline; slow platform runs to completion."""

    class _CampaignSeller(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="test")

        async def get_products(self, req, ctx):
            await asyncio.sleep(0.05)
            return {"products": [{"product_id": "p3", "name": "Campaign Product"}]}

    handler = PlatformHandler(
        _CampaignSeller(),
        executor=executor,
        registry=InMemoryTaskRegistry(),
    )
    req = GetProductsRequest.model_construct(
        account=None,
        time_budget=_make_time_budget(interval=1, unit="campaign"),
    )
    result = await handler.get_products(req, context=ToolContext())
    products = (
        result.get("products")
        if isinstance(result, dict)
        else list(getattr(result, "products", []))
    )  # type: ignore[union-attr]
    assert len(products) == 1


@pytest.mark.asyncio
async def test_sync_timeout_admission_saturates_without_executor_queue_growth(
    executor: ThreadPoolExecutor,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Timed-out threads retain permits; later short-budget calls are not submitted."""
    release = threading.Event()
    two_started = threading.Event()
    calls = 0
    calls_lock = threading.Lock()
    deadline = [0.05]

    class _BlockingSyncSeller(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="test")

        def get_products(self, req, ctx):
            nonlocal calls
            with calls_lock:
                calls += 1
                if calls == 2:
                    two_started.set()
            release.wait(timeout=2.0)
            return {"products": [{"product_id": f"p{calls}", "name": "Recovered"}]}

    monkeypatch.setattr("adcp.decisioning.handler.resolve_time_budget", lambda _value: deadline[0])
    handler = PlatformHandler(
        _BlockingSyncSeller(),
        executor=executor,
        registry=InMemoryTaskRegistry(),
        timed_sync_get_products_limit=2,
    )
    req = GetProductsRequest.model_construct(
        account=None,
        time_budget=_make_time_budget(interval=1, unit="seconds"),
    )

    first_two = [
        asyncio.create_task(handler.get_products(req, context=ToolContext())) for _ in range(2)
    ]
    assert await asyncio.to_thread(two_started.wait, 1.0)
    timed_out = await asyncio.gather(*first_two)
    assert all(getattr(result, "incomplete", None) for result in timed_out)

    # Both permits remain attached to the still-running worker threads. This
    # request exhausts its budget waiting and never reaches executor.submit.
    saturated = await handler.get_products(req, context=ToolContext())
    assert getattr(saturated, "incomplete", None)
    assert calls == 2

    # Once real worker completion callbacks return the permits, admission
    # recovers and a later call executes normally.
    release.set()
    deadline[0] = 0.5
    recovered = await handler.get_products(req, context=ToolContext())
    products = (
        recovered.get("products", [])
        if isinstance(recovered, dict)
        else list(getattr(recovered, "products", []))
    )
    assert len(products) == 1
    assert calls == 3


@pytest.mark.asyncio
@pytest.mark.parametrize("router_kind", ["eager", "lazy"])
async def test_router_sync_timeout_uses_bounded_admission(
    router_kind: str,
    executor: ThreadPoolExecutor,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Eager and lazy async routers must not bypass sync-child admission."""
    release = threading.Event()
    started = threading.Event()
    calls = 0
    deadline = [0.05]

    class _BlockingChild(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="child")

        def get_products(self, req, ctx):
            nonlocal calls
            calls += 1
            started.set()
            release.wait(timeout=2.0)
            return {"products": [{"product_id": f"p{calls}", "name": "Recovered"}]}

    accounts = SingletonAccounts(
        account_id="router",
        metadata_factory=lambda: {"tenant_id": "tenant-a"},
    )
    capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
    if router_kind == "eager":
        platform: DecisioningPlatform = PlatformRouter(
            accounts=accounts,
            platforms={"tenant-a": _BlockingChild()},
            capabilities=capabilities,
        )
    else:
        platform = LazyPlatformRouter(
            accounts=accounts,
            factory=lambda _tenant_id: _BlockingChild(),
            capabilities=capabilities,
        )

    monkeypatch.setattr("adcp.decisioning.handler.resolve_time_budget", lambda _value: deadline[0])
    handler = PlatformHandler(
        platform,
        executor=executor,
        registry=InMemoryTaskRegistry(),
        timed_sync_get_products_limit=1,
    )
    req = GetProductsRequest.model_construct(
        account=None,
        time_budget=_make_time_budget(interval=1, unit="seconds"),
    )

    first = asyncio.create_task(handler.get_products(req, context=ToolContext()))
    assert await asyncio.to_thread(started.wait, 1.0)
    assert getattr(await first, "incomplete", None)

    # The first timed-out child still owns the sole permit, so this request
    # times out waiting for admission and is never submitted.
    assert getattr(await handler.get_products(req, context=ToolContext()), "incomplete", None)
    assert calls == 1

    release.set()
    deadline[0] = 0.5
    recovered = await handler.get_products(req, context=ToolContext())
    products = (
        recovered.get("products", [])
        if isinstance(recovered, dict)
        else list(getattr(recovered, "products", []))
    )
    assert len(products) == 1
    assert calls == 2


@pytest.mark.asyncio
async def test_router_sync_without_deadline_uses_configured_executor() -> None:
    observed_threads: list[str] = []

    class _SyncChild(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="child")

        def get_products(self, req, ctx):
            observed_threads.append(threading.current_thread().name)
            return {"products": []}

    router = PlatformRouter(
        accounts=SingletonAccounts(
            account_id="router",
            metadata_factory=lambda: {"tenant_id": "tenant-a"},
        ),
        platforms={"tenant-a": _SyncChild()},
        capabilities=DecisioningCapabilities(specialisms=["sales-non-guaranteed"]),
    )
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="framework-router-") as pool:
        handler = PlatformHandler(
            router,
            executor=pool,
            registry=InMemoryTaskRegistry(),
        )
        req = GetProductsRequest.model_construct(account=None, time_budget=None)
        await handler.get_products(req, context=ToolContext())

    assert len(observed_threads) == 1
    assert observed_threads[0].startswith("framework-router-")


@pytest.mark.asyncio
async def test_sync_campaign_requests_bypass_deadline_admission() -> None:
    """Campaign-unit semantics remain unlimited by the deadline-only gate."""
    release = threading.Event()
    two_started = threading.Event()
    calls = 0
    calls_lock = threading.Lock()

    class _CampaignSyncSeller(DecisioningPlatform):
        capabilities = DecisioningCapabilities(specialisms=["sales-non-guaranteed"])
        accounts = SingletonAccounts(account_id="test")

        def get_products(self, req, ctx):
            nonlocal calls
            with calls_lock:
                calls += 1
                if calls == 2:
                    two_started.set()
            release.wait(timeout=2.0)
            return {"products": [{"product_id": "campaign", "name": "Campaign"}]}

    with ThreadPoolExecutor(max_workers=2) as campaign_executor:
        handler = PlatformHandler(
            _CampaignSyncSeller(),
            executor=campaign_executor,
            registry=InMemoryTaskRegistry(),
            timed_sync_get_products_limit=1,
        )
        req = GetProductsRequest.model_construct(
            account=None,
            time_budget=_make_time_budget(interval=1, unit="campaign"),
        )
        tasks = [
            asyncio.create_task(handler.get_products(req, context=ToolContext())) for _ in range(2)
        ]
        assert await asyncio.to_thread(two_started.wait, 1.0)
        release.set()
        results = await asyncio.gather(*tasks)

    assert calls == 2
    assert all(
        len(
            result.get("products", [])
            if isinstance(result, dict)
            else list(getattr(result, "products", []))
        )
        == 1
        for result in results
    )


@pytest.mark.asyncio
async def test_get_products_timeout_logs_warning(executor, caplog):
    """A timeout emits a WARNING with budget info."""
    import logging

    handler = PlatformHandler(
        _make_platform_with_delay(10.0),
        executor=executor,
        registry=InMemoryTaskRegistry(),
    )
    req = GetProductsRequest.model_construct(
        account=None,
        time_budget=_make_time_budget(interval=1, unit="seconds"),
    )
    with caplog.at_level(logging.WARNING, logger="adcp.decisioning.handler"):
        await handler.get_products(req, context=ToolContext())
    assert any("timed out" in r.message.lower() for r in caplog.records)


# ---------------------------------------------------------------------------
# Public API importability
# ---------------------------------------------------------------------------


def test_incremental_get_products_importable_from_decisioning():
    from adcp.decisioning import IncrementalGetProducts as ImportedIncrementalGetProducts

    assert ImportedIncrementalGetProducts is IncrementalGetProducts


def test_products_checkpoint_importable_from_decisioning():
    from adcp.decisioning import ProductsCheckpoint as ImportedProductsCheckpoint

    assert ImportedProductsCheckpoint is ProductsCheckpoint


def test_products_checkpoint_accumulates_batches():
    cp = ProductsCheckpoint()
    cp.add_batch({"products": [{"product_id": "a"}]})
    cp.add_batch({"products": [{"product_id": "b"}]})
    assert len(cp.batches) == 2
    assert cp.batches[0]["products"][0]["product_id"] == "a"


def test_incremental_get_products_is_runtime_checkable():
    """Protocol is @runtime_checkable so isinstance works at runtime."""

    class FakeIncremental:
        async def get_products_incremental(self, req, ctx, checkpoint):
            yield {}  # pragma: no cover

    assert isinstance(FakeIncremental(), IncrementalGetProducts)
