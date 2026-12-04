import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

SYNC_TRIGGERS = ("manual", "scheduled", "webhook", "import")
SYNC_STATUSES = ("running", "success", "partial", "failed")


class SyncRun(Base):
    """One execution of a data sync. `kind` is open-ended: later steps add more kinds."""

    __tablename__ = "sync_runs"
    __table_args__ = (
        CheckConstraint(
            "trigger IN ('manual', 'scheduled', 'webhook', 'import')", name="ck_sync_runs_trigger"
        ),
        CheckConstraint(
            "status IN ('running', 'success', 'partial', 'failed')", name="ck_sync_runs_status"
        ),
        Index("ix_sync_runs_tenant_started", "tenant_id", text("started_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(30), server_default="products")
    trigger: Mapped[str] = mapped_column(String(20))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), server_default="running")
    counts: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
