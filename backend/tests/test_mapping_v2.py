from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.integrations.errors import IntegrationError
from app.integrations.mapping import extract_pages_report, extract_products, extract_report
from app.integrations.mapping_spec import MappingSpec, dump_mapping, resolve_mapping
from app.integrations.normalize import (
    parse_datetime,
    parse_in_stock,
    parse_money,
    parse_stock,
    parse_tags,
)


def one(item: dict[str, Any], mapping: dict[str, Any] | None = None) -> Any:
    products, _ = extract_products([{"id": 1, "name": "Mug", "price": 10, **item}], mapping)
    assert len(products) == 1
    return products[0]


def test_v1_mapping_keys_still_work_and_new_fields_stay_empty() -> None:
    product = one({"description": "d"}, {"items_path": "", "id": "id", "name": "name", "price": "price"})

    assert product.description == "d"
    assert (product.sku, product.brand, product.stock_quantity, product.in_stock) == (None, None, None, None)
    assert product.tags == [] and product.categories == [] and product.variants == []
    assert product.currency == "BDT"


def test_price_divisor_converts_the_smallest_unit() -> None:
    assert one({"price": 12345}, {"price_divisor": 100}).price == Decimal("123.45")
    assert one({"price": "999"}, {"price_divisor": 1000}).price == Decimal("1.00")


def test_price_text_with_symbols_and_thousand_separators() -> None:
    assert parse_money("৳ 1,299.50") == Decimal("1299.50")
    assert parse_money("$25") == Decimal("25.00")
    assert parse_money("12,5") is None
    assert parse_money(True) is None and parse_money(None) is None and parse_money({"a": 1}) is None


def test_currency_comes_from_a_path_or_the_default() -> None:
    assert one({"cur": "usd"}, {"currency": "cur"}).currency == "USD"
    assert one({"cur": "dollars"}, {"currency": "cur", "default_currency": "inr"}).currency == "INR"
    assert one({}, {"default_currency": "eur"}).currency == "EUR"


def test_compare_at_price_sku_brand_and_url() -> None:
    product = one(
        {"was": "20", "code": " A-1 ", "b": "Aarong", "link": "https://s.test/p/1"},
        {"compare_at_price": "was", "sku": "code", "brand": "b", "url": "link"},
    )

    assert product.compare_at_price == Decimal("20.00")
    assert (product.sku, product.brand, product.url) == ("A-1", "Aarong", "https://s.test/p/1")
    assert one({"link": "javascript:alert(1)"}, {"url": "link"}).url is None


def test_tags_accept_lists_and_comma_strings_and_are_deduplicated() -> None:
    assert one({"t": "a, b ,A,,c"}, {"tags": "t"}).tags == ["a", "b", "c"]
    assert one({"t": ["x", "y", "x"]}, {"tags": "t"}).tags == ["x", "y"]
    assert len(parse_tags([str(i) for i in range(100)])) == 30
    assert parse_tags(5) == []


def test_stock_is_a_non_negative_integer_and_unknown_is_null() -> None:
    assert parse_stock("7") == 7 and parse_stock(7.9) == 7 and parse_stock(-3) == 0
    assert parse_stock("many") is None and parse_stock(None) is None and parse_stock(True) is None
    assert one({"q": 4}, {"stock": "q"}).stock_quantity == 4
    assert one({}, {"stock": "q"}).stock_quantity is None


def test_in_stock_uses_true_values_and_derives_from_stock() -> None:
    assert parse_in_stock("InStock", [True, "instock"]) is True
    assert parse_in_stock("sold out", [True, "instock"]) is False
    assert parse_in_stock(None, [True]) is None
    assert one({"s": "available"}, {"in_stock": "s"}).in_stock is True
    assert one({"s": "backorder"}, {"in_stock": "s"}).in_stock is False
    assert one({"s": "backorder"}, {"in_stock": "s", "in_stock_true_values": ["backorder"]}).in_stock is True
    assert one({"s": True}, {"in_stock": "s"}).in_stock is True
    assert one({"q": 0}, {"stock": "q"}).in_stock is False
    assert one({"q": 5}, {"stock": "q"}).in_stock is True
    assert one({"q": 0, "s": "yes"}, {"stock": "q", "in_stock": "s"}).in_stock is True


def test_images_first_valid_http_url_wins_and_image_url_still_works() -> None:
    item = {"images": [{"url": "ftp://bad"}, {"url": "https://i.test/2.jpg"}, "https://i.test/3.jpg"]}

    assert one(item, {"images": "images"}).image_url == "https://i.test/2.jpg"
    assert one({"pics": ["javascript:x", "http://i.test/a.png"]}, {"images": "pics"}).image_url == "http://i.test/a.png"
    assert one({"image_url": "https://i.test/main.jpg", **item}, {"images": "images"}).image_url == "https://i.test/main.jpg"
    assert one({"cover": "https://c.test/1.jpg"}, {"images": "cover"}).image_url == "https://c.test/1.jpg"
    assert one({"images": [{"src": "https://i.test/s.jpg"}]}, {"images": "images"}).image_url == "https://i.test/s.jpg"
    assert one({"images": []}, {"images": "images"}).image_url is None


