import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runtime import ChatRuntime
from app.models import ApiKey, Conversation, Integration, Order, Product, Tenant
from app.models.order import ORDER_STATUSES
from app.schemas.admin.common import CurrencyAmount
from app.schemas.admin.tenants import (
    KeysSummary,
    TenantCreate,
    TenantDetail,
    TenantListItem,
    TenantOut,
    TenantUpdate,
)
from app.schemas.integration import IntegrationOut
from app.services import tenant_service
from app.services.admin import agent_data, audit
from app.services.admin.errors import ConflictError, InvalidRequestError, NotFoundError
from app.services.admin.pagination import PageParams, paginate
from app.services.product_service import escape_like

EDITABLE_FIELDS = (
    "name",
    "slug",
    "contact_email",
    "notes",
    "is_active",
    "chat_enabled",
    "image_search_enabled",
    "live_call_enabled",
    "web_push_enabled",
    "merchant_ai_enabled",
    "plan_name",
    "monthly_fee_bdt",
    "subscription_expires_at",
    "merchant_ai_features",
    "portal_menus",
    "assistant_instructions",
    "pii_retention_days",
)
SALES_WINDOW_DAYS = 30
SORTS = {
    "created_desc": lambda sales: (Tenant.created_at.desc(),),
    "name_asc": lambda sales: (func.lower(Tenant.name), Tenant.created_at.desc()),
    "sales_desc": lambda sales: (sales.desc(), Tenant.created_at.desc()),
}


