import json
import uuid
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import select

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import SessionFactory
from app.models import Conversation, Order
from tests.fake_llm import ScriptedChat, call, say
from tests.helpers import bearer, catalog, integration_body, make_tenant, storefront

CUSTOMER = {"customer_ref": "cust-0001-abcdefgh"}
DETAILS = {"customer_name": "Rahim", "phone": "01712345678", "address": "House 1, Road 2, Dhaka"}


async def seed_store(client: AsyncClient, store: Any, issued: Any, orders: list[httpx.Request] | None = None) -> dict[str, str]:
    """Connects a fake store with two products and returns {external_id: product uuid}."""
    products = catalog({"id": "a", "title": "Red T-Shirt", "cost": 450}, {"id": "b", "title": "Blue Cap", "cost": 250})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            if orders is not None:
                orders.append(request)
            return httpx.Response(200, json={"order_id": "S-1"})
        return products(request)

    store(handler)
    await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(issued))
    await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    listed = await client.get("/api/v1/products", headers=bearer(issued))
    return {p["external_id"]: p["id"] for p in listed.json()}


async def send(client: AsyncClient, issued: Any, message: str, conversation_id: str | None = None, **extra: Any) -> httpx.Response:
    body = {"message": message, **CUSTOMER, **extra}
    if conversation_id:
        body["conversation_id"] = conversation_id
    return await client.post("/api/v1/chat", json=body, headers=storefront(issued))


def tool_messages(llm: ScriptedChat, call_index: int) -> list[str]:
    return [str(m.content) for m in llm.seen[call_index] if isinstance(m, ToolMessage)]


