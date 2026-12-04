"""Live order verification: ask the store to confirm price and availability right before an
order is committed (optional `validate_url`).

Contract (see docs/INTEGRATION_GUIDE.md): POST {reference, items[], total, currency[, subtotal,
shipping]} -> {ok: bool, message?: str, items?: [{product_id, variant_id?, unit_price?,
available_quantity?, in_stock?}], shipping?: {amount, label?}, total?}. A refusal or a
price/availability/delivery difference stops the order and refreshes our copy of the affected items;
an outage never confirms silently. The same call (read-only, `quote-` key) runs when the order is
proposed, to learn the delivery charge before the customer is shown a total.
"""

import logging
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.client import (
    StoreRejectedError,
    post_json,
    rejection_reason,
    sanitize_reason,
)
from app.integrations.errors import IntegrationError
from app.integrations.normalize import clean_text, derive_in_stock, parse_money, parse_stock
from app.integrations.ssrf import UnsafeUrlError
from app.services import inventory_updates, order_shipping
from app.services.integration_service import auth_headers, get_integration
from app.services.order_push import store_item

logger = logging.getLogger(__name__)

REJECTION_STATUSES = frozenset({400, 409, 422})
DEFAULT_REFUSAL = "The store could not confirm this order"
DIFFERENT_FIGURES = "The store reports a different price, availability or delivery charge"
MAX_STORE_ITEMS = 100


@dataclass(frozen=True)
class StoreReply:
    ok: bool
    message: str | None
    entries: list[dict[str, Any]]
    shipping: order_shipping.Shipping | None
    total: Decimal | None


