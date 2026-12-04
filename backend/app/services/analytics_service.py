import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import (
    Category,
    Conversation,
    Integration,
    Order,
    OrderItem,
    Product,
    ProductCategory,
)
from app.models.order import FULFILLMENT_STATUSES
from app.schemas.analytics import (
    AnalyticsSummary,
    DailySales,
    IntegrationHealth,
    ProblemOrder,
    TopCategory,
    TopProduct,
)

DEFAULT_CURRENCY = "BDT"
SERIES_DAYS = 7
RECENT_PROBLEMS = 10
TOP_DAYS = 30
TOP_LIMIT = 5
STUCK_AFTER = timedelta(hours=48)


def day_start_utc(zone: ZoneInfo, days_ago: int = 0) -> datetime:
    local_midnight = datetime.now(zone).replace(hour=0, minute=0, second=0, microsecond=0)
    return (local_midnight - timedelta(days=days_ago)).astimezone(UTC)


async def _tenant_currency(session: AsyncSession, tenant_id: uuid.UUID) -> str:
    """Currency the tenant trades in: latest order, else any product, else the platform default."""
    latest_order = await session.scalar(
        select(Order.currency)
        .where(Order.tenant_id == tenant_id)
        .order_by(Order.created_at.desc())
        .limit(1)
    )
    if latest_order:
        return latest_order
    product = await session.scalar(select(Product.currency).where(Product.tenant_id == tenant_id).limit(1))
    return product or DEFAULT_CURRENCY


async def _top_products(session: AsyncSession, tenant_id: uuid.UUID) -> list[TopProduct]:
    since = datetime.now(UTC) - timedelta(days=TOP_DAYS)
    quantity = func.sum(OrderItem.quantity)
    revenue = func.sum(OrderItem.quantity * OrderItem.unit_price)
    rows = await session.execute(
        select(OrderItem.product_id, OrderItem.product_name, quantity, revenue)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.tenant_id == tenant_id, Order.status == "confirmed", Order.created_at >= since)
        .group_by(OrderItem.product_id, OrderItem.product_name)
        .order_by(quantity.desc(), revenue.desc(), OrderItem.product_name)
        .limit(TOP_LIMIT)
    )
    return [TopProduct(product_id=pid, name=name, quantity=qty, revenue=rev) for pid, name, qty, rev in rows]


async def _top_categories(session: AsyncSession, tenant_id: uuid.UUID) -> list[TopCategory]:
    since = datetime.now(UTC) - timedelta(days=TOP_DAYS)
    quantity = func.sum(OrderItem.quantity)
    revenue = func.sum(OrderItem.quantity * OrderItem.unit_price)
    rows = await session.execute(
        select(Category.id, Category.name, quantity, revenue)
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(ProductCategory, ProductCategory.product_id == OrderItem.product_id)
        .join(Category, Category.id == ProductCategory.category_id)
        .where(
            Order.tenant_id == tenant_id,
            Category.tenant_id == tenant_id,
            Order.status == "confirmed",
            Order.created_at >= since,
        )
        .group_by(Category.id, Category.name)
        .order_by(quantity.desc(), revenue.desc(), Category.name)
        .limit(TOP_LIMIT)
    )
    return [TopCategory(category_id=cid, name=name, quantity=qty, revenue=rev) for cid, name, qty, rev in rows]


async def _fulfillment_breakdown(
    session: AsyncSession, tenant_id: uuid.UUID
) -> tuple[dict[str, int], int]:
    """Confirmed orders per fulfilment status (every status present) and how many are stuck."""
    rows = (
        await session.execute(
            select(Order.fulfillment_status, func.count())
            .where(Order.tenant_id == tenant_id, Order.status == "confirmed")
            .group_by(Order.fulfillment_status)
        )
    ).all()
    counts = dict.fromkeys(FULFILLMENT_STATUSES, 0) | {status: count for status, count in rows}
    cutoff = datetime.now(UTC) - STUCK_AFTER
    stuck = await session.scalar(
        select(func.count()).where(
            Order.tenant_id == tenant_id,
            Order.status == "confirmed",
            Order.fulfillment_status.in_(("unfulfilled", "processing")),
            func.coalesce(Order.store_created_at, Order.created_at) < cutoff,
        )
    )
    return counts, stuck or 0


async def build_summary(session: AsyncSession, tenant_id: uuid.UUID) -> AnalyticsSummary:
    zone_name = get_settings().business_timezone
    zone = ZoneInfo(zone_name)
    today_start = day_start_utc(zone)
    series_start = day_start_utc(zone, SERIES_DAYS - 1)

    confirmed = Order.tenant_id == tenant_id, Order.status == "confirmed"

    today_sales, today_orders = (
        await session.execute(
            select(func.coalesce(func.sum(Order.total), 0), func.count()).where(
                *confirmed, Order.created_at >= today_start
            )
        )
    ).one()
    pending = await session.scalar(
        select(func.count()).where(Order.tenant_id == tenant_id, Order.status == "pending")
    )
    failed_total = await session.scalar(
        select(func.count()).where(Order.tenant_id == tenant_id, Order.status == "failed")
    )
    conversations_today, converted_today = (
        await session.execute(
            select(func.count(), func.count(Conversation.order_id)).where(
                Conversation.tenant_id == tenant_id, Conversation.created_at >= today_start
            )
        )
    ).one()
    active_products = await session.scalar(
        select(func.count()).where(Product.tenant_id == tenant_id, Product.is_active.is_(True))
    )

    local_day = cast(func.timezone(zone_name, Order.created_at), Date)
    rows = (
        await session.execute(
            select(local_day, func.sum(Order.total), func.count())
            .where(*confirmed, Order.created_at >= series_start)
            .group_by(local_day)
        )
    ).all()
    by_day: dict[date, tuple[Decimal, int]] = {day: (total, count) for day, total, count in rows}
    today_local = datetime.now(zone).date()
    daily = []
    for offset in range(SERIES_DAYS - 1, -1, -1):
        day = today_local - timedelta(days=offset)
        total, count = by_day.get(day, (Decimal("0"), 0))
        daily.append(DailySales(date=day, sales=total, orders=count))

    problems = await session.scalars(
        select(Order)
        .where(Order.tenant_id == tenant_id, Order.status == "failed")
        .order_by(Order.created_at.desc())
        .limit(RECENT_PROBLEMS)
    )
    integration = await session.scalar(select(Integration).where(Integration.tenant_id == tenant_id))
    by_fulfillment, stuck = await _fulfillment_breakdown(session, tenant_id)

    return AnalyticsSummary(
        currency=await _tenant_currency(session, tenant_id),
        today_sales=today_sales,
        today_orders=today_orders,
        pending_orders=pending or 0,
        failed_orders_total=failed_total or 0,
        conversations_today=conversations_today,
        conversion_rate_today=round(converted_today / conversations_today, 4) if conversations_today else 0.0,
        active_products=active_products or 0,
        daily_sales=daily,
        recent_problems=[
            ProblemOrder(
                reference=str(order.id)[:8].upper(),
                reason=order.failure_reason,
                total=order.total,
                currency=order.currency,
                created_at=order.created_at,
            )
            for order in problems
        ],
        integration=IntegrationHealth(
            configured=integration is not None,
            last_sync_at=integration.last_sync_at if integration else None,
            last_sync_error=integration.last_sync_error if integration else None,
        ),
        top_products=await _top_products(session, tenant_id),
        top_categories=await _top_categories(session, tenant_id),
        orders_by_fulfillment=by_fulfillment,
        unfulfilled_over_48h=stuck,
    )
