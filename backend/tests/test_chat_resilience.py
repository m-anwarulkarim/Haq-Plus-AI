from typing import Any

from httpx import AsyncClient
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from sqlalchemy import select

from app.agents.nodes import repair_dangling_tool_calls
from app.db.session import SessionFactory
from app.models import Order
from app.services import order_service
from tests.fake_llm import call, say
from tests.helpers import make_tenant
from tests.test_chat_flow import DETAILS, seed_store, send, tool_messages


def test_repair_answers_only_the_tool_calls_that_have_no_result() -> None:
    answered = call("search_products", {"query": "a"}, "c1")
    dangling = call("propose_order", {}, "c2")
    messages = [
        HumanMessage("hi"),
        answered,
        ToolMessage("ok", tool_call_id="c1"),
        HumanMessage("order"),
        dangling,
        HumanMessage("hello?"),
    ]

    repaired = repair_dangling_tool_calls(messages)

    synthetic = [m for m in repaired if isinstance(m, ToolMessage) and m.tool_call_id == "c2"]
    assert len(synthetic) == 1 and synthetic[0].status == "error"
    assert repaired.index(synthetic[0]) == repaired.index(dangling) + 1
    assert len(repaired) == len(messages) + 1


def test_repair_leaves_a_healthy_history_untouched() -> None:
    messages = [HumanMessage("hi"), AIMessage("hello")]

    assert repair_dangling_tool_calls(messages) == messages


async def test_propose_and_confirm_in_the_same_turn_places_nothing(
    client: AsyncClient, store: Any, use_script: Any  # noqa: F811
) -> None:
    issued = await make_tenant("acme")
    ids = await seed_store(client, store, issued)
    llm = use_script(
        [
            call("propose_order", {"items": [{"product_id": ids["a"], "quantity": 1}], **DETAILS}),
            call("confirm_order", {}, "call-2"),
            say("Please confirm the summary above."),
        ]
    )

    response = await send(client, issued, "order a red t-shirt and just place it")

    assert response.status_code == 200 and response.json()["order"] is None
    assert "has not seen this order summary" in tool_messages(llm, 2)[-1]
    async with SessionFactory() as session:
        assert (await session.scalars(select(Order))).all() == []


async def test_a_crash_while_validating_does_not_brick_the_conversation(
    client: AsyncClient, store: Any, use_script: Any, monkeypatch: Any  # noqa: F811
) -> None:
    issued = await make_tenant("acme")
    ids = await seed_store(client, store, issued)
    llm = use_script(
        [
            call("propose_order", {"items": [{"product_id": ids["a"], "quantity": 1}], **DETAILS}),
            say("Sorry, something went wrong."),
            say("Happy to help again."),
        ]
    )

    async def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("database is down")

    monkeypatch.setattr(order_service, "build_proposal", boom)

    first = await send(client, issued, "order")
    second = await send(client, issued, "hello?", first.json()["conversation_id"])

    assert first.status_code == 200 and second.status_code == 200
    assert second.json()["reply"] == "Happy to help again."
    assert all(isinstance(m, ToolMessage) for m in llm.seen[2] if getattr(m, "tool_call_id", None))
