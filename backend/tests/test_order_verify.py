import json
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.agents import order_messages
from app.db.session import SessionFactory
from app.models import Order, Product
from app.services import order_service
from app.services.order_verify import (
    OrderVerificationFailedError,
    OrderVerificationUnavailableError,
)
from tests.fake_llm import call, say
from tests.helpers import make_tenant
from tests.helpers_orders import World, build_world, new_conversation
from tests.test_chat_flow import DETAILS, send, tool_messages

PHONE = "01712345678"


def verdict(**body: Any) -> Any:
    return lambda request: httpx.Response(200, json=body)


async def propose(world: World, quantity: int = 2) -> dict[str, Any]:
    async with SessionFactory() as session:
        return await order_service.build_proposal(
            session, world.tenant_id, [(world.product_id(), quantity)], "Rahim", PHONE, "House 1, Dhaka"
        )


async def confirm(world: World, proposal: dict[str, Any], customer_ref: str = "cust-0001-abcdefgh") -> Any:
    conversation_id = await new_conversation(world.tenant_id, customer_ref)
    async with SessionFactory() as session:
        return await order_service.place_order(
            session, tenant_id=world.tenant_id, conversation_id=conversation_id,
            customer_ref=customer_ref, proposal=proposal,
        )  # fmt: skip


async def product(world: World, external_id: str = "3") -> Product:
    async with SessionFactory() as session:
        return await session.scalar(select(Product).where(Product.id == world.products[external_id]))  # type: ignore[return-value]


async def orders() -> list[Order]:
    async with SessionFactory() as session:
        return list(await session.scalars(select(Order)))


async def test_without_validate_url_nothing_is_asked_and_the_order_goes_through(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store)

    placed = await confirm(world, await propose(world))

    assert placed.status == "confirmed" and world.state.validations == [] and len(world.state.pushes) == 1


