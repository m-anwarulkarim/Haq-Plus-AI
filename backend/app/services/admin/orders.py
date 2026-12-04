import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import String, cast, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models import Order, OrderItem, Tenant
from app.schemas.admin.common import TenantRef
from app.schemas.admin.orders import (
    AdminOrderDetail,
    AdminOrderItem,
    AdminOrderListItem,
    OrderPiiOut,
    OrderUpdate,
)
from app.schemas.order import OrderStateOut
from app.services import order_push, pii
from app.services.admin import audit
from app.services.admin.errors import ConflictError, NotFoundError
from app.services.admin.pagination import PageParams, paginate
from app.services.product_service import escape_like

AUDITED_FIELDS = (
    "status",
    "failure_reason",
    "external_order_id",
    "fulfillment_status",
    "payment_status",
    "tracking_number",
    "tracking_url",
)


def _local_day_start(day: date) -> datetime:
    zone = ZoneInfo(get_settings().business_timezone)
    return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(UTC)


def _list_item(order: Order, tenant_name: str, items_count: int) -> dict[str, Any]:
    return {
        **OrderStateOut.model_validate(order).model_dump(),
        "id": order.id,
        "reference": str(order.id)[:8].upper(),
        "tenant": TenantRef(id=order.tenant_id, name=tenant_name),
        "customer_ref": order.customer_ref,
        "total": order.total,
        "currency": order.currency,
        "items_count": items_count,
        "external_order_id": order.external_order_id,
        "created_at": order.created_at,
        **pii.contact_fields(order, masked=True),
    }


def _detail(order: Order, tenant_name: str) -> AdminOrderDetail:
    return AdminOrderDetail(
        **_list_item(order, tenant_name, len(order.items)),
        items=[
            AdminOrderItem(
                id=item.id,
                product_id=item.product_id,
                product_name=item.product_name,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=item.unit_price * item.quantity,
                variant_label=item.variant_label,
            )
            for item in order.items
        ],
    )


async def _load(session: AsyncSession, order_id: uuid.UUID) -> tuple[Order, str]:
    row = (
        await session.execute(
            select(Order, Tenant.name)
            .join(Tenant, Tenant.id == Order.tenant_id)
            .where(Order.id == order_id)
            .options(selectinload(Order.items))
        )
    ).first()
    if row is None:
        raise NotFoundError("Order")
    return row[0], row[1]


def _contact_matches(term: str) -> list[Any]:
    """A searched phone number or email matches through the keyed hashes (never the ciphertext)."""
    matches: list[Any] = []
    if phone := pii.phone_hash(term):
        matches.append(Order.customer_phone_hash == phone)
    if email := pii.email_hash(term):
        matches.append(Order.customer_email_hash == email)
    return matches


async def list_orders(
    session: AsyncSession,
    params: PageParams,
    *,
    tenant_id: uuid.UUID | None,
    status: str | None,
    search: str | None,
    date_from: date | None,
    date_to: date | None,
    fulfillment_status: str | None = None,
    payment_status: str | None = None,
    source: str | None = None,
) -> tuple[list[AdminOrderListItem], int]:
    items_count = (
        select(func.count()).where(OrderItem.order_id == Order.id).correlate(Order).scalar_subquery()
    )
    stmt = (
        select(Order, Tenant.name, items_count.label("items_count"))
        .join(Tenant, Tenant.id == Order.tenant_id)
        .order_by(Order.created_at.desc(), Order.id)
    )
    if tenant_id:
        stmt = stmt.where(Order.tenant_id == tenant_id)
    for column, value in (
        (Order.status, status),
        (Order.fulfillment_status, fulfillment_status),
        (Order.payment_status, payment_status),
        (Order.source, source),
    ):
        if value:
            stmt = stmt.where(column == value)
    if date_from:
        stmt = stmt.where(Order.created_at >= _local_day_start(date_from))
    if date_to:
        stmt = stmt.where(Order.created_at < _local_day_start(date_to + timedelta(days=1)))
    for term in (search or "").split()[:6]:
        pattern = f"%{escape_like(term)}%"
        prefix = f"{escape_like(term)}%"
        stmt = stmt.where(
            or_(
                cast(Order.id, String).ilike(prefix, escape="\\"),
                Order.external_order_id.ilike(prefix, escape="\\"),
                Order.customer_ref.ilike(pattern, escape="\\"),
                *_contact_matches(term),
                exists().where(
                    OrderItem.order_id == Order.id, OrderItem.product_name.ilike(pattern, escape="\\")
                ),
            )
        )
    count = select(func.count()).select_from(
        stmt.with_only_columns(Order.id).order_by(None).subquery()
    )
    rows, total = await paginate(session, stmt, params, count)
    return [AdminOrderListItem(**_list_item(r[0], r[1], r[2])) for r in rows], total


