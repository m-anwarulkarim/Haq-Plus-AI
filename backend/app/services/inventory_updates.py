"""Price/stock-only updates of the catalog copy (inventory webhooks and live order verification).

Only the fields an update carries are written, so an unknown value is never turned into zero.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.mapping_spec import MappingSpec
from app.integrations.normalize import (
    clean_text,
    derive_in_stock,
    parse_in_stock,
    parse_money,
    parse_stock,
)
from app.integrations.paths import get_path
from app.models import Product, ProductVariant


@dataclass(frozen=True)
class InventoryUpdate:
    product_external_id: str
    variant_external_id: str | None = None
    price: Decimal | None = None
    stock_quantity: int | None = None
    in_stock: bool | None = None

    @property
    def has_changes(self) -> bool:
        return any(v is not None for v in (self.price, self.stock_quantity, self.in_stock))


@dataclass(frozen=True)
class InventoryResult:
    updated: int = 0
    unknown: int = 0


def updates_from_objects(items: list[Any], spec: MappingSpec) -> list[InventoryUpdate]:
    """Reads store-shaped inventory objects: product id via `id`, optional `variant_id` key, and
    price/stock/in_stock via the products mapping (the variant paths when a variant is named)."""
    variants = spec.variants
    found: list[InventoryUpdate] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        product_id = clean_text(get_path(item, spec.id), 200)
        if product_id is None:
            continue
        variant_id = clean_text(item.get("variant_id"), 200)
        use_variant = variant_id is not None and variants is not None
        price_path = (variants.price if use_variant and variants.price else None) or spec.price
        stock_path = (variants.stock if use_variant and variants.stock else None) or spec.stock
        flag_path = (variants.in_stock if use_variant and variants.in_stock else None) or spec.in_stock
        stock = parse_stock(get_path(item, stock_path)) if stock_path else None
        explicit = (
            parse_in_stock(get_path(item, flag_path), spec.in_stock_true_values) if flag_path else None
        )
        found.append(
            InventoryUpdate(
                product_external_id=product_id,
                variant_external_id=variant_id,
                price=parse_money(get_path(item, price_path), spec.price_divisor),
                stock_quantity=stock,
                in_stock=derive_in_stock(explicit, stock),
            )
        )
    return found


def _set_fields(target: Product | ProductVariant, update: InventoryUpdate) -> None:
    if update.price is not None:
        target.price = update.price
    if update.stock_quantity is not None:
        target.stock_quantity = update.stock_quantity
    if update.in_stock is not None:
        target.in_stock = update.in_stock


def _derive_product_availability(product: Product, variants: list[ProductVariant]) -> None:
    """Products whose stock comes only from their variants follow them (like a full sync does)."""
    if product.stock_quantity is not None:
        return
    known = [v.in_stock for v in variants if v.is_active and v.in_stock is not None]
    active = [v for v in variants if v.is_active]
    if any(known):
        product.in_stock = True
    elif known and len(known) == len(active):
        product.in_stock = False


async def apply_inventory_updates(
    session: AsyncSession, tenant_id: uuid.UUID, updates: list[InventoryUpdate]
) -> InventoryResult:
    """Applies updates to one tenant's products. Unknown products/variants are counted, not created."""
    changes = [u for u in updates if u.has_changes]
    if not changes:
        return InventoryResult(unknown=len(updates))
    products = {
        p.external_id: p
        for p in await session.scalars(
            select(Product).where(
                Product.tenant_id == tenant_id,
                Product.external_id.in_({u.product_external_id for u in changes}),
            )
        )
    }
    variants: dict[uuid.UUID, dict[str, ProductVariant]] = {}
    if any(u.variant_external_id for u in changes):
        for variant in await session.scalars(
            select(ProductVariant).where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.product_id.in_([p.id for p in products.values()]),
            )
        ):
            variants.setdefault(variant.product_id, {})[variant.external_id] = variant

    now = datetime.now(UTC)
    updated = unknown = 0
    touched: dict[uuid.UUID, Product] = {}
    for update in changes:
        product = products.get(update.product_external_id)
        if product is None:
            unknown += 1
            continue
        if update.variant_external_id:
            variant = variants.get(product.id, {}).get(update.variant_external_id)
            if variant is None:
                unknown += 1
                continue
            _set_fields(variant, update)
            touched[product.id] = product
        else:
            _set_fields(product, update)
        product.last_synced_at = now
        updated += 1
    for product in touched.values():
        _derive_product_availability(product, list(variants.get(product.id, {}).values()))
    await session.flush()
    return InventoryResult(updated=updated, unknown=unknown + len(updates) - len(changes))
