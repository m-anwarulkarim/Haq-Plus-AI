"""add AI subscription plan, expiry, granular 8 merchant AI switches and portal menu locks

Revision ID: 0017
Revises: 0016
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_AI_FEATURES_JSON = (
    '{"photo_listing": true, "order_parser": true, "landing_copy": true, '
    '"order_risk": true, "recovery_pitch": true, "business_brief": true, '
    '"review_reply": true, "admin_copilot": true}'
)
DEFAULT_PORTAL_MENUS_JSON = (
    '["dashboard", "orders", "products", "categories", "analytics", "integrations", "widget", "guide"]'
)


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column("plan_name", sa.String(100), server_default=sa.text("'Enterprise AI'"), nullable=False),
    )
    op.add_column(
        "tenants",
        sa.Column("monthly_fee_bdt", sa.Integer(), server_default=sa.text("1490"), nullable=False),
    )
    op.add_column(
        "tenants",
        sa.Column("subscription_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tenants",
        sa.Column(
            "merchant_ai_features",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.literal_column(f"'{DEFAULT_AI_FEATURES_JSON}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "tenants",
        sa.Column(
            "portal_menus",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.literal_column(f"'{DEFAULT_PORTAL_MENUS_JSON}'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("tenants", "portal_menus")
    op.drop_column("tenants", "merchant_ai_features")
    op.drop_column("tenants", "subscription_expires_at")
    op.drop_column("tenants", "monthly_fee_bdt")
    op.drop_column("tenants", "plan_name")
