"""platform admin: tenant controls, audit_logs, cross-tenant indexes

Revision ID: 0006
Revises: 0005
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TRUE = sa.text("true")


def upgrade() -> None:
    op.add_column("tenants", sa.Column("is_active", sa.Boolean(), server_default=TRUE, nullable=False))
    op.add_column("tenants", sa.Column("contact_email", sa.String(320), nullable=True))
    op.add_column("tenants", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column("tenants", sa.Column("chat_enabled", sa.Boolean(), server_default=TRUE, nullable=False))
    op.add_column(
        "tenants", sa.Column("image_search_enabled", sa.Boolean(), server_default=TRUE, nullable=False)
    )
    op.add_column("tenants", sa.Column("assistant_instructions", sa.Text(), nullable=True))
    op.add_column(
        "tenants",
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_check_constraint(
        "ck_tenants_name_not_blank", "tenants", "char_length(btrim(name)) > 0"
    )
    op.create_check_constraint(
        "ck_tenants_assistant_instructions_length",
        "tenants",
        "char_length(assistant_instructions) <= 2000",
    )

    op.create_table(
        "audit_logs",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("actor", sa.String(50), server_default="admin", nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.String(100), nullable=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("summary", sa.String(300), nullable=False),
        sa.Column("details", postgresql.JSONB(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", [sa.text("created_at DESC")])
    op.create_index(
        "ix_audit_logs_tenant_created", "audit_logs", ["tenant_id", sa.text("created_at DESC")]
    )
    op.create_index("ix_audit_logs_entity_type", "audit_logs", ["entity_type"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])

    # Platform-wide dashboards filter orders / conversations without a tenant prefix.
    op.create_index("ix_orders_created_at", "orders", ["created_at"])
    op.create_index("ix_orders_status_created", "orders", ["status", "created_at"])
    op.create_index("ix_conversations_last_message_at", "conversations", ["last_message_at"])


def downgrade() -> None:
    op.drop_index("ix_conversations_last_message_at", table_name="conversations")
    op.drop_index("ix_orders_status_created", table_name="orders")
    op.drop_index("ix_orders_created_at", table_name="orders")
    op.drop_table("audit_logs")
    op.drop_constraint("ck_tenants_assistant_instructions_length", "tenants", type_="check")
    op.drop_constraint("ck_tenants_name_not_blank", "tenants", type_="check")
    for column in (
        "updated_at",
        "assistant_instructions",
        "image_search_enabled",
        "chat_enabled",
        "notes",
        "contact_email",
        "is_active",
    ):
        op.drop_column("tenants", column)
