"""order delivery charge and the total quoted to the customer

Revision ID: 0009
Revises: 0008
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("shipping_amount", sa.Numeric(12, 2), nullable=True))
    op.add_column("orders", sa.Column("quoted_total", sa.Numeric(12, 2), nullable=True))
    op.create_check_constraint(
        "ck_orders_shipping_amount", "orders", "shipping_amount IS NULL OR shipping_amount >= 0"
    )


def downgrade() -> None:
    op.drop_constraint("ck_orders_shipping_amount", "orders", type_="check")
    op.drop_column("orders", "quoted_total")
    op.drop_column("orders", "shipping_amount")