def test_attributes_collect_labelled_facts() -> None:
    product = one(
        {"fabric": "Linen", "care": ["wash", "dry"], "empty": ""},
        {"attributes": {"Fabric": "fabric", "Care": "care", "Empty": "empty", "Gone": "nope"}},
    )

    assert product.attributes == {"Fabric": "Linen", "Care": "wash, dry"}
    assert one({}, {"attributes": {"Fabric": "fabric"}}).attributes is None


def test_updated_at_parses_iso_and_epoch() -> None:
    assert parse_datetime("2026-01-02T03:04:05Z") == datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert parse_datetime("2026-01-02") == datetime(2026, 1, 2, tzinfo=UTC)
    assert parse_datetime(1_767_323_045) == datetime.fromtimestamp(1_767_323_045, tz=UTC)
    assert parse_datetime(1_767_323_045_000) == datetime.fromtimestamp(1_767_323_045, tz=UTC)
    assert parse_datetime("yesterday") is None and parse_datetime(None) is None
    assert one({"u": "2026-01-02T00:00:00+06:00"}, {"updated_at": "u"}).source_updated_at is not None


def test_categories_from_names_ids_objects_and_wildcards() -> None:
    names = one({"c": ["Shoes", "shoes", "Men"]}, {"categories": "c"}).categories
    assert [(c.external_id, c.name) for c in names] == [("shoes", "Shoes"), ("men", "Men")]

    csv_like = one({"c": "Shoes, Bags"}, {"categories": "c"}).categories
    assert [c.name for c in csv_like] == ["Shoes", "Bags"]

    objects = one(
        {"c": [{"cid": 7, "label": "Sneakers", "up": 3}]},
        {"categories": "c", "category_id": "cid", "category_name": "label", "category_parent": "up"},
    ).categories
    assert (objects[0].external_id, objects[0].name, objects[0].parent_external_id) == ("7", "Sneakers", "3")

    wildcard = one({"c": [{"name": "A"}, {"name": "B"}]}, {"categories": "c[].name"}).categories
    assert [c.name for c in wildcard] == ["A", "B"]
    assert one({"c": [{"id": 4}]}, {"categories": "c"}).categories[0].name == "4"


def test_categories_feed_supplies_names_and_parents_for_embedded_ids() -> None:
    mapping = {
        "categories": "cats",
        "category_feed": {"items_path": "list", "id": "cid", "name": "title", "parent": "up"},
    }
    feed = {"list": [{"cid": "7", "title": "Sneakers", "up": "3"}, {"cid": "3", "title": "Shoes"}]}
    payload = [{"id": 1, "name": "Mug", "price": 1, "cats": ["7", "Shoes", "Unlisted"]}]

    report = extract_report(payload, mapping, category_payload=feed)

    by_id = {c.external_id: c for c in report.products[0].categories}
    assert by_id["7"].name == "Sneakers" and by_id["7"].parent_external_id == "3"
    assert by_id["3"].name == "Shoes"  # matched the feed by name
    assert by_id["unlisted"].name == "Unlisted"
    assert {c.external_id for c in report.categories} == {"7", "3"}


def test_variants_with_option_dicts_pairs_and_inherited_price() -> None:
    mapping = {
        "variants": {
            "path": "vars",
            "id": "vid",
            "sku": "code",
            "title": "label",
            "price": "amount",
            "stock": "qty",
            "in_stock": "avail",
            "image_url": "img",
            "options": {"Size": "size", "Colour": "colour"},
        }
    }
    item = {
        "vars": [
            {"vid": "a", "code": "S1", "amount": "12.5", "qty": 2, "size": "M", "colour": "Red", "img": "https://i.test/a.jpg"},
            {"vid": "b", "qty": 0, "size": "L", "avail": "yes"},
            "junk",
            {"size": "XL"},
        ]
    }

    variants = one(item, mapping).variants

    assert [v.external_id for v in variants] == ["a", "b", "XL"]
    assert variants[0].price == Decimal("12.50") and variants[0].options == {"Size": "M", "Colour": "Red"}
    assert variants[0].image_url == "https://i.test/a.jpg" and variants[0].sku == "S1"
    assert variants[1].price is None  # inherits the product price
    assert variants[1].in_stock is True and variants[1].stock_quantity == 0  # explicit flag wins
    assert variants[2].in_stock is None