async def get_tenant(session: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFoundError("Tenant")
    return tenant


def _snapshot(tenant: Tenant) -> dict[str, Any]:
    return {field: getattr(tenant, field) for field in EDITABLE_FIELDS}


async def _slug_taken(session: AsyncSession, slug: str, *, except_id: uuid.UUID | None = None) -> bool:
    stmt = select(Tenant.id).where(Tenant.slug == slug)
    if except_id:
        stmt = stmt.where(Tenant.id != except_id)
    return await session.scalar(stmt) is not None


def _slug_conflict() -> ConflictError:
    return ConflictError("That slug is already in use")


async def create_tenant(
    session: AsyncSession, data: TenantCreate
) -> tenant_service.IssuedKeys:
    if await _slug_taken(session, data.slug):
        raise _slug_conflict()
    issued = await tenant_service.issue_tenant(
        session, data.name, data.slug, contact_email=data.contact_email, notes=data.notes
    )
    audit.record(
        session,
        action="tenant.create",
        entity_type="tenant",
        entity_id=issued.tenant.id,
        tenant_id=issued.tenant.id,
        summary=f"Created tenant {issued.tenant.name}",
        details={"name": data.name, "slug": data.slug, "contact_email": data.contact_email},
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise _slug_conflict() from exc
    return issued


async def update_tenant(session: AsyncSession, tenant_id: uuid.UUID, data: TenantUpdate) -> Tenant:
    tenant = await get_tenant(session, tenant_id)
    requested = data.model_dump(exclude_unset=True)
    if "slug" in requested and await _slug_taken(session, requested["slug"], except_id=tenant.id):
        raise _slug_conflict()

    before = _snapshot(tenant)
    for field, value in requested.items():
        setattr(tenant, field, value)
    diff = audit.changes(before, _snapshot(tenant), EDITABLE_FIELDS)

    status_change = diff.pop("is_active", None)
    if diff:
        audit.record(
            session,
            action="tenant.update",
            entity_type="tenant",
            entity_id=tenant.id,
            tenant_id=tenant.id,
            summary=f"Updated {', '.join(diff)} of tenant {tenant.name}",
            details=diff,
        )
    if status_change:
        suspended = status_change["new"] is False
        audit.record(
            session,
            action="tenant.suspend" if suspended else "tenant.activate",
            entity_type="tenant",
            entity_id=tenant.id,
            tenant_id=tenant.id,
            summary=f"{'Suspended' if suspended else 'Reactivated'} tenant {tenant.name}",
            details={"is_active": status_change},
        )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise _slug_conflict() from exc
    await session.refresh(tenant)
    return tenant


async def delete_tenant(
    session: AsyncSession, tenant_id: uuid.UUID, confirm_slug: str, runtime: ChatRuntime
) -> None:
    tenant = await get_tenant(session, tenant_id)
    if confirm_slug != tenant.slug:
        raise InvalidRequestError("confirm_slug does not match the tenant slug")

    conversation_ids = list(
        await session.scalars(select(Conversation.id).where(Conversation.tenant_id == tenant_id))
    )
    audit.record(
        session,
        action="tenant.delete",
        entity_type="tenant",
        entity_id=tenant.id,
        tenant_id=tenant.id,
        summary=f"Deleted tenant {tenant.name}",
        details={"name": tenant.name, "slug": tenant.slug},
    )
    await session.delete(tenant)
    await session.commit()
    # After the commit: the tenant is gone even if the LangGraph cleanup fails.
    await agent_data.delete_threads(runtime, tenant_id, conversation_ids)
    await agent_data.delete_memories(runtime, tenant_id)


def _since(days: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=days)


def _count_of(model: type[Product] | type[Order] | type[Conversation]):
    return select(func.count()).where(model.tenant_id == Tenant.id).correlate(Tenant).scalar_subquery()


def _list_stmt(search: str | None, status: str, sort: str) -> Select[Any]:
    sales_30d = (
        select(func.coalesce(func.sum(Order.total), 0))
        .where(
            Order.tenant_id == Tenant.id,
            Order.status == "confirmed",
            Order.created_at >= _since(SALES_WINDOW_DAYS),
        )
        .correlate(Tenant)
        .scalar_subquery()
    )
    stmt = select(
        Tenant,
        _count_of(Product).label("products_count"),
        _count_of(Order).label("orders_count"),
        _count_of(Conversation).label("conversations_count"),
        select(func.max(Order.created_at))
        .where(Order.tenant_id == Tenant.id)
        .correlate(Tenant)
        .scalar_subquery()
        .label("last_order_at"),
        exists().where(Integration.tenant_id == Tenant.id).label("integration_configured"),
        select(Integration.last_sync_at)
        .where(Integration.tenant_id == Tenant.id)
        .correlate(Tenant)
        .scalar_subquery()
        .label("last_sync_at"),
    ).order_by(*SORTS[sort](sales_30d))
    if status != "all":
        stmt = stmt.where(Tenant.is_active.is_(status == "active"))
    for term in (search or "").split()[:6]:
        pattern = f"%{escape_like(term)}%"
        stmt = stmt.where(
            or_(
                Tenant.name.ilike(pattern, escape="\\"),
                Tenant.slug.ilike(pattern, escape="\\"),
                Tenant.contact_email.ilike(pattern, escape="\\"),
            )
        )
    return stmt


async def list_tenants(
    session: AsyncSession, params: PageParams, *, search: str | None, status: str, sort: str
) -> tuple[list[TenantListItem], int]:
    stmt = _list_stmt(search, status, sort)
    count = select(func.count()).select_from(
        stmt.with_only_columns(Tenant.id).order_by(None).subquery()
    )
    rows, total = await paginate(session, stmt, params, count)
    items = [
        TenantListItem(
            id=row.Tenant.id,
            name=row.Tenant.name,
            slug=row.Tenant.slug,
            is_active=row.Tenant.is_active,
            contact_email=row.Tenant.contact_email,
            created_at=row.Tenant.created_at,
            products_count=row.products_count,
            orders_count=row.orders_count,
            conversations_count=row.conversations_count,
            last_order_at=row.last_order_at,
            integration_configured=row.integration_configured,
            last_sync_at=row.last_sync_at,
        )
        for row in rows
    ]
    return items, total


async def tenant_detail(session: AsyncSession, tenant_id: uuid.UUID) -> TenantDetail:
    tenant = await get_tenant(session, tenant_id)
    counts = (
        await session.execute(
            select(
                select(func.count()).where(Product.tenant_id == tenant_id).scalar_subquery(),
                select(func.count()).where(Order.tenant_id == tenant_id).scalar_subquery(),
                select(func.count()).where(Conversation.tenant_id == tenant_id).scalar_subquery(),
                select(func.max(Order.created_at)).where(Order.tenant_id == tenant_id).scalar_subquery(),
            )
        )
    ).one()
    integration = await session.scalar(select(Integration).where(Integration.tenant_id == tenant_id))
    keys = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(ApiKey.is_active.is_(True)),
                func.max(ApiKey.last_used_at),
            ).where(ApiKey.tenant_id == tenant_id)
        )
    ).one()
    sales = (
        await session.execute(
            select(Order.currency, func.sum(Order.total), func.count())
            .where(
                Order.tenant_id == tenant_id,
                Order.status == "confirmed",
                Order.created_at >= _since(SALES_WINDOW_DAYS),
            )
            .group_by(Order.currency)
            .order_by(Order.currency)
        )
    ).all()
    status_rows = (
        await session.execute(
            select(Order.status, func.count()).where(Order.tenant_id == tenant_id).group_by(Order.status)
        )
    ).all()
    breakdown = {status: 0 for status in ORDER_STATUSES} | {row[0]: row[1] for row in status_rows}

    return TenantDetail(
        **TenantOut.model_validate(tenant).model_dump(),
        products_count=counts[0],
        orders_count=counts[1],
        conversations_count=counts[2],
        last_order_at=counts[3],
        integration=IntegrationOut.from_integration(integration) if integration else None,
        keys=KeysSummary(total=keys[0], active=keys[1], last_used_at=keys[2]),
        sales_30d=[CurrencyAmount(currency=c, amount=amount) for c, amount, _ in sales],
        confirmed_orders_30d=sum(count for _, _, count in sales),
        order_status_breakdown=breakdown,
    )
