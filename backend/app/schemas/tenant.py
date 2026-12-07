import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TenantMe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    public_key: str | None = None
    plan_name: str = "Enterprise AI"
    monthly_fee_bdt: int = 1490
    subscription_expires_at: datetime | None = None
    is_subscription_expired: bool = False
    portal_menus: list[str] = Field(default_factory=list)
    merchant_ai_features: dict[str, bool] = Field(default_factory=dict)