class OrderVerificationFailedError(Exception):
    """The store refused the order or reported different price/availability/delivery. Nothing was placed."""

    def __init__(
        self,
        reason: str,
        changed_items: list[dict[str, Any]],
        *,
        new_total: Decimal | None = None,
        currency: str | None = None,
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.changed_items = changed_items
        self.new_total = new_total
        self.currency = currency


class OrderVerificationUnavailableError(Exception):
    """The verification call failed (timeout/5xx/bad reply). Safe to try again shortly."""


def _verification_payload(proposal: dict[str, Any]) -> dict[str, Any]:
    return {
        "reference": proposal["order_id"],
        "items": [store_item(line) for line in proposal["lines"]],
        "total": proposal["total"],
        "currency": proposal["currency"],
        # Where the order goes decides the store's delivery charge (and whether it will accept it).
        "customer": proposal["customer"],
        **order_shipping.payload_fields(proposal),
    }


def _parse_reply(body: Any) -> StoreReply:
    if not isinstance(body, dict) or not isinstance(body.get("ok"), bool):
        raise OrderVerificationUnavailableError("The store's verification reply was not understood")
    items = body.get("items")
    entries = [i for i in items[:MAX_STORE_ITEMS] if isinstance(i, dict)] if isinstance(items, list) else []
    return StoreReply(
        body["ok"],
        sanitize_reason(body.get("message")),
        entries,
        order_shipping.parse_shipping(body.get("shipping")),
        parse_money(body.get("total")),
    )


def _line_key(line: dict[str, Any]) -> tuple[str, str | None]:
    return line["external_id"], line.get("variant_external_id")


def _differences(
    proposal: dict[str, Any], entries: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[inventory_updates.InventoryUpdate]]:
    """(human-readable changes against our proposal, catalog updates from the store's figures)."""
    lines = {_line_key(line): line for line in proposal["lines"]}
    changes: list[dict[str, Any]] = []
    updates: list[inventory_updates.InventoryUpdate] = []
    for entry in entries:
        product_id = clean_text(entry.get("product_id"), 200)
        variant_id = clean_text(entry.get("variant_id"), 200)
        if product_id is None:
            continue
        price = parse_money(entry.get("unit_price"))
        stock = parse_stock(entry.get("available_quantity"))
        flag = entry.get("in_stock") if isinstance(entry.get("in_stock"), bool) else None
        updates.append(
            inventory_updates.InventoryUpdate(
                product_id, variant_id, price, stock, derive_in_stock(flag, stock)
            )
        )
        line = lines.get((product_id, variant_id))
        if line is None:
            continue
        if price is not None and price != Decimal(line["unit_price"]):
            changes.append(
                {"name": line["name"], "change": "price", "old": line["unit_price"], "new": str(price)}
            )
        out_of_stock = flag is False or stock == 0
        if out_of_stock or (stock is not None and stock < line["quantity"]):
            changes.append(
                {
                    "name": line["name"],
                    "change": "availability",
                    "requested": line["quantity"],
                    "available_quantity": 0 if out_of_stock else stock,
                }
            )
    return changes, updates


async def _call_store(
    session: AsyncSession, tenant_id: uuid.UUID, proposal: dict[str, Any], *, purpose: str
) -> StoreReply | None:
    """The store's verdict, or None when no validate_url is configured."""
    integration = await get_integration(session, tenant_id)
    if integration is None or not integration.validate_url:
        return None
    url, headers = integration.validate_url, auth_headers(integration)
    await session.commit()  # release the DB connection during network I/O
    try:
        body = await post_json(
            url, headers, _verification_payload(proposal), idempotency_key=f"{purpose}-{proposal['order_id']}"
        )
    except StoreRejectedError as exc:
        if exc.status_code not in REJECTION_STATUSES:
            raise OrderVerificationUnavailableError(
                f"The store's verification endpoint answered HTTP {exc.status_code}"
            ) from exc
        return StoreReply(False, rejection_reason(exc.body), [], None, None)
    except (IntegrationError, UnsafeUrlError) as exc:
        raise OrderVerificationUnavailableError(str(exc)[:200]) from exc
    return _parse_reply(body)


def _repriced_subtotal(proposal: dict[str, Any], entries: list[dict[str, Any]]) -> Decimal:
    prices = {
        (clean_text(e.get("product_id"), 200), clean_text(e.get("variant_id"), 200)): price
        for e in entries
        if (price := parse_money(e.get("unit_price"))) is not None
    }
    return sum(
        (prices.get(_line_key(line), Decimal(line["unit_price"])) * line["quantity"] for line in proposal["lines"]),
        Decimal("0.00"),
    )


def _delivery_and_total(
    proposal: dict[str, Any], reply: StoreReply
) -> tuple[list[dict[str, Any]], Decimal]:
    """Delivery changes (as change entries) and the grand total the store's reply implies."""
    subtotal = _repriced_subtotal(proposal, reply.entries)
    seen = order_shipping.shipping_of(proposal)
    reported = order_shipping.derive(subtotal, reply.shipping, reply.total)
    seen_amount = seen.amount if seen else Decimal("0.00")
    delivery_delta = reported.amount - seen_amount if reported is not None else Decimal("0.00")
    new_total = (
        reply.total
        if reply.total is not None
        else Decimal(proposal["total"]) + (subtotal - order_shipping.subtotal_of(proposal)) + delivery_delta
    )
    changes: list[dict[str, Any]] = []
    if reported is not None and reported.amount != seen_amount:
        changes.append(
            {
                "change": "shipping",
                "label": reported.label or (seen.label if seen else None) or "Delivery",
                "old": str(seen.amount) if seen else None,
                "new": str(reported.amount),
            }
        )
    return changes, new_total


def _assess(
    proposal: dict[str, Any], reply: StoreReply
) -> tuple[list[dict[str, Any]], list[inventory_updates.InventoryUpdate], Decimal]:
    """Everything that differs from what the customer was shown: (changes, catalog updates, new total)."""
    changes, updates = _differences(proposal, reply.entries)
    delivery_changes, new_total = _delivery_and_total(proposal, reply)
    changes = [*changes, *delivery_changes]
    if new_total != Decimal(proposal["total"]) and not changes:
        changes.append({"change": "total", "old": proposal["total"], "new": str(new_total)})
    return changes, updates, new_total


async def correction_from_rejection(
    session: AsyncSession, tenant_id: uuid.UUID, proposal: dict[str, Any], body: Any
) -> OrderVerificationFailedError | None:
    """A store's 409 reply to the order push that corrects price, delivery, total or stock.

    Returns the failure to treat like a confirm-time mismatch (the customer must confirm the new
    figures), or None when the rejection is about something else and the order stays failed.
    """
    if not isinstance(body, dict):
        return None
    items = body.get("items")
    entries = [i for i in items[:MAX_STORE_ITEMS] if isinstance(i, dict)] if isinstance(items, list) else []
    reply = StoreReply(
        False,
        rejection_reason(body),
        entries,
        order_shipping.parse_shipping(body.get("shipping")),
        parse_money(body.get("total")),
    )
    changes, updates, new_total = _assess(proposal, reply)
    if not changes:
        return None
    await _refresh_catalog(session, tenant_id, updates)
    return OrderVerificationFailedError(
        reply.message or DIFFERENT_FIGURES, changes, new_total=new_total, currency=proposal["currency"]
    )


async def quote_proposal(
    session: AsyncSession, tenant_id: uuid.UUID, proposal: dict[str, Any]
) -> dict[str, Any]:
    """A proposal carrying the store's current delivery charge (read-only; nothing is placed).

    Returns the proposal unchanged without a validate_url. When the store cannot be reached the
    proposal is flagged `delivery_pending` (delivery is the store's to calculate; never guessed).
    Raises OrderVerificationFailedError when the store already refuses or reprices the order.
    """
    try:
        reply = await _call_store(session, tenant_id, proposal, purpose="quote")
    except OrderVerificationUnavailableError as exc:
        logger.info("Delivery quote unavailable: %s", exc)
        return {**proposal, "delivery_pending": True}
    if reply is None:
        return proposal
    changes, updates = _differences(proposal, reply.entries)
    if not reply.ok or changes:
        await _refresh_catalog(session, tenant_id, updates)
        _, new_total = _delivery_and_total(proposal, reply)
        raise OrderVerificationFailedError(
            reply.message or (DEFAULT_REFUSAL if not reply.ok else DIFFERENT_FIGURES),
            changes,
            new_total=new_total,
            currency=proposal["currency"],
        )
    shipping = order_shipping.derive(order_shipping.subtotal_of(proposal), reply.shipping, reply.total)
    if shipping is None:
        return proposal
    return order_shipping.with_shipping(proposal, shipping, reply.total)


async def _refresh_catalog(
    session: AsyncSession, tenant_id: uuid.UUID, updates: list[inventory_updates.InventoryUpdate]
) -> None:
    if updates:
        await inventory_updates.apply_inventory_updates(session, tenant_id, updates)
        await session.commit()


async def verify_before_confirm(
    session: AsyncSession, tenant_id: uuid.UUID, proposal: dict[str, Any]
) -> None:
    """Returns normally when the order may be placed. Raises OrderVerificationFailedError or
    OrderVerificationUnavailableError otherwise; nothing is persisted for the order in either case.

    A different delivery charge or grand total than the customer saw also stops the order: they
    must confirm the new summary."""
    reply = await _call_store(session, tenant_id, proposal, purpose="verify")
    if reply is None:
        return
    changes, updates, new_total = _assess(proposal, reply)
    if reply.ok and not changes:
        return
    await _refresh_catalog(session, tenant_id, updates)
    reason = reply.message or (DEFAULT_REFUSAL if not reply.ok else DIFFERENT_FIGURES)
    raise OrderVerificationFailedError(reason, changes, new_total=new_total, currency=proposal["currency"])
