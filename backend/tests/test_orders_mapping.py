from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.integrations.errors import IntegrationError
from app.integrations.orders_extract import extract_orders, extract_orders_pages, to_order
from app.integrations.orders_mapping import OrdersMappingSpec, resolve_orders_mapping
from tests.helpers_orders import ORDERS_MAPPING, feed, store_order

SPEC = OrdersMappingSpec.model_validate(ORDERS_MAPPING)


def test_a_full_order_is_normalised() -> None:
    order = to_order(
        store_order("A-1", "Dispatched", payment="PAID", tracking={"number": "TRK9", "url": "https://t.test/9"}), SPEC
    )

    assert order is not None
    assert (order.external_id, order.fulfillment_status, order.payment_status) == ("A-1", "shipped", "paid")
    assert order.external_status_text == "Dispatched"
    assert order.total == Decimal("900.00") and order.currency == "BDT"
    assert order.store_created_at.isoformat() == "2026-03-01T10:00:00+00:00"  # type: ignore[union-attr]
    assert (order.tracking_number, order.tracking_url) == ("TRK9", "https://t.test/9")
    assert order.contact.name == "Rahim Uddin" and order.contact.phone == "+8801712345678"
    assert order.contact.email == "rahim@example.com"
    assert order.contact.address == "House 1, Road 2, Dhaka, 1207"
    assert order.contact.address_parts == {"line1": "House 1, Road 2", "city": "Dhaka", "zip": "1207"}
    (line,) = order.items
    assert (line.product_external_id, line.name, line.quantity, line.unit_price) == ("3", "Red T-Shirt", 2, Decimal("450.00"))


def test_status_maps_are_case_insensitive_and_unknown_values_get_defaults() -> None:
    known = to_order(store_order("A-1", "  dispatched "), SPEC)
    unknown = to_order(store_order("A-2", "On the moon", payment="Weird"), SPEC)
    own_vocabulary = to_order(store_order("A-3", "Delivered", payment="paid"), SPEC)

    assert known and known.fulfillment_status == "shipped"
    assert unknown and (unknown.fulfillment_status, unknown.payment_status) == ("processing", "unpaid")
    assert unknown.external_status_text == "On the moon"  # the raw text is always kept
    assert own_vocabulary and (own_vocabulary.fulfillment_status, own_vocabulary.payment_status) == ("delivered", "paid")


def test_missing_status_stays_unset_so_an_existing_order_keeps_its_own() -> None:
    raw = store_order("A-1")
    del raw["status"], raw["payment"]

    order = to_order(raw, SPEC)

    assert order and order.fulfillment_status is None and order.payment_status is None and order.external_status_text is None


def test_total_falls_back_to_the_item_sum_and_is_unset_without_items() -> None:
    no_total = store_order("A-1")
    del no_total["total_cents"]
    nothing = store_order("A-2", lines=[])
    del nothing["total_cents"]

    summed, unknown = to_order(no_total, SPEC), to_order(nothing, SPEC)

    assert summed and summed.total == Decimal("900.00")
    assert unknown and unknown.total is None


def test_addresses_may_be_text_lists_or_objects_and_are_bounded() -> None:
    text = to_order(store_order("A-1", ship="House 5, Dhaka"), SPEC)
    listed = to_order(store_order("A-2", ship=["House 5", "Dhaka", None]), SPEC)
    huge = to_order(store_order("A-3", ship="x" * 5000), SPEC)

    assert text and text.contact.address == "House 5, Dhaka" and text.contact.address_parts is None
    assert listed and listed.contact.address == "House 5, Dhaka"
    assert huge and len(huge.contact.address or "") == 500


def test_invalid_and_duplicate_orders_are_counted_not_crashed_on() -> None:
    items = [store_order("A-1"), {"status": "Pending"}, "junk", store_order("A-1", "Delivered"), store_order("A-2")]

    report = extract_orders(items, SPEC)

    assert [o.external_id for o in report.orders] == ["A-1", "A-2"]
    assert (report.invalid, report.duplicates, report.skipped) == (2, 1, 3)
    assert report.orders[0].fulfillment_status == "delivered"  # the last occurrence wins


def test_items_with_bad_quantity_or_name_are_dropped_and_missing_price_is_zero() -> None:
    lines = [
        {"sku_id": "3", "title": "Ok", "qty": 1, "price_cents": 1000},
        {"sku_id": "3", "title": "Zero qty", "qty": 0, "price_cents": 1000},
        {"sku_id": "3", "qty": 1, "price_cents": 1000},
        {"sku_id": "3", "title": "No price", "qty": "2"},
    ]

    order = to_order(store_order("A-1", lines=lines), SPEC)

    assert order and [(i.name, i.quantity, i.unit_price) for i in order.items] == [
        ("Ok", 1, Decimal("10.00")), ("No price", 2, Decimal("0.00"))
    ]  # fmt: skip


def test_pages_are_combined_and_xml_single_item_is_wrapped() -> None:
    pages = [feed(store_order("A-1")), feed(store_order("A-2"))]
    single = {"data": {"orders": store_order("A-9")}}

    combined = extract_orders_pages(pages, SPEC)
    wrapped = extract_orders_pages([single], SPEC, wrap_single=True)
    missing = extract_orders_pages([{"data": {}}], SPEC)

    assert [o.external_id for o in combined.orders] == ["A-1", "A-2"] and combined.lists_found == 2
    assert [o.external_id for o in wrapped.orders] == ["A-9"]
    assert missing.lists_found == 0 and missing.orders == []


def test_the_mapping_rejects_unknown_keys_bad_paths_and_bad_status_targets() -> None:
    for bad in (
        {"unknown_key": "x"},
        {"id": ""},
        {"status": "a..b"},
        {"status_map": {"x": "teleported"}},
        {"payment_status_map": {"x": "shipped"}},
        {"price_divisor": 0},
        {"items": {"path": ""}},
        {"items": {"path": "lines", "surprise": "x"}},
        {"default_currency": "TAKA"},
    ):
        with pytest.raises(ValidationError):
            OrdersMappingSpec.model_validate(bad)


def test_the_stored_mapping_must_exist_and_be_valid() -> None:
    with pytest.raises(IntegrationError, match="No orders mapping"):
        resolve_orders_mapping(None)
    with pytest.raises(IntegrationError, match="invalid"):
        resolve_orders_mapping({"id": 5})
    assert resolve_orders_mapping({"items_path": "orders"}).id == "id"