async def get_order(session: AsyncSession, order_id: uuid.UUID) -> AdminOrderDetail:
    order, tenant_name = await _load(session, order_id)
    return _detail(order, tenant_name)


async def update_order(
    session: AsyncSession, order_id: uuid.UUID, data: OrderUpdate
) -> AdminOrderDetail:
    order, tenant_name = await _load(session, order_id)
    requested = data.model_dump(exclude_unset=True)
    if requested.get("status") == "confirmed":
        requested["failure_reason"] = None
    if requested.get("status") in {"confirmed", "cancelled"}:
        order.failure_kind = order.next_push_at = None  # nothing left to retry automatically
    before = {field: getattr(order, field) for field in AUDITED_FIELDS}
    for field, value in requested.items():
        setattr(order, field, value)
    diff = audit.changes(before, {f: getattr(order, f) for f in AUDITED_FIELDS}, AUDITED_FIELDS)
    if diff:
        audit.record(
            session,
            action="order.update",
            entity_type="order",
            entity_id=order.id,
            tenant_id=order.tenant_id,
            summary=f"Updated {', '.join(diff)} of order {str(order.id)[:8].upper()}",
            details=diff,
        )
    await session.commit()
    return _detail(order, tenant_name)


async def view_pii(session: AsyncSession, order_id: uuid.UUID) -> OrderPiiOut:
    """Decrypted contact details; the audit row records THAT it was viewed, never the values."""
    order, _ = await _load(session, order_id)
    contact = pii.read_contact(order)
    audit.record(
        session,
        action="order.pii_view",
        entity_type="order",
        entity_id=order.id,
        tenant_id=order.tenant_id,
        summary=f"Viewed customer details of order {str(order.id)[:8].upper()}",
        details={"reference": str(order.id)[:8].upper()},
    )
    await session.commit()
    return OrderPiiOut(
        customer_name=contact.name,
        customer_phone=contact.phone,
        customer_email=contact.email,
        shipping_address=contact.address,
        shipping_address_parts=contact.address_parts,
        pii_erased_at=order.pii_erased_at,
    )


async def retry_push(session: AsyncSession, order_id: uuid.UUID) -> AdminOrderDetail:
    order, _ = await _load(session, order_id)
    tenant_id = order.tenant_id
    try:
        updated = await order_push.retry_push(session, tenant_id, order_id)
    except order_push.OrderNotRetryableError as exc:
        raise ConflictError("Only failed orders can be retried") from exc
    audit.record(
        session,
        action="order.retry_push",
        entity_type="order",
        entity_id=order_id,
        tenant_id=tenant_id,
        summary=f"Retried sending order {str(order_id)[:8].upper()} to the store",
        details={"result": updated.status, "push_attempts": updated.push_attempts},
    )
    await session.commit()
    return await get_order(session, order_id)


async def delete_order(session: AsyncSession, order_id: uuid.UUID) -> None:
    order, _ = await _load(session, order_id)
    audit.record(
        session,
        action="order.delete",
        entity_type="order",
        entity_id=order.id,
        tenant_id=order.tenant_id,
        summary=f"Deleted order {str(order.id)[:8].upper()}",
        details={
            "status": order.status,
            "total": order.total,
            "currency": order.currency,
            "customer_ref": order.customer_ref,
        },
    )
    await session.delete(order)
    await session.commit()
