import json
import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import SessionFactory
from app.models import OrderLookupState
from app.services import order_lookup
from app.services.order_lookup import (
    LOCKED,
    NEED_PROOF,
    NO_ORDERS,
    NOT_MATCHED,
    RATE_LIMITED,
    LookupContext,
)
from tests.fake_llm import ScriptedChat, call, say
from tests.helpers import make_tenant
from tests.helpers_orders import World, build_world, chat_order, new_conversation, store_order
from tests.test_chat_flow import send, tool_messages

API = "/api/v1/integrations"
OWNER_REF = "cust-owner-0000000001"
OTHER_REF = "cust-other-0000000002"
OTHER_PHONE = "01999888777"


async def ctx_for(world: World, customer_ref: str = OTHER_REF) -> LookupContext:
    return LookupContext(
        session_factory=SessionFactory,
        tenant_id=world.tenant_id,
        conversation_id=await new_conversation(world.tenant_id, customer_ref),
        customer_ref=customer_ref,
    )


async def shop_with_orders(client: AsyncClient, store: Any) -> tuple[World, Any]:
    """One chat order (placed by OWNER_REF, phone 01712345678) plus two store orders."""
    world = await build_world(client, store)
    placed, _, _ = await chat_order(world.tenant_id, world.product_id(), customer_ref=OWNER_REF)
    world.state.feed = [
        store_order("WEB-1", "Dispatched", tracking={"number": "TRK1", "url": "https://t.test/1"}),
        store_order(
            "WEB-2", "Pending",
            customer={"name": "Karim", "phone": OTHER_PHONE, "email": "karim@example.com"},
            ship="Road 9, Sylhet",
        ),
    ]  # fmt: skip
    synced = await client.post(f"{API}/orders/sync", headers={"Authorization": f"Bearer {world.issued.secret_key}"})
    assert synced.status_code == 200, synced.text
    return world, placed


def parse(output: str) -> Any:
    return json.loads(output)


# --- trust model ------------------------------------------------------------------------------


async def test_orders_placed_in_this_chat_need_no_proof(client: AsyncClient, store: Any) -> None:
    world, placed = await shop_with_orders(client, store)
    owner = await ctx_for(world, OWNER_REF)

    by_reference = parse(await order_lookup.lookup_order(owner, str(placed.order_id)[:8].lower()))
    by_number = parse(await order_lookup.lookup_order(owner, "S-1"))

    assert by_reference == by_number
    assert by_reference["reference"] == str(placed.order_id)[:8].upper()
    assert by_reference["items"] == [{"name": "Red T-Shirt", "quantity": 2}]
    assert (by_reference["total"], by_reference["currency"]) == ("900.00", "BDT")
    assert by_reference["order_status"] == "confirmed" and by_reference["order_number"] == "S-1"


async def test_the_view_never_contains_contact_details(client: AsyncClient, store: Any) -> None:
    world, placed = await shop_with_orders(client, store)
    owner = await ctx_for(world, OWNER_REF)

    outputs = [
        await order_lookup.lookup_order(owner, str(placed.order_id)[:8]),
        await order_lookup.lookup_order(owner, "WEB-1", phone="01712345678"),
        await order_lookup.list_my_orders(owner, phone="+8801712345678"),
    ]

    for output in outputs:
        for private in ("Rahim", "01712345678", "8801712345678", "rahim@example.com", "House 1", "Road 2"):
            assert private not in output
    assert parse(outputs[0])["ship_to"] == "…, Dhaka"
    store_view = parse(outputs[1])
    assert store_view["ship_to"] == "…, 1207" and store_view["tracking_number"] == "TRK1"
    assert store_view["fulfillment_status"] == "shipped" and store_view["store_status_text"] == "Dispatched"
    assert store_view["tracking_url"] == "https://t.test/1" and "customer_ref" not in store_view and "id" not in store_view


async def test_another_customer_needs_proof_for_a_chat_order(client: AsyncClient, store: Any) -> None:
    world, placed = await shop_with_orders(client, store)
    stranger = await ctx_for(world, OTHER_REF)
    reference = str(placed.order_id)[:8]

    assert await order_lookup.lookup_order(stranger, reference) == NEED_PROOF
    assert await order_lookup.lookup_order(stranger, reference, phone="01700000000") == NOT_MATCHED
    assert parse(await order_lookup.lookup_order(stranger, reference, phone="01712345678"))["reference"] == reference.upper()


