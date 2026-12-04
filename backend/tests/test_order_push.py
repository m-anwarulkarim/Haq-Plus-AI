import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select, text

from app.db.session import SessionFactory
from app.integrations.client import rejection_reason, sanitize_reason
from app.models import AuditLog, Integration, Order, Tenant
from app.services import order_push
from tests.helpers import admin, bearer, make_tenant
from tests.helpers_orders import World, build_world, chat_order

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)


def reply(code: int, body: Any = None) -> Any:
    return lambda request: httpx.Response(code, json=body) if body is not None else httpx.Response(code)


async def load_order(order_id: Any) -> Order:
    async with SessionFactory() as session:
        return await session.scalar(select(Order).where(Order.id == order_id))  # type: ignore[return-value]


async def place(world: World) -> Any:
    placed, _, _ = await chat_order(world.tenant_id, world.product_id())
    return placed


# --- classification ---------------------------------------------------------------------------


@pytest.mark.parametrize("key", ["message", "error", "detail", "reason"])
async def test_a_4xx_reason_is_stored_and_the_failure_is_permanent(client: AsyncClient, store: Any, key: str) -> None:
    world = await build_world(client, store)
    world.state.push = reply(422, {key: "Delivery area not served"})

    placed = await place(world)

    order = await load_order(placed.order_id)
    assert placed.status == "failed"
    assert order.failure_reason == "Store rejected the order (HTTP 422): Delivery area not served"
    assert (order.failure_kind, order.push_attempts, order.next_push_at) == ("permanent", 1, None)
    assert len(world.state.pushes) == 1  # a 4xx is never repeated inside the push


async def test_a_4xx_without_a_readable_body_still_fails_permanently(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = lambda request: httpx.Response(400, text="<html>Bad</html>")

    order = await load_order((await place(world)).order_id)

    assert order.failure_reason == "Store rejected the order (HTTP 400)" and order.failure_kind == "permanent"


@pytest.mark.parametrize("code", [500, 502, 503, 408, 429])
async def test_5xx_and_throttling_are_retryable_with_the_first_backoff(client: AsyncClient, store: Any, code: int) -> None:
    world = await build_world(client, store)
    world.state.push = reply(code, {"message": "busy"})

    before = datetime.now(UTC)
    order = await load_order((await place(world)).order_id)

    assert order.status == "failed" and order.failure_kind == "retryable" and order.push_attempts == 1
    assert order.failure_reason and f"HTTP {code}" in order.failure_reason
    assert before + timedelta(seconds=55) < order.next_push_at < before + timedelta(minutes=2)


async def test_timeouts_are_retryable(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)

    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    world.state.push = timeout

    order = await load_order((await place(world)).order_id)

    assert order.failure_kind == "retryable" and "ReadTimeout" in (order.failure_reason or "")


async def test_success_records_one_attempt_and_no_retry(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)

    order = await load_order((await place(world)).order_id)

    assert (order.status, order.failure_kind, order.push_attempts, order.next_push_at) == ("confirmed", None, 1, None)


def test_rejection_reason_is_plain_short_text() -> None:
    assert rejection_reason({"message": "  Out   of\nstock \x00 "}) == "Out of stock"
    assert rejection_reason({"error": {"nested": "x"}, "detail": "d"}) == "d"
    assert rejection_reason({"message": "<b>bold</b> <script>alert(1)</script>"}) == "bold alert(1)"
    assert rejection_reason({"message": "a" * 1000}) == "a" * 300
    assert rejection_reason(["not", "a", "dict"]) is None and sanitize_reason(5) is None
    assert rejection_reason({"message": "   "}) is None


def test_retry_delays_follow_the_schedule_and_stop() -> None:
    waits = [order_push.retry_delay(n) for n in range(0, 8)]

    assert waits == [
        None, timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30),
        timedelta(hours=2), timedelta(hours=6), None, None,
    ]  # fmt: skip


# --- automatic retries ------------------------------------------------------------------------


