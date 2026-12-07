import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.tenant import MAX_ASSISTANT_INSTRUCTIONS
from app.schemas.admin.common import CurrencyAmount
from app.schemas.integration import IntegrationOut

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{1,98}$")]
Email = Annotated[str, StringConstraints(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Notes = Annotated[str, StringConstraints(max_length=5000)]
Instructions = Annotated[str, StringConstraints(max_length=MAX_ASSISTANT_INSTRUCTIONS)]

NOT_NULLABLE = (
    "name",
    "slug",
    "is_active",
    "chat_enabled",
    "image_search_enabled",
    "live_call_enabled",
    "web_push_enabled",
    "merchant_ai_enabled",
    "plan_name",
    "monthly_fee_bdt",
    "merchant_ai_features",
    "portal_menus",
)


class TenantCreate(BaseModel):
    name: Name
    slug: Slug
    contact_email: Email | None = None
    notes: Notes | None = None


class TenantUpdate(BaseModel):
    name: Name | None = None
    slug: Slug | None = None
    contact_email: Email | None = None
    notes: Notes | None = None
    is_active: bool | None = None
    chat_enabled: bool | None = None
    image_search_enabled: bool | None = None
    live_call_enabled: bool | None = None
    web_push_enabled: bool | None = None
    merchant_ai_enabled: bool | None = None
    plan_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)] | None = None
    monthly_fee_bdt: Annotated[int, Field(ge=0, le=500000)] | None = None
    subscription_expires_at: datetime | None = None
    merchant_ai_features: dict[str, bool] | None = None
    portal_menus: list[str] | None = None
    assistant_instructions: Instructions | None = None
    pii_retention_days: Annotated[int, Field(ge=30, le=3650)] | None = Field(
        default=None, description="Erase customer contact details of orders older than this; null keeps them."
    )

    @model_validator(mode="after")
    def _reject_null_for_required_fields(self) -> Self:
        for field in NOT_NULLABLE:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    contact_email: str | None
    notes: str | None
    chat_enabled: bool
    image_search_enabled: bool
    live_call_enabled: bool
    web_push_enabled: bool
    merchant_ai_enabled: bool
    plan_name: str
    monthly_fee_bdt: int
    subscription_expires_at: datetime | None
    merchant_ai_features: dict[str, bool]
    portal_menus: list[str]
    assistant_instructions: str | None
    pii_retention_days: int | None
    created_at: datetime
    updated_at: datetime


class TenantListItem(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    contact_email: str | None
    created_at: datetime
    products_count: int
    orders_count: int
    conversations_count: int
    last_order_at: datetime | None
    integration_configured: bool
    last_sync_at: datetime | None


class KeysSummary(BaseModel):
    total: int
    active: int
    last_used_at: datetime | None


class TenantDetail(TenantOut):
    products_count: int
    orders_count: int
    conversations_count: int
    last_order_at: datetime | None
    integration: IntegrationOut | None
    keys: KeysSummary
    sales_30d: list[CurrencyAmount]
    confirmed_orders_30d: int
    order_status_breakdown: dict[str, int] = Field(
        description="Order count per status over all time; every status is present."
    )


class TenantCreated(BaseModel):
    tenant: TenantOut
    public_key: str
    secret_key: str = Field(description="Shown once; only a hash is stored.")
