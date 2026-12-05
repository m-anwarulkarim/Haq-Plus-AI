"""What a customer may see of an order in chat: no contact details except a masked address tail."""

from typing import Any

from app.models import Order
from app.services import pii
from app.services.tracking import safe_tracking_url

PLACEMENT_TEXT = {
    "pending": "being processed",
    "confirmed": "confirmed",
    "failed": "received, awaiting confirmation from the shop",
    "cancelled": "cancelled",
}


def order_view(order: Order) -> dict[str, Any]:
    """Model-visible order data. Never includes the customer's name, phone, email or full address.

    `order_number` (the store's own number) comes first when known; `reference` is HaqPlus' internal one.
    """
    view: dict[str, Any] = {
        "reference": str(order.id)[:8].upper(),
        "order_status": PLACEMENT_TEXT.get(order.status, order.status),
        "fulfillment_status": order.fulfillment_status,
        "payment_status": order.payment_status,
        "placed_at": (order.store_created_at or order.created_at).date().isoformat(),
        "items": [
            {"name": item.product_name, "quantity": item.quantity}
            | ({"variant": item.variant_label} if item.variant_label else {})
            for item in order.items
        ],
        "total": str(order.total),
        "currency": order.currency,
    }
    optional = {
        "store_status_text": order.external_status_text,
        "delivery_charge": str(order.shipping_amount) if order.shipping_amount is not None else None,
        "tracking_number": order.tracking_number,
        "tracking_url": safe_tracking_url(order.tracking_url),
        "ship_to": pii.last_part_of_address(pii.read_contact(order).address),
    }
    number = {"order_number": order.external_order_id} if order.external_order_id else {}
    return number | view | {key: value for key, value in optional.items() if value}