@pytest.mark.parametrize("phone", ["01712345678", "+8801712345678", "8801712345678", "+880 1712-345678", "008801712345678", "1712345678", " 0171 234 5678 "])
async def test_phone_variants_are_equivalent(client: AsyncClient, store: Any, phone: str) -> None:
    world, _ = await shop_with_orders(client, store)

    output = await order_lookup.lookup_order(await ctx_for(world), "WEB-1", phone=phone)

    assert parse(output)["order_number"] == "WEB-1"


@pytest.mark.parametrize("email", ["rahim@example.com", "Rahim@Example.COM", "  RAHIM@example.com "])
async def test_email_is_matched_case_insensitively(client: AsyncClient, store: Any, email: str) -> None:
    world, _ = await shop_with_orders(client, store)

    assert parse(await order_lookup.lookup_order(await ctx_for(world), "WEB-1", email=email))["order_number"] == "WEB-1"


async def test_other_formats_and_wrong_details_do_not_match(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)

    for wrong in ("01712345679", "abc", "12", "+8801712345670"):
        assert await order_lookup.lookup_order(ctx, "WEB-1", phone=wrong) == NOT_MATCHED
    assert await order_lookup.lookup_order(ctx, "WEB-1", email="other@example.com") == NOT_MATCHED


async def test_a_phone_for_a_different_order_does_not_unlock_this_one(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)

    output = await order_lookup.lookup_order(await ctx_for(world), "WEB-1", phone=OTHER_PHONE)

    assert output == NOT_MATCHED


# --- anti-enumeration -------------------------------------------------------------------------


async def test_unknown_and_unverified_orders_get_identical_replies(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)

    no_proof = {await order_lookup.lookup_order(ctx, ref) for ref in ("WEB-1", "WEB-404", "ZZZZZZZZ", "")}
    with_proof = {
        await order_lookup.lookup_order(ctx, ref, phone="01000000000") for ref in ("WEB-1", "WEB-404", "ZZZZZZZZ")
    }

    assert no_proof == {NEED_PROOF} and with_proof == {NOT_MATCHED}


async def test_five_failures_lock_the_conversation_even_for_the_right_answer(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)

    for _ in range(5):
        assert await order_lookup.lookup_order(ctx, "WEB-1", phone="01000000000") == NOT_MATCHED
    locked = await order_lookup.lookup_order(ctx, "WEB-1", phone="01712345678")
    locked_list = await order_lookup.list_my_orders(ctx, phone="01712345678")
    fresh = await ctx_for(world)
    fresh_ok = await order_lookup.lookup_order(fresh, "WEB-1", phone="01712345678")

    assert locked == LOCKED and locked_list == LOCKED and "order_number" in fresh_ok
    async with SessionFactory() as session:
        state = await session.get(OrderLookupState, (world.tenant_id, ctx.conversation_id))
    assert state.failed_attempts == 5  # type: ignore[union-attr]


async def test_lockout_does_not_hide_orders_placed_in_this_chat(client: AsyncClient, store: Any) -> None:
    world, placed = await shop_with_orders(client, store)
    ctx = await ctx_for(world, OWNER_REF)
    for _ in range(5):
        await order_lookup.lookup_order(ctx, "WEB-1", phone="01000000000")

    own = await order_lookup.lookup_order(ctx, str(placed.order_id)[:8])
    other = await order_lookup.lookup_order(ctx, "WEB-1", phone="01712345678")

    assert parse(own)["reference"] == str(placed.order_id)[:8].upper() and other == LOCKED


async def test_the_failure_counter_is_per_conversation_and_survives_new_context_objects(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)
    for _ in range(3):
        await order_lookup.lookup_order(ctx, "WEB-1", phone="01000000000")
    again = LookupContext(SessionFactory, world.tenant_id, ctx.conversation_id, ctx.customer_ref)
    for _ in range(2):
        await order_lookup.lookup_order(again, "WEB-1", phone="01000000000")

    assert await order_lookup.lookup_order(again, "WEB-1", phone="01712345678") == LOCKED


