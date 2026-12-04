import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models import Order
from app.services import pii

OrderStatus = Literal["pending", "confirmed", "failed", "cancelled"]
FulfillmentStatus = Literal["unfulfilled", "processing", "shipped", "delivered", "cancelled", "returned"]
PaymentStatus = Literal["unpaid", "paid", "partially_paid", "refunded"]
OrderSource = Literal["chat", "store"]


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_name: str
    quantity: int
    unit_price: Decimal
    variant_label: str | None = None


class OrderStateOut(BaseModel):
    """Lifecycle, fulfilment, payment and delivery-tracking fields shared by tenant and admin."""

    model_config = ConfigDict(from_attributes=True)

    status: OrderStatus
    fulfillment_status: FulfillmentStatus
    payment_status: PaymentStatus
    source: OrderSource
    external_status_text: str | None
    tracking_number: str | None
    tracking_url: str | None
    store_created_at: datetime | None
    store_updated_at: datetime | None
    failure_reason: str | None
    failure_kind: Literal["permanent", "retryable"] | None
    push_attempts: int
    next_push_at: datetime | None
    pii_erased_at: datetime | None
    shipping_amount: Decimal | None = None  # the store's delivery charge, when it reported one
    quoted_total: Decimal | None = None  # total shown to the customer in chat (set for chat orders)


class OrderOut(OrderStateOut):
    """What the business owner sees for their own tenant: full contact details."""

    id: uuid.UUID
    customer_ref: str
    total: Decimal
    currency: str
    external_order_id: str | None
    created_at: datetime
    items: list[OrderItemOut]
    customer_name: str | None = Field(default=None)
    customer_phone: str | None = None
    customer_email: str | None = None
    shipping_address: str | None = None

    @computed_field
    @property
    def reference(self) -> str:
        return str(self.id)[:8].upper()

    @classmethod
    def from_order(cls, order: Order) -> "OrderOut":
        return cls.model_validate(order).model_copy(update=pii.contact_fields(order, masked=False))
