"""Read models for products with their categories and variants (tenant-scoped helpers)."""

import uuid
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Product, ProductCategory, ProductVariant
from app.schemas.product import CategoryOut, CategoryRef, ProductOut, VariantOut

PRODUCT_SCALARS = (
    "id", "external_id", "name", "description", "price", "currency", "image_url", "is_active",
    "sku", "brand", "url", "compare_at_price", "stock_quantity", "in_stock", "tags", "attributes",
    "source_updated_at", "last_synced_at",
)  # fmt: skip


async def load_categories(
    session: AsyncSession, product_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, list[CategoryRef]]:
    ids = list(product_ids)
    if not ids:
        return {}
    rows = await session.execute(
        select(ProductCategory.product_id, Category.id, Category.name)
        .join(Category, Category.id == ProductCategory.category_id)
        .where(ProductCategory.product_id.in_(ids))
        .order_by(Category.name)
    )
    found: dict[uuid.UUID, list[CategoryRef]] = defaultdict(list)
    for product_id, category_id, name in rows:
        found[product_id].append(CategoryRef(id=category_id, name=name))
    return found


async def load_variants(
    session: AsyncSession, product_ids: Iterable[uuid.UUID], *, active_only: bool = False
) -> dict[uuid.UUID, list[ProductVariant]]:
    ids = list(product_ids)
    if not ids:
        return {}
    stmt = select(ProductVariant).where(ProductVariant.product_id.in_(ids))
    if active_only:
        stmt = stmt.where(ProductVariant.is_active.is_(True))
    found: dict[uuid.UUID, list[ProductVariant]] = defaultdict(list)
    for variant in await session.scalars(stmt.order_by(ProductVariant.created_at, ProductVariant.external_id)):
        found[variant.product_id].append(variant)
    return found


def scalar_fields(product: Product) -> dict[str, Any]:
    return {name: getattr(product, name) for name in PRODUCT_SCALARS}


async def to_product_outs(session: AsyncSession, products: list[Product]) -> list[ProductOut]:
    ids = [p.id for p in products]
    categories = await load_categories(session, ids)
    variants = await load_variants(session, ids)
    return [
        ProductOut(
            **scalar_fields(p),
            categories=categories.get(p.id, []),
            variants=[VariantOut.model_validate(v) for v in variants.get(p.id, [])],
        )
        for p in products
    ]


async def list_categories(
    session: AsyncSession, tenant_id: uuid.UUID, *, active_products_only: bool = True
) -> list[CategoryOut]:
    """Flat, name-ordered list; `parent_id` links the tree. product_count = active products."""
    count_stmt = (
        select(ProductCategory.category_id, func.count())
        .join(Product, Product.id == ProductCategory.product_id)
        .where(Product.tenant_id == tenant_id)
        .group_by(ProductCategory.category_id)
    )
    if active_products_only:
        count_stmt = count_stmt.where(Product.is_active.is_(True))
    counts = {category_id: count for category_id, count in await session.execute(count_stmt)}
    categories = list(
        await session.scalars(
            select(Category).where(Category.tenant_id == tenant_id).order_by(Category.name, Category.id)
        )
    )
    by_external = {c.external_id: c.id for c in categories}
    return [
        CategoryOut(
            id=c.id,
            external_id=c.external_id,
            name=c.name,
            parent_id=by_external.get(c.parent_external_id) if c.parent_external_id else None,
            product_count=counts.get(c.id, 0),
        )
        for c in categories
    ]