async def test_rate_limits_apply_per_customer_and_per_tenant(
    client: AsyncClient, store: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    world, _ = await shop_with_orders(client, store)
    per_customer, per_tenant = SlidingWindowLimiter(2), SlidingWindowLimiter(4)
    monkeypatch.setattr(order_lookup, "get_order_lookup_limiter", lambda: per_customer)
    monkeypatch.setattr(order_lookup, "get_order_lookup_tenant_limiter", lambda: per_tenant)
    first, second = await ctx_for(world, OTHER_REF), await ctx_for(world, "cust-third-000000000003")

    results = [await order_lookup.lookup_order(first, "WEB-1") for _ in range(3)]
    other_customer = await order_lookup.list_my_orders(second)
    tenant_wide = await order_lookup.list_my_orders(second)

    assert results == [NEED_PROOF, NEED_PROOF, RATE_LIMITED]
    assert other_customer == NO_ORDERS and tenant_wide == RATE_LIMITED


# --- verified state and listing ---------------------------------------------------------------


async def test_a_verified_phone_unlocks_that_customers_other_orders_for_the_rest_of_the_conversation(
    client: AsyncClient, store: Any
) -> None:
    world, placed = await shop_with_orders(client, store)
    ctx = await ctx_for(world)
    reference = str(placed.order_id)[:8]

    await order_lookup.lookup_order(ctx, "WEB-1", phone="01712345678")
    same_customer = await order_lookup.lookup_order(ctx, reference)  # no phone repeated
    someone_else = await order_lookup.lookup_order(ctx, "WEB-2")

    assert parse(same_customer)["reference"] == reference.upper() and someone_else == NOT_MATCHED
    async with SessionFactory() as session:
        state = await session.get(OrderLookupState, (world.tenant_id, ctx.conversation_id))
    assert state.verified_phone_hash and state.verified_email_hash is None  # type: ignore[union-attr]


async def test_a_wrong_claim_is_never_stored_as_verified(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)

    await order_lookup.lookup_order(ctx, "WEB-1", phone="01712345678", email="wrong@example.com")

    async with SessionFactory() as session:
        state = await session.get(OrderLookupState, (world.tenant_id, ctx.conversation_id))
    assert state.verified_phone_hash and state.verified_email_hash is None  # type: ignore[union-attr]


async def test_list_my_orders_shows_chat_orders_without_proof_and_nothing_else(client: AsyncClient, store: Any) -> None:
    world, placed = await shop_with_orders(client, store)

    owner = parse(await order_lookup.list_my_orders(await ctx_for(world, OWNER_REF)))
    stranger = await order_lookup.list_my_orders(await ctx_for(world, OTHER_REF))
    store_ref = await order_lookup.list_my_orders(await ctx_for(world, "store"))

    assert [o["reference"] for o in owner] == [str(placed.order_id)[:8].upper()]
    assert stranger == NO_ORDERS and store_ref == NO_ORDERS  # imported orders never match a customer ref


async def test_list_my_orders_with_a_phone_returns_only_that_phones_orders(client: AsyncClient, store: Any) -> None:
    world, placed = await shop_with_orders(client, store)
    ctx = await ctx_for(world, OTHER_REF)

    mine = parse(await order_lookup.list_my_orders(ctx, phone="+880 1712 345678"))
    karim = parse(await order_lookup.list_my_orders(await ctx_for(world), email="KARIM@example.com"))

    assert len(mine) == 2 and str(placed.order_id)[:8].upper() in {o["reference"] for o in mine}
    assert {o.get("order_number") for o in mine} == {"S-1", "WEB-1"}
    assert [o["order_number"] for o in karim] == ["WEB-2"] and karim[0]["ship_to"] == "…, Sylhet"
    assert all("Karim" not in json.dumps(o) for o in mine + karim)


async def test_list_my_orders_with_wrong_details_counts_as_a_failure(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)

    outputs = [await order_lookup.list_my_orders(ctx, phone="01000000000") for _ in range(5)]
    locked = await order_lookup.list_my_orders(ctx, phone="01712345678")

    assert set(outputs) == {NOT_MATCHED} and locked == LOCKED


async def test_a_wrong_phone_cannot_hide_behind_an_earlier_verification(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)
    await order_lookup.list_my_orders(ctx, phone="01712345678")  # verified once

    for _ in range(5):
        assert await order_lookup.list_my_orders(ctx, phone="01000000000") == NOT_MATCHED

    assert await order_lookup.list_my_orders(ctx, phone="01999888777") == LOCKED


# --- isolation --------------------------------------------------------------------------------


async def test_orders_of_other_tenants_are_invisible_even_with_the_right_phone(client: AsyncClient, store: Any) -> None:
    world, placed = await shop_with_orders(client, store)
    rival = await make_tenant("rival")
    rival_ctx = LookupContext(SessionFactory, rival.tenant.id, await new_conversation(rival.tenant.id, OTHER_REF), OTHER_REF)

    by_number = await order_lookup.lookup_order(rival_ctx, "WEB-1", phone="01712345678")
    by_reference = await order_lookup.lookup_order(rival_ctx, str(placed.order_id)[:8], phone="01712345678")
    listed = await order_lookup.list_my_orders(rival_ctx, phone="01712345678")

    assert (by_number, by_reference, listed) == (NOT_MATCHED, NOT_MATCHED, NOT_MATCHED)


async def test_ambiguous_references_match_nothing(client: AsyncClient, store: Any) -> None:
    world, _ = await shop_with_orders(client, store)
    ctx = await ctx_for(world)

    assert await order_lookup.lookup_order(ctx, "%", phone="01712345678") == NOT_MATCHED
    assert await order_lookup.lookup_order(ctx, "_" * 8, phone="01712345678") == NOT_MATCHED
    assert await order_lookup.lookup_order(ctx, "'; DROP TABLE orders; --", phone="01712345678") == NOT_MATCHED


# --- through the assistant --------------------------------------------------------------------


def runtime_with(llm: ScriptedChat, store: InMemoryStore) -> None:
    from app.main import app

    runtime = ChatRuntime(checkpointer=InMemorySaver(), store=store, _llm=llm)
    app.dependency_overrides[get_chat_runtime] = lambda: runtime


async def test_assistant_flow_verifies_through_the_tool_and_never_reads_memory(
    client: AsyncClient, store: Any
) -> None:
    """A phone number sitting in long-term memory is NOT proof: only what the tool is given counts."""
    world, _ = await shop_with_orders(client, store)
    memory = InMemoryStore()
    await memory.aput(("memories", str(world.tenant_id), OTHER_REF), str(uuid.uuid4()), {"content": "phone is 01712345678"})
    llm = ScriptedChat(
        script=[
            call("lookup_order", {"order_reference": "WEB-1"}),
            say("Please tell me the phone number used on the order."),
            call("lookup_order", {"order_reference": "WEB-1", "phone": "01712345678"}, "call-2"),
            say("It has shipped, tracking TRK1."),
        ]
    )
    runtime_with(llm, memory)

    first = await send(client, world.issued, "where is order WEB-1?", customer_ref=OTHER_REF)
    conversation_id = first.json()["conversation_id"]
    second = await send(client, world.issued, "my phone is 01712345678", conversation_id, customer_ref=OTHER_REF)

    assert tool_messages(llm, 1)[-1] == NEED_PROOF
    answer = parse(tool_messages(llm, 3)[-1])
    assert answer["tracking_number"] == "TRK1" and answer["fulfillment_status"] == "shipped"
    assert second.json()["reply"] == "It has shipped, tracking TRK1."
    for tool_output in tool_messages(llm, 3):
        assert "01712345678" not in tool_output and "Rahim" not in tool_output


async def test_the_model_cannot_reach_another_customers_chat_order_by_guessing(
    client: AsyncClient, store: Any, use_script: Any
) -> None:
    world, placed = await shop_with_orders(client, store)
    reference = str(placed.order_id)[:8]
    llm = use_script([call("lookup_order", {"order_reference": reference}), say("I need your phone number.")])

    response = await send(client, world.issued, "status of my order?", customer_ref=OTHER_REF)

    assert response.status_code == 200 and tool_messages(llm, 1)[-1] == NEED_PROOF


async def test_system_prompt_explains_the_lookup_rules() -> None:
    from app.agents.prompts import build_system_prompt

    prompt = build_system_prompt("Acme", with_memory=True)

    assert "list_my_orders" in prompt and "another customer's orders" in prompt
    assert "VALIDATION_FAILED" in prompt and "never store phone numbers" in prompt
