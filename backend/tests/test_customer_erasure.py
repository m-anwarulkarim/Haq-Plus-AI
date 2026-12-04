import json
import uuid
from typing import Any

from httpx import AsyncClient
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from sqlalchemy import select, text

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.db.session import SessionFactory
from app.models import AuditLog, Conversation, Order, OrderLookupState
from app.services import order_lookup
from tests.fake_llm import ScriptedChat, say
from tests.helpers import admin, bearer
from tests.helpers_orders import build_world, chat_order, store_order
from tests.test_chat_flow import send
from tests.test_order_lookup import ctx_for

API = "/api/v1"
REF_A = "cust-erase-0000000001"
REF_B = "cust-keep-00000000002"


def erase_url(world: Any) -> str:
    return f"{API}/admin/tenants/{world.tenant_id}/erase-customer-data"


async def pii_columns(order_id: Any) -> dict[str, Any]:
    async with SessionFactory() as session:
        row = (
            await session.execute(
                text(
                    "SELECT customer_name_encrypted, customer_phone_encrypted, customer_email_encrypted, "
                    "shipping_address_encrypted, customer_phone_hash, customer_email_hash, pii_erased_at "
                    "FROM orders WHERE id = :i"
                ),
                {"i": order_id},
            )
        ).mappings().one()
    return dict(row)


def erased(row: dict[str, Any]) -> bool:
    return row["pii_erased_at"] is not None and all(v is None for k, v in row.items() if k != "pii_erased_at")


async def test_erasing_by_phone_wipes_chat_and_store_orders_of_that_customer_only(client: AsyncClient, store: Any, runtime: Any) -> None:
    world = await build_world(client, store)
    mine, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=REF_A, phone="01712345678")
    theirs, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=REF_B, phone="01888000111")
    world.state.feed = [
        store_order("W-1"),  # +8801712345678, the same customer as `mine`
        store_order("W-2", customer={"name": "Other", "phone": "01888000111", "email": "o@x.co"}),
    ]
    await client.post(f"{API}/integrations/orders/sync", headers=bearer(world.issued))

    response = await client.post(erase_url(world), json={"phone": "+880 1712-345678"}, headers=admin())

    assert response.status_code == 200 and response.json()["orders_erased"] == 2
    assert erased(await pii_columns(mine.order_id)) and not erased(await pii_columns(theirs.order_id))
    async with SessionFactory() as session:
        store_rows = {o.external_order_id: o for o in await session.scalars(select(Order).where(Order.source == "store"))}
    assert store_rows["W-1"].pii_erased_at is not None and store_rows["W-1"].customer_phone_encrypted is None
    assert store_rows["W-2"].pii_erased_at is None and store_rows["W-2"].customer_phone_encrypted is not None
    assert str(store_rows["W-1"].total) == "900.00"  # the sale record remains


async def test_erasing_by_email_and_by_customer_ref(client: AsyncClient, store: Any, runtime: Any) -> None:
    world = await build_world(client, store)
    world.state.feed = [store_order("W-1"), store_order("W-2", customer={"name": "O", "phone": "01888000111", "email": "o@x.co"})]
    await client.post(f"{API}/integrations/orders/sync", headers=bearer(world.issued))
    mine, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=REF_A)
    keep, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=REF_B)

    by_email = await client.post(erase_url(world), json={"email": "RAHIM@example.com"}, headers=admin())
    by_ref = await client.post(erase_url(world), json={"customer_ref": REF_A}, headers=admin())
    missing = await client.post(erase_url(world), json={"customer_ref": "cust-nobody-0000000000"}, headers=admin())

    assert by_email.json()["orders_erased"] == 1 and by_ref.json()["orders_erased"] == 1 and missing.json()["orders_erased"] == 0
    assert erased(await pii_columns(mine.order_id)) and not erased(await pii_columns(keep.order_id))
    async with SessionFactory() as session:
        other = await session.scalar(select(Order).where(Order.external_order_id == "W-2"))
    assert other.customer_phone_encrypted is not None  # type: ignore[union-attr]


async def test_erasure_is_scoped_to_the_tenant(client: AsyncClient, store: Any, runtime: Any) -> None:
    first = await build_world(client, store, "acme")
    second = await build_world(client, store, "globex")
    a, _, _ = await chat_order(first.tenant_id, first.product_id(), customer_ref=REF_A)
    b, _, _ = await chat_order(second.tenant_id, second.product_id(), customer_ref=REF_A)

    response = await client.post(erase_url(first), json={"phone": "01712345678"}, headers=admin())

    assert response.json()["orders_erased"] == 1
    assert erased(await pii_columns(a.order_id)) and not erased(await pii_columns(b.order_id))


