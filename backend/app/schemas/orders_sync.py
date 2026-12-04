"""Request/response models of the order status feed: sync result and (PII-masked) preview."""

from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, HttpUrl

from app.integrations.orders_mapping import OrdersMappingSpec
from app.integrations.pagination import PaginationConfig
from app.schemas.integration import FieldCoverage, ResponseFormat


class OrdersSyncResultOut(BaseModel):
    created: int
    updated: int
    skipped: int
    pages: int = 1
    complete: bool = True


class OrdersPreviewIn(BaseModel):
    """An unsaved orders feed config; the saved token can be reused with use_saved_token."""

    model_config = ConfigDict(populate_by_name=True)

    orders_sync_url: HttpUrl
    auth_header_name: str = Field(default="Authorization", min_length=1, max_length=100, pattern=r"^[A-Za-z0-9-]+$")
    response_format: ResponseFormat = "json"
    orders_pagination: PaginationConfig | None = None
    auth_token: str | None = Field(default=None, max_length=2000)
    use_saved_token: bool = False
    mapping: OrdersMappingSpec | None = Field(
        default=None, validation_alias=AliasChoices("mapping", "orders_mapping")
    )


class OrderPreviewItem(BaseModel):
    name: str
    quantity: int
    unit_price: str


class OrderPreview(BaseModel):
    """One parsed order; every contact field is masked."""

    external_id: str
    fulfillment_status: str | None
    payment_status: str | None
    external_status_text: str | None
    total: str | None
    currency: str
    store_created_at: str | None
    customer_name: str | None
    customer_phone: str | None
    customer_email: str | None
    shipping_address: str | None
    tracking_number: str | None
    tracking_url: str | None
    items: list[OrderPreviewItem]


class OrdersPreviewOut(BaseModel):
    http_status: int
    content_type: str
    sample_raw: Any  # first raw orders with contact details masked
    detected_items_count: int
    parsed: list[OrderPreview]
    coverage: dict[str, FieldCoverage]
    warnings: list[str]
