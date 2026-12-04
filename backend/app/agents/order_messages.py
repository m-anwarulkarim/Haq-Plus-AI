"""Tool-result texts for orders the store refused or could not be asked about."""

import json
from typing import Any

from app.services.order_verify import OrderVerificationFailedError

VALIDATION_FAILED = "VALIDATION_FAILED"
VERIFICATION_UNAVAILABLE = "VERIFICATION_UNAVAILABLE"


def _describe(change: dict[str, Any]) -> str:
    if change["change"] == "shipping":
        was = f" (was {change['old']})" if change.get("old") is not None else " (not charged before)"
        return f"{change['label']}: charge is now {change['new']}{was}"
    if change["change"] == "total":
        return f"total is now {change['new']} (was {change['old']})"
    if change["change"] == "price":
        return f"{change['name']}: price is now {change['new']} (was {change['old']})"
    available = change["available_quantity"]
    left = "out of stock" if not available else f"only {available} available"
    return f"{change['name']}: {left} (customer wanted {change['requested']})"


def verification_failed(exc: OrderVerificationFailedError) -> str:
    detail: dict[str, Any] = {"reason": exc.reason, "changed_items": [_describe(c) for c in exc.changed_items]}
    if exc.new_total is not None:
        detail["new_total"] = f"{exc.new_total} {exc.currency or ''}".strip()
    return (
        f"{VALIDATION_FAILED} {json.dumps(detail, ensure_ascii=False)}\n"
        "The order was NOT placed. Tell the customer what changed (new price, availability or delivery charge) and the new total. "
        "If they still want it, call propose_order again with the updated details, show the new "
        "summary and wait for their explicit yes before calling confirm_order."
    )


def quote_rejected(exc: OrderVerificationFailedError) -> str:
    """The store refused or repriced the order while it was only being proposed."""
    detail: dict[str, Any] = {"reason": exc.reason, "changed_items": [_describe(c) for c in exc.changed_items]}
    return (
        f"{VALIDATION_FAILED} {json.dumps(detail, ensure_ascii=False)}\n"
        "The order cannot be proposed as it stands. Tell the customer what changed (price or "
        "availability), and propose again with updated details only if they still want it."
    )


def verification_unavailable() -> str:
    return (
        f"{VERIFICATION_UNAVAILABLE} (retryable): the store could not be reached to verify this "
        "order right now. The order was NOT placed. Tell the customer you could not verify it "
        "with the store at the moment and ask whether to try again shortly; call confirm_order "
        "again only if they say yes."
    )
