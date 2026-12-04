import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.admin.audit import AuditLogOut
from app.schemas.admin.common import CurrencyAmount


class DailyStat(BaseModel):
    date: date
    orders: int
    sales: Decimal = Field(description="Confirmed sales in `chart_currency` (single series for charts).")
    sales_by_currency: list[CurrencyAmount]


class TopTenant(BaseModel):
    id: uuid.UUID
    name: str
    orders: int
    sales: Decimal
    currency: str


class PlatformProblem(BaseModel):
    order_id: uuid.UUID
    reference: str
    tenant_id: uuid.UUID
    tenant_name: str
    reason: str | None
    total: Decimal
    currency: str
    created_at: datetime


class Overview(BaseModel):
    tenants_total: int
    tenants_active: int
    tenants_suspended: int
    today_orders: int
    today_sales_by_currency: list[CurrencyAmount]
    pending_orders: int
    failed_orders_total: int
    conversations_today: int
    products_total: int
    chart_currency: str
    daily: list[DailyStat]
    top_tenants: list[TopTenant]
    recent_problems: list[PlatformProblem]
    recent_audit: list[AuditLogOut]
