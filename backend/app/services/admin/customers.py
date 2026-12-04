"""Erasure of one customer's data on request (privacy). Audit rows never contain the identifier."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runtime import ChatRuntime
from app.models import Conversation, Order, OrderLookupState
from app.schemas.admin.customers import EraseCustomerIn, EraseCustomerOut
from app.services import pii
from app.services.admin import agent_data, audit
from app.services.admin.errors import InvalidRequestError
from app.services.admin.tenants import get_tenant

ERASE_BATCH = 5000


def _match(tenant_id: uuid.UUID, data: EraseCustomerIn) -> tuple[str, object]:
    """(identifier kind, SQL condition on orders of this tenant)."""
    if data.phone is not None:
        digest = pii.phone_hash(data.phone)
        if digest is None:
            raise InvalidRequestError("phone is not a valid phone number")
        return "phone", Order.customer_phone_hash == digest
    if data.email is not None:
        digest = pii.email_hash(data.email)
        if digest is None:
            raise InvalidRequestError("email is not a valid email address")
        return "email", Order.customer_email_hash == digest
    return "customer_ref", (Order.customer_ref == data.customer_ref) & (Order.source == "chat")


async def erase_customer(
    session: AsyncSession, tenant_id: uuid.UUID, data: EraseCustomerIn, runtime: ChatRuntime
) -> EraseCustomerOut:
    await get_tenant(session, tenant_id)
    kind, condition = _match(tenant_id, data)
    rows = (
        await session.execute(
            select(Order.id, Order.customer_ref, Order.source)
            .where(Order.tenant_id == tenant_id, condition)
            .limit(ERASE_BATCH)
        )
    ).all()
    order_ids = [row.id for row in rows]
    chat_refs = {row.customer_ref for row in rows if row.source == "chat"}
    if data.customer_ref:
        chat_refs.add(data.customer_ref)

    if order_ids:
        await session.execute(
            update(Order)
            .where(Order.tenant_id == tenant_id, Order.id.in_(order_ids))
            .values(**pii.erase_values(), pii_erased_at=datetime.now(UTC))
        )
    conversation_ids = list(
        await session.scalars(
            select(Conversation.id).where(
                Conversation.tenant_id == tenant_id,
                or_(Conversation.customer_ref.in_(chat_refs), Conversation.order_id.in_(order_ids)),
            )
        )
    )
    if conversation_ids:  # forget what was verified in those conversations
        await session.execute(
            delete(OrderLookupState).where(
                OrderLookupState.tenant_id == tenant_id,
                OrderLookupState.conversation_id.in_(conversation_ids),
            )
        )
    audit.record(
        session,
        action="customer.erase",
        entity_type="customer",
        tenant_id=tenant_id,
        summary="Erased a customer's data on request",
        details={"by": kind, "orders": len(order_ids), "conversations": len(conversation_ids)},
    )
    await session.commit()

    # After the commit: the database is already clean even if LangGraph cleanup fails.
    cleared = await agent_data.delete_threads(runtime, tenant_id, conversation_ids)
    memories = 0
    for customer_ref in chat_refs:
        memories += await agent_data.delete_customer_memories(runtime, tenant_id, customer_ref)
    return EraseCustomerOut(
        orders_erased=len(order_ids), conversations_cleared=cleared, memories_removed=memories
    )
