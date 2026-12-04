"""Turns a store's order payloads into normalised OrderPayloads using the tenant's orders mapping.

Used by the scheduled/manual orders sync, the orders preview and the order webhooks. Nothing is
guessed: a field the mapping does not cover stays None and an existing order keeps its value.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.integrations.normalize import (
    clean_text,
    clean_url,
    parse_datetime,
    parse_money,
    parse_stock,
)
from app.integrations.orders_mapping import (
    DEFAULT_FULFILLMENT,
    DEFAULT_PAYMENT,
    FULFILLMENT_VALUES,
    PAYMENT_VALUES,
    OrdersMappingSpec,
)
from app.integrations.paths import as_list, get_path
from app.services.pii import MAX_ADDRESS_CHARS, Contact, normalize_email

MAX_ORDER_ITEMS = 200
MAX_STATUS_TEXT = 200
MAX_ADDRESS_PARTS = 20


@dataclass(frozen=True)
class OrderItemPayload:
    product_external_id: str | None
    name: str
    quantity: int
    unit_price: Decimal
    variant_external_id: str | None = None
    variant_label: str | None = None


@dataclass(frozen=True)
class OrderPayload:
    external_id: str
    reference: str | None = None
    fulfillment_status: str | None = None
    payment_status: str | None = None
    external_status_text: str | None = None
    total: Decimal | None = None
    currency: str = "BDT"
    store_created_at: datetime | None = None
    store_updated_at: datetime | None = None
    contact: Contact = field(default_factory=Contact)
    tracking_number: str | None = None
    tracking_url: str | None = None
    items: list[OrderItemPayload] = field(default_factory=list)


@dataclass(frozen=True)
class OrdersReport:
    orders: list[OrderPayload] = field(default_factory=list)
    total_items: int = 0
    invalid: int = 0
    duplicates: int = 0
    lists_found: int = 0

    @property
    def skipped(self) -> int:
        return self.invalid + self.duplicates


def order_list(payload: Any, spec: OrdersMappingSpec, *, wrap_single: bool = False) -> list[Any] | None:
    items = get_path(payload, spec.items_path)
    if isinstance(items, dict) and wrap_single:
        return [items]
    return items if isinstance(items, list) else None


def _status(raw: Any, mapping: dict[str, str], valid: frozenset[str], default: str) -> str | None:
    """None when the store did not send a status (the order keeps its own); unknown -> default."""
    text = clean_text(raw, MAX_STATUS_TEXT)
    if text is None:
        return None
    key = text.casefold()
    if key in mapping:
        return mapping[key]
    return key if key in valid else default


def _flatten_address(raw: Any) -> tuple[str | None, dict[str, Any] | None]:
    if isinstance(raw, dict):
        parts = {
            str(key): text
            for key, value in list(raw.items())[:MAX_ADDRESS_PARTS]
            if (text := clean_text(value, 200))
        }
        line = ", ".join(parts.values())[:MAX_ADDRESS_CHARS]
        return (line or None), (parts or None)
    if isinstance(raw, list):
        line = ", ".join(t for t in (clean_text(v, 200) for v in raw[:MAX_ADDRESS_PARTS]) if t)
        return (line[:MAX_ADDRESS_CHARS] or None), None
    return clean_text(raw, MAX_ADDRESS_CHARS), None


def _contact(item: dict[str, Any], spec: OrdersMappingSpec) -> Contact:
    def text(path: str | None, limit: int) -> str | None:
        return clean_text(get_path(item, path), limit) if path else None

    address, parts = _flatten_address(get_path(item, spec.shipping_address)) if spec.shipping_address else (None, None)
    return Contact(
        name=text(spec.customer_name, 200),
        phone=text(spec.customer_phone, 40),
        email=normalize_email(text(spec.customer_email, 320)),
        address=address,
        address_parts=parts,
    )


def _items(item: dict[str, Any], spec: OrdersMappingSpec) -> list[OrderItemPayload]:
    mapping = spec.items
    if mapping is None:
        return []
    found: list[OrderItemPayload] = []
    for line in as_list(get_path(item, mapping.path))[:MAX_ORDER_ITEMS]:
        if not isinstance(line, dict):
            continue
        name = clean_text(get_path(line, mapping.name), 300)
        quantity = parse_stock(get_path(line, mapping.quantity))
        if name is None or not quantity:
            continue
        price = parse_money(get_path(line, mapping.unit_price), spec.price_divisor)
        found.append(
            OrderItemPayload(
                product_external_id=(
                    clean_text(get_path(line, mapping.product_id), 200) if mapping.product_id else None
                ),
                name=name,
                quantity=quantity,
                unit_price=price if price is not None else Decimal("0.00"),
                variant_external_id=(
                    clean_text(get_path(line, mapping.variant_id), 200) if mapping.variant_id else None
                ),
                variant_label=(
                    clean_text(get_path(line, mapping.variant_label), 300) if mapping.variant_label else None
                ),
            )
        )
    return found


def _currency(item: dict[str, Any], spec: OrdersMappingSpec) -> str:
    raw = get_path(item, spec.currency) if spec.currency else None
    code = raw.strip() if isinstance(raw, str) else ""
    return code.upper() if len(code) == 3 and code.isalpha() else spec.default_currency


def to_order(item: Any, spec: OrdersMappingSpec) -> OrderPayload | None:
    if not isinstance(item, dict):
        return None
    external_id = clean_text(get_path(item, spec.id), 200)
    if external_id is None:
        return None
    items = _items(item, spec)
    total = parse_money(get_path(item, spec.total), spec.price_divisor)
    if total is None and items:
        total = sum((line.unit_price * line.quantity for line in items), Decimal("0.00"))

    def text(path: str | None, limit: int) -> str | None:
        return clean_text(get_path(item, path), limit) if path else None

    raw_status = get_path(item, spec.status) if spec.status else None
    return OrderPayload(
        external_id=external_id,
        reference=text(spec.reference, 200),
        fulfillment_status=_status(raw_status, spec.status_map, FULFILLMENT_VALUES, DEFAULT_FULFILLMENT),
        payment_status=_status(
            get_path(item, spec.payment_status) if spec.payment_status else None,
            spec.payment_status_map,
            PAYMENT_VALUES,
            DEFAULT_PAYMENT,
        ),
        external_status_text=clean_text(raw_status, MAX_STATUS_TEXT),
        total=total,
        currency=_currency(item, spec),
        store_created_at=parse_datetime(get_path(item, spec.created_at)) if spec.created_at else None,
        store_updated_at=parse_datetime(get_path(item, spec.updated_at)) if spec.updated_at else None,
        contact=_contact(item, spec),
        tracking_number=text(spec.tracking_number, 200),
        tracking_url=clean_url(get_path(item, spec.tracking_url)) if spec.tracking_url else None,
        items=items,
    )


def extract_orders(items: list[Any], spec: OrdersMappingSpec) -> OrdersReport:
    """Unique valid orders; a repeated id keeps its last occurrence."""
    parsed = [to_order(item, spec) for item in items]
    valid = [order for order in parsed if order is not None]
    unique = {order.external_id: order for order in valid}
    return OrdersReport(
        orders=list(unique.values()),
        total_items=len(items),
        invalid=len(items) - len(valid),
        duplicates=len(valid) - len(unique),
    )


def extract_orders_pages(
    payloads: list[Any], spec: OrdersMappingSpec, *, wrap_single: bool = False
) -> OrdersReport:
    items: list[Any] = []
    lists_found = 0
    for payload in payloads:
        page_items = order_list(payload, spec, wrap_single=wrap_single)
        lists_found += page_items is not None
        items.extend(page_items or [])
    report = extract_orders(items, spec)
    return OrdersReport(
        orders=report.orders,
        total_items=report.total_items,
        invalid=report.invalid,
        duplicates=report.duplicates,
        lists_found=lists_found,
    )
