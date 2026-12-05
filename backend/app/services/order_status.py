"""Customer-facing status of the orders a browser placed through chat (powers the widget's tracking card)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import get_order_lookup_limiter, get_order_lookup_tenant_limiter
from app.models import Order
from app.schemas.chat import CustomerOrderOut
from app.services.order_lookup import own_chat_orders_filter
from app.services.tracking import safe_tracking_url

MAX_ORDERS = 10


def is_rate_limited(tenant_id: uuid.UUID, customer_ref: str) -> bool:
    """Own counters (prefix `status:`), same limits as the assistant's lookups, so polling cannot starve them."""
    per_customer = get_order_lookup_limiter().retry_after(f"status:{tenant_id}:{customer_ref}")
    per_tenant = get_order_lookup_tenant_limiter().retry_after(f"status:{tenant_id}")
    return per_customer is not None or per_tenant is not None


def to_customer_order(order: Order) -> CustomerOrderOut:
    return CustomerOrderOut(
        reference=str(order.id)[:8].upper(),
        order_number=order.external_order_id,
        status=order.status,
        fulfillment_status=order.fulfillment_status,
        payment_status=order.payment_status,
        tracking_number=order.tracking_number,
        tracking_url=safe_tracking_url(order.tracking_url),
        total=order.total,
        currency=order.currency,
        updated_at=order.store_updated_at or order.created_at,
    )


async def list_chat_orders(
    session: AsyncSession, tenant_id: uuid.UUID, customer_ref: str, limit: int
) -> list[CustomerOrderOut]:
    """Newest first, only orders this exact customer_ref placed through chat in this tenant."""
    rows = await session.scalars(
        select(Order)
        .where(*own_chat_orders_filter(tenant_id, customer_ref))
        .order_by(Order.created_at.desc(), Order.id)
        .limit(max(1, min(limit, MAX_ORDERS)))
    )
    return [to_customer_order(order) for order in rows]
