import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class DailySales(BaseModel):
    date: date
    sales: Decimal
    orders: int


class ProblemOrder(BaseModel):
    reference: str
    reason: str | None
    total: Decimal
    currency: str
    created_at: datetime


class IntegrationHealth(BaseModel):
    configured: bool
    last_sync_at: datetime | None
    last_sync_error: str | None


class TopProduct(BaseModel):
    product_id: uuid.UUID | None
    name: str
    quantity: int
    revenue: Decimal


class TopCategory(BaseModel):
    category_id: uuid.UUID
    name: str
    quantity: int
    revenue: Decimal


class AnalyticsSummary(BaseModel):
    currency: str
    today_sales: Decimal
    today_orders: int
    pending_orders: int
    failed_orders_total: int
    conversations_today: int
    conversion_rate_today: float
    active_products: int
    daily_sales: list[DailySales]
    recent_problems: list[ProblemOrder]
    integration: IntegrationHealth
    top_products: list[TopProduct] = []
    top_categories: list[TopCategory] = []
    orders_by_fulfillment: dict[str, int] = {}
    unfulfilled_over_48h: int = 0
