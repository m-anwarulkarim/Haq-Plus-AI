import asyncio
import uuid
from typing import Any

import httpx
from httpx import AsyncClient
from sqlalchemy import func, select

from app.db.session import SessionFactory
from app.models import SyncRun
from app.services import sync_scheduler
from app.services.sync_lock import SyncAlreadyRunningError, lock_key, tenant_sync_lock
from tests.helpers import admin, bearer, make_tenant
from tests.helpers_catalog import shop_payload
from tests.helpers_orders import FEED_PATH, connect_store, feed, store_order

API = "/api/v1/integrations"


class GatedStore:
    """A store whose product feed blocks until released, so syncs can overlap."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.calls = 0

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == FEED_PATH:
            return httpx.Response(200, json=feed(store_order("A-1")))
        if request.url.path != "/products":
            return httpx.Response(404)  # product images fetched by background indexing
        self.calls += 1
        self.entered.set()
        await self.release.wait()
        return httpx.Response(200, json=shop_payload())


async def start_blocked_sync(client: AsyncClient, store: Any, issued: Any) -> tuple[GatedStore, asyncio.Task[httpx.Response]]:
    gate = GatedStore()
    await connect_store(client, store, issued, gate)
    task = asyncio.create_task(client.post(f"{API}/sync", headers=bearer(issued)))
    await asyncio.wait_for(gate.entered.wait(), 5)
    return gate, task


async def test_a_second_concurrent_manual_sync_gets_409(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    gate, running = await start_blocked_sync(client, store, issued)

    second = await client.post(f"{API}/sync", headers=bearer(issued))
    gate.release.set()
    first = await running
    after = await client.post(f"{API}/sync", headers=bearer(issued))

    assert second.status_code == 409 and second.json()["detail"] == "A sync is already running"
    assert first.status_code == 200 and after.status_code == 200
    assert gate.calls == 2  # the refused sync never reached the store


async def test_admin_sync_is_refused_while_one_runs(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    gate, running = await start_blocked_sync(client, store, issued)

    refused = await client.post(f"/api/v1/admin/tenants/{issued.tenant.id}/integration/sync", headers=admin())
    gate.release.set()
    await running

    assert refused.status_code == 409


async def test_the_lock_is_per_tenant_and_per_kind(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("globex")
    gate, running = await start_blocked_sync(client, store, acme)
    await connect_store(client, store, other)  # replaces the installed store; acme's task keeps its own
    gate.release.set()
    await running

    async with tenant_sync_lock(acme.tenant.id, "products"):
        async with tenant_sync_lock(other.tenant.id, "products"), tenant_sync_lock(acme.tenant.id, "orders"):
            pass
        try:
            async with tenant_sync_lock(acme.tenant.id, "products"):
                raise AssertionError("second holder must not get the lock")
        except SyncAlreadyRunningError:
            pass
    async with tenant_sync_lock(acme.tenant.id, "products"):  # released afterwards
        pass
    assert lock_key(acme.tenant.id, "products") != lock_key(acme.tenant.id, "orders")
    assert lock_key(uuid.UUID(int=1), "products") != lock_key(uuid.UUID(int=2), "products")


async def test_the_lock_is_released_when_a_sync_fails(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_store(client, store, issued, lambda request: httpx.Response(500))

    failed = await client.post(f"{API}/sync", headers=bearer(issued))
    async with tenant_sync_lock(issued.tenant.id, "products"):
        pass

    assert failed.status_code == 502


async def test_the_scheduler_skips_a_tenant_whose_sync_is_running(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    gate, running = await start_blocked_sync(client, store, issued)

    await sync_scheduler.sync_tenant(issued.tenant.id)
    gate.release.set()
    await running

    assert gate.calls == 1
    async with SessionFactory() as session:
        runs = await session.scalar(select(func.count()).select_from(SyncRun).where(SyncRun.trigger == "scheduled"))
    assert runs == 0


async def test_a_second_concurrent_orders_sync_gets_409(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    entered, release = asyncio.Event(), asyncio.Event()

    async def slow_feed(request: httpx.Request) -> httpx.Response:
        entered.set()
        await release.wait()
        return httpx.Response(200, json=feed(store_order("A-1")))

    await connect_store(client, store, issued, slow_feed)
    running = asyncio.create_task(client.post(f"{API}/orders/sync", headers=bearer(issued)))
    await asyncio.wait_for(entered.wait(), 5)

    second = await client.post(f"{API}/orders/sync", headers=bearer(issued))
    release.set()
    first = await running

    assert second.status_code == 409 and first.status_code == 200
