"""Extraction of the nested parts of a product: images, categories and variants."""

import json
from typing import Any

from app.integrations.mapping_spec import MappingSpec, VariantMapping
from app.integrations.normalize import (
    clean_text,
    clean_url,
    derive_in_stock,
    parse_in_stock,
    parse_money,
    parse_stock,
)
from app.integrations.paths import as_list, get_path
from app.schemas.product import CategoryPayload, VariantPayload

MAX_CATEGORIES_PER_PRODUCT = 20
MAX_VARIANTS_PER_PRODUCT = 200
MAX_VARIANT_RAW_CHARS = 5_000
IMAGE_KEYS = ("url", "src", "image_url", "original", "large", "href")


def _image_candidates(value: Any) -> list[Any]:
    if isinstance(value, dict):
        return [value.get(key) for key in IMAGE_KEYS]
    return as_list(value)


def first_image_url(item: dict[str, Any], image_path: str, images_path: str | None) -> str | None:
    """First valid http(s) URL: the explicit image field wins, then the images list."""
    candidates = _image_candidates(get_path(item, image_path)) if image_path else []
    if images_path:
        for entry in _image_candidates(get_path(item, images_path)):
            candidates.extend(_image_candidates(entry) if isinstance(entry, dict) else [entry])
    return next((url for url in map(clean_url, candidates) if url), None)


def _category(external_id: Any, name: Any, parent: Any = None) -> CategoryPayload | None:
    label = clean_text(name, 300) or clean_text(external_id, 200)
    ref = clean_text(external_id, 200) or (label.casefold()[:200] if label else None)
    if not label or not ref:
        return None
    return CategoryPayload(
        external_id=ref, name=label, parent_external_id=clean_text(parent, 200)
    )


def item_categories(item: dict[str, Any], spec: MappingSpec) -> list[CategoryPayload]:
    if not spec.categories:
        return []
    raw = get_path(item, spec.categories)
    entries = raw.split(",") if isinstance(raw, str) else as_list(raw)
    found: dict[str, CategoryPayload] = {}
    for entry in entries[:MAX_CATEGORIES_PER_PRODUCT]:
        if isinstance(entry, dict):
            category = _category(
                get_path(entry, spec.category_id or "id"),
                get_path(entry, spec.category_name or "name"),
                get_path(entry, spec.category_parent) if spec.category_parent else None,
            )
        elif isinstance(entry, str | int | float) and not isinstance(entry, bool):
            label = clean_text(entry, 300)
            category = _category(label.casefold() if label else None, label)
        else:
            category = None
        if category:
            found.setdefault(category.external_id, category)
    return list(found.values())


def feed_categories(payload: Any, spec: MappingSpec) -> list[CategoryPayload]:
    feed = spec.category_feed
    if feed is None:
        return []
    items = as_list(get_path(payload, feed.items_path))
    found: dict[str, CategoryPayload] = {}
    for entry in items:
        if not isinstance(entry, dict):
            continue
        category = _category(
            get_path(entry, feed.id),
            get_path(entry, feed.name),
            get_path(entry, feed.parent) if feed.parent else None,
        )
        if category:
            found[category.external_id] = category
    return list(found.values())


def resolve_against_feed(
    embedded: list[CategoryPayload], feed: list[CategoryPayload]
) -> list[CategoryPayload]:
    """Prefers the feed's id/name/parent when an embedded category refers to a feed entry."""
    by_id = {c.external_id: c for c in feed}
    by_name = {c.name.casefold(): c for c in feed}
    resolved: dict[str, CategoryPayload] = {}
    for category in embedded:
        match = by_id.get(category.external_id) or by_name.get(category.name.casefold())
        chosen = match or category
        resolved[chosen.external_id] = chosen
    return list(resolved.values())


def _options(variant: dict[str, Any], mapping: VariantMapping) -> dict[str, str]:
    spec = mapping.options
    options: dict[str, str] = {}
    if isinstance(spec, dict):
        for label, path in spec.items():
            value = clean_text(get_path(variant, path), 100)
            if value:
                options[label] = value
    elif isinstance(spec, str):
        raw = get_path(variant, spec)
        if isinstance(raw, dict):
            pairs = [(k, v) for k, v in raw.items() if not str(k).startswith("@")]
        else:
            pairs = [
                (get_path(entry, mapping.option_name), get_path(entry, mapping.option_value))
                for entry in as_list(raw)
                if isinstance(entry, dict)
            ]
        for label, value in pairs:
            label_text, value_text = clean_text(label, 60), clean_text(value, 100)
            if label_text and value_text:
                options[label_text] = value_text
    return options


def _variant_id(variant: dict[str, Any], mapping: VariantMapping, sku: str | None,
                title: str | None, options: dict[str, str]) -> str | None:
    explicit = clean_text(get_path(variant, mapping.id), 200) if mapping.id else None
    fallback = "/".join(options.values()) if options else None
    return explicit or sku or title or fallback


def _bounded(variant: dict[str, Any]) -> dict[str, Any] | None:
    return variant if len(json.dumps(variant, default=str)) <= MAX_VARIANT_RAW_CHARS else None


def item_variants(item: dict[str, Any], spec: MappingSpec) -> list[VariantPayload]:
    mapping = spec.variants
    if mapping is None:
        return []
    found: dict[str, VariantPayload] = {}
    for entry in as_list(get_path(item, mapping.path))[:MAX_VARIANTS_PER_PRODUCT]:
        if not isinstance(entry, dict):
            continue
        sku = clean_text(get_path(entry, mapping.sku), 100) if mapping.sku else None
        title = clean_text(get_path(entry, mapping.title), 300) if mapping.title else None
        options = _options(entry, mapping)
        external_id = _variant_id(entry, mapping, sku, title, options)
        if not external_id:
            continue
        stock = parse_stock(get_path(entry, mapping.stock)) if mapping.stock else None
        explicit = (
            parse_in_stock(get_path(entry, mapping.in_stock), spec.in_stock_true_values)
            if mapping.in_stock
            else None
        )
        found[external_id[:200]] = VariantPayload(
            external_id=external_id[:200],
            sku=sku,
            title=title,
            price=parse_money(get_path(entry, mapping.price), spec.price_divisor) if mapping.price else None,
            stock_quantity=stock,
            in_stock=derive_in_stock(explicit, stock),
            options=options,
            image_url=clean_url(get_path(entry, mapping.image_url)) if mapping.image_url else None,
            raw=_bounded(entry),
        )
    return list(found.values())
