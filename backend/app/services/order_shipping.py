"""The store's delivery charge as it travels through a proposal.

A proposal dict carries `subtotal` (items), `shipping` (None, or {"amount", "label"}), `total` (the
grand total the customer is shown: subtotal + delivery when the store reported it) and
`delivery_pending` (the store was asked but could not answer, so delivery is NOT in `total`).
Amounts only ever come from the store's reply, never from the model.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.integrations.client import sanitize_reason
from app.integrations.normalize import parse_money

MAX_LABEL_CHARS = 100
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Shipping:
    amount: Decimal
    label: str | None = None


def parse_shipping(raw: Any) -> Shipping | None:
    """`{"amount": "60.00", "label": "Delivery (Inside Dhaka)"}` from a store reply, or None."""
    if not isinstance(raw, dict):
        return None
    amount = parse_money(raw.get("amount"))
    if amount is None:
        return None
    label = sanitize_reason(raw.get("label"))
    return Shipping(amount, label[:MAX_LABEL_CHARS] if label else None)


def subtotal_of(proposal: dict[str, Any]) -> Decimal:
    return Decimal(proposal.get("subtotal") or proposal["total"])


def shipping_of(proposal: dict[str, Any]) -> Shipping | None:
    stored = proposal.get("shipping")
    if not stored:
        return None
    return Shipping(Decimal(stored["amount"]), stored.get("label"))


def derive(subtotal: Decimal, shipping: Shipping | None, grand_total: Decimal | None) -> Shipping | None:
    """The delivery charge a store reply implies: given directly, or as total minus items."""
    if shipping is not None:
        return shipping
    if grand_total is not None and grand_total > subtotal:
        return Shipping(grand_total - subtotal)
    return None


def with_shipping(proposal: dict[str, Any], shipping: Shipping, grand_total: Decimal | None) -> dict[str, Any]:
    subtotal = subtotal_of(proposal)
    return {
        **proposal,
        "subtotal": str(subtotal),
        "shipping": {"amount": str(shipping.amount), "label": shipping.label},
        "total": str(grand_total if grand_total is not None else subtotal + shipping.amount),
        "delivery_pending": False,
    }


def payload_fields(proposal: dict[str, Any]) -> dict[str, Any]:
    """Optional additive fields for requests to the store; empty when no delivery charge is known."""
    shipping = shipping_of(proposal)
    if shipping is None:
        return {}
    return {"subtotal": str(subtotal_of(proposal)), "shipping": {"amount": str(shipping.amount)}}
