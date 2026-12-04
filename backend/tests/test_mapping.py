from decimal import Decimal

from app.integrations.mapping import extract_products, get_path


def test_get_path_reads_nested_keys_and_returns_none_when_missing() -> None:
    assert get_path({"a": {"b": 1}}, "a.b") == 1
    assert get_path({"a": {"b": 1}}, "a.c") is None
    assert get_path([1, 2], "") == [1, 2]


def test_extract_products_uses_default_mapping() -> None:
    payload = [{"id": 7, "name": "Mug", "price": "120.50", "image_url": "https://x.test/m.png"}]

    products, skipped = extract_products(payload, None)

    assert skipped == 0
    assert products[0].external_id == "7"
    assert products[0].price == Decimal("120.50")


def test_extract_products_applies_custom_mapping() -> None:
    payload = {"data": {"items": [{"sku": "A1", "title": "Cap", "cost": 99}]}}
    mapping = {"items_path": "data.items", "id": "sku", "name": "title", "price": "cost"}

    products, _ = extract_products(payload, mapping)

    assert [(p.external_id, p.name, p.price) for p in products] == [("A1", "Cap", Decimal("99"))]


def test_extract_products_keeps_the_last_of_duplicate_ids_so_upserts_cannot_collide() -> None:
    payload = [
        {"id": 1, "name": "Old", "price": 10},
        {"id": 1, "name": "New", "price": 12},
        {"id": 2, "name": "Other", "price": 5},
    ]

    products, skipped = extract_products(payload, None)

    assert [(p.external_id, p.name) for p in products] == [("1", "New"), ("2", "Other")]
    assert skipped == 1


def test_extract_products_bounds_and_rounds_prices() -> None:
    payload = [
        {"id": 1, "name": "Huge", "price": "1e20"},
        {"id": 2, "name": "Rounded", "price": "10.005"},
        {"id": 3, "name": "Free", "price": 0},
    ]

    products, skipped = extract_products(payload, None)

    assert {p.external_id: p.price for p in products} == {"2": Decimal("10.01"), "3": Decimal("0.00")}
    assert skipped == 1


def test_extract_products_caps_description_and_drops_oversized_raw_payloads() -> None:
    payload = [{"id": 1, "name": "Big", "price": 1, "description": "x" * 5000, "blob": "y" * 30000}]

    products, _ = extract_products(payload, None)

    assert len(products[0].description or "") == 2000
    assert products[0].raw is None


def test_extract_products_skips_invalid_items_and_unsafe_image_urls() -> None:
    payload = [
        {"id": 1, "name": "Ok", "price": 10, "image_url": "javascript:alert(1)"},
        {"id": 2, "name": "No price"},
        {"id": 3, "name": "Negative", "price": -5},
        {"id": 4, "name": "NaN", "price": "NaN"},
        "not-a-dict",
    ]

    products, skipped = extract_products(payload, None)

    assert len(products) == 1 and skipped == 4
    assert products[0].image_url is None
