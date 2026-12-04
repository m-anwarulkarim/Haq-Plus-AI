import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionFactory
from app.models import AuditLog, Conversation
from tests.fake_llm import ScriptedChat, say
from tests.helpers import admin, make_order, make_tenant, storefront

ADMIN = "/api/v1/admin"
CUSTOMER = {"customer_ref": "cust-0001-abcdefgh"}


async def test_list_orders_filters_by_tenant_status_and_search(client: AsyncClient) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    shirt = await make_order(acme.tenant.id, customer_ref="alice-ref")
    await make_order(acme.tenant.id, status="failed", items=(("Blue Cap", 2, "50.00"),))
    await make_order(other.tenant.id)

    by_tenant = await client.get(f"{ADMIN}/orders", params={"tenant_id": str(acme.tenant.id)}, headers=admin())
    failed = await client.get(f"{ADMIN}/orders", params={"status": "failed"}, headers=admin())
    by_product = await client.get(f"{ADMIN}/orders", params={"search": "blue cap"}, headers=admin())
    by_customer = await client.get(f"{ADMIN}/orders", params={"search": "alice"}, headers=admin())
    by_reference = await client.get(f"{ADMIN}/orders", params={"search": str(shirt.id)[:8].upper()}, headers=admin())
    bad_status = await client.get(f"{ADMIN}/orders", params={"status": "weird"}, headers=admin())

    assert by_tenant.json()["total"] == 2
    assert failed.json()["total"] == 1 and failed.json()["items"][0]["items_count"] == 1
    assert by_product.json()["total"] == 1
    assert by_customer.json()["items"][0]["id"] == str(shirt.id)
    assert str(shirt.id) in [o["id"] for o in by_reference.json()["items"]]
    assert bad_status.status_code == 422


