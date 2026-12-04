import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Order


async def list_orders(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    status: str | None = None,
    fulfillment_status: str | None = None,
    payment_status: str | None = None,
    source: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Order]:
    stmt = select(Order).where(Order.tenant_id == tenant_id).options(selectinload(Order.items))
    for column, value in (
        (Order.status, status),
        (Order.fulfillment_status, fulfillment_status),
        (Order.payment_status, payment_status),
        (Order.source, source),
    ):
        if value:
            stmt = stmt.where(column == value)
    result = await session.scalars(stmt.order_by(Order.created_at.desc(), Order.id).limit(limit).offset(offset))
    return list(result)


async def get_order(session: AsyncSession, tenant_id: uuid.UUID, order_id: uuid.UUID) -> Order | None:
    return await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.tenant_id == tenant_id)
        .options(selectinload(Order.items))
    )
