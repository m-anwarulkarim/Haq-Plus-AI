import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

ORDER_STATUSES = ("pending", "confirmed", "failed", "cancelled")
FULFILLMENT_STATUSES = ("unfulfilled", "processing", "shipped", "delivered", "cancelled", "returned")
PAYMENT_STATUSES = ("unpaid", "paid", "partially_paid", "refunded")
ORDER_SOURCES = ("chat", "store")
FAILURE_KINDS = ("permanent", "retryable")
PII_COLUMNS = (
    "shipping_address_encrypted",
    "customer_name_encrypted",
    "customer_phone_encrypted",
    "customer_email_encrypted",
    "customer_phone_hash",
    "customer_email_hash",
)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'failed', 'cancelled')", name="ck_orders_status"
        ),
        CheckConstraint(
            "fulfillment_status IN ('unfulfilled', 'processing', 'shipped', 'delivered', "
            "'cancelled', 'returned')",
            name="ck_orders_fulfillment_status",
        ),
        CheckConstraint(
            "payment_status IN ('unpaid', 'paid', 'partially_paid', 'refunded')",
            name="ck_orders_payment_status",
        ),
        CheckConstraint("source IN ('chat', 'store')", name="ck_orders_source"),
        CheckConstraint(
            "failure_kind IS NULL OR failure_kind IN ('permanent', 'retryable')",
            name="ck_orders_failure_kind",
        ),
        CheckConstraint("total >= 0", name="ck_orders_total"),
        CheckConstraint(
            "shipping_amount IS NULL OR shipping_amount >= 0", name="ck_orders_shipping_amount"
        ),
        CheckConstraint("char_length(currency) = 3", name="ck_orders_currency"),
        Index("ix_orders_tenant_status_created", "tenant_id", "status", "created_at"),
        Index("ix_orders_created_at", "created_at"),
        Index("ix_orders_status_created", "status", "created_at"),
        Index(
            "uq_orders_tenant_external_order",
            "tenant_id",
            "external_order_id",
            unique=True,
            postgresql_where=text("external_order_id IS NOT NULL"),
        ),
        Index(
            "ix_orders_next_push_at",
            "next_push_at",
            postgresql_where=text("next_push_at IS NOT NULL"),
        ),
        Index("ix_orders_tenant_phone_hash", "tenant_id", "customer_phone_hash"),
        Index("ix_orders_tenant_email_hash", "tenant_id", "customer_email_hash"),
        Index("ix_orders_tenant_customer_ref", "tenant_id", "customer_ref"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    customer_ref: Mapped[str] = mapped_column(String(200))
    external_order_id: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), server_default="pending")
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # grand total incl. delivery when known
    shipping_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    # What the customer was shown in chat; kept when the store's own total later differs.
    quoted_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="BDT")
    failure_reason: Mapped[str | None] = mapped_column(Text)
    failure_kind: Mapped[str | None] = mapped_column(String(20))
    push_attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    next_push_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fulfillment_status: Mapped[str] = mapped_column(String(20), server_default="unfulfilled")
    payment_status: Mapped[str] = mapped_column(String(20), server_default="unpaid")
    source: Mapped[str] = mapped_column(String(10), server_default="chat")
    external_status_text: Mapped[str | None] = mapped_column(String(200))
    tracking_number: Mapped[str | None] = mapped_column(String(200))
    tracking_url: Mapped[str | None] = mapped_column(String(1000))
    # Customer PII: Fernet ciphertext; the hashes are keyed HMACs used only for lookups.
    shipping_address_encrypted: Mapped[str | None] = mapped_column(Text)
    customer_name_encrypted: Mapped[str | None] = mapped_column(Text)
    customer_phone_encrypted: Mapped[str | None] = mapped_column(Text)
    customer_email_encrypted: Mapped[str | None] = mapped_column(Text)
    customer_phone_hash: Mapped[str | None] = mapped_column(String(64))
    customer_email_hash: Mapped[str | None] = mapped_column(String(64))
    store_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    store_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pii_erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity"),
        CheckConstraint("unit_price >= 0", name="ck_order_items_unit_price"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL")
    )
    product_name: Mapped[str] = mapped_column(String(300))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    variant_external_id: Mapped[str | None] = mapped_column(String(200))
    variant_label: Mapped[str | None] = mapped_column(String(300))

    order: Mapped[Order] = relationship(back_populates="items")
