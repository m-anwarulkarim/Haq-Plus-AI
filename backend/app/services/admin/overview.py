from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import Conversation, Order, Product, Tenant
from app.schemas.admin.common import CurrencyAmount
from app.schemas.admin.overview import DailyStat, Overview, PlatformProblem, TopTenant
from app.services.admin import audit
from app.services.admin.pagination import PageParams
from app.services.analytics_service import day_start_utc

DEFAULT_CURRENCY = "BDT"
SERIES_DAYS = 14
TOP_TENANTS = 5
TOP_WINDOW_DAYS = 30
RECENT_PROBLEMS = 10
RECENT_AUDIT = 8
CONFIRMED = Order.status == "confirmed"


async def _count(session: AsyncSession, *conditions: object) -> int:
    return await session.scalar(select(func.count()).where(*conditions)) or 0


async def _sales_by_currency(session: AsyncSession, since: datetime) -> list[CurrencyAmount]:
    rows = (
        await session.execute(
            select(Order.currency, func.sum(Order.total))
            .where(CONFIRMED, Order.created_at >= since)
            .group_by(Order.currency)
            .order_by(Order.currency)
        )
    ).all()
    return [CurrencyAmount(currency=currency, amount=amount) for currency, amount in rows]


async def _daily(session: AsyncSession, zone: ZoneInfo, zone_name: str) -> tuple[str, list[DailyStat]]:
    local_day = cast(func.timezone(zone_name, Order.created_at), Date)
    rows = (
        await session.execute(
            select(local_day, Order.currency, func.sum(Order.total), func.count())
            .where(CONFIRMED, Order.created_at >= day_start_utc(zone, SERIES_DAYS - 1))
            .group_by(local_day, Order.currency)
        )
    ).all()
    sales: dict[date, dict[str, Decimal]] = defaultdict(dict)
    orders: dict[date, int] = defaultdict(int)
    window_totals: dict[str, Decimal] = defaultdict(Decimal)
    for day, currency, total, count in rows:
        sales[day][currency] = total
        orders[day] += count
        window_totals[currency] += total
    chart_currency = max(window_totals, key=lambda c: window_totals[c], default=DEFAULT_CURRENCY)

    today = datetime.now(zone).date()
    series = []
    for offset in range(SERIES_DAYS - 1, -1, -1):
        day = today - timedelta(days=offset)
        by_currency = sales.get(day, {})
        series.append(
            DailyStat(
                date=day,
                orders=orders.get(day, 0),
                sales=by_currency.get(chart_currency, Decimal("0")),
                sales_by_currency=[
                    CurrencyAmount(currency=c, amount=by_currency[c]) for c in sorted(by_currency)
                ],
            )
        )
    return chart_currency, series


async def _top_tenants(session: AsyncSession) -> list[TopTenant]:
    since = day_start_utc(ZoneInfo(get_settings().business_timezone), TOP_WINDOW_DAYS - 1)
    total = func.sum(Order.total)
    rows = (
        await session.execute(
            select(Tenant.id, Tenant.name, func.count(), total, Order.currency)
            .join(Tenant, Tenant.id == Order.tenant_id)
            .where(CONFIRMED, Order.created_at >= since)
            .group_by(Tenant.id, Tenant.name, Order.currency)
            .order_by(total.desc())
            .limit(TOP_TENANTS)
        )
    ).all()
    return [
        TopTenant(id=r[0], name=r[1], orders=r[2], sales=r[3], currency=r[4]) for r in rows
    ]


async def _problems(session: AsyncSession) -> list[PlatformProblem]:
    rows = (
        await session.execute(
            select(Order, Tenant.name)
            .join(Tenant, Tenant.id == Order.tenant_id)
            .where(Order.status == "failed")
            .order_by(Order.created_at.desc())
            .limit(RECENT_PROBLEMS)
        )
    ).all()
    return [
        PlatformProblem(
            order_id=order.id,
            reference=str(order.id)[:8].upper(),
            tenant_id=order.tenant_id,
            tenant_name=name,
            reason=order.failure_reason,
            total=order.total,
            currency=order.currency,
            created_at=order.created_at,
        )
        for order, name in rows
    ]


async def build_overview(session: AsyncSession) -> Overview:
    zone_name = get_settings().business_timezone
    zone = ZoneInfo(zone_name)
    today_start = day_start_utc(zone)

    tenants_total = await _count(session, Tenant.id.is_not(None))
    tenants_active = await _count(session, Tenant.is_active.is_(True))
    today_orders = await _count(session, CONFIRMED, Order.created_at >= today_start)
    chart_currency, daily = await _daily(session, zone, zone_name)
    recent_logs, _ = await audit.list_logs(session, PageParams(page=1, page_size=RECENT_AUDIT))

    return Overview(
        tenants_total=tenants_total,
        tenants_active=tenants_active,
        tenants_suspended=tenants_total - tenants_active,
        today_orders=today_orders,
        today_sales_by_currency=await _sales_by_currency(session, today_start),
        pending_orders=await _count(session, Order.status == "pending"),
        failed_orders_total=await _count(session, Order.status == "failed"),
        conversations_today=await _count(session, Conversation.created_at >= today_start),
        products_total=await _count(session, Product.id.is_not(None)),
        chart_currency=chart_currency,
        daily=daily,
        top_tenants=await _top_tenants(session),
        recent_problems=await _problems(session),
        recent_audit=[audit.to_out(entry, name) for entry, name in recent_logs],
    )
