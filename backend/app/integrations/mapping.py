"""Turns a store payload into normalised products using the tenant's mapping.

Backward compatible: a v1 mapping (items_path/id/name/price/description/image_url) behaves as
before. See `mapping_spec.MappingSpec` for every supported option.
"""

import json
from dataclasses import dataclass, field, replace
from typing import Any

from app.integrations.mapping_parts import (
    feed_categories,
    first_image_url,
    item_categories,
    item_variants,
    resolve_against_feed,
)
from app.integrations.mapping_spec import MappingSpec, resolve_mapping
from app.integrations.normalize import (
    attribute_text,
    clean_long_text,
    clean_text,
    clean_url,
    derive_in_stock,
    parse_datetime,
    parse_in_stock,
    parse_money,
    parse_stock,
    parse_tags,
)
from app.integrations.paths import get_path
from app.schemas.product import CategoryPayload, ProductPayload, VariantPayload

MAX_DESCRIPTION_CHARS = 2000
MAX_RAW_CHARS = 20_000
MAX_ATTRIBUTE_ENTRIES = 30

__all__ = [
    "ExtractionReport",
    "extract_items_report",
    "extract_pages_report",
    "extract_products",
    "extract_report",
    "get_path",
    "list_items",
]


@dataclass(frozen=True)
class ExtractionReport:
    products: list[ProductPayload] = field(default_factory=list)
    categories: list[CategoryPayload] = field(default_factory=list)
    total_items: int = 0
    invalid: int = 0
    duplicates: int = 0
    lists_found: int = 0  # pages on which a product list existed at items_path

    @property
    def skipped(self) -> int:
        return self.invalid + self.duplicates


def _bounded_raw(item: dict[str, Any]) -> dict[str, Any] | None:
    return item if len(json.dumps(item, default=str)) <= MAX_RAW_CHARS else None


def list_items(payload: Any, spec: MappingSpec, *, wrap_single: bool = False) -> list[Any] | None:
    """The product list at items_path (None when it is not a list). `wrap_single` accepts the
    one-element-collapsed form XML produces."""
    items = get_path(payload, spec.items_path)
    if isinstance(items, dict) and wrap_single:
        return [items]
    return items if isinstance(items, list) else None


def _derived_in_stock(explicit: bool | None, variants: list[VariantPayload]) -> bool | None:
    if explicit is not None or not variants:
        return explicit
    known = [v.in_stock for v in variants if v.in_stock is not None]
    if any(known):
        return True
    return False if known and len(known) == len(variants) else None


def _currency(item: dict[str, Any], spec: MappingSpec) -> str:
    raw = get_path(item, spec.currency) if spec.currency else None
    code = raw.strip() if isinstance(raw, str) else ""
    return code.upper() if len(code) == 3 and code.isalpha() else spec.default_currency


def _attributes(item: dict[str, Any], spec: MappingSpec) -> dict[str, str] | None:
    if not spec.attributes:
        return None
    found = {
        label: text
        for label, path in list(spec.attributes.items())[:MAX_ATTRIBUTE_ENTRIES]
        if (text := attribute_text(get_path(item, path)))
    }
    return found or None


def _to_product(item: Any, spec: MappingSpec) -> ProductPayload | None:
    if not isinstance(item, dict):
        return None
    external_id = clean_text(get_path(item, spec.id), 200)
    name = clean_text(get_path(item, spec.name), 300)
    price = parse_money(get_path(item, spec.price), spec.price_divisor)
    if external_id is None or name is None or price is None:
        return None
    stock = parse_stock(get_path(item, spec.stock)) if spec.stock else None
    explicit = (
        parse_in_stock(get_path(item, spec.in_stock), spec.in_stock_true_values)
        if spec.in_stock
        else None
    )
    variants = item_variants(item, spec)

    def text(path: str | None, limit: int) -> str | None:
        return clean_text(get_path(item, path), limit) if path else None

    return ProductPayload(
        external_id=external_id,
        name=name,
        price=price,
        currency=_currency(item, spec),
        description=clean_long_text(get_path(item, spec.description), MAX_DESCRIPTION_CHARS),
        image_url=first_image_url(item, spec.image_url, spec.images),
        sku=text(spec.sku, 100),
        brand=text(spec.brand, 200),
        url=clean_url(get_path(item, spec.url)) if spec.url else None,
        compare_at_price=(
            parse_money(get_path(item, spec.compare_at_price), spec.price_divisor)
            if spec.compare_at_price
            else None
        ),
        stock_quantity=stock,
        in_stock=_derived_in_stock(derive_in_stock(explicit, stock), variants),
        tags=parse_tags(get_path(item, spec.tags)) if spec.tags else [],
        attributes=_attributes(item, spec),
        source_updated_at=parse_datetime(get_path(item, spec.updated_at)) if spec.updated_at else None,
        categories=item_categories(item, spec),
        variants=variants,
        raw=_bounded_raw(item),
    )


def _report_from_items(
    items: list[Any], spec: MappingSpec, category_payload: Any = None
) -> ExtractionReport:
    parsed = [_to_product(item, spec) for item in items]
    valid = [product for product in parsed if product is not None]
    unique = {product.external_id: product for product in valid}
    feed = feed_categories(category_payload, spec) if category_payload is not None else []
    products = [
        product.model_copy(update={"categories": resolve_against_feed(product.categories, feed)})
        if feed and product.categories
        else product
        for product in unique.values()
    ]
    return ExtractionReport(
        products=products,
        categories=feed,
        total_items=len(items),
        invalid=len(items) - len(valid),
        duplicates=len(valid) - len(unique),
    )


def extract_pages_report(
    payloads: list[Any],
    mapping: dict[str, Any] | MappingSpec | None,
    *,
    wrap_single: bool = False,
    category_payload: Any = None,
) -> ExtractionReport:
    """Extracts products from every fetched page; a repeated id keeps its last occurrence."""
    spec = mapping if isinstance(mapping, MappingSpec) else resolve_mapping(mapping)
    items: list[Any] = []
    lists_found = 0
    for payload in payloads:
        page_items = list_items(payload, spec, wrap_single=wrap_single)
        lists_found += page_items is not None
        items.extend(page_items or [])
    report = _report_from_items(items, spec, category_payload)
    return replace(report, lists_found=lists_found)


def extract_items_report(items: list[Any], spec: MappingSpec) -> ExtractionReport:
    """Normalises product objects that are already in hand (a webhook event) with the same rules."""
    return replace(_report_from_items(items, spec), lists_found=1)


def extract_report(
    payload: Any,
    mapping: dict[str, Any] | MappingSpec | None,
    *,
    wrap_single: bool = False,
    category_payload: Any = None,
) -> ExtractionReport:
    return extract_pages_report(
        [payload], mapping, wrap_single=wrap_single, category_payload=category_payload
    )


def extract_products(
    payload: Any, custom_mapping: dict[str, Any] | None
) -> tuple[list[ProductPayload], int]:
    """Returns (unique valid products, number of skipped invalid or duplicate items)."""
    report = extract_report(payload, custom_mapping)
    return report.products, report.skipped
