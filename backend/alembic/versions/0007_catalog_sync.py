"""full product catalog (categories, variants, stock), paginated/scheduled sync and sync_runs

Revision ID: 0007
Revises: 0006
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID_PK = postgresql.UUID(as_uuid=True)
NOW = sa.func.now()


def _uuid_pk() -> sa.Column:
    return sa.Column("id", UUID_PK, server_default=sa.text("gen_random_uuid()"), nullable=False)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
    ]


def upgrade() -> None:
    op.add_column("products", sa.Column("sku", sa.String(100), nullable=True))
    op.add_column("products", sa.Column("brand", sa.String(200), nullable=True))
    op.add_column("products", sa.Column("url", sa.String(1000), nullable=True))
    op.add_column("products", sa.Column("compare_at_price", sa.Numeric(12, 2), nullable=True))
    op.add_column("products", sa.Column("stock_quantity", sa.Integer(), nullable=True))
    op.add_column("products", sa.Column("in_stock", sa.Boolean(), nullable=True))
    op.add_column(
        "products",
        sa.Column(
            "tags", postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False
        ),
    )
    op.add_column("products", sa.Column("attributes", postgresql.JSONB(), nullable=True))
    op.add_column(
        "products", sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("products", sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        "ck_products_compare_at_price", "products", "compare_at_price IS NULL OR compare_at_price >= 0"
    )
    op.create_check_constraint(
        "ck_products_stock_quantity", "products", "stock_quantity IS NULL OR stock_quantity >= 0"
    )
    op.create_index(
        "ix_products_tenant_active_name", "products", ["tenant_id", "is_active", "name"]
    )
    op.create_index("ix_products_tenant_in_stock", "products", ["tenant_id", "in_stock"])

    op.create_table(
        "categories",
        _uuid_pk(),
        sa.Column("tenant_id", UUID_PK, nullable=False),
        sa.Column("external_id", sa.String(200), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("parent_external_id", sa.String(200), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "external_id", name="uq_categories_tenant_external"),
    )
    op.create_index(
        "ix_categories_tenant_parent", "categories", ["tenant_id", "parent_external_id"]
    )
    op.create_table(
        "product_categories",
        sa.Column("product_id", UUID_PK, nullable=False),
        sa.Column("category_id", UUID_PK, nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("product_id", "category_id"),
    )
    op.create_index(
        "ix_product_categories_category", "product_categories", ["category_id", "product_id"]
    )

    op.create_table(
        "product_variants",
        _uuid_pk(),
        sa.Column("tenant_id", UUID_PK, nullable=False),
        sa.Column("product_id", UUID_PK, nullable=False),
        sa.Column("external_id", sa.String(200), nullable=False),
        sa.Column("sku", sa.String(100), nullable=True),
        sa.Column("title", sa.String(300), nullable=True),
        sa.Column("price", sa.Numeric(12, 2), nullable=True),
        sa.Column("stock_quantity", sa.Integer(), nullable=True),
        sa.Column("in_stock", sa.Boolean(), nullable=True),
        sa.Column("options", postgresql.JSONB(), nullable=True),
        sa.Column("image_url", sa.String(1000), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("raw", postgresql.JSONB(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("product_id", "external_id", name="uq_product_variants_product_external"),
        sa.CheckConstraint("price IS NULL OR price >= 0", name="ck_product_variants_price"),
        sa.CheckConstraint(
            "stock_quantity IS NULL OR stock_quantity >= 0", name="ck_product_variants_stock"
        ),
    )
    op.create_index("ix_product_variants_tenant", "product_variants", ["tenant_id"])

    op.add_column("order_items", sa.Column("variant_external_id", sa.String(200), nullable=True))
    op.add_column("order_items", sa.Column("variant_label", sa.String(300), nullable=True))

    op.add_column("integrations", sa.Column("sync_interval_minutes", sa.Integer(), nullable=True))
    op.add_column(
        "integrations", sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "integrations", sa.Column("last_full_sync_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "integrations",
        sa.Column("sync_failure_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column("integrations", sa.Column("categories_url", sa.String(1000), nullable=True))
    op.add_column("integrations", sa.Column("pagination", postgresql.JSONB(), nullable=True))
    op.add_column(
        "integrations",
        sa.Column("response_format", sa.String(10), server_default="json", nullable=False),
    )
    op.create_check_constraint(
        "ck_integrations_sync_interval",
        "integrations",
        "sync_interval_minutes IS NULL OR sync_interval_minutes BETWEEN 5 AND 1440",
    )
    op.create_check_constraint(
        "ck_integrations_response_format", "integrations", "response_format IN ('json', 'csv', 'xml')"
    )
    op.create_index(
        "ix_integrations_next_sync_at",
        "integrations",
        ["next_sync_at"],
        postgresql_where=sa.text("sync_interval_minutes IS NOT NULL"),
    )

    op.create_table(
        "sync_runs",
        _uuid_pk(),
        sa.Column("tenant_id", UUID_PK, nullable=False),
        sa.Column("kind", sa.String(30), server_default="products", nullable=False),
        sa.Column("trigger", sa.String(20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), server_default="running", nullable=False),
        sa.Column("counts", postgresql.JSONB(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "trigger IN ('manual', 'scheduled', 'webhook', 'import')", name="ck_sync_runs_trigger"
        ),
        sa.CheckConstraint(
            "status IN ('running', 'success', 'partial', 'failed')", name="ck_sync_runs_status"
        ),
    )
    op.create_index(
        "ix_sync_runs_tenant_started", "sync_runs", ["tenant_id", sa.text("started_at DESC")]
    )


def downgrade() -> None:
    op.drop_table("sync_runs")
    op.drop_index("ix_integrations_next_sync_at", table_name="integrations")
    op.drop_constraint("ck_integrations_response_format", "integrations", type_="check")
    op.drop_constraint("ck_integrations_sync_interval", "integrations", type_="check")
    for column in (
        "response_format",
        "pagination",
        "categories_url",
        "sync_failure_count",
        "last_full_sync_at",
        "next_sync_at",
        "sync_interval_minutes",
    ):
        op.drop_column("integrations", column)
    op.drop_column("order_items", "variant_label")
    op.drop_column("order_items", "variant_external_id")
    op.drop_table("product_variants")
    op.drop_table("product_categories")
    op.drop_table("categories")
    op.drop_index("ix_products_tenant_in_stock", table_name="products")
    op.drop_index("ix_products_tenant_active_name", table_name="products")
    op.drop_constraint("ck_products_stock_quantity", "products", type_="check")
    op.drop_constraint("ck_products_compare_at_price", "products", type_="check")
    for column in (
        "last_synced_at",
        "source_updated_at",
        "attributes",
        "tags",
        "in_stock",
        "stock_quantity",
        "compare_at_price",
        "url",
        "brand",
        "sku",
    ):
        op.drop_column("products", column)