async def test_customer_can_search_propose_confirm_and_order_reaches_the_store(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    issued = await make_tenant("acme")
    orders: list[httpx.Request] = []
    ids = await seed_store(client, store, issued, orders)
    llm = use_script(
        [
            call("search_products", {"query": "red"}),
            say("We have a Red T-Shirt for 450."),
            call("propose_order", {"items": [{"product_id": ids["a"], "quantity": 2}], **DETAILS}),
            say("2 x Red T-Shirt, total 900. Confirm?"),
            call("confirm_order", {}),
            say("Done! Your order is placed."),
        ]
    )

    first = await send(client, issued, "I want a red t-shirt")
    conversation_id = first.json()["conversation_id"]
    await send(client, issued, "2 please, Rahim 01712345678, House 1, Road 2, Dhaka", conversation_id)
    final = await send(client, issued, "yes", conversation_id)

    assert final.status_code == 200
    body = final.json()
    assert body["reply"] == "Done! Your order is placed."
    assert body["order"]["status"] == "confirmed" and body["order"]["total"] == "900.00"
    assert "Red T-Shirt" in tool_messages(llm, 1)[0]
    assert "Total: 900.00 BDT" in tool_messages(llm, 3)[-1]

    async with SessionFactory() as session:
        order = (await session.scalars(select(Order))).one()
        conversation = await session.get(Conversation, uuid.UUID(conversation_id))
    assert order.status == "confirmed" and order.external_order_id == "S-1"
    assert conversation is not None and conversation.order_id == order.id and conversation.message_count == 6

    pushed = json.loads(orders[0].content)
    assert pushed["items"] == [{"product_id": "a", "name": "Red T-Shirt", "quantity": 2, "unit_price": "450.00"}]
    assert pushed["reference"] == str(order.id) and orders[0].headers["idempotency-key"] == str(order.id)


async def test_model_cannot_set_prices_or_use_other_tenants_products(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    acme = await make_tenant("acme")
    rival = await make_tenant("rival")
    await seed_store(client, store, acme)
    rival_ids = await seed_store(client, store, rival)
    llm = use_script(
        [
            call("propose_order", {"items": [{"product_id": rival_ids["a"], "quantity": 1}], **DETAILS}),
            say("Sorry, that product is unavailable."),
            call("propose_order", {"items": [{"product_id": "not-a-uuid", "quantity": 1}], **DETAILS}),
            say("Sorry."),
        ]
    )

    await send(client, acme, "buy rival's shirt")
    await send(client, acme, "buy garbage")

    assert tool_messages(llm, 1)[0].startswith("Invalid order: Product not available")
    assert tool_messages(llm, 3)[-1].startswith("Invalid order: Unknown product id")
    async with SessionFactory() as session:
        assert (await session.scalars(select(Order))).all() == []


async def test_confirm_without_a_proposal_places_nothing(client: AsyncClient, store: Any, use_script: Any) -> None:
    issued = await make_tenant("acme")
    await seed_store(client, store, issued)
    llm = use_script([call("confirm_order", {}), say("Please tell me what you want first.")])

    response = await send(client, issued, "yes")

    assert response.status_code == 200 and response.json()["order"] is None
    assert "No order is awaiting confirmation" in tool_messages(llm, 1)[0]
    async with SessionFactory() as session:
        assert (await session.scalars(select(Order))).all() == []


async def test_invalid_phone_is_rejected_before_any_order_exists(client: AsyncClient, store: Any, use_script: Any) -> None:
    issued = await make_tenant("acme")
    ids = await seed_store(client, store, issued)
    llm = use_script(
        [
            call("propose_order", {"items": [{"product_id": ids["a"], "quantity": 1}], **{**DETAILS, "phone": "abc"}}),
            say("Could you re-check your phone number?"),
        ]
    )

    await send(client, issued, "order")

    assert "Phone number looks invalid" in tool_messages(llm, 1)[0]


async def test_order_is_recorded_as_failed_when_store_rejects_it(client: AsyncClient, store: Any, use_script: Any) -> None:
    issued = await make_tenant("acme")
    products = catalog({"id": "a", "title": "Red T-Shirt", "cost": 450})
    store(lambda request: products(request) if request.method == "GET" else httpx.Response(500))
    await client.put("/api/v1/integrations", json=integration_body(), headers=bearer(issued))
    await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    product_id = (await client.get("/api/v1/products", headers=bearer(issued))).json()[0]["id"]
    use_script(
        [
            call("propose_order", {"items": [{"product_id": product_id, "quantity": 1}], **DETAILS}),
            say("Confirm?"),
            call("confirm_order", {}),
            say("The store will follow up."),
        ]
    )

    first = await send(client, issued, "order")
    final = await send(client, issued, "yes", first.json()["conversation_id"])

    assert final.json()["order"]["status"] == "failed"
    async with SessionFactory() as session:
        order = (await session.scalars(select(Order))).one()
    assert order.status == "failed" and order.failure_reason


async def test_chat_requires_a_public_key_and_validates_input(client: AsyncClient, use_script: Any) -> None:
    issued = await make_tenant("acme")
    use_script([say("hi")])

    too_short = await send(client, issued, "hi", customer_ref="short")
    assert too_short.status_code == 422

    no_key = await client.post("/api/v1/chat", json={"message": "hi", **CUSTOMER})
    secret_as_public = await client.post(
        "/api/v1/chat", json={"message": "hi", **CUSTOMER}, headers={"X-Public-Key": issued.secret_key}
    )
    bad_ref = await send(client, issued, "hi", customer_ref="bad ref!")
    empty = await send(client, issued, "   ")

    assert no_key.status_code == 401 and secret_as_public.status_code == 401
    assert bad_ref.status_code == 422 and empty.status_code == 422


async def test_conversations_are_private_to_their_tenant_and_customer(client: AsyncClient, use_script: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    use_script([say("hello"), say("x"), say("y")])
    conversation_id = (await send(client, acme, "hi")).json()["conversation_id"]

    other_tenant = await send(client, other, "hi", conversation_id)
    other_customer = await send(client, acme, "hi", conversation_id, customer_ref="someone-else-0000-xyz")

    assert other_tenant.status_code == 404 and other_customer.status_code == 404


async def test_returns_503_when_no_llm_is_configured(client: AsyncClient) -> None:
    from app.main import app

    issued = await make_tenant("acme")
    app.dependency_overrides[get_chat_runtime] = lambda: ChatRuntime(checkpointer=InMemorySaver(), store=None)

    response = await send(client, issued, "hi")

    assert response.status_code == 503


async def test_chat_is_rate_limited_per_key(client: AsyncClient, use_script: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    issued = await make_tenant("acme")
    use_script([say("1"), say("2"), say("3")])
    limiter = SlidingWindowLimiter(limit=2)
    monkeypatch.setattr("app.api.deps.get_storefront_limiter", lambda: limiter)

    statuses = [(await send(client, issued, "hi")).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]
