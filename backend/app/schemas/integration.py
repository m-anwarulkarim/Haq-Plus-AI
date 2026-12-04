import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.integrations.mapping_spec import MappingSpec
from app.integrations.orders_mapping import OrdersMappingSpec
from app.integrations.pagination import PaginationConfig, QueryParam
from app.schemas.product import ProductPayload

ResponseFormat = Literal["json", "csv", "xml"]


class _ConnectionBase(BaseModel):
    products_url: HttpUrl
    auth_header_name: str = Field(default="Authorization", min_length=1, max_length=100, pattern=r"^[A-Za-z0-9-]+$")
    response_format: ResponseFormat = "json"
    pagination: PaginationConfig | None = None
    categories_url: HttpUrl | None = None


class IntegrationIn(_ConnectionBase):
    """Full replacement of the store connection (PUT): omitted optional fields are cleared."""

    orders_url: HttpUrl
    auth_token: str | None = Field(
        default=None,
        max_length=2000,
        description="Sent verbatim as the auth header value. Omit to keep the stored one; empty string clears it.",
    )
    products_mapping: MappingSpec | None = None
    sync_interval_minutes: int | None = Field(
        default=None, ge=5, le=1440, description="Minutes between automatic syncs; null = manual only."
    )
    validate_url: HttpUrl | None = Field(
        default=None,
        description="Optional live order verification endpoint, called before an order is committed.",
    )
    orders_sync_url: HttpUrl | None = Field(
        default=None, description="Order history / status feed (GET). Requires orders_mapping."
    )
    orders_mapping: OrdersMappingSpec | None = None
    orders_pagination: PaginationConfig | None = None
    orders_sync_interval_minutes: int | None = Field(
        default=None, ge=5, le=1440, description="Minutes between automatic orders syncs; null = manual."
    )
    orders_updated_since_param: QueryParam | None = Field(
        default=None,
        description="Query parameter that receives the last sync time (ISO-8601) for incremental reads.",
    )

    @model_validator(mode="after")
    def _orders_feed_is_complete(self) -> "IntegrationIn":
        if self.orders_sync_url and not self.orders_mapping:
            raise ValueError("orders_mapping is required with orders_sync_url")
        if self.orders_sync_interval_minutes and not self.orders_sync_url:
            raise ValueError("orders_sync_interval_minutes needs orders_sync_url")
        return self


class IntegrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    products_url: str
    orders_url: str
    auth_header_name: str
    has_auth_token: bool
    products_mapping: dict[str, Any] | None
    response_format: str
    pagination: dict[str, Any] | None
    categories_url: str | None
    sync_interval_minutes: int | None
    next_sync_at: datetime | None
    last_sync_at: datetime | None
    last_full_sync_at: datetime | None
    last_sync_error: str | None
    sync_failure_count: int
    validate_url: str | None
    webhook_enabled: bool
    has_webhook_secret: bool
    orders_sync_url: str | None
    orders_mapping: dict[str, Any] | None
    orders_pagination: dict[str, Any] | None
    orders_sync_interval_minutes: int | None
    orders_updated_since_param: str | None
    next_orders_sync_at: datetime | None
    last_orders_sync_at: datetime | None
    last_orders_sync_error: str | None
    orders_sync_failure_count: int

    @classmethod
    def from_integration(cls, integration: Any) -> "IntegrationOut":
        return cls(
            products_url=integration.products_url,
            orders_url=integration.orders_url,
            auth_header_name=integration.auth_header_name,
            has_auth_token=bool(integration.auth_token_encrypted),
            products_mapping=integration.products_mapping,
            response_format=integration.response_format,
            pagination=integration.pagination,
            categories_url=integration.categories_url,
            sync_interval_minutes=integration.sync_interval_minutes,
            next_sync_at=integration.next_sync_at,
            last_sync_at=integration.last_sync_at,
            last_full_sync_at=integration.last_full_sync_at,
            last_sync_error=integration.last_sync_error,
            sync_failure_count=integration.sync_failure_count or 0,
            validate_url=integration.validate_url,
            webhook_enabled=bool(integration.webhook_enabled),
            has_webhook_secret=bool(integration.webhook_secret_encrypted),
            orders_sync_url=integration.orders_sync_url,
            orders_mapping=integration.orders_mapping,
            orders_pagination=integration.orders_pagination,
            orders_sync_interval_minutes=integration.orders_sync_interval_minutes,
            orders_updated_since_param=integration.orders_updated_since_param,
            next_orders_sync_at=integration.next_orders_sync_at,
            last_orders_sync_at=integration.last_orders_sync_at,
            last_orders_sync_error=integration.last_orders_sync_error,
            orders_sync_failure_count=integration.orders_sync_failure_count or 0,
        )


class SyncResultOut(BaseModel):
    created: int
    updated: int
    skipped: int
    deactivated: int
    categories: int = 0
    variants: int = 0
    pages: int = 1
    complete: bool = True


class SyncRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    trigger: str
    started_at: datetime
    finished_at: datetime | None
    status: str
    counts: dict[str, Any] | None
    error: str | None


class ConnectionTestIn(_ConnectionBase):
    """An unsaved connection config used by preview and suggest-mapping."""

    model_config = ConfigDict(populate_by_name=True)

    auth_token: str | None = Field(default=None, max_length=2000)
    use_saved_token: bool = False
    mapping: MappingSpec | None = Field(
        default=None, validation_alias=AliasChoices("mapping", "products_mapping")
    )


class ProductPreview(ProductPayload):
    raw: dict[str, Any] | None = Field(default=None, exclude=True)


class FieldCoverage(BaseModel):
    present: int
    total: int


class PreviewOut(BaseModel):
    http_status: int
    content_type: str
    sample_raw: Any
    detected_items_count: int
    parsed: list[ProductPreview]
    coverage: dict[str, FieldCoverage]
    warnings: list[str]
    categories_count: int | None = None


class SuggestionOut(BaseModel):
    mapping: dict[str, Any]
    pagination: dict[str, Any] | None
    notes: str | None
    confidence: Literal["high", "medium", "low"]
    examples: dict[str, Any]
    preview: PreviewOut
