"""Orders feed preview: first page of an UNSAVED config, parsed and PII-masked. Never writes."""

import re
from typing import Any

from app.core.crypto import decrypt
from app.integrations.errors import IntegrationError
from app.integrations.orders_extract import OrderPayload, extract_orders, order_list
from app.integrations.orders_feed import read_orders_feed
from app.integrations.orders_mapping import OrdersMappingSpec
from app.integrations.sample import display_sample, find_list_paths
from app.models import Integration
from app.schemas.integration import FieldCoverage
from app.schemas.orders_sync import (
    OrderPreview,
    OrderPreviewItem,
    OrdersPreviewIn,
    OrdersPreviewOut,
)
from app.services import integration_service, pii
from app.services.connect_assist import NoSavedConnectionError

PREVIEW_ORDERS = 10
_PII_KEY = re.compile(
    r"(phone|mobile|tel|email|mail|address|street|city|zip|postal|billing|ship(?!ped)|customer"
    r"|contact|recipient|first_?name|last_?name|full_?name|buyer)",
    re.IGNORECASE,
)
_EMAIL_VALUE = re.compile(r"[^@\s]+@[^@\s]+")
_PHONE_VALUE = re.compile(r"(?:\+?\d[\s-]?){9,}")
HIDDEN = "[masked]"

COVERAGE_FIELDS: dict[str, Any] = {
    "id": lambda o: True,
    "total": lambda o: o.total is not None,
    "fulfillment_status": lambda o: o.fulfillment_status is not None,
    "payment_status": lambda o: o.payment_status is not None,
    "created_at": lambda o: o.store_created_at is not None,
    "updated_at": lambda o: o.store_updated_at is not None,
    "customer_name": lambda o: bool(o.contact.name),
    "customer_phone": lambda o: bool(o.contact.phone),
    "customer_email": lambda o: bool(o.contact.email),
    "shipping_address": lambda o: bool(o.contact.address),
    "tracking_number": lambda o: bool(o.tracking_number),
    "items": lambda o: bool(o.items),
}


def mask_raw(value: Any, *, under_pii_key: bool = False) -> Any:
    """Copy of a raw payload with contact-looking values hidden (by key name and by value shape)."""
    if isinstance(value, dict):
        return {
            str(k): mask_raw(v, under_pii_key=under_pii_key or bool(_PII_KEY.search(str(k))))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [mask_raw(v, under_pii_key=under_pii_key) for v in value]
    if isinstance(value, str) and (
        under_pii_key or _EMAIL_VALUE.search(value) or _PHONE_VALUE.fullmatch(value.strip())
    ):
        return HIDDEN
    if under_pii_key and isinstance(value, int | float) and not isinstance(value, bool):
        return HIDDEN
    return value


def _preview(order: OrderPayload) -> OrderPreview:
    masked = pii.masked_contact(order.contact)
    return OrderPreview(
        external_id=order.external_id,
        fulfillment_status=order.fulfillment_status,
        payment_status=order.payment_status,
        external_status_text=order.external_status_text,
        total=str(order.total) if order.total is not None else None,
        currency=order.currency,
        store_created_at=order.store_created_at.isoformat() if order.store_created_at else None,
        customer_name=masked.name,
        customer_phone=masked.phone,
        customer_email=masked.email,
        shipping_address=pii.last_part_of_address(order.contact.address),
        tracking_number=order.tracking_number,
        tracking_url=order.tracking_url,
        items=[
            OrderPreviewItem(name=i.name, quantity=i.quantity, unit_price=str(i.unit_price))
            for i in order.items
        ],
    )


def _headers(body: OrdersPreviewIn, saved: Integration | None) -> dict[str, str]:
    if body.auth_token:
        return {body.auth_header_name: body.auth_token}
    if body.use_saved_token:
        if saved is None:
            raise NoSavedConnectionError
        if saved.auth_token_encrypted:
            return {body.auth_header_name: decrypt(saved.auth_token_encrypted)}
    return {}


def _warnings(spec: OrdersMappingSpec, payload: Any, items: list[Any] | None, total: int, invalid: int) -> list[str]:
    if items is None:
        paths = find_list_paths(payload)
        hint = (
            " Lists found at: " + ", ".join(f"'{p}' ({c} items)" for p, c in paths)
            if paths
            else " No list of objects was found in the response."
        )
        return [f"No order list found at items_path '{spec.items_path}'.{hint}"]
    if not items:
        return ["The order list is empty."]
    warnings = []
    if invalid:
        warnings.append(f"{invalid} of {total} items were skipped (missing order id).")
    if spec.status is None:
        warnings.append("No status path is mapped; imported orders keep the default fulfilment status.")
    if spec.status and not spec.status_map:
        warnings.append("status_map is empty; unrecognised store statuses become 'processing'.")
    if not (spec.customer_phone or spec.customer_email):
        warnings.append("No customer phone or email is mapped, so customers cannot look these orders up in chat.")
    return warnings


async def build_orders_preview(body: OrdersPreviewIn, saved: Integration | None) -> OrdersPreviewOut:
    await integration_service.validate_public_urls([str(body.orders_sync_url)])
    spec = body.mapping or OrdersMappingSpec()
    wrap = body.response_format == "xml"
    read = await read_orders_feed(
        str(body.orders_sync_url),
        _headers(body, saved),
        response_format=body.response_format,
        pagination=body.orders_pagination,
        spec=spec,
        first_page_only=True,
    )
    if not read.payloads:
        raise IntegrationError("The store returned no data")
    payload = read.payloads[0]
    items = order_list(payload, spec, wrap_single=wrap)
    report = extract_orders(items or [], spec)
    response = read.first_response
    return OrdersPreviewOut(
        http_status=response.status_code if response else 0,
        content_type=response.content_type if response else "",
        sample_raw=mask_raw(display_sample(items) if items else display_sample([payload])),
        detected_items_count=len(items or []),
        parsed=[_preview(o) for o in report.orders[:PREVIEW_ORDERS]],
        coverage={
            name: FieldCoverage(present=sum(1 for o in report.orders if check(o)), total=len(items or []))
            for name, check in COVERAGE_FIELDS.items()
        },
        warnings=_warnings(spec, payload, items, len(items or []), report.invalid),
    )
