import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Product, Tenant
from app.models.product import MANUAL_EXTERNAL_ID_PREFIX
from app.schemas.admin.catalog import AdminProductOut, ProductCreate, ProductUpdate
from app.schemas.product import CategoryRef, VariantOut
from app.services import catalog_queries
from app.services.admin import audit
from app.services.admin.errors import NotFoundError
from app.services.admin.pagination import PageParams, paginate
from app.services.admin.tenants import get_tenant
from app.services.product_service import apply_filters, category_scope

AUDITED_FIELDS = (
    "name", "description", "price", "currency", "image_url", "is_active", "sku", "brand", "url",
    "compare_at_price", "stock_quantity", "in_stock", "tags", "attributes",
)  # fmt: skip


def to_out(
    product: Product,
    tenant_name: str,
    categories: list[CategoryRef] | None = None,
    variants: list[VariantOut] | None = None,
) -> AdminProductOut:
    return AdminProductOut(
        sku=product.sku,
        brand=product.brand,
        url=product.url,
        compare_at_price=product.compare_at_price,
        stock_quantity=product.stock_quantity,
        in_stock=product.in_stock,
        tags=product.tags or [],
        attributes=product.attributes,
        source_updated_at=product.source_updated_at,
        last_synced_at=product.last_synced_at,
        categories=categories or [],
        variants=variants or [],
        id=product.id,
        tenant_id=product.tenant_id,
        tenant_name=tenant_name,
        external_id=product.external_id,
        is_manual=product.external_id.startswith(MANUAL_EXTERNAL_ID_PREFIX),
        name=product.name,
        description=product.description,
        price=product.price,
        currency=product.currency,
        image_url=product.image_url,
        has_image_embedding=product.image_embedding is not None,
        is_active=product.is_active,
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


def _snapshot(product: Product) -> dict[str, Any]:
    return {field: getattr(product, field) for field in AUDITED_FIELDS}


async def _load(session: AsyncSession, product_id: uuid.UUID) -> tuple[Product, str]:
    row = (
        await session.execute(
            select(Product, Tenant.name)
            .join(Tenant, Tenant.id == Product.tenant_id)
            .where(Product.id == product_id)
        )
    ).first()
    if row is None:
        raise NotFoundError("Product")
    return row[0], row[1]


async def _filter_category_ids(
    session: AsyncSession, tenant_id: uuid.UUID | None, reference: str
) -> list[uuid.UUID]:
    if tenant_id:
        return await category_scope(session, tenant_id, reference)
    needle = reference.strip().casefold()
    rows = await session.execute(select(Category.id, Category.name))
    return [cid for cid, name in rows if str(cid) == needle or name.casefold() == needle]


async def _with_details(
    session: AsyncSession, rows: list[tuple[Product, str]]
) -> list[AdminProductOut]:
    ids = [product.id for product, _ in rows]
    categories = await catalog_queries.load_categories(session, ids)
    variants = await catalog_queries.load_variants(session, ids)
    return [
        to_out(
            product,
            tenant_name,
            categories.get(product.id),
            [VariantOut.model_validate(v) for v in variants.get(product.id, [])],
        )
        for product, tenant_name in rows
    ]


async def list_products(
    session: AsyncSession,
    params: PageParams,
    *,
    tenant_id: uuid.UUID | None,
    search: str | None,
    active: bool | None,
    category: str | None = None,
    in_stock: bool | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
) -> tuple[list[AdminProductOut], int]:
    stmt = (
        select(Product, Tenant.name)
        .join(Tenant, Tenant.id == Product.tenant_id)
        .order_by(Product.created_at.desc(), Product.id)
    )
    if tenant_id:
        stmt = stmt.where(Product.tenant_id == tenant_id)
    if active is not None:
        stmt = stmt.where(Product.is_active.is_(active))
    category_ids = await _filter_category_ids(session, tenant_id, category) if category else None
    stmt = apply_filters(
        stmt,
        category_ids=category_ids,
        in_stock=in_stock,
        min_price=min_price,
        max_price=max_price,
        search=search,
        extra_search_columns=(Product.external_id,),
    )
    count = select(func.count()).select_from(
        stmt.with_only_columns(Product.id).order_by(None).subquery()
    )
    rows, total = await paginate(session, stmt, params, count)
    return await _with_details(session, [(row[0], row[1]) for row in rows]), total


async def get_product(session: AsyncSession, product_id: uuid.UUID) -> AdminProductOut:
    product, tenant_name = await _load(session, product_id)
    return (await _with_details(session, [(product, tenant_name)]))[0]


async def create_product(
    session: AsyncSession, tenant_id: uuid.UUID, data: ProductCreate
) -> AdminProductOut:
    tenant = await get_tenant(session, tenant_id)
    product = Product(
        tenant_id=tenant_id,
        external_id=f"{MANUAL_EXTERNAL_ID_PREFIX}{uuid.uuid4()}",
        name=data.name,
        description=data.description,
        price=data.price,
        currency=data.currency,
        image_url=data.image_url,
        is_active=data.is_active,
        sku=data.sku,
        brand=data.brand,
        url=data.url,
        compare_at_price=data.compare_at_price,
        stock_quantity=data.stock_quantity,
        in_stock=data.in_stock,
        tags=data.tags,
        attributes=data.attributes,
        raw={"source": "manual"},
    )
    session.add(product)
    await session.flush()
    await session.refresh(product)
    audit.record(
        session,
        action="product.create",
        entity_type="product",
        entity_id=product.id,
        tenant_id=tenant_id,
        summary=f"Created product {product.name}",
        details=_snapshot(product),
    )
    await session.commit()
    return to_out(product, tenant.name)


async def update_product(
    session: AsyncSession, product_id: uuid.UUID, data: ProductUpdate
) -> AdminProductOut:
    product, tenant_name = await _load(session, product_id)
    before = _snapshot(product)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    diff = audit.changes(before, _snapshot(product), AUDITED_FIELDS)
    if "image_url" in diff:
        product.image_embedding = None  # re-queued: picked up by the next image indexing run
    if diff:
        audit.record(
            session,
            action="product.update",
            entity_type="product",
            entity_id=product.id,
            tenant_id=product.tenant_id,
            summary=f"Updated {', '.join(diff)} of product {product.name}",
            details=diff,
        )
    await session.commit()
    await session.refresh(product)
    return (await _with_details(session, [(product, tenant_name)]))[0]


async def delete_product(session: AsyncSession, product_id: uuid.UUID) -> None:
    product, _ = await _load(session, product_id)
    audit.record(
        session,
        action="product.delete",
        entity_type="product",
        entity_id=product.id,
        tenant_id=product.tenant_id,
        summary=f"Deleted product {product.name}",
        details=_snapshot(product),
    )
    await session.delete(product)
    await session.commit()