def test_variant_options_from_a_dict_path_and_from_name_value_pairs() -> None:
    from_dict = one({"v": [{"id": "1", "opts": {"size": "M", "n": 5}}]}, {"variants": {"path": "v", "id": "id", "options": "opts"}})
    from_pairs = one(
        {"v": [{"id": "1", "o": [{"name": "Size", "value": "M"}, {"name": "Color", "value": "Red"}]}]},
        {"variants": {"path": "v", "id": "id", "options": "o"}},
    )
    custom_keys = one(
        {"v": [{"id": "1", "o": [{"k": "Size", "val": "S"}]}]},
        {"variants": {"path": "v", "id": "id", "options": "o", "option_name": "k", "option_value": "val"}},
    )

    assert from_dict.variants[0].options == {"size": "M", "n": "5"}
    assert from_pairs.variants[0].options == {"Size": "M", "Color": "Red"}
    assert custom_keys.variants[0].options == {"Size": "S"}


def test_variant_ids_are_unique_per_product_and_capped() -> None:
    item = {"v": [{"id": "x", "q": 1}, {"id": "x", "q": 2}] + [{"id": f"n{i}"} for i in range(300)]}

    variants = one(item, {"variants": {"path": "v", "id": "id", "stock": "q"}}).variants

    assert len(variants) == 199  # 200 entries read, one duplicate id
    assert variants[0].stock_quantity == 2  # the last duplicate wins


def test_product_stock_is_derived_from_variants_when_not_mapped() -> None:
    mapping = {"variants": {"path": "v", "id": "id", "stock": "q"}}

    in_stock = one({"v": [{"id": "a", "q": 0}, {"id": "b", "q": 3}]}, mapping)
    sold_out = one({"v": [{"id": "a", "q": 0}, {"id": "b", "q": 0}]}, mapping)
    unknown = one({"v": [{"id": "a"}]}, mapping)

    assert in_stock.in_stock is True and sold_out.in_stock is False and unknown.in_stock is None
    assert in_stock.stock_quantity is None  # never invented


def test_xml_single_item_is_wrapped_when_requested() -> None:
    payload = {"products": {"product": {"id": "1", "name": "Mug", "price": "10"}}}
    mapping = {"items_path": "products.product"}

    assert extract_report(payload, mapping).products == []
    assert len(extract_report(payload, mapping, wrap_single=True).products) == 1


def test_multi_page_extraction_merges_pages_and_counts_lists() -> None:
    pages = [
        {"items": [{"id": 1, "name": "A", "price": 1}]},
        {"items": [{"id": 1, "name": "A2", "price": 2}, {"id": 2, "name": "B", "price": 3}, {"id": 3}]},
        {"other": []},
    ]

    report = extract_pages_report(pages, {"items_path": "items"})

    assert [(p.external_id, p.name) for p in report.products] == [("1", "A2"), ("2", "B")]
    assert (report.invalid, report.duplicates, report.lists_found, report.total_items) == (1, 1, 2, 4)


def test_name_and_id_must_be_scalars() -> None:
    products, skipped = extract_products(
        [{"id": {"a": 1}, "name": "x", "price": 1}, {"id": 2, "name": ["x"], "price": 1}, {"id": 3, "name": " ", "price": 1}], None
    )

    assert products == [] and skipped == 3


def test_text_fields_are_length_capped() -> None:
    product = one({"name": "n" * 500, "s": "s" * 300, "b": "b" * 400}, {"sku": "s", "brand": "b"})

    assert len(product.name) == 300 and len(product.sku or "") == 100 and len(product.brand or "") == 200


def test_mapping_validation_rejects_bad_input() -> None:
    bad_values: list[dict[str, Any]] = [
        {"bogus": "x"},
        {"price_divisor": 0},
        {"price_divisor": -5},
        {"price_divisor": 1e12},
        {"default_currency": "TAKA"},
        {"id": ""},
        {"name": "a" * 300},
        {"price": "a..b"},
        {"price": ".price"},
        {"price": "a[0]"},
        {"price": "a;DROP"},
        {"attributes": {"x": ""}},
        {"attributes": {f"k{i}": "p" for i in range(31)}},
        {"variants": {"path": ""}},
        {"variants": {"path": "v", "bogus": "x"}},
        {"variants": {"path": "v", "options": {f"o{i}": "p" for i in range(11)}}},
        {"in_stock_true_values": ["x"] * 31},
    ]
    for bad in bad_values:
        with pytest.raises(ValidationError):
            MappingSpec.model_validate(bad)


def test_mapping_validation_accepts_the_documented_path_syntax() -> None:
    spec = MappingSpec.model_validate(
        {"items_path": "data.items", "id": "product.id", "name": "নাম", "price": "prices.0.amount", "images": "pics[].url"}
    )

    assert spec.images == "pics[].url" and spec.name == "নাম"
    assert dump_mapping(spec) == {
        "items_path": "data.items", "id": "product.id", "name": "নাম", "price": "prices.0.amount", "images": "pics[].url",
    }


def test_resolve_mapping_ignores_legacy_unknown_keys_and_reports_invalid_ones() -> None:
    assert resolve_mapping({"id": "sku", "legacy": "x"}).id == "sku"
    assert resolve_mapping(None).price == "price"
    with pytest.raises(IntegrationError, match="saved field mapping is invalid"):
        resolve_mapping({"price_divisor": -1})
