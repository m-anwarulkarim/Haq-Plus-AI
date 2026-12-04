import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
from httpx import AsyncClient
from sqlalchemy import select, text

from app.db.session import SessionFactory
from app.models import Conversation, Order
from app.services.order_service import build_proposal, place_order
from tests.helpers import make_tenant
from tests.test_chat_flow import seed_store


async def prepare(client: AsyncClient, store: Any, posts: list[httpx.Request]) -> dict[str, Any]:
    issued = await make_tenant("acme")
    ids = await seed_store(client, store, issued, posts)
    async with SessionFactory() as session:
        conversation = Conversation(tenant_id=issued.tenant.id, customer_ref="cust-1")
        session.add(conversation)
        await session.commit()
        proposal = await build_proposal(
            session, issued.tenant.id, [(ids["a"], 2)], "Rahim", "01712345678", "Dhaka"
        )
    return {"tenant_id": issued.tenant.id, "conversation_id": conversation.id, "proposal": proposal}


async def place(ctx: dict[str, Any]):
    async with SessionFactory() as session:
        return await place_order(
            session,
            tenant_id=ctx["tenant_id"],
            conversation_id=ctx["conversation_id"],
            customer_ref="cust-1",
            proposal=ctx["proposal"],
        )


async def order_rows() -> list[Order]:
    async with SessionFactory() as session:
        return list(await session.scalars(select(Order)))


async def insert_pending(ctx: dict[str, Any], age: timedelta) -> None:
    async with SessionFactory() as session:
        session.add(
            Order(
                id=uuid.UUID(ctx["proposal"]["order_id"]),
                tenant_id=ctx["tenant_id"],
                customer_ref="cust-1",
                status="pending",
                total=Decimal("900.00"),
                currency="BDT",
                created_at=datetime.now(UTC) - age,
            )
        )
        await session.commit()


async def test_concurrent_confirms_create_and_push_the_order_exactly_once(
    client: AsyncClient, store: Any
) -> None:
    posts: list[httpx.Request] = []
    ctx = await prepare(client, store, posts)

    first, second = await asyncio.gather(place(ctx), place(ctx))

    assert first.reference == second.reference
    assert len(await order_rows()) == 1 and len(posts) == 1
    assert "confirmed" in {first.status, second.status}


async def test_replaying_a_confirmed_order_does_not_push_again(client: AsyncClient, store: Any) -> None:
    posts: list[httpx.Request] = []
    ctx = await prepare(client, store, posts)

    await place(ctx)
    replay = await place(ctx)

    assert replay.status == "confirmed" and len(posts) == 1


async def test_stale_pending_order_is_retried_with_the_same_idempotency_key(
    client: AsyncClient, store: Any
) -> None:
    posts: list[httpx.Request] = []
    ctx = await prepare(client, store, posts)
    await insert_pending(ctx, age=timedelta(minutes=5))

    placed = await place(ctx)

    assert placed.status == "confirmed"
    assert [r.headers["idempotency-key"] for r in posts] == [ctx["proposal"]["order_id"]]


async def test_fresh_pending_order_is_left_to_the_request_that_created_it(
    client: AsyncClient, store: Any
) -> None:
    posts: list[httpx.Request] = []
    ctx = await prepare(client, store, posts)
    await insert_pending(ctx, age=timedelta(seconds=1))

    placed = await place(ctx)

    assert placed.status == "pending" and posts == []


async def test_unexpected_push_error_marks_the_order_failed_instead_of_leaving_it_pending(
    client: AsyncClient, store: Any
) -> None:
    ctx = await prepare(client, store, [])
    async with SessionFactory() as session:
        await session.execute(text("UPDATE integrations SET auth_token_encrypted = 'not-a-fernet-token'"))
        await session.commit()

    placed = await place(ctx)

    assert placed.status == "failed"
    assert placed.failure_reason == "Unexpected error while contacting the store"
    assert [o.status for o in await order_rows()] == ["failed"]


async def test_order_without_connected_store_is_recorded_as_failed(client: AsyncClient, store: Any) -> None:
    ctx = await prepare(client, store, [])
    async with SessionFactory() as session:
        await session.execute(text("DELETE FROM integrations"))
        await session.commit()

    placed = await place(ctx)

    assert placed.status == "failed" and "not connected" in (placed.failure_reason or "")