async def test_erasure_forgets_the_verified_state_and_lookup_cannot_find_the_order_any_more(client: AsyncClient, store: Any, runtime: Any) -> None:
    world = await build_world(client, store)
    placed, _, conversation_id = await chat_order(world.tenant_id, world.product_id(), customer_ref=REF_A)
    ctx = await ctx_for(world)
    await order_lookup.lookup_order(ctx, str(placed.order_id)[:8], phone="01712345678")  # verified
    async with SessionFactory() as session:
        session.add(OrderLookupState(tenant_id=world.tenant_id, conversation_id=conversation_id, failed_attempts=2))
        await session.commit()

    await client.post(erase_url(world), json={"phone": "01712345678"}, headers=admin())

    again = await order_lookup.lookup_order(await ctx_for(world), str(placed.order_id)[:8], phone="01712345678")
    assert again == order_lookup.NOT_MATCHED
    async with SessionFactory() as session:
        assert await session.get(OrderLookupState, (world.tenant_id, conversation_id)) is None
        assert await session.get(OrderLookupState, (world.tenant_id, ctx.conversation_id)) is not None  # other conversation


async def test_erasure_deletes_checkpoints_and_memories_of_the_customer(client: AsyncClient, store: Any) -> None:
    from app.main import app

    world = await build_world(client, store)
    memory = InMemoryStore()
    runtime = ChatRuntime(
        checkpointer=InMemorySaver(), store=memory, _llm=ScriptedChat(script=[say("Hello!"), say("Hi again")])
    )
    app.dependency_overrides[get_chat_runtime] = lambda: runtime
    first = await send(client, world.issued, "hello", customer_ref=REF_A)
    other = await send(client, world.issued, "hello", customer_ref=REF_B)
    mine_id, other_id = first.json()["conversation_id"], other.json()["conversation_id"]
    await memory.aput(("memories", str(world.tenant_id), REF_A), "m1", {"content": "likes red"})
    await memory.aput(("memories", str(world.tenant_id), REF_B), "m2", {"content": "likes blue"})
    await chat_order(world.tenant_id, world.product_id(), customer_ref=REF_A)

    def config(conversation_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": f"{world.tenant_id}:{conversation_id}"}}

    assert await runtime.checkpointer.aget_tuple(config(mine_id)) is not None

    response = await client.post(erase_url(world), json={"customer_ref": REF_A}, headers=admin())

    body = response.json()
    assert body["orders_erased"] == 1 and body["memories_removed"] == 1 and body["conversations_cleared"] >= 1
    assert await runtime.checkpointer.aget_tuple(config(mine_id)) is None
    assert await runtime.checkpointer.aget_tuple(config(other_id)) is not None
    assert await memory.asearch(("memories", str(world.tenant_id), REF_A)) == []
    assert len(await memory.asearch(("memories", str(world.tenant_id), REF_B))) == 1
    async with SessionFactory() as session:
        assert await session.scalar(select(Conversation.id).where(Conversation.id == uuid.UUID(mine_id))) is not None


async def test_erasure_is_audited_without_the_identifier(client: AsyncClient, store: Any, runtime: Any) -> None:
    world = await build_world(client, store)
    await chat_order(world.tenant_id, world.product_id())

    await client.post(erase_url(world), json={"phone": "01712345678"}, headers=admin())

    async with SessionFactory() as session:
        (log,) = list(await session.scalars(select(AuditLog).where(AuditLog.action == "customer.erase")))
    assert log.tenant_id == world.tenant_id and log.details == {"by": "phone", "orders": 1, "conversations": 1}
    assert "01712345678" not in json.dumps([log.summary, log.details, log.entity_id])


async def test_erasure_requests_are_validated_and_admin_only(client: AsyncClient, store: Any, runtime: Any) -> None:
    world = await build_world(client, store)

    nothing = await client.post(erase_url(world), json={}, headers=admin())
    two = await client.post(erase_url(world), json={"phone": "01712345678", "email": "a@b.co"}, headers=admin())
    bad_phone = await client.post(erase_url(world), json={"phone": "abcdef"}, headers=admin())
    bad_email = await client.post(erase_url(world), json={"email": "not-an-email"}, headers=admin())
    store_ref = await client.post(erase_url(world), json={"customer_ref": "store"}, headers=admin())
    tenant_key = await client.post(erase_url(world), json={"phone": "01712345678"}, headers=bearer(world.issued))
    unknown = await client.post(f"{API}/admin/tenants/{uuid.UUID(int=3)}/erase-customer-data", json={"phone": "01712345678"}, headers=admin())

    assert [r.status_code for r in (nothing, two, bad_phone, bad_email, store_ref, tenant_key, unknown)] == [422, 422, 422, 422, 422, 401, 404]