async def test_list_orders_date_range_uses_business_day_bounds(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    old = datetime.now(UTC) - timedelta(days=10)
    await make_order(issued.tenant.id, created_at=old)
    await make_order(issued.tenant.id)
    # The API filters by business-timezone days, so derive the calendar day the same way;
    # using the UTC date breaks for six hours every day (Dhaka is UTC+6).
    old_date = old.astimezone(ZoneInfo(get_settings().business_timezone)).date()
    old_day = old_date.isoformat()

    only_old = await client.get(
        f"{ADMIN}/orders", params={"date_from": old_day, "date_to": old_day}, headers=admin()
    )
    recent = await client.get(
        f"{ADMIN}/orders", params={"date_from": (old_date + timedelta(days=2)).isoformat()}, headers=admin()
    )

    assert only_old.json()["total"] == 1 and recent.json()["total"] == 1


async def test_order_detail_has_items_and_tenant(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    order = await make_order(issued.tenant.id, total="300.00", items=(("Mug", 3, "100.00"),))

    detail = (await client.get(f"{ADMIN}/orders/{order.id}", headers=admin())).json()

    assert detail["tenant"] == {"id": str(issued.tenant.id), "name": "Acme"}
    assert detail["items"][0]["line_total"] == "300.00" and detail["reference"] == str(order.id)[:8].upper()
    assert (await client.get(f"{ADMIN}/orders/{uuid.uuid4()}", headers=admin())).status_code == 404


async def test_patch_order_changes_status_and_clears_failure_on_confirm(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    order = await make_order(issued.tenant.id, status="failed", failure_reason="Store timeout")

    edited = await client.patch(
        f"{ADMIN}/orders/{order.id}", json={"external_order_id": "S-77"}, headers=admin()
    )
    confirmed = await client.patch(f"{ADMIN}/orders/{order.id}", json={"status": "confirmed"}, headers=admin())
    invalid = await client.patch(f"{ADMIN}/orders/{order.id}", json={"status": "shipped"}, headers=admin())
    null_status = await client.patch(f"{ADMIN}/orders/{order.id}", json={"status": None}, headers=admin())

    assert edited.json()["external_order_id"] == "S-77" and edited.json()["failure_reason"] == "Store timeout"
    assert confirmed.json()["status"] == "confirmed" and confirmed.json()["failure_reason"] is None
    assert invalid.status_code == 422 and null_status.status_code == 422
    async with SessionFactory() as session:
        entry = await session.scalar(
            select(AuditLog).where(AuditLog.action == "order.update").order_by(AuditLog.created_at.desc())
        )
    assert entry.details["status"] == {"old": "failed", "new": "confirmed"}


async def test_delete_order_keeps_the_linked_conversation(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    order = await make_order(issued.tenant.id)
    async with SessionFactory() as session:
        conversation = Conversation(tenant_id=issued.tenant.id, customer_ref="c", order_id=order.id)
        session.add(conversation)
        await session.commit()

    deleted = await client.delete(f"{ADMIN}/orders/{order.id}", headers=admin())
    again = await client.delete(f"{ADMIN}/orders/{order.id}", headers=admin())

    assert deleted.status_code == 204 and again.status_code == 404
    async with SessionFactory() as session:
        assert (await session.get(Conversation, conversation.id)).order_id is None


async def chat_once(client: AsyncClient, issued: Any, runtime: Any, reply: str = "Hello there") -> str:
    runtime._llm = ScriptedChat(script=[say(reply)])
    response = await client.post(
        "/api/v1/chat", json={"message": "hi shop", **CUSTOMER}, headers=storefront(issued)
    )
    assert response.status_code == 200, response.text
    return response.json()["conversation_id"]


async def test_conversation_transcript_comes_from_the_checkpointer(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    conversation_id = await chat_once(client, issued, runtime)

    listed = await client.get(f"{ADMIN}/conversations", params={"tenant_id": str(issued.tenant.id)}, headers=admin())
    detail = await client.get(f"{ADMIN}/conversations/{conversation_id}", headers=admin())

    assert listed.json()["total"] == 1 and listed.json()["items"][0]["message_count"] == 2
    assert listed.json()["items"][0]["tenant"]["name"] == "Acme"
    assert detail.json()["messages"] == [
        {"role": "user", "content": "hi shop", "at": None},
        {"role": "assistant", "content": "Hello there", "at": None},
    ]
    assert detail.json()["customer_ref"] == CUSTOMER["customer_ref"]


async def test_transcript_skips_tool_messages_and_empty_turns() -> None:
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    from app.services.admin.conversations import transcript_from

    turns = transcript_from(
        [
            HumanMessage("find mugs"),
            AIMessage("", tool_calls=[{"name": "search_products", "args": {}, "id": "1", "type": "tool_call"}]),
            ToolMessage("secret tool output", tool_call_id="1"),
            AIMessage([{"type": "text", "text": "Here are mugs"}, {"type": "tool_use", "id": "x"}]),
        ]
    )

    assert [(t.role, t.content) for t in turns] == [("user", "find mugs"), ("assistant", "Here are mugs")]


async def test_transcript_is_empty_without_state_and_never_500s(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    async with SessionFactory() as session:
        conversation = Conversation(tenant_id=issued.tenant.id, customer_ref="c")
        session.add(conversation)
        await session.commit()

    empty = await client.get(f"{ADMIN}/conversations/{conversation.id}", headers=admin())

    async def boom(config: Any) -> None:
        raise RuntimeError("db down")

    runtime.checkpointer.aget_tuple = boom
    broken = await client.get(f"{ADMIN}/conversations/{conversation.id}", headers=admin())

    assert empty.status_code == 200 and empty.json()["messages"] == []
    assert broken.status_code == 200 and broken.json()["messages"] == []
    assert (await client.get(f"{ADMIN}/conversations/{uuid.uuid4()}", headers=admin())).status_code == 404


async def test_delete_conversation_removes_row_and_thread(client: AsyncClient, runtime: Any) -> None:
    issued = await make_tenant("acme")
    conversation_id = await chat_once(client, issued, runtime)

    deleted = await client.delete(f"{ADMIN}/conversations/{conversation_id}", headers=admin())
    gone = await client.get(f"{ADMIN}/conversations/{conversation_id}", headers=admin())

    config = {"configurable": {"thread_id": f"{issued.tenant.id}:{conversation_id}"}}
    assert deleted.status_code == 204 and gone.status_code == 404
    assert await runtime.checkpointer.aget_tuple(config) is None
    async with SessionFactory() as session:
        actions = list(await session.scalars(select(AuditLog.action)))
    assert "conversation.delete" in actions
