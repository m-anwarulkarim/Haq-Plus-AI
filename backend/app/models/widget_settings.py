import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

HEX_COLOR_PATTERN = "^#[0-9a-fA-F]{6}$"
POSITIONS = ("right", "left")
LANGUAGES = ("auto", "en", "bn")
THEMES = ("solid", "gradient")


class WidgetSettings(Base):
    """Per-tenant look and wording of the storefront chat widget. Every column is public data."""

    __tablename__ = "widget_settings"
    __table_args__ = (
        CheckConstraint(f"primary_color ~ '{HEX_COLOR_PATTERN}'", name="ck_widget_settings_primary_color"),
        CheckConstraint(f"accent_color ~ '{HEX_COLOR_PATTERN}'", name="ck_widget_settings_accent_color"),
        CheckConstraint("position IN ('right', 'left')", name="ck_widget_settings_position"),
        CheckConstraint(
            "default_language IN ('auto', 'en', 'bn')", name="ck_widget_settings_default_language"
        ),
        CheckConstraint("theme IN ('solid', 'gradient')", name="ck_widget_settings_theme"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True
    )
    primary_color: Mapped[str] = mapped_column(String(7), server_default="#1d4ed8")
    accent_color: Mapped[str] = mapped_column(String(7), server_default="#f59e0b")
    title: Mapped[str | None] = mapped_column(String(60))
    greeting_en: Mapped[str | None] = mapped_column(String(300))
    greeting_bn: Mapped[str | None] = mapped_column(String(300))
    launcher_label: Mapped[str | None] = mapped_column(String(40))
    position: Mapped[str] = mapped_column(String(5), server_default="right")
    logo_url: Mapped[str | None] = mapped_column(String(500))
    default_language: Mapped[str] = mapped_column(String(4), server_default="auto")
    theme: Mapped[str] = mapped_column(String(12), server_default="solid")
    require_name: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    require_phone: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    require_email: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    lead_fields_locked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
