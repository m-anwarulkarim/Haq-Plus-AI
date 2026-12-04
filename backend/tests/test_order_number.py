"""Customers are told the store's own order number, not HaqPlus' internal reference."""

import json
from typing import Any

from httpx import AsyncClient

from app.agents import nodes
from app.services import order_service
from tests.fake_llm import call, say
from tests.helpers_orders import build_world
from tests.test_chat_flow import DETAILS, send, tool_messages


async def order_through_chat(client: AsyncClient, store: Any, use_script: Any) -> tuple[Any, Any, Any]:
    world = await build_world(client, store)
    item = [{"product_id": world.product_id(), "quantity": 2}]
    llm = use_script(
        [
            call("propose_order", {"items": item, **DETAILS}),
            say("Confirm?"),
            call("confirm_order", {}),
            say("Your order is placed"),
            call("lookup_order", {"order_reference": "S-1"}, "call-2"),
            say("Found it"),
        ]
    )
    first = await send(client, world.issued, "order")
    placed = await send(client, world.issued, "yes", first.json()["conversation_id"])
    return world, llm, placed


async def test_the_chat_response_and_tool_result_carry_the_store_order_number(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    _, llm, placed = await order_through_chat(client, store, use_script)

    order = placed.json()["order"]
    assert order["order_number"] == "S-1" and len(order["reference"]) == 8
    result = tool_messages(llm, 3)[-1]
    assert "order number is S-1" in result and order["reference"] in result


def test_confirmation_text_falls_back_to_the_reference_without_a_store_number() -> None:
    import uuid
    from decimal import Decimal

    placed = order_service.PlacedOrder(uuid.uuid4(), "confirmed", Decimal("5"), "BDT", None)

    assert placed.reference in nodes._submit_result(placed) and placed.order_number is None


async def test_lookup_accepts_the_store_number_or_the_reference_and_shows_the_number_first(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world, llm, placed = await order_through_chat(client, store, use_script)
    conversation_id = placed.json()["conversation_id"]

    await send(client, world.issued, "where is S-1?", conversation_id)

    view = json.loads(tool_messages(llm, 5)[-1])
    assert list(view)[0] == "order_number" and view["order_number"] == "S-1"
    assert view["reference"] == placed.json()["order"]["reference"]


async def test_lookup_by_reference_also_works(client: AsyncClient, store: Any, use_script: Any) -> None:
    world, _, placed = await order_through_chat(client, store, use_script)
    reference = placed.json()["order"]["reference"]
    llm = use_script([call("lookup_order", {"order_reference": reference}), say("ok")])

    await send(client, world.issued, "status?", placed.json()["conversation_id"])

    assert json.loads(tool_messages(llm, 1)[-1])["order_number"] == "S-1"


async def test_other_tenants_cannot_find_the_number(client: AsyncClient, store: Any, use_script: Any) -> None:
    await order_through_chat(client, store, use_script)
    other = await build_world(client, store, slug="other")
    llm = use_script([call("lookup_order", {"order_reference": "S-1"}), say("no")])

    await send(client, other.issued, "where is S-1?")

    assert "couldn't match" in tool_messages(llm, 1)[-1] or "phone number or email" in tool_messages(llm, 1)[-1]

