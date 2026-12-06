import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CallSession(Base):
    """Live WebRTC (LiveKit) voice call session between a storefront customer and a store admin."""

    __tablename__ = "call_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    room_name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    caller_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    caller_phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    caller_page_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    caller_orders_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    visitor_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    direction: Mapped[str] = mapped_column(String(16), default="inbound", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ringing", index=True, nullable=False)
    answered_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
