import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.schemas.product import CategoryRef, VariantOut

PRODUCT_NOT_NULLABLE = ("name", "price", "currency", "is_active", "tags")
VARIANT_NOT_NULLABLE = ("is_active",)


def _upper(value: str) -> str:
    return value.upper()


Currency = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z]{3}$"), AfterValidator(_upper)
]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Price = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
ImageUrl = Annotated[str, StringConstraints(max_length=1000, pattern=r"^https?://[^\s]+$")]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Brand = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Stock = Annotated[int, Field(ge=0, le=2_000_000_000)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
AttributeMap = Annotated[dict[Annotated[str, Field(max_length=60)], Annotated[str, Field(max_length=300)]], Field(max_length=30)]
OptionMap = Annotated[dict[Annotated[str, Field(max_length=60)], Annotated[str, Field(max_length=100)]], Field(max_length=10)]


class ProductCreate(BaseModel):
    name: ProductName
    description: str | None = Field(default=None, max_length=5000)
    price: Price
    currency: Currency = "BDT"
    image_url: ImageUrl | None = None
    is_active: bool = True
    sku: Sku | None = None
    brand: Brand | None = None
    url: ImageUrl | None = None
    compare_at_price: Price | None = None
    stock_quantity: Stock | None = None
    in_stock: bool | None = None
    tags: list[Tag] = Field(default_factory=list, max_length=30)
    attributes: AttributeMap | None = None


class ProductUpdate(BaseModel):
    name: ProductName | None = None
    description: str | None = Field(default=None, max_length=5000)
    price: Price | None = None
    currency: Currency | None = None
    image_url: ImageUrl | None = None
    is_active: bool | None = None
    sku: Sku | None = None
    brand: Brand | None = None
    url: ImageUrl | None = None
    compare_at_price: Price | None = None
    stock_quantity: Stock | None = None
    in_stock: bool | None = None
    tags: list[Tag] | None = Field(default=None, max_length=30)
    attributes: AttributeMap | None = None

    @model_validator(mode="after")
    def _reject_null_for_required_fields(self) -> Self:
        for field in PRODUCT_NOT_NULLABLE:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class AdminProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    tenant_name: str
    external_id: str
    is_manual: bool
    name: str
    description: str | None
    price: Decimal
    currency: str
    image_url: str | None
    has_image_embedding: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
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


class VariantCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)] | None = None
    sku: Sku | None = None
    price: Price | None = None
    stock_quantity: Stock | None = None
    in_stock: bool | None = None
    options: OptionMap | None = None
    image_url: ImageUrl | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def _needs_identity(self) -> Self:
        if not (self.title or self.sku or self.options):
            raise ValueError("a variant needs a title, a sku or options")
        return self


class VariantUpdate(BaseModel):
    price: Price | None = None
    stock_quantity: Stock | None = None
    in_stock: bool | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _reject_null_is_active(self) -> Self:
        for field in VARIANT_NOT_NULLABLE:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
