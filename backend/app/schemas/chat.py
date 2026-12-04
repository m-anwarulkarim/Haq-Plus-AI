import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

# Unguessable by design: it scopes a customer's long-term memory, so clients must generate >= 16 random chars.
CustomerRef = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{16,100}$")]


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    customer_ref: CustomerRef
    conversation_id: uuid.UUID | None = None


class OrderOutcome(BaseModel):
    reference: str
    order_number: str | None = None  # the store's own number once it accepted the order
    status: str
    total: Decimal
    currency: str


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    reply: str
    order: OrderOutcome | None = Field(default=None)


class ChatImageForm(BaseModel):
    """Text fields of POST /chat/image (the file itself is validated separately)."""

    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    customer_ref: CustomerRef
    conversation_id: uuid.UUID | None = None