async def test_matching_store_reply_lets_the_order_through(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = verdict(ok=True, items=[{"product_id": "3", "unit_price": "450.00", "available_quantity": 12, "in_stock": True}])

    placed = await confirm(world, await propose(world))

    assert placed.status == "confirmed" and len(world.state.validations) == 1 and len(world.state.pushes) == 1
    sent = json.loads(world.state.validations[0].content)
    assert set(sent) == {"reference", "items", "total", "currency", "customer"}
    assert sent["items"] == [{"product_id": "3", "name": "Red T-Shirt", "quantity": 2, "unit_price": "450.00"}]
    assert (sent["total"], sent["currency"]) == ("900.00", "BDT")
    assert world.state.validations[0].headers["authorization"] == "Bearer store-token"


async def test_price_change_blocks_the_order_and_refreshes_our_copy(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = verdict(ok=True, items=[{"product_id": "3", "unit_price": "500.00"}])

    with pytest.raises(OrderVerificationFailedError) as caught:
        await confirm(world, await propose(world))

    assert caught.value.changed_items == [{"name": "Red T-Shirt", "change": "price", "old": "450.00", "new": "500.00"}]
    assert world.state.pushes == [] and await orders() == []
    assert str((await product(world)).price) == "500.00"
    assert (await product(world)).stock_quantity == 12  # stock fields were not in the reply


@pytest.mark.parametrize(
    ("item", "available"),
    [
        ({"product_id": "3", "available_quantity": 0}, 0),
        ({"product_id": "3", "in_stock": False}, 0),
        ({"product_id": "3", "available_quantity": 1}, 1),
    ],
)
async def test_out_of_stock_or_lower_availability_blocks_the_order(
    client: AsyncClient, store: Any, item: dict[str, Any], available: int
) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = verdict(ok=True, items=[item])

    with pytest.raises(OrderVerificationFailedError) as caught:
        await confirm(world, await propose(world))

    (change,) = caught.value.changed_items
    assert change["change"] == "availability" and change["requested"] == 2 and change["available_quantity"] == available
    assert world.state.pushes == [] and await orders() == []
    refreshed = await product(world)
    assert refreshed.in_stock is (available > 0) and (refreshed.stock_quantity == available or "available_quantity" not in item)


async def test_a_refusal_carries_the_stores_reason(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = verdict(ok=False, message="We do not deliver to that area <b>today</b>")

    with pytest.raises(OrderVerificationFailedError) as caught:
        await confirm(world, await propose(world))

    assert caught.value.reason == "We do not deliver to that area today" and caught.value.changed_items == []
    assert await orders() == [] and world.state.pushes == []


async def test_a_422_reply_is_a_refusal_and_other_4xx_is_an_outage(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = lambda request: httpx.Response(422, json={"message": "Item discontinued"})
    with pytest.raises(OrderVerificationFailedError, match="Item discontinued"):
        await confirm(world, await propose(world))

    world.state.validate = lambda request: httpx.Response(401, json={"message": "bad token"})
    with pytest.raises(OrderVerificationUnavailableError):
        await confirm(world, await propose(world))
    assert await orders() == []


@pytest.mark.parametrize(
    "outage",
    [
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, text="<html>maintenance</html>"),
        lambda request: httpx.Response(200, json={"items": []}),
        lambda request: httpx.Response(200, json=["ok"]),
    ],
)
async def test_an_outage_never_confirms_silently(client: AsyncClient, store: Any, outage: Any) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = outage

    with pytest.raises(OrderVerificationUnavailableError):
        await confirm(world, await propose(world))

    assert world.state.pushes == [] and await orders() == []
    assert str((await product(world)).price) == "450.00"  # our copy is not touched by an outage


async def test_timeouts_are_an_outage(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")

    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    world.state.validate = timeout

    with pytest.raises(OrderVerificationUnavailableError):
        await confirm(world, await propose(world))
    assert await orders() == []


async def test_replaying_a_confirmed_order_does_not_ask_the_store_again(client: AsyncClient, store: Any) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    proposal = await propose(world)
    conversation_id = await new_conversation(world.tenant_id)

    async def place() -> Any:
        async with SessionFactory() as session:
            return await order_service.place_order(
                session, tenant_id=world.tenant_id, conversation_id=conversation_id,
                customer_ref="cust-0001-abcdefgh", proposal=proposal,
            )  # fmt: skip

    await place()
    await place()

    assert len(world.state.validations) == 1 and len(world.state.pushes) == 1


async def test_validate_url_must_be_public(client: AsyncClient) -> None:
    from tests.helpers import bearer, integration_body

    issued = await make_tenant("acme")

    response = await client.put(
        "/api/v1/integrations", json=integration_body(validate_url="http://127.0.0.1/validate"), headers=bearer(issued)
    )

    assert response.status_code == 422


# --- through the assistant --------------------------------------------------------------------


async def test_assistant_gets_a_structured_failure_and_the_new_summary_needs_a_new_confirmation(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = verdict(ok=True)  # the store agrees while the order is proposed
    item = [{"product_id": world.product_id(), "quantity": 2}]
    llm = use_script(
        [
            call("propose_order", {"items": item, **DETAILS}),
            say("2 x Red T-Shirt, total 900. Confirm?"),
            call("confirm_order", {}),
            say("The price changed to 500 each (1000 total). Do you still want it?"),
            call("confirm_order", {}, "call-2"),  # tries again without a new proposal
            say("Let me re-check."),
            call("propose_order", {"items": item, **DETAILS}, "call-3"),
            say("2 x Red T-Shirt at 500, total 1000. Confirm?"),
            call("confirm_order", {}, "call-4"),
            say("Done!"),
        ]
    )

    first = await send(client, world.issued, "2 red t-shirts, Rahim 01712345678, House 1, Road 2, Dhaka")
    conversation_id = first.json()["conversation_id"]
    world.state.validate = verdict(ok=True, items=[{"product_id": "3", "unit_price": "500.00"}])  # then it reprices
    refused = await send(client, world.issued, "yes", conversation_id)
    retry = await send(client, world.issued, "yes still", conversation_id)
    world.state.validate = verdict(ok=True, items=[{"product_id": "3", "unit_price": "500.00"}])
    # the store now agrees with our refreshed copy of the price
    reproposal = await send(client, world.issued, "ok, show me again", conversation_id)
    final = await send(client, world.issued, "yes", conversation_id)

    failure = tool_messages(llm, 3)[-1]
    assert failure.startswith(order_messages.VALIDATION_FAILED)
    detail = json.loads(failure.splitlines()[0].split(" ", 1)[1])
    assert detail["changed_items"] == ["Red T-Shirt: price is now 500.00 (was 450.00)"]
    assert "NOT placed" in failure and "propose_order again" in failure
    assert refused.json()["order"] is None
    assert "No order is awaiting confirmation" in tool_messages(llm, 5)[-1]  # the old proposal is gone
    assert retry.json()["order"] is None and reproposal.status_code == 200
    assert "Total: 1000.00 BDT" in tool_messages(llm, 7)[-1]
    assert final.json()["order"]["total"] == "1000.00" and final.json()["order"]["status"] == "confirmed"
    assert len(world.state.pushes) == 1 and json.loads(world.state.pushes[0].content)["total"] == "1000.00"


async def test_assistant_is_told_to_retry_later_during_a_verification_outage(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world = await build_world(client, store, validate_url="https://store.test/validate")
    world.state.validate = lambda request: httpx.Response(503)
    llm = use_script(
        [
            call("propose_order", {"items": [{"product_id": world.product_id(), "quantity": 1}], **DETAILS}),
            say("1 x Red T-Shirt, 450. Confirm?"),
            call("confirm_order", {}),
            say("I could not verify with the store right now. Shall I try again shortly?"),
            call("confirm_order", {}, "call-2"),
            say("Placed!"),
        ]
    )

    first = await send(client, world.issued, "one red tshirt")
    conversation_id = first.json()["conversation_id"]
    outage = await send(client, world.issued, "yes", conversation_id)
    world.state.validate = verdict(ok=True)
    retried = await send(client, world.issued, "yes try again", conversation_id)

    unavailable = tool_messages(llm, 3)[-1]
    assert unavailable.startswith(order_messages.VERIFICATION_UNAVAILABLE) and "NOT placed" in unavailable
    assert outage.json()["order"] is None and retried.json()["order"]["status"] == "confirmed"
    assert len(await orders()) == 1


