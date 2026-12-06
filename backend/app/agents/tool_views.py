"""Compact, data-only views of catalog rows returned to the model by the read tools.

Unknown stock is reported as "unknown" and never guessed. The model must not see raw store data.
"""

from typing import Any

from app.models import Product, ProductVariant
from app.services.availability import availability
from app.services.order_service import variant_label

DESCRIPTION_LIMIT = 200
DETAIL_DESCRIPTION_LIMIT = 1000
SUMMARY_VARIANTS = 10
DETAIL_VARIANTS = 30


def variant_view(product: Product, variant: ProductVariant, *, detailed: bool = False) -> dict[str, Any]:
    view: dict[str, Any] = {
        "variant_id": str(variant.id),
        "label": variant_label(variant),
        "price": str(variant.price if variant.price is not None else product.price),
        "availability": availability(variant.in_stock, variant.stock_quantity),
    }
    if variant.stock_quantity is not None:
        view["stock_quantity"] = variant.stock_quantity
    if variant.image_url:
        view["image_url"] = variant.image_url
    if detailed and variant.sku:
        view["sku"] = variant.sku
    return view


def product_view(
    product: Product,
    category_names: list[str],
    variants: list[ProductVariant],
    *,
    detailed: bool = False,
) -> dict[str, Any]:
    description_limit = DETAIL_DESCRIPTION_LIMIT if detailed else DESCRIPTION_LIMIT
    limit = DETAIL_VARIANTS if detailed else SUMMARY_VARIANTS
    view: dict[str, Any] = {
        "product_id": str(product.id),
        "name": product.name,
        "sku": product.sku,
        "brand": product.brand,
        "price": str(product.price),
        "currency": product.currency,
        "image_url": product.image_url,
        "availability": availability(product.in_stock, product.stock_quantity),
        "categories": category_names,
        "description": (product.description or "")[:description_limit],
        "variants": [variant_view(product, v, detailed=detailed) for v in variants[:limit]],
    }
    if product.compare_at_price is not None:
        view["compare_at_price"] = str(product.compare_at_price)
    if product.stock_quantity is not None:
        view["stock_quantity"] = product.stock_quantity
    if detailed:
        view |= {"tags": product.tags or [], "attributes": product.attributes or {}}
    return {key: value for key, value in view.items() if value not in (None, "", [], {})}
