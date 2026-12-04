from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.schemas.chat import CustomerRef


class EraseCustomerIn(BaseModel):
    """Identify the customer by exactly ONE of phone, email or customer_ref (chat browser id)."""

    phone: str | None = Field(default=None, min_length=5, max_length=40)
    email: str | None = Field(default=None, min_length=3, max_length=320)
    customer_ref: CustomerRef | None = None

    @model_validator(mode="after")
    def _exactly_one_identifier(self) -> Self:
        if sum(value is not None for value in (self.phone, self.email, self.customer_ref)) != 1:
            raise ValueError("Provide exactly one of phone, email or customer_ref")
        return self


class EraseCustomerOut(BaseModel):
    orders_erased: int
    conversations_cleared: int
    memories_removed: int
