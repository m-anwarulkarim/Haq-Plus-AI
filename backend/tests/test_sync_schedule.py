import asyncio
import random
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select, text

from app.db.session import SessionFactory
from app.models import Integration, Tenant
from app.services import sync_scheduler
from app.services.sync_schedule import (
    CLAIM_LEASE,
    MAX_BACKOFF,
    MAX_JITTER,
    jitter_for,
    next_sync_time,
)
from tests.helpers import bearer, integration_body, make_tenant
from tests.helpers_catalog import SHOP_MAPPING, authed, connect_shop

API = "/api/v1/integrations"
NOW = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)


def test_next_sync_is_now_plus_interval_when_healthy() -> None:
    assert next_sync_time(NOW, 30) == NOW + timedelta(minutes=30)
    assert next_sync_time(NOW, 30, jitter=timedelta(seconds=40)) == NOW + timedelta(minutes=30, seconds=40)


def test_failures_back_off_exponentially_up_to_six_hours() -> None:
    delays = [next_sync_time(NOW, 15, failures) - NOW for failures in range(0, 8)]

    assert delays[0] == timedelta(minutes=15)
    assert delays[1] == timedelta(minutes=30) and delays[2] == timedelta(minutes=60)
    assert delays[3] == timedelta(minutes=120) and delays[5] == MAX_BACKOFF
    assert max(delays) == MAX_BACKOFF
    assert next_sync_time(NOW, 15, 999) - NOW == MAX_BACKOFF


def test_backoff_never_goes_below_the_configured_interval() -> None:
    assert next_sync_time(NOW, 1440, 1) - NOW == timedelta(minutes=1440)


def test_jitter_is_small_and_bounded() -> None:
    rng = random.Random(7)  # noqa: S311
    samples = [jitter_for(30, rng) for _ in range(50)]

    assert all(timedelta(0) <= j <= timedelta(minutes=1.5) for j in samples)
    assert jitter_for(1440, random.Random(1)) <= MAX_JITTER  # noqa: S311


async def make_due(tenant_id: uuid.UUID, *, minutes: int | None = 15, due: bool = True) -> None:
    async with SessionFactory() as session:
        integration = Integration(
            tenant_id=tenant_id,
            products_url="https://store.test/products",
            orders_url="https://store.test/orders",
            sync_interval_minutes=minutes,
            next_sync_at=NOW - timedelta(minutes=1) if due else NOW + timedelta(hours=1),
        )
        session.add(integration)
        await session.commit()


async def test_claim_selects_only_due_active_scheduled_integrations(client: AsyncClient) -> None:
    due = await make_tenant("due")
    later = await make_tenant("later")
    manual = await make_tenant("manual")
    suspended = await make_tenant("suspended")
    await make_due(due.tenant.id)
    await make_due(later.tenant.id, due=False)
    await make_due(manual.tenant.id, minutes=None)
    await make_due(suspended.tenant.id)
    async with SessionFactory() as session:
        (await session.get(Tenant, suspended.tenant.id)).is_active = False  # type: ignore[union-attr]
        await session.commit()

    async with SessionFactory() as session:
        claimed = await sync_scheduler.claim_due_tenants(session, NOW)
    async with SessionFactory() as session:
        again = await sync_scheduler.claim_due_tenants(session, NOW)
        lease = await session.scalar(select(Integration.next_sync_at).where(Integration.tenant_id == due.tenant.id))

    assert claimed == [due.tenant.id]
    assert again == []  # claiming pushed next_sync_at forward
    assert lease == NOW + CLAIM_LEASE


async def test_rows_locked_by_another_replica_are_skipped(client: AsyncClient) -> None:
    issued = await make_tenant("busy")
    await make_due(issued.tenant.id)

    async with SessionFactory() as holder:
        await holder.execute(
            select(Integration).where(Integration.tenant_id == issued.tenant.id).with_for_update()
        )
        async with SessionFactory() as other_replica:
            claimed = await sync_scheduler.claim_due_tenants(other_replica, NOW)
        await holder.rollback()
    async with SessionFactory() as after:
        claimed_after = await sync_scheduler.claim_due_tenants(after, NOW)

    assert claimed == [] and claimed_after == [issued.tenant.id]


async def test_run_due_once_limits_concurrency_and_survives_failing_jobs(client: AsyncClient) -> None:
    tenants = [await make_tenant(f"t{i}") for i in range(5)]
    for issued in tenants:
        await make_due(issued.tenant.id)
    running = peak = 0
    seen: list[uuid.UUID] = []

    async def runner(tenant_id: uuid.UUID) -> None:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.02)
        running -= 1
        seen.append(tenant_id)
        if len(seen) == 2:
            raise RuntimeError("boom")

    count = await sync_scheduler.run_due_once(runner=runner, concurrency=2, now=NOW)

    assert count == 5 and len(seen) == 5 and peak == 2


