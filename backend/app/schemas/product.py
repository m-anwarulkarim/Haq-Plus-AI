import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CategoryPayload(BaseModel):
    """A category as read from the store (embedded in a product or from the categories feed)."""

    external_id: str
    name: str
    parent_external_id: str | None = None


class VariantPayload(BaseModel):
    external_id: str
    sku: str | None = None
    title: str | None = None
    price: Decimal | None = None  # None = inherits the product price
    stock_quantity: int | None = None
    in_stock: bool | None = None
    options: dict[str, str] = Field(default_factory=dict)
    image_url: str | None = None
    raw: dict[str, Any] | None = None


class ProductPayload(BaseModel):
    """A product normalised from a tenant's store API."""

    external_id: str
    name: str
    price: Decimal
    currency: str = "BDT"
    description: str | None = None
    image_url: str | None = None
    sku: str | None = None
    brand: str | None = None
    url: str | None = None
    compare_at_price: Decimal | None = None
    stock_quantity: int | None = None
    in_stock: bool | None = None
    tags: list[str] = Field(default_factory=list)
    attributes: dict[str, str] | None = None
    source_updated_at: datetime | None = None
    categories: list[CategoryPayload] = Field(default_factory=list)
    variants: list[VariantPayload] = Field(default_factory=list)
    raw: dict[str, Any] | None = None


class CategoryRef(BaseModel):
    id: uuid.UUID
    name: str


class VariantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str
    sku: str | None
    title: str | None
    price: Decimal | None
    stock_quantity: int | None
    in_stock: bool | None
    options: dict[str, Any] | None
    image_url: str | None
    is_active: bool


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str
    name: str
    description: str | None
    price: Decimal
    currency: str
    image_url: str | None
    is_active: bool
    sku: str | None = None
    brand: str | None = None
    url: str | None = None
    compare_at_price: Decimal | None = None
    stock_quantity: int | None = None
    in_stock: bool | None = None
    tags: list[str] = Field(default_factory=list)
    attributes: dict[str, Any] | None = None
    source_updated_at: datetime | None = None
    last_synced_at: datetime | None = None
    categories: list[CategoryRef] = Field(default_factory=list)
    variants: list[VariantOut] = Field(default_factory=list)


class CategoryOut(BaseModel):
    id: uuid.UUID
    external_id: str
    name: str
    parent_id: uuid.UUID | None
    product_count: int
