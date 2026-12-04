"""The ONE path by which store orders enter the database (scheduled/manual sync and webhooks).

Orders are matched by the store's order id (unique per tenant). A chat order we pushed earlier is
matched by the `reference` the store echoes and adopts the store's id. Only fields the payload
carries are updated; imported items replace the stored item list.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.integrations.orders_extract import OrderPayload
from app.models import Order, OrderItem, Product
from app.services import pii

STORE_CUSTOMER_REF = "store"
LOOKUP_BATCH = 500


@dataclass(frozen=True)
class OrdersUpsertResult:
    created: int = 0
    updated: int = 0
    skipped: int = 0


def _as_uuid(value: str | None) -> uuid.UUID | None:
    try:
        return uuid.UUID(value) if value else None
    except ValueError:
        return None


async def _load_by_external_ids(
    session: AsyncSession, tenant_id: uuid.UUID, ids: list[str]
) -> dict[str, Order]:
    rows = await session.scalars(
        select(Order)
        .where(Order.tenant_id == tenant_id, Order.external_order_id.in_(ids))
        .options(selectinload(Order.items))
        .execution_options(populate_existing=True)
    )
    return {order.external_order_id: order for order in rows if order.external_order_id}


async def _load_by_references(
    session: AsyncSession, tenant_id: uuid.UUID, references: list[uuid.UUID]
) -> dict[uuid.UUID, Order]:
    if not references:
        return {}
    rows = await session.scalars(
        select(Order)
        .where(
            Order.tenant_id == tenant_id,
            Order.id.in_(references),
            Order.source == "chat",
            Order.external_order_id.is_(None),
        )
        .options(selectinload(Order.items))
        .execution_options(populate_existing=True)
    )
    return {order.id: order for order in rows}


async def _product_ids(
    session: AsyncSession, tenant_id: uuid.UUID, orders: list[OrderPayload]
) -> dict[str, uuid.UUID]:
    wanted = {i.product_external_id for o in orders for i in o.items if i.product_external_id}
    if not wanted:
        return {}
    rows = await session.execute(
        select(Product.external_id, Product.id).where(
            Product.tenant_id == tenant_id, Product.external_id.in_(wanted)
        )
    )
    return {external_id: product_id for external_id, product_id in rows}


async def _insert_minimal(session: AsyncSession, tenant_id: uuid.UUID, p: OrderPayload) -> Order | None:
    """Claims the (tenant, store order id) slot. None means another writer got there first."""
    stmt = (
        insert(Order)
        .values(
            tenant_id=tenant_id,
            customer_ref=STORE_CUSTOMER_REF,
            external_order_id=p.external_id,
            source="store",
            status="confirmed",
            total=p.total,
            currency=p.currency,
        )
        .on_conflict_do_nothing(
            index_elements=["tenant_id", "external_order_id"],
            index_where=text("external_order_id IS NOT NULL"),
        )
        .returning(Order.id)
    )
    order_id = await session.scalar(stmt)
    if order_id is None:
        return None
    return await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.tenant_id == tenant_id)
        .options(selectinload(Order.items))
        .execution_options(populate_existing=True)
    )


def _placement_status(order: Order, p: OrderPayload) -> str:
    if p.fulfillment_status == "cancelled":
        return "cancelled"
    if p.fulfillment_status is not None or order.status in {"pending", "failed"}:
        return "confirmed"
    return order.status


def _store_pii(order: Order, p: OrderPayload, cutoff: datetime | None, now: datetime) -> None:
    if order.pii_erased_at is not None:
        return  # the store feed must never bring erased data back
    if cutoff is not None and p.store_created_at is not None and p.store_created_at < cutoff:
        order.pii_erased_at = now  # already past retention: never store it
        return
    pii.apply_contact(order, p.contact)


def _replace_items(order: Order, p: OrderPayload, products: dict[str, uuid.UUID]) -> None:
    order.items[:] = [
        OrderItem(
            product_id=products.get(line.product_external_id or ""),
            product_name=line.name,
            quantity=line.quantity,
            unit_price=line.unit_price,
            variant_external_id=line.variant_external_id,
            variant_label=line.variant_label,
        )
        for line in p.items
    ]


def _apply(
    order: Order, p: OrderPayload, products: dict[str, uuid.UUID], cutoff: datetime | None, now: datetime
) -> None:
    if p.total is not None:
        if order.quoted_total is None and order.source == "chat" and p.total != order.total:
            order.quoted_total = order.total  # remember what the customer was shown in chat
        order.total = p.total
        order.currency = p.currency
    order.status = _placement_status(order, p)
    if order.status == "confirmed":
        order.failure_reason = order.failure_kind = order.next_push_at = None
    if order.external_order_id is None:
        order.external_order_id = p.external_id
    provided = {
        "fulfillment_status": p.fulfillment_status,
        "payment_status": p.payment_status,
        "external_status_text": p.external_status_text,
        "tracking_number": p.tracking_number,
        "tracking_url": p.tracking_url,
        "store_created_at": p.store_created_at,
        "store_updated_at": p.store_updated_at,
    }
    for column, value in provided.items():
        if value is not None:
            setattr(order, column, value)
    _store_pii(order, p, cutoff, now)
    if p.items:
        _replace_items(order, p, products)


async def upsert_orders(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    orders: list[OrderPayload],
    *,
    pii_retention_days: int | None = None,
) -> OrdersUpsertResult:
    """Creates or updates orders for one tenant. The caller commits."""
    now = datetime.now(UTC)
    cutoff = now - timedelta(days=pii_retention_days) if pii_retention_days else None
    created = updated = skipped = 0
    for start in range(0, len(orders), LOOKUP_BATCH):
        batch = orders[start : start + LOOKUP_BATCH]
        by_external = await _load_by_external_ids(session, tenant_id, [o.external_id for o in batch])
        references = [r for o in batch if o.external_id not in by_external and (r := _as_uuid(o.reference))]
        by_reference = await _load_by_references(session, tenant_id, references)
        products = await _product_ids(session, tenant_id, batch)
        for payload in batch:
            order = by_external.get(payload.external_id)
            if order is None and (ref := _as_uuid(payload.reference)):
                order = by_reference.pop(ref, None)
            is_new = False
            if order is None:
                if payload.total is None:
                    skipped += 1
                    continue
                order = await _insert_minimal(session, tenant_id, payload)
                is_new = order is not None
                if order is None:  # lost a race to a concurrent webhook/sync
                    order = (await _load_by_external_ids(session, tenant_id, [payload.external_id]))[
                        payload.external_id
                    ]
            _apply(order, payload, products, cutoff, now)
            created += is_new
            updated += not is_new
        await session.flush()
    return OrdersUpsertResult(created=created, updated=updated, skipped=skipped)


__all__ = ["STORE_CUSTOMER_REF", "OrdersUpsertResult", "upsert_orders"]
