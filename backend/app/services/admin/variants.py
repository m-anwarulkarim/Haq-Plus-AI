"""Admin edits of product variants. Values synced from a store are overwritten by the next sync."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Product, ProductVariant
from app.models.product import MANUAL_EXTERNAL_ID_PREFIX
from app.schemas.admin.catalog import VariantCreate, VariantUpdate
from app.schemas.product import VariantOut
from app.services.admin import audit
from app.services.admin.errors import NotFoundError

AUDITED_FIELDS = ("price", "stock_quantity", "in_stock", "is_active")


def _snapshot(variant: ProductVariant) -> dict[str, Any]:
    return {field: getattr(variant, field) for field in AUDITED_FIELDS}


async def _product(session: AsyncSession, product_id: uuid.UUID) -> Product:
    product = await session.get(Product, product_id)
    if product is None:
        raise NotFoundError("Product")
    return product


async def _variant(
    session: AsyncSession, product_id: uuid.UUID, variant_id: uuid.UUID
) -> ProductVariant:
    variant = await session.scalar(
        select(ProductVariant).where(
            ProductVariant.id == variant_id, ProductVariant.product_id == product_id
        )
    )
    if variant is None:
        raise NotFoundError("Variant")
    return variant


def _label(variant: ProductVariant) -> str:
    return variant.title or ", ".join((variant.options or {}).values()) or variant.sku or variant.external_id


async def create_variant(
    session: AsyncSession, product_id: uuid.UUID, data: VariantCreate
) -> VariantOut:
    product = await _product(session, product_id)
    variant = ProductVariant(
        tenant_id=product.tenant_id,
        product_id=product.id,
        external_id=f"{MANUAL_EXTERNAL_ID_PREFIX}{uuid.uuid4()}",
        **data.model_dump(),
    )
    session.add(variant)
    await session.flush()
    await session.refresh(variant)
    audit.record(
        session,
        action="variant.create",
        entity_type="product_variant",
        entity_id=variant.id,
        tenant_id=product.tenant_id,
        summary=f"Added variant {_label(variant)} to {product.name}",
        details={"product_id": product.id, **_snapshot(variant)},
    )
    await session.commit()
    return VariantOut.model_validate(variant)


async def update_variant(
    session: AsyncSession, product_id: uuid.UUID, variant_id: uuid.UUID, data: VariantUpdate
) -> VariantOut:
    variant = await _variant(session, product_id, variant_id)
    before = _snapshot(variant)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(variant, field, value)
    diff = audit.changes(before, _snapshot(variant), AUDITED_FIELDS)
    if diff:
        audit.record(
            session,
            action="variant.update",
            entity_type="product_variant",
            entity_id=variant.id,
            tenant_id=variant.tenant_id,
            summary=f"Updated {', '.join(diff)} of variant {_label(variant)}",
            details={"product_id": product_id, **diff},
        )
    await session.commit()
    await session.refresh(variant)
    return VariantOut.model_validate(variant)


async def delete_variant(
    session: AsyncSession, product_id: uuid.UUID, variant_id: uuid.UUID
) -> None:
    variant = await _variant(session, product_id, variant_id)
    audit.record(
        session,
        action="variant.delete",
        entity_type="product_variant",
        entity_id=variant.id,
        tenant_id=variant.tenant_id,
        summary=f"Deleted variant {_label(variant)}",
        details={"product_id": product_id, **_snapshot(variant)},
    )
    await session.delete(variant)
    await session.commit()