async def test_scheduled_sync_runs_the_sync_and_reschedules(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_shop(client, store, issued)
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, sync_interval_minutes=10), headers=bearer(issued))

    class NoImages:
        async def embed_image(self, data: bytes) -> list[float]:
            raise AssertionError("no images should be fetched")

        async def embed_text(self, text: str) -> list[float]:
            raise AssertionError

    await sync_scheduler.sync_tenant(issued.tenant.id, embedder=NoImages())  # type: ignore[arg-type]
    runs = (await client.get(f"{API}/sync-runs", headers=bearer(issued))).json()
    state = (await client.get(API, headers=bearer(issued))).json()

    assert [(r["trigger"], r["status"]) for r in runs] == [("scheduled", "success")]
    next_at = datetime.fromisoformat(state["next_sync_at"])
    assert timedelta(minutes=9) < next_at - datetime.now(UTC) < timedelta(minutes=13)
    assert state["last_full_sync_at"] is not None and state["sync_failure_count"] == 0


async def test_failures_back_off_and_success_resets(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, sync_interval_minutes=10), headers=bearer(issued))
    store(lambda request: httpx.Response(500))

    await client.post(f"{API}/sync", headers=bearer(issued))
    await client.post(f"{API}/sync", headers=bearer(issued))
    failing = (await client.get(API, headers=bearer(issued))).json()
    store(authed({"data": {"items": [{"id": 1, "name": "A", "price_cents": 100}]}}))
    await client.post(f"{API}/sync", headers=bearer(issued))
    healthy = (await client.get(API, headers=bearer(issued))).json()

    assert failing["sync_failure_count"] == 2
    assert datetime.fromisoformat(failing["next_sync_at"]) - datetime.now(UTC) > timedelta(minutes=38)
    assert healthy["sync_failure_count"] == 0 and healthy["last_sync_error"] is None


async def test_scheduled_sync_failures_are_swallowed(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, sync_interval_minutes=10), headers=bearer(issued))
    store(lambda request: httpx.Response(500))

    await sync_scheduler.sync_tenant(issued.tenant.id)  # must not raise
    await sync_scheduler.sync_tenant(uuid.uuid4())  # unknown tenant: also fine
    runs = (await client.get(f"{API}/sync-runs", headers=bearer(issued))).json()

    assert [r["status"] for r in runs] == ["failed"]


async def test_saving_an_interval_schedules_the_first_sync_and_clearing_removes_it(
    client: AsyncClient, store: Any
) -> None:
    issued = await make_tenant("acme")
    headers = bearer(issued)

    manual = await client.put(API, json=integration_body(), headers=headers)
    scheduled = await client.put(API, json=integration_body(sync_interval_minutes=30), headers=headers)
    first_due = scheduled.json()["next_sync_at"]
    resaved = await client.put(API, json=integration_body(sync_interval_minutes=30), headers=headers)
    cleared = await client.put(API, json=integration_body(), headers=headers)

    assert manual.json()["next_sync_at"] is None and manual.json()["sync_interval_minutes"] is None
    assert first_due is not None and datetime.fromisoformat(first_due) <= datetime.now(UTC) + timedelta(seconds=5)
    assert resaved.json()["next_sync_at"] == first_due  # an unchanged interval keeps its timer
    assert cleared.json()["next_sync_at"] is None


@pytest.mark.parametrize("minutes", [0, 4, 1441, -5])
async def test_interval_bounds_are_enforced(client: AsyncClient, minutes: int) -> None:
    issued = await make_tenant("acme")

    response = await client.put(API, json=integration_body(sync_interval_minutes=minutes), headers=bearer(issued))

    assert response.status_code == 422


async def test_manual_sync_resets_the_timer(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await connect_shop(client, store, issued)
    await client.put(API, json=integration_body(products_mapping=SHOP_MAPPING, sync_interval_minutes=60), headers=bearer(issued))

    await client.post(f"{API}/sync", headers=bearer(issued))
    state = (await client.get(API, headers=bearer(issued))).json()

    assert datetime.fromisoformat(state["next_sync_at"]) - datetime.now(UTC) > timedelta(minutes=55)


def test_scheduler_is_disabled_in_the_test_environment() -> None:
    assert sync_scheduler.start_scheduler() is None


async def test_stop_scheduler_cancels_a_running_loop() -> None:
    task = asyncio.create_task(asyncio.sleep(60))

    await sync_scheduler.stop_scheduler(task)

    assert task.cancelled()
    await sync_scheduler.stop_scheduler(None)


async def test_the_poll_loop_survives_a_failing_poll(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    async def failing(**kwargs: Any) -> int:
        nonlocal calls
        calls += 1
        raise RuntimeError("database down")

    monkeypatch.setattr(sync_scheduler, "run_due_once", failing)
    monkeypatch.setattr(sync_scheduler.get_settings(), "sync_poll_seconds", 0)
    task = asyncio.create_task(sync_scheduler.scheduler_loop())
    for _ in range(50):
        await asyncio.sleep(0.01)
        if calls >= 3:
            break
    await sync_scheduler.stop_scheduler(task)

    assert calls >= 3
    async with SessionFactory() as session:
        await session.execute(text("SELECT 1"))
