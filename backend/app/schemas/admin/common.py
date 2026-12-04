import uuid
from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 20


class Page(BaseModel, Generic[T]):  # noqa: UP046 - explicit Generic keeps pydantic's schema naming stable
    items: list[T]
    total: int
    page: int
    page_size: int


class CurrencyAmount(BaseModel):
    currency: str
    amount: Decimal


class TenantRef(BaseModel):
    id: uuid.UUID
    name: str
