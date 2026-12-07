import uuid
from datetime import datetime

from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

MAX_ASSISTANT_INSTRUCTIONS = 2000

DEFAULT_MERCHANT_AI_FEATURES: dict[str, bool] = {
    "photo_listing": True,
    "order_parser": True,
    "landing_copy": True,
    "order_risk": True,
    "recovery_pitch": True,
    "business_brief": True,
    "review_reply": True,
    "admin_copilot": True,
}

DEFAULT_PORTAL_MENUS: list[str] = [
    "dashboard",
    "orders",
    "products",
    "categories",
    "analytics",
    "integrations",
    "widget",
    "guide",
]


class Tenant(Base):
    __tablename__ = "tenants"
    __table_args__ = (
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_tenants_name_not_blank"),
        CheckConstraint(
            f"char_length(assistant_instructions) <= {MAX_ASSISTANT_INSTRUCTIONS}",
            name="ck_tenants_assistant_instructions_length",
        ),
        CheckConstraint(
            "pii_retention_days IS NULL OR pii_retention_days BETWEEN 30 AND 3650",
            name="ck_tenants_pii_retention_days",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    contact_email: Mapped[str | None] = mapped_column(String(320))
    notes: Mapped[str | None] = mapped_column(Text)
    chat_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    image_search_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    live_call_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    web_push_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    merchant_ai_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    plan_name: Mapped[str] = mapped_column(String(100), server_default=text("'Enterprise AI'"))
    monthly_fee_bdt: Mapped[int] = mapped_column(Integer, server_default=text("1490"))
    subscription_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    merchant_ai_features: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=lambda: dict(DEFAULT_MERCHANT_AI_FEATURES),
    )
    portal_menus: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: list(DEFAULT_PORTAL_MENUS),
    )
    assistant_instructions: Mapped[str | None] = mapped_column(Text)
    pii_retention_days: Mapped[int | None] = mapped_column(Integer)  # None = keep customer data
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
