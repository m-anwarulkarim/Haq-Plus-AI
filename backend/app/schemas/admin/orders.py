import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.admin.common import TenantRef
from app.schemas.order import FulfillmentStatus, OrderStateOut, OrderStatus, PaymentStatus

__all__ = [
    "AdminOrderDetail",
    "AdminOrderItem",
    "AdminOrderListItem",
    "OrderPiiOut",
    "OrderStatus",
    "OrderUpdate",
]


class AdminOrderItem(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID | None
    product_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    variant_label: str | None = None


class AdminOrderListItem(OrderStateOut):
    id: uuid.UUID
    reference: str
    tenant: TenantRef
    customer_ref: str
    total: Decimal
    currency: str
    items_count: int
    external_order_id: str | None
    created_at: datetime
    # Contact details are MASKED here; GET /admin/orders/{id}/pii returns them (and is audited).
    customer_name: str | None = None
    customer_phone: str | None = None
    customer_email: str | None = None
    shipping_address: str | None = None
    contact_masked: bool = True


class AdminOrderDetail(AdminOrderListItem):
    items: list[AdminOrderItem]


class OrderPiiOut(BaseModel):
    """Decrypted customer details of one order (every read writes an `order.pii_view` audit row)."""

    customer_name: str | None
    customer_phone: str | None
    customer_email: str | None
    shipping_address: str | None
    shipping_address_parts: dict[str, Any] | None
    pii_erased_at: datetime | None


class OrderUpdate(BaseModel):
    status: OrderStatus | None = None
    failure_reason: Annotated[str, StringConstraints(max_length=2000)] | None = None
    external_order_id: Annotated[str, StringConstraints(max_length=200)] | None = Field(default=None)
    fulfillment_status: FulfillmentStatus | None = None
    payment_status: PaymentStatus | None = None
    tracking_number: Annotated[str, StringConstraints(max_length=200)] | None = None
    tracking_url: Annotated[str, StringConstraints(max_length=1000, pattern=r"^https?://\S+$")] | None = None

    @model_validator(mode="after")
    def _reject_null_state(self) -> Self:
        for field in ("status", "fulfillment_status", "payment_status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
