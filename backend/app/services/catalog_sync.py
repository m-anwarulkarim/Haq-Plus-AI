"""Writes normalised products, categories and variants into the database.

Used by every ingestion path (scheduled/manual sync, file import). Upserts are idempotent and
batched; nothing is deactivated unless the caller says the read was complete.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from itertools import batched
from typing import Any

from sqlalchemy import ARRAY, String, all_, case, delete, func, literal, literal_column, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.mapping import ExtractionReport
from app.models import Category, Product, ProductCategory, ProductVariant
from app.models.product import MANUAL_EXTERNAL_ID_PREFIX
from app.schemas.product import CategoryPayload, ProductPayload

UPSERT_BATCH_SIZE = 500
VARIANT_BATCH_SIZE = 300
LINK_BATCH_SIZE = 2000


@dataclass(frozen=True)
class PersistResult:
    created: int = 0
    updated: int = 0
    deactivated: int = 0
    categories: int = 0
    variants: int = 0
    skipped_manual: int = 0


def drop_manual(products: list[ProductPayload]) -> tuple[list[ProductPayload], int]:
    """The "manual-" id space belongs to admin-created products; a feed must never overwrite it."""
    kept = [p for p in products if not p.external_id.startswith(MANUAL_EXTERNAL_ID_PREFIX)]
    return kept, len(products) - len(kept)


def _unique_categories(
    products: list[ProductPayload], extra: list[CategoryPayload]
) -> list[CategoryPayload]:
    found: dict[str, CategoryPayload] = {}
    for category in [*extra, *(c for p in products for c in p.categories)]:
        found[category.external_id] = category
    return list(found.values())


async def _upsert_categories(
    session: AsyncSession, tenant_id: uuid.UUID, categories: list[CategoryPayload]
) -> dict[str, uuid.UUID]:
    ids: dict[str, uuid.UUID] = {}
    for batch in batched(categories, UPSERT_BATCH_SIZE):
        stmt = insert(Category).values(
            [
                {
                    "tenant_id": tenant_id,
                    "external_id": c.external_id,
                    "name": c.name,
                    "parent_external_id": c.parent_external_id,
                }
                for c in batch
            ]
        )
        stmt = stmt.on_conflict_do_update(
            constraint="uq_categories_tenant_external",
            set_={
                "name": stmt.excluded.name,
                "parent_external_id": stmt.excluded.parent_external_id,
                "updated_at": func.now(),
            },
        ).returning(Category.external_id, Category.id)
        ids.update({row.external_id: row.id for row in (await session.execute(stmt)).all()})
    return ids


def _product_values(tenant_id: uuid.UUID, p: ProductPayload, synced_at: datetime) -> dict[str, Any]:
    return {
        "tenant_id": tenant_id,
        "external_id": p.external_id,
        "name": p.name,
        "description": p.description,
        "price": p.price,
        "currency": p.currency,
        "image_url": p.image_url,
        "raw": p.raw,
        "sku": p.sku,
        "brand": p.brand,
        "url": p.url,
        "compare_at_price": p.compare_at_price,
        "stock_quantity": p.stock_quantity,
        "in_stock": p.in_stock,
        "tags": p.tags,
        "attributes": p.attributes,
        "source_updated_at": p.source_updated_at,
        "last_synced_at": synced_at,
        "is_active": True,
    }


async def _upsert_products(
    session: AsyncSession, tenant_id: uuid.UUID, batch: tuple[ProductPayload, ...], synced_at: datetime
) -> tuple[dict[str, uuid.UUID], int]:
    """Upserts one batch; returns ({external_id: id}, newly created count)."""
    stmt = insert(Product).values([_product_values(tenant_id, p, synced_at) for p in batch])
    excluded = stmt.excluded
    update_columns = (
        "name", "description", "price", "currency", "image_url", "raw", "sku", "brand", "url",
        "compare_at_price", "stock_quantity", "in_stock", "tags", "attributes",
        "source_updated_at", "last_synced_at",
    )  # fmt: skip
    stmt = stmt.on_conflict_do_update(
        constraint="uq_products_tenant_external",
        set_={
            **{column: getattr(excluded, column) for column in update_columns},
            "is_active": True,
            "updated_at": func.now(),
            # Re-embed only when the image actually changed.
            "image_embedding": case(
                (Product.image_url.is_distinct_from(excluded.image_url), None),
                else_=Product.image_embedding,
            ),
        },
    ).returning(Product.id, Product.external_id, literal_column("(xmax = 0)").label("inserted"))
    rows = (await session.execute(stmt)).all()
    return {row.external_id: row.id for row in rows}, sum(1 for row in rows if row.inserted)


async def _replace_category_links(
    session: AsyncSession,
    product_ids: dict[str, uuid.UUID],
    batch: tuple[ProductPayload, ...],
    category_ids: dict[str, uuid.UUID],
) -> None:
    await session.execute(
        delete(ProductCategory).where(ProductCategory.product_id.in_(list(product_ids.values())))
    )
    links = [
        {"product_id": product_ids[p.external_id], "category_id": category_ids[c.external_id]}
        for p in batch
        for c in p.categories
        if c.external_id in category_ids
    ]
    for chunk in batched(links, LINK_BATCH_SIZE):
        await session.execute(
            insert(ProductCategory).values(list(chunk)).on_conflict_do_nothing()
        )


async def _sync_variants(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    product_ids: dict[str, uuid.UUID],
    batch: tuple[ProductPayload, ...],
    *,
    deactivate_missing: bool,
) -> int:
    if deactivate_missing:
        await session.execute(
            update(ProductVariant)
            .where(
                ProductVariant.product_id.in_(list(product_ids.values())),
                ProductVariant.external_id.not_like(f"{MANUAL_EXTERNAL_ID_PREFIX}%"),
            )
            .values(is_active=False)
        )  # variants still present are re-activated by the upsert below
    rows = [
        {
            "tenant_id": tenant_id,
            "product_id": product_ids[p.external_id],
            "external_id": v.external_id,
            "sku": v.sku,
            "title": v.title,
            "price": v.price,
            "stock_quantity": v.stock_quantity,
            "in_stock": v.in_stock,
            "options": v.options or None,
            "image_url": v.image_url,
            "raw": v.raw,
            "is_active": True,
        }
        for p in batch
        for v in p.variants
    ]
    for chunk in batched(rows, VARIANT_BATCH_SIZE):
        stmt = insert(ProductVariant).values(list(chunk))
        excluded = stmt.excluded
        await session.execute(
            stmt.on_conflict_do_update(
                constraint="uq_product_variants_product_external",
                set_={
                    **{
                        column: getattr(excluded, column)
                        for column in (
                            "sku", "title", "price", "stock_quantity", "in_stock", "options",
                            "image_url", "raw",
                        )  # fmt: skip
                    },
                    "is_active": True,
                    "updated_at": func.now(),
                },
            )
        )
    return len(rows)


async def deactivate_missing_products(
    session: AsyncSession, tenant_id: uuid.UUID, seen_ids: list[str]
) -> int:
    result = await session.execute(
        update(Product)
        .where(
            Product.tenant_id == tenant_id,
            Product.is_active.is_(True),
            Product.external_id.not_like(f"{MANUAL_EXTERNAL_ID_PREFIX}%"),
            Product.external_id != all_(literal(seen_ids, ARRAY(String))),
        )
        .values(is_active=False)
    )
    return result.rowcount or 0


async def persist_report(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    report: ExtractionReport,
    *,
    synced_at: datetime,
    sync_categories: bool,
    sync_variants: bool,
    deactivate_missing: bool,
    prune_variants: bool | None = None,
) -> PersistResult:
    """Persists a report. `deactivate_missing` must only be True for a COMPLETE, non-empty read.

    `prune_variants` (default: same as `deactivate_missing`) deactivates variants that a persisted
    product no longer lists; a webhook passes True with deactivate_missing=False.
    """
    prune = deactivate_missing if prune_variants is None else prune_variants
    products, skipped_manual = drop_manual(report.products)
    categories = _unique_categories(products, report.categories) if sync_categories else []
    category_ids = await _upsert_categories(session, tenant_id, categories) if categories else {}

    created = variant_count = 0
    for batch in batched(products, UPSERT_BATCH_SIZE):
        product_ids, new_rows = await _upsert_products(session, tenant_id, batch, synced_at)
        created += new_rows
        if sync_categories:
            await _replace_category_links(session, product_ids, batch, category_ids)
        if sync_variants:
            variant_count += await _sync_variants(
                session, tenant_id, product_ids, batch, deactivate_missing=prune
            )

    deactivated = 0
    if deactivate_missing and products:
        deactivated = await deactivate_missing_products(
            session, tenant_id, [p.external_id for p in products]
        )
    return PersistResult(
        created=created,
        updated=len(products) - created,
        deactivated=deactivated,
        categories=len(category_ids),
        variants=variant_count,
        skipped_manual=skipped_manual,
    )
