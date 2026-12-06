import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

# Unguessable by design: it scopes a customer's long-term memory, so clients must generate >= 16 random chars.
CUSTOMER_REF_PATTERN = r"^[A-Za-z0-9_-]{16,100}$"
CustomerRef = Annotated[str, StringConstraints(pattern=CUSTOMER_REF_PATTERN)]


class CustomerProfileIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = None
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    customer_ref: CustomerRef
    conversation_id: uuid.UUID | None = None
    customer_profile: CustomerProfileIn | None = None


class OrderOutcome(BaseModel):
    reference: str
    order_number: str | None = None  # the store's own number once it accepted the order
    status: str
    total: Decimal
    currency: str
    tracking_number: str | None = None
    tracking_url: str | None = None  # absolute http(s) link only


class CustomerOrderOut(BaseModel):
    """One order as its customer's widget may see it: no contact details, no address."""

    reference: str
    order_number: str | None
    status: str
    fulfillment_status: str
    payment_status: str
    tracking_number: str | None
    tracking_url: str | None
    total: Decimal
    currency: str
    updated_at: datetime


class ProductVariantCardOut(BaseModel):
    variant_id: str
    label: str
    price: str
    availability: str = "unknown"
    image_url: str | None = None


class ProductCardOut(BaseModel):
    product_id: str
    name: str
    price: str
    currency: str
    compare_at_price: str | None = None
    image_url: str | None = None
    availability: str = "unknown"
    description: str | None = None
    variants: list[ProductVariantCardOut] = Field(default_factory=list)


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    reply: str
    order: OrderOutcome | None = Field(default=None)
    products: list[ProductCardOut] = Field(default_factory=list)


class ChatImageForm(BaseModel):
    """Text fields of POST /chat/image (the file itself is validated separately)."""

    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    customer_ref: CustomerRef
    conversation_id: uuid.UUID | None = None
