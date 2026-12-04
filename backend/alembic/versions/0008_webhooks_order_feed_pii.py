"""webhooks, live order verification, reliable order push, order status feed and customer PII

Revision ID: 0008
Revises: 0007
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID_PK = postgresql.UUID(as_uuid=True)
NOW = sa.func.now()

ORDER_PII_COLUMNS = (
    "shipping_address_encrypted",
    "customer_name_encrypted",
    "customer_phone_encrypted",
    "customer_email_encrypted",
)


def _upgrade_integrations() -> None:
    op.add_column("integrations", sa.Column("webhook_secret_encrypted", sa.Text(), nullable=True))
    op.add_column(
        "integrations",
        sa.Column("webhook_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("integrations", sa.Column("validate_url", sa.String(1000), nullable=True))
    op.add_column("integrations", sa.Column("orders_sync_url", sa.String(1000), nullable=True))
    op.add_column("integrations", sa.Column("orders_mapping", postgresql.JSONB(), nullable=True))
    op.add_column("integrations", sa.Column("orders_pagination", postgresql.JSONB(), nullable=True))
    op.add_column("integrations", sa.Column("orders_sync_interval_minutes", sa.Integer(), nullable=True))
    op.add_column("integrations", sa.Column("orders_updated_since_param", sa.String(50), nullable=True))
    op.add_column(
        "integrations", sa.Column("last_orders_sync_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("integrations", sa.Column("last_orders_sync_error", sa.Text(), nullable=True))
    op.add_column(
        "integrations", sa.Column("next_orders_sync_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "integrations",
        sa.Column(
            "orders_sync_failure_count", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
    )
    op.create_check_constraint(
        "ck_integrations_orders_sync_interval",
        "integrations",
        "orders_sync_interval_minutes IS NULL OR orders_sync_interval_minutes BETWEEN 5 AND 1440",
    )
    op.create_index(
        "ix_integrations_next_orders_sync_at",
        "integrations",
        ["next_orders_sync_at"],
        postgresql_where=sa.text("orders_sync_interval_minutes IS NOT NULL"),
    )


def _upgrade_orders() -> None:
    op.add_column("orders", sa.Column("failure_kind", sa.String(20), nullable=True))
    op.add_column(
        "orders", sa.Column("push_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False)
    )
    op.add_column("orders", sa.Column("next_push_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "orders",
        sa.Column("fulfillment_status", sa.String(20), server_default="unfulfilled", nullable=False),
    )
    op.add_column(
        "orders", sa.Column("payment_status", sa.String(20), server_default="unpaid", nullable=False)
    )
    op.add_column("orders", sa.Column("source", sa.String(10), server_default="chat", nullable=False))
    op.add_column("orders", sa.Column("external_status_text", sa.String(200), nullable=True))
    op.add_column("orders", sa.Column("tracking_number", sa.String(200), nullable=True))
    op.add_column("orders", sa.Column("tracking_url", sa.String(1000), nullable=True))
    for column in ORDER_PII_COLUMNS:
        op.add_column("orders", sa.Column(column, sa.Text(), nullable=True))
    op.add_column("orders", sa.Column("customer_phone_hash", sa.String(64), nullable=True))
    op.add_column("orders", sa.Column("customer_email_hash", sa.String(64), nullable=True))
    op.add_column("orders", sa.Column("store_created_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("store_updated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("pii_erased_at", sa.DateTime(timezone=True), nullable=True))

    op.execute("UPDATE orders SET fulfillment_status = 'cancelled' WHERE status = 'cancelled'")
    op.execute(
        "UPDATE orders SET failure_kind = 'permanent' WHERE status = 'failed' AND failure_kind IS NULL"
    )
    op.create_check_constraint(
        "ck_orders_fulfillment_status",
        "orders",
        "fulfillment_status IN ('unfulfilled', 'processing', 'shipped', 'delivered', "
        "'cancelled', 'returned')",
    )
    op.create_check_constraint(
        "ck_orders_payment_status",
        "orders",
        "payment_status IN ('unpaid', 'paid', 'partially_paid', 'refunded')",
    )
    op.create_check_constraint("ck_orders_source", "orders", "source IN ('chat', 'store')")
    op.create_check_constraint(
        "ck_orders_failure_kind",
        "orders",
        "failure_kind IS NULL OR failure_kind IN ('permanent', 'retryable')",
    )
    op.create_index(
        "uq_orders_tenant_external_order",
        "orders",
        ["tenant_id", "external_order_id"],
        unique=True,
        postgresql_where=sa.text("external_order_id IS NOT NULL"),
    )
    op.create_index(
        "ix_orders_next_push_at",
        "orders",
        ["next_push_at"],
        postgresql_where=sa.text("next_push_at IS NOT NULL"),
    )
    op.create_index("ix_orders_tenant_phone_hash", "orders", ["tenant_id", "customer_phone_hash"])
    op.create_index("ix_orders_tenant_email_hash", "orders", ["tenant_id", "customer_email_hash"])
    op.create_index("ix_orders_tenant_customer_ref", "orders", ["tenant_id", "customer_ref"])


def upgrade() -> None:
    _upgrade_integrations()
    _upgrade_orders()
    op.add_column("tenants", sa.Column("pii_retention_days", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_tenants_pii_retention_days",
        "tenants",
        "pii_retention_days IS NULL OR pii_retention_days BETWEEN 30 AND 3650",
    )

    op.create_table(
        "webhook_events",
        sa.Column("id", UUID_PK, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID_PK, nullable=False),
        sa.Column("event_id", sa.String(200), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.CheckConstraint(
            "status IN ('processed', 'ignored', 'failed')", name="ck_webhook_events_status"
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_webhook_events_tenant_event", "webhook_events", ["tenant_id", "event_id"], unique=True
    )
    op.create_index(
        "ix_webhook_events_tenant_received",
        "webhook_events",
        ["tenant_id", sa.text("received_at DESC")],
    )

    op.create_table(
        "order_lookup_states",
        sa.Column("tenant_id", UUID_PK, nullable=False),
        sa.Column("conversation_id", UUID_PK, nullable=False),
        sa.Column("failed_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("verified_phone_hash", sa.String(64), nullable=True),
        sa.Column("verified_email_hash", sa.String(64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.CheckConstraint("failed_attempts >= 0", name="ck_order_lookup_states_attempts"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("tenant_id", "conversation_id"),
    )


def downgrade() -> None:
    op.drop_table("order_lookup_states")
    op.drop_table("webhook_events")
    op.drop_constraint("ck_tenants_pii_retention_days", "tenants", type_="check")
    op.drop_column("tenants", "pii_retention_days")

    for index in (
        "ix_orders_tenant_customer_ref",
        "ix_orders_tenant_email_hash",
        "ix_orders_tenant_phone_hash",
        "ix_orders_next_push_at",
        "uq_orders_tenant_external_order",
    ):
        op.drop_index(index, table_name="orders")
    for constraint in (
        "ck_orders_failure_kind",
        "ck_orders_source",
        "ck_orders_payment_status",
        "ck_orders_fulfillment_status",
    ):
        op.drop_constraint(constraint, "orders", type_="check")
    for column in (
        "pii_erased_at", "store_updated_at", "store_created_at", "customer_email_hash",
        "customer_phone_hash", *reversed(ORDER_PII_COLUMNS), "tracking_url", "tracking_number",
        "external_status_text", "source", "payment_status", "fulfillment_status", "next_push_at",
        "push_attempts", "failure_kind",
    ):  # fmt: skip
        op.drop_column("orders", column)

    op.drop_index("ix_integrations_next_orders_sync_at", table_name="integrations")
    op.drop_constraint("ck_integrations_orders_sync_interval", "integrations", type_="check")
    for column in (
        "orders_sync_failure_count", "next_orders_sync_at", "last_orders_sync_error",
        "last_orders_sync_at", "orders_updated_since_param", "orders_sync_interval_minutes",
        "orders_pagination", "orders_mapping", "orders_sync_url", "validate_url",
        "webhook_enabled", "webhook_secret_encrypted",
    ):  # fmt: skip
        op.drop_column("integrations", column)
