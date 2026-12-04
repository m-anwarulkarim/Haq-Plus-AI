import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Integration(Base):
    __tablename__ = "integrations"
    __table_args__ = (
        CheckConstraint(
            "sync_interval_minutes IS NULL OR sync_interval_minutes BETWEEN 5 AND 1440",
            name="ck_integrations_sync_interval",
        ),
        CheckConstraint(
            "response_format IN ('json', 'csv', 'xml')", name="ck_integrations_response_format"
        ),
        CheckConstraint(
            "orders_sync_interval_minutes IS NULL OR orders_sync_interval_minutes BETWEEN 5 AND 1440",
            name="ck_integrations_orders_sync_interval",
        ),
        Index(
            "ix_integrations_next_orders_sync_at",
            "next_orders_sync_at",
            postgresql_where=text("orders_sync_interval_minutes IS NOT NULL"),
        ),
        Index(
            "ix_integrations_next_sync_at",
            "next_sync_at",
            postgresql_where=text("sync_interval_minutes IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), unique=True
    )
    products_url: Mapped[str] = mapped_column(String(1000))
    orders_url: Mapped[str] = mapped_column(String(1000))
    auth_header_name: Mapped[str] = mapped_column(String(100), server_default="Authorization")
    auth_token_encrypted: Mapped[str | None] = mapped_column(Text)
    products_mapping: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_error: Mapped[str | None] = mapped_column(Text)
    sync_interval_minutes: Mapped[int | None] = mapped_column(Integer)  # None = manual only
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_full_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sync_failure_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    categories_url: Mapped[str | None] = mapped_column(String(1000))
    pagination: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    response_format: Mapped[str] = mapped_column(String(10), server_default="json")
    # Step 2: inbound webhooks and live order verification.
    webhook_secret_encrypted: Mapped[str | None] = mapped_column(Text)
    webhook_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    validate_url: Mapped[str | None] = mapped_column(String(1000))
    # Step 3: order history / status feed.
    orders_sync_url: Mapped[str | None] = mapped_column(String(1000))
    orders_mapping: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    orders_pagination: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    orders_sync_interval_minutes: Mapped[int | None] = mapped_column(Integer)
    orders_updated_since_param: Mapped[str | None] = mapped_column(String(50))
    last_orders_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_orders_sync_error: Mapped[str | None] = mapped_column(Text)
    next_orders_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    orders_sync_failure_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
