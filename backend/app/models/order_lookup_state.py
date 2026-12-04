import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class OrderLookupState(Base):
    """Server-side order-lookup verification state of one conversation.

    The model never sees or sets it: it only passes the contact detail a customer claims.
    """

    __tablename__ = "order_lookup_states"
    __table_args__ = (
        CheckConstraint("failed_attempts >= 0", name="ck_order_lookup_states_attempts"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True
    )
    failed_attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    verified_phone_hash: Mapped[str | None] = mapped_column(String(64))
    verified_email_hash: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
