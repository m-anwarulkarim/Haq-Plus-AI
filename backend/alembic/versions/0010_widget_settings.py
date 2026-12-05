"""per-tenant chat widget appearance settings

Revision ID: 0010
Revises: 0009
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

HEX = "'^#[0-9a-fA-F]{6}$'"


def upgrade() -> None:
    op.create_table(
        "widget_settings",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("primary_color", sa.String(7), server_default="#1d4ed8", nullable=False),
        sa.Column("accent_color", sa.String(7), server_default="#f59e0b", nullable=False),
        sa.Column("title", sa.String(60), nullable=True),
        sa.Column("greeting_en", sa.String(300), nullable=True),
        sa.Column("greeting_bn", sa.String(300), nullable=True),
        sa.Column("launcher_label", sa.String(40), nullable=True),
        sa.Column("position", sa.String(5), server_default="right", nullable=False),
        sa.Column("logo_url", sa.String(500), nullable=True),
        sa.Column("default_language", sa.String(4), server_default="auto", nullable=False),
        sa.Column("theme", sa.String(12), server_default="solid", nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(f"primary_color ~ {HEX}", name="ck_widget_settings_primary_color"),
        sa.CheckConstraint(f"accent_color ~ {HEX}", name="ck_widget_settings_accent_color"),
        sa.CheckConstraint("position IN ('right', 'left')", name="ck_widget_settings_position"),
        sa.CheckConstraint(
            "default_language IN ('auto', 'en', 'bn')", name="ck_widget_settings_default_language"
        ),
        sa.CheckConstraint("theme IN ('solid', 'gradient')", name="ck_widget_settings_theme"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("tenant_id"),
    )


def downgrade() -> None:
    op.drop_table("widget_settings")
