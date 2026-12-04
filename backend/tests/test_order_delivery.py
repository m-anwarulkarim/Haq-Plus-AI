"""Delivery charge: quoted at propose time, re-checked at confirm, pushed and persisted."""

import json
from itertools import count
from typing import Any

import httpx
from httpx import AsyncClient
from sqlalchemy import select

from app.db.session import SessionFactory
from app.models import Order
from app.services import order_service, order_verify
from tests.fake_llm import call, say
from tests.helpers import admin, bearer
from tests.helpers_orders import World, build_world, store_order
from tests.test_chat_flow import DETAILS, send, tool_messages
from tests.test_order_verify import propose

DELIVERY = {"amount": "60.00", "label": "Delivery (Inside Dhaka)"}
VALIDATE_URL = {"validate_url": "https://store.test/validate"}


def reply(**body: Any) -> Any:
    return lambda request: httpx.Response(200, json={"ok": True, **body})


async def quoted(world: World) -> dict[str, Any]:
    proposal = await propose(world)
    async with SessionFactory() as session:
        return await order_verify.quote_proposal(session, world.tenant_id, proposal)


async def only_order() -> Order:
    async with SessionFactory() as session:
        return (await session.scalars(select(Order))).one()


async def test_propose_shows_subtotal_delivery_with_label_and_grand_total(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply(shipping=DELIVERY)

    summary = order_service.proposal_summary(await quoted(world))

    assert "Subtotal: 900.00 BDT" in summary
    assert "Delivery (Inside Dhaka): 60.00 BDT" in summary
    assert "Total: 960.00 BDT" in summary
    request = world.state.validations[0]
    assert request.headers["Idempotency-Key"].startswith("quote-")


async def test_a_grand_total_without_a_shipping_object_still_reveals_the_delivery(
    client: AsyncClient, store: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply(total="960.00")

    proposal = await quoted(world)

    assert proposal["shipping"]["amount"] == "60.00" and proposal["total"] == "960.00"


async def test_without_a_validate_url_the_summary_is_unchanged(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)

    proposal = await quoted(world)
    summary = order_service.proposal_summary(proposal)

    assert proposal["shipping"] is None and "Total: 900.00 BDT" in summary
    assert "Delivery" not in summary and world.state.validations == []


async def test_a_store_without_shipping_data_is_backward_compatible(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply()

    proposal = await quoted(world)

    assert proposal["shipping"] is None and proposal["total"] == "900.00" and not proposal.get("delivery_pending")


async def test_when_the_store_is_down_the_summary_says_delivery_is_the_stores_to_calculate(
    client: AsyncClient, store: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = lambda request: httpx.Response(503)

    proposal = await quoted(world)
    summary = order_service.proposal_summary(proposal)

    assert proposal["delivery_pending"] and proposal["shipping"] is None
    assert "Items subtotal: 900.00 BDT" in summary and "calculated by the store" in summary
    assert "Total:" not in summary.replace("Items subtotal", "")


async def test_a_price_the_store_changed_is_already_right_in_the_first_summary(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply(items=[{"product_id": "3", "unit_price": "500.00"}], shipping=DELIVERY)
    item = [{"product_id": world.product_id(), "quantity": 2}]
    llm = use_script([call("propose_order", {"items": item, **DETAILS}), say("Here you go")])

    await send(client, world.issued, "2 red t-shirts")

    summary = tool_messages(llm, 1)[-1]
    assert "Subtotal: 1000.00 BDT" in summary and "Total: 1060.00 BDT" in summary


async def place_through_chat(world: World, use_script: Any, client: AsyncClient) -> tuple[Any, Any]:
    item = [{"product_id": world.product_id(), "quantity": 2}]
    llm = use_script(
        [
            call("propose_order", {"items": item, **DETAILS}),
            say("Subtotal 900, delivery 60, total 960. Confirm?"),
            call("confirm_order", {}),
            say("Done"),
            call("propose_order", {"items": item, **DETAILS}, "call-2"),
            say("New total. Confirm?"),
            call("confirm_order", {}, "call-3"),
            say("Done"),
        ]
    )
    first = await send(client, world.issued, "2 red t-shirts")
    return llm, first.json()["conversation_id"]


async def test_confirmed_order_is_pushed_with_the_grand_total_and_persisted(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply(shipping=DELIVERY)
    _, conversation_id = await place_through_chat(world, use_script, client)

    done = await send(client, world.issued, "yes", conversation_id)

    pushed = json.loads(world.state.pushes[0].content)
    assert (pushed["subtotal"], pushed["shipping"], pushed["total"]) == ("900.00", {"amount": "60.00"}, "960.00")
    confirm_request = json.loads(world.state.validations[-1].content)
    assert confirm_request["total"] == "960.00" and confirm_request["shipping"] == {"amount": "60.00"}
    assert done.json()["order"]["total"] == "960.00"
    order = await only_order()
    assert (order.total, order.shipping_amount, order.quoted_total) == (960, 60, 960)


async def test_a_store_without_shipping_gets_the_old_push_payload(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply()
    _, conversation_id = await place_through_chat(world, use_script, client)

    await send(client, world.issued, "yes", conversation_id)

    pushed = json.loads(world.state.pushes[0].content)
    assert "shipping" not in pushed and "subtotal" not in pushed and pushed["total"] == "900.00"
    assert (await only_order()).shipping_amount is None


async def test_a_delivery_change_between_summary_and_confirm_places_nothing(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    amounts = count(0)

    def reprice(request: httpx.Request) -> httpx.Response:
        amount = "60.00" if next(amounts) == 0 else "80.00"  # quote at propose, then a higher charge
        return httpx.Response(200, json={"ok": True, "shipping": {"amount": amount, "label": "Delivery"}})

    world.state.validate = reprice
    llm, conversation_id = await place_through_chat(world, use_script, client)

    refused = await send(client, world.issued, "yes", conversation_id)

    failure = tool_messages(llm, 3)[-1]
    assert failure.startswith("VALIDATION_FAILED")
    assert "980.00 BDT" in failure and "charge is now 80.00 (was 60.00)" in failure
    assert refused.json()["order"] is None and world.state.pushes == []
    async with SessionFactory() as session:
        assert (await session.scalars(select(Order))).all() == []

    again = await send(client, world.issued, "ok show it", conversation_id)
    assert "Total: 980.00 BDT" in tool_messages(llm, 5)[-1] and again.status_code == 200
    placed = await send(client, world.issued, "yes", conversation_id)
    assert placed.json()["order"]["total"] == "980.00"
    assert json.loads(world.state.pushes[0].content)["shipping"] == {"amount": "80.00"}


async def test_a_delivery_charge_the_customer_never_saw_blocks_the_order(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    down = {"now": True}

    def late_charge(request: httpx.Request) -> httpx.Response:
        if down["now"]:
            return httpx.Response(503)  # down while proposing: delivery unknown to the customer
        return httpx.Response(200, json={"ok": True, "shipping": {"amount": "60.00"}})

    world.state.validate = late_charge
    llm, conversation_id = await place_through_chat(world, use_script, client)
    down["now"] = False

    refused = await send(client, world.issued, "yes", conversation_id)

    assert tool_messages(llm, 3)[-1].startswith("VALIDATION_FAILED") and refused.json()["order"] is None
    assert world.state.pushes == []


async def test_store_total_wins_but_the_quoted_total_is_kept(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply(shipping=DELIVERY)
    _, conversation_id = await place_through_chat(world, use_script, client)
    await send(client, world.issued, "yes", conversation_id)
    order = await only_order()
    world.state.feed = [store_order("S-1", "Pending", total_cents=116000, ref=str(order.id))]

    synced = await client.post("/api/v1/integrations/orders/sync", headers=bearer(world.issued))

    assert synced.status_code == 200, synced.text
    refreshed = await only_order()
    assert (refreshed.total, refreshed.quoted_total, refreshed.shipping_amount) == (1160, 960, 60)
    detail = await client.get(f"/api/v1/admin/orders/{order.id}", headers=admin())
    body = detail.json()
    assert (body["total"], body["quoted_total"], body["shipping_amount"]) == ("1160.00", "960.00", "60.00")
    tenant_view = await client.get("/api/v1/orders", headers=bearer(world.issued))
    assert tenant_view.json()[0]["quoted_total"] == "960.00"


async def test_an_older_chat_order_without_a_quoted_total_gets_one_on_import(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    from sqlalchemy import update

    world = await build_world(client, store)
    _, conversation_id = await place_through_chat(world, use_script, client)
    await send(client, world.issued, "yes", conversation_id)
    order = await only_order()
    async with SessionFactory() as session:
        await session.execute(update(Order).values(quoted_total=None))
        await session.commit()
    world.state.feed = [store_order("S-1", "Pending", total_cents=116000, ref=str(order.id))]

    await client.post("/api/v1/integrations/orders/sync", headers=bearer(world.issued))

    assert (await only_order()).quoted_total == 900


async def test_validate_requests_carry_the_customer_details_for_area_pricing(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply(shipping=DELIVERY)
    _, conversation_id = await place_through_chat(world, use_script, client)
    await send(client, world.issued, "yes", conversation_id)

    quote, verify = (json.loads(r.content) for r in world.state.validations[:2])

    for body in (quote, verify):
        assert body["customer"] == {"name": "Rahim", "phone": "01712345678", "address": "House 1, Road 2, Dhaka"}


async def test_the_delivery_charge_for_the_customers_address_is_what_the_summary_shows(
    client: AsyncClient, store: Any
) -> None:
    world = await build_world(client, store, **VALIDATE_URL)

    def by_area(request: httpx.Request) -> httpx.Response:
        outside = "Sylhet" in json.loads(request.content)["customer"]["address"]
        amount = "130.00" if outside else "60.00"
        return httpx.Response(200, json={"ok": True, "shipping": {"amount": amount, "label": "Delivery"}})

    world.state.validate = by_area
    async with SessionFactory() as session:
        proposal = await order_service.build_proposal(
            session, world.tenant_id, [(world.product_id(), 2)], "Rahim", "01712345678", "Zindabazar, Sylhet"
        )
        proposal = await order_verify.quote_proposal(session, world.tenant_id, proposal)

    summary = order_service.proposal_summary(proposal)
    assert "Delivery: 130.00 BDT" in summary and "Total: 1030.00 BDT" in summary


async def place_with_push_reply(
    client: AsyncClient, store: Any, use_script: Any, push: Any
) -> tuple[World, Any, Any]:
    world = await build_world(client, store, **VALIDATE_URL)
    world.state.validate = reply(shipping=DELIVERY)
    world.state.push = push
    llm, conversation_id = await place_through_chat(world, use_script, client)
    response = await send(client, world.issued, "yes", conversation_id)
    return world, llm, response


async def test_a_409_with_corrected_delivery_asks_the_customer_to_confirm_again(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    def conflict(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"message": "Delivery area changed", "shipping": {"amount": "130.00"}})

    world, llm, response = await place_with_push_reply(client, store, use_script, conflict)

    failure = tool_messages(llm, 3)[-1]
    assert failure.startswith("VALIDATION_FAILED") and "1030.00 BDT" in failure
    assert "charge is now 130.00 (was 60.00)" in failure
    assert response.json()["order"] is None
    async with SessionFactory() as session:
        assert (await session.scalars(select(Order))).all() == []
    assert len(world.state.pushes) == 1  # not retried


async def test_a_409_with_a_corrected_total_is_handled_the_same_way(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    def conflict(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"error": "Total mismatch", "total": "1200.00"})

    _, llm, response = await place_with_push_reply(client, store, use_script, conflict)

    assert "1200.00 BDT" in tool_messages(llm, 3)[-1] and response.json()["order"] is None


async def test_a_409_that_is_not_a_correction_stays_a_failed_order(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    def duplicate(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"message": "Duplicate order"})

    _, _, response = await place_with_push_reply(client, store, use_script, duplicate)

    order = await only_order()
    assert order.status == "failed" and order.failure_kind == "permanent"
    assert response.json()["order"]["status"] == "failed"
