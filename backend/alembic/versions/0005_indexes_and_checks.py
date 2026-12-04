"""composite tenant indexes and non-negative / currency CHECK constraints

Plain (non-CONCURRENT) index builds are fine at the current table sizes. For large tables,
run the CREATE INDEX statements manually with CONCURRENTLY before deploying this revision.

Revision ID: 0005
Revises: 0004
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECKS = (
    ("products", "ck_products_price", "price >= 0"),
    ("products", "ck_products_currency", "char_length(currency) = 3"),
    ("orders", "ck_orders_total", "total >= 0"),
    ("orders", "ck_orders_currency", "char_length(currency) = 3"),
    ("order_items", "ck_order_items_unit_price", "unit_price >= 0"),
    ("conversations", "ck_conversations_message_count", "message_count >= 0"),
)


def upgrade() -> None:
    # The new composite indexes lead with tenant_id, so the single-column ones are redundant.
    op.drop_index("ix_orders_tenant_id", table_name="orders")
    op.create_index(
        "ix_orders_tenant_status_created", "orders", ["tenant_id", "status", "created_at"]
    )
    op.drop_index("ix_conversations_tenant_id", table_name="conversations")
    op.create_index(
        "ix_conversations_tenant_created", "conversations", ["tenant_id", "created_at"]
    )
    # uq_products_tenant_external already leads with tenant_id.
    op.drop_index("ix_products_tenant_id", table_name="products")

    for table, name, condition in CHECKS:
        op.create_check_constraint(name, table, condition)


def downgrade() -> None:
    for table, name, _ in reversed(CHECKS):
        op.drop_constraint(name, table, type_="check")

    op.create_index("ix_products_tenant_id", "products", ["tenant_id"])
    op.drop_index("ix_conversations_tenant_created", table_name="conversations")
    op.create_index("ix_conversations_tenant_id", "conversations", ["tenant_id"])
    op.drop_index("ix_orders_tenant_status_created", table_name="orders")
    op.create_index("ix_orders_tenant_id", "orders", ["tenant_id"])