async def test_due_retryable_orders_are_retried_with_the_same_idempotency_key(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(503)
    placed = await place(world)
    world.state.push = reply(200, {"order_id": "S-77"})

    not_yet = await order_push.retry_due_once(now=datetime.now(UTC))
    attempted = await order_push.retry_due_once(now=datetime.now(UTC) + timedelta(minutes=2))

    order = await load_order(placed.order_id)
    assert (not_yet, attempted) == (0, 1)
    assert (order.status, order.external_order_id, order.push_attempts) == ("confirmed", "S-77", 2)
    assert (order.failure_reason, order.failure_kind, order.next_push_at) == (None, None, None)
    keys = {r.headers["idempotency-key"] for r in world.state.pushes}
    assert keys == {str(placed.order_id)} and len(world.state.pushes) == 4  # 3 inner attempts + 1 retry


async def test_the_retried_payload_matches_the_original(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(503)
    await place(world)
    world.state.push = reply(200, {"order_id": "S-1"})

    await order_push.retry_due_once(now=datetime.now(UTC) + timedelta(minutes=2))

    first, last = json.loads(world.state.pushes[0].content), json.loads(world.state.pushes[-1].content)
    assert first == last and first["customer"]["phone"] == "01712345678"


async def test_permanent_failures_are_never_retried_automatically(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(422, {"message": "no"})
    await place(world)
    sent = len(world.state.pushes)

    attempted = await order_push.retry_due_once(now=datetime.now(UTC) + timedelta(days=30))

    assert attempted == 0 and len(world.state.pushes) == sent


async def test_retries_stop_after_the_last_scheduled_attempt(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(503)
    placed = await place(world)

    rounds = [await order_push.retry_due_once(now=datetime.now(UTC) + timedelta(days=n)) for n in range(1, 9)]

    order = await load_order(placed.order_id)
    assert rounds == [1, 1, 1, 1, 1, 0, 0, 0]
    assert (order.status, order.push_attempts, order.next_push_at) == ("failed", 6, None)


async def test_suspended_tenants_and_removed_integrations_are_skipped(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    other = await build_world(client, store, "globex")
    world.state.push = reply(503)
    other.state.push = reply(503)
    await place(world)
    await place(other)
    world.state.push = other.state.push = reply(200, {"order_id": "S-2"})
    later = datetime.now(UTC) + timedelta(hours=1)
    async with SessionFactory() as session:
        (await session.get(Tenant, world.tenant_id)).is_active = False  # type: ignore[union-attr]
        integration = await session.scalar(select(Integration).where(Integration.tenant_id == other.tenant_id))
        await session.delete(integration)
        await session.commit()

    attempted = await order_push.retry_due_once(now=later)

    assert attempted == 0
    async with SessionFactory() as session:
        statuses = {o.status for o in await session.scalars(select(Order))}
    assert statuses == {"failed"}


async def test_two_workers_never_retry_the_same_order_twice(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(503)
    await place(world)
    world.state.push = reply(200, {"order_id": "S-1"})
    sent = len(world.state.pushes)

    results = await asyncio.gather(*(order_push.retry_due_once(now=datetime.now(UTC) + timedelta(hours=1)) for _ in range(3)))

    assert sum(results) == 1 and len(world.state.pushes) == sent + 1


async def test_a_crashed_retry_is_picked_up_again_after_its_lease(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(503)
    placed = await place(world)
    async with SessionFactory() as session:  # a worker claimed it and died mid-push
        await session.execute(
            text("UPDATE orders SET status='pending', next_push_at = now() - interval '1 minute' WHERE id = :id"),
            {"id": placed.order_id},
        )
        await session.commit()
    world.state.push = reply(200, {"order_id": "S-3"})

    attempted = await order_push.retry_due_once(now=datetime.now(UTC))

    assert attempted == 1 and (await load_order(placed.order_id)).status == "confirmed"


async def test_erased_customer_data_makes_the_retry_permanent(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(503)
    placed = await place(world)
    async with SessionFactory() as session:
        await session.execute(text("UPDATE orders SET customer_phone_encrypted = NULL, customer_name_encrypted = NULL"))
        await session.commit()

    await order_push.retry_due_once(now=datetime.now(UTC) + timedelta(hours=1))

    order = await load_order(placed.order_id)
    assert (order.failure_kind, order.next_push_at) == ("permanent", None)
    assert "cannot be re-sent" in (order.failure_reason or "")


# --- manual retry -----------------------------------------------------------------------------


async def test_tenant_can_retry_a_failed_order_and_the_conversation_is_untouched(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(422, {"message": "closed"})
    placed, _, conversation_id = await chat_order(world.tenant_id, world.product_id())
    world.state.push = reply(200, {"order_id": "S-9"})

    response = await client.post(f"/api/v1/orders/{placed.order_id}/retry-push", headers=bearer(world.issued))

    body = response.json()
    assert response.status_code == 200
    assert (body["status"], body["external_order_id"], body["push_attempts"], body["failure_kind"]) == ("confirmed", "S-9", 2, None)
    assert body["failure_reason"] is None and body["items"][0]["product_name"] == "Red T-Shirt"
    async with SessionFactory() as session:
        from app.models import Conversation

        assert (await session.get(Conversation, conversation_id)).order_id == placed.order_id  # type: ignore[union-attr]


async def test_manual_retry_is_only_for_failed_orders_of_the_callers_tenant(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    other = await make_tenant("globex")
    placed = await place(world)  # confirmed

    confirmed = await client.post(f"/api/v1/orders/{placed.order_id}/retry-push", headers=bearer(world.issued))
    foreign = await client.post(f"/api/v1/orders/{placed.order_id}/retry-push", headers=bearer(other))
    missing = await client.post(f"/api/v1/orders/{uuid.UUID(int=5)}/retry-push", headers=bearer(world.issued))

    assert (confirmed.status_code, foreign.status_code, missing.status_code) == (409, 404, 404)


async def test_a_failing_manual_retry_leaves_the_order_failed_and_counts_the_attempt(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(503)
    placed = await place(world)

    response = await client.post(f"/api/v1/orders/{placed.order_id}/retry-push", headers=bearer(world.issued))

    body = response.json()
    assert response.status_code == 200 and body["status"] == "failed" and body["push_attempts"] == 2
    assert body["failure_kind"] == "retryable" and body["next_push_at"]


async def test_admin_retry_is_audited(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)
    world.state.push = reply(422, {"message": "closed"})
    placed = await place(world)
    world.state.push = reply(200, {"order_id": "S-5"})

    response = await client.post(f"/api/v1/admin/orders/{placed.order_id}/retry-push", headers=admin())
    again = await client.post(f"/api/v1/admin/orders/{placed.order_id}/retry-push", headers=admin())

    assert response.status_code == 200 and response.json()["status"] == "confirmed" and again.status_code == 409
    async with SessionFactory() as session:
        logs = list(await session.scalars(select(AuditLog).where(AuditLog.action == "order.retry_push")))
    assert len(logs) == 1 and logs[0].tenant_id == world.tenant_id and logs[0].details["result"] == "confirmed"
