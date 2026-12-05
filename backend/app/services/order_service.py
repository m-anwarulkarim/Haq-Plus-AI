import logging
import re
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, NamedTuple

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation, Order, OrderItem, Product, ProductVariant
from app.services import order_push, order_shipping, order_verify, pii
from app.services.availability import shortage
from app.services.tracking import safe_tracking_url

logger = logging.getLogger(__name__)

MAX_QUANTITY = 50
STALE_PENDING_AFTER = timedelta(seconds=60)
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\s-]{5,19}$")


class OrderValidationError(Exception):
    """The proposed order is invalid; the message is safe to show the assistant."""


@dataclass(frozen=True)
class PlacedOrder:
    order_id: uuid.UUID
    status: str
    total: Decimal
    currency: str
    failure_reason: str | None
    external_order_id: str | None = None
    tracking_number: str | None = None
    tracking_url: str | None = None

    @property
    def reference(self) -> str:
        return str(self.order_id)[:8].upper()

    @property
    def order_number(self) -> str | None:
        """The store's own number for the order, once it has accepted it."""
        return self.external_order_id


def _clean(value: str, field: str, max_length: int) -> str:
    cleaned = " ".join(value.split())
    if not cleaned:
        raise OrderValidationError(f"{field} is required")
    return cleaned[:max_length]


class OrderLineRequest(NamedTuple):
    product_id: str
    quantity: int
    variant_id: str | None = None


LineKey = tuple[uuid.UUID, uuid.UUID | None]


def _parse_id(raw: str, what: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError as exc:
        raise OrderValidationError(f"Unknown {what} id: {raw[:40]}") from exc


def _merge_quantities(items: list[tuple[Any, ...]]) -> dict[LineKey, int]:
    quantities: dict[LineKey, int] = defaultdict(int)
    for item in items:
        line = OrderLineRequest(*item)
        variant = _parse_id(line.variant_id, "variant") if line.variant_id else None
        quantities[(_parse_id(line.product_id, "product"), variant)] += line.quantity
    if not quantities:
        raise OrderValidationError("The order has no items")
    if any(quantity > MAX_QUANTITY for quantity in quantities.values()):
        raise OrderValidationError(f"Maximum quantity per product is {MAX_QUANTITY}")
    return quantities


def variant_label(variant: ProductVariant) -> str:
    if variant.options:
        return ", ".join(f"{label}: {value}" for label, value in variant.options.items())[:300]
    return (variant.title or variant.sku or variant.external_id)[:300]


async def _load_products(
    session: AsyncSession, tenant_id: uuid.UUID, product_ids: set[uuid.UUID]
) -> dict[uuid.UUID, Product]:
    rows = await session.scalars(
        select(Product).where(
            Product.tenant_id == tenant_id,
            Product.id.in_(product_ids),
            Product.is_active.is_(True),
        )
    )
    products = {product.id: product for product in rows}
    missing = product_ids - set(products)
    if missing:
        raise OrderValidationError(f"Product not available: {sorted(str(m) for m in missing)[0]}")
    return products


async def _active_variants(
    session: AsyncSession, tenant_id: uuid.UUID, product_ids: set[uuid.UUID]
) -> dict[uuid.UUID, list[ProductVariant]]:
    rows = await session.scalars(
        select(ProductVariant)
        .where(
            ProductVariant.tenant_id == tenant_id,
            ProductVariant.product_id.in_(product_ids),
            ProductVariant.is_active.is_(True),
        )
        .order_by(ProductVariant.created_at, ProductVariant.external_id)
    )
    found: dict[uuid.UUID, list[ProductVariant]] = defaultdict(list)
    for variant in rows:
        found[variant.product_id].append(variant)
    return found


def _chosen_variant(
    product: Product, variant_id: uuid.UUID | None, options: list[ProductVariant]
) -> ProductVariant | None:
    if variant_id is None:
        if options:
            choices = "; ".join(variant_label(v) for v in options[:6])
            raise OrderValidationError(
                f"{product.name} comes in several variants. Ask the customer to choose one: {choices}"
            )
        return None
    variant = next((v for v in options if v.id == variant_id), None)
    if variant is None:
        raise OrderValidationError(f"Variant not available for {product.name}")
    return variant


def _check_stock(
    product: Product,
    variant: ProductVariant | None,
    variant_quantity: int,
    product_quantity: int,
) -> None:
    """Fails only on KNOWN shortages: unknown stock never blocks an order."""
    name = f"{product.name} ({variant_label(variant)})" if variant else product.name
    if variant is not None and (variant.in_stock is not None or variant.stock_quantity is not None):
        reason = shortage(variant.in_stock, variant.stock_quantity, variant_quantity)
    else:
        reason = shortage(product.in_stock, product.stock_quantity, product_quantity)
    if reason:
        raise OrderValidationError(f"{name} {reason}")


async def build_proposal(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    items: list[tuple[Any, ...]],
    customer_name: str,
    phone: str,
    address: str,
) -> dict[str, Any]:
    """Validates a proposed order and prices it from the database, never from the model.

    Items are (product_id, quantity) or (product_id, quantity, variant_id).
    """
    name = _clean(customer_name, "Customer name", 100)
    address = _clean(address, "Delivery address", 300)
    phone = _clean(phone, "Phone number", 30)
    if not PHONE_PATTERN.match(phone):
        raise OrderValidationError("Phone number looks invalid")

    quantities = _merge_quantities(items)
    product_ids = {product_id for product_id, _ in quantities}
    products = await _load_products(session, tenant_id, product_ids)
    if len({product.currency for product in products.values()}) > 1:
        raise OrderValidationError("Products with different currencies cannot be ordered together")
    variants = await _active_variants(session, tenant_id, product_ids)
    per_product: dict[uuid.UUID, int] = defaultdict(int)
    for (product_id, _), quantity in quantities.items():
        per_product[product_id] += quantity

    lines = []
    total = Decimal("0")
    for (product_id, variant_id), quantity in quantities.items():
        product = products[product_id]
        variant = _chosen_variant(product, variant_id, variants.get(product_id, []))
        _check_stock(product, variant, quantity, per_product[product_id])
        unit_price = variant.price if variant is not None and variant.price is not None else product.price
        line_total = unit_price * quantity
        total += line_total
        line = {
            "product_id": str(product.id),
            "external_id": product.external_id,
            "name": product.name,
            "quantity": quantity,
            "unit_price": str(unit_price),
            "line_total": str(line_total),
        }
        if variant is not None:
            line |= {
                "variant_id": str(variant.id),
                "variant_external_id": variant.external_id,
                "variant_label": variant_label(variant),
            }
        lines.append(line)
    return {
        "order_id": str(uuid.uuid4()),
        "lines": lines,
        "subtotal": str(total),
        "shipping": None,
        "total": str(total),
        "currency": next(iter(products.values())).currency,
        "customer": {"name": name, "phone": phone, "address": address},
    }


def proposal_summary(proposal: dict[str, Any]) -> str:
    lines = [
        f"{line['quantity']} x {line['name']}"
        f"{' (' + line['variant_label'] + ')' if line.get('variant_label') else ''}"
        f" @ {line['unit_price']} = {line['line_total']}"
        for line in proposal["lines"]
    ]
    customer = proposal["customer"]
    return (
        f"Order summary ({_finality(proposal)}):\n"
        + "\n".join(lines)
        + _totals_text(proposal)
        + f"\nDeliver to: {customer['name']}, {customer['phone']}, {customer['address']}"
        + "\nAsk the customer to confirm. Call confirm_order only after an explicit yes."
    )


def _finality(proposal: dict[str, Any]) -> str:
    if proposal.get("delivery_pending"):
        return "item prices are final; the delivery charge is added by the store"
    return "prices are final"


def _totals_text(proposal: dict[str, Any]) -> str:
    currency = proposal["currency"]
    shipping = order_shipping.shipping_of(proposal)
    if shipping is not None:
        charge = f"{shipping.amount} {currency}" if shipping.amount else "free"
        return (
            f"\nSubtotal: {proposal['subtotal']} {currency}"
            f"\n{shipping.label or 'Delivery'}: {charge}"
            f"\nTotal: {proposal['total']} {currency}"
        )
    if proposal.get("delivery_pending"):
        return (
            f"\nItems subtotal: {proposal['total']} {currency}"
            "\nDelivery: calculated by the store and NOT included above. Tell the customer the "
            "delivery charge will be added by the store; do not guess it or present the subtotal "
            "as the final total."
        )
    return f"\nTotal: {proposal['total']} {currency}"


def _placed(order: Order) -> PlacedOrder:
    return PlacedOrder(
        order.id,
        order.status,
        order.total,
        order.currency,
        order.failure_reason,
        order.external_order_id,
        order.tracking_number,
        safe_tracking_url(order.tracking_url),
    )


def _customer_columns(proposal: dict[str, Any]) -> dict[str, Any]:
    """The customer's details as encrypted columns + lookup hashes (so chat orders can be looked up)."""
    customer = proposal["customer"]
    return pii.contact_columns(
        pii.Contact(name=customer["name"], phone=customer["phone"], address=customer["address"])
    )


async def _insert_order_once(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    customer_ref: str,
    proposal: dict[str, Any],
) -> bool:
    """Atomically claims the order id. Returns True only for the caller that created it."""
    order_id = uuid.UUID(proposal["order_id"])
    claimed = await session.scalar(
        insert(Order)
        .values(
            id=order_id,
            tenant_id=tenant_id,
            customer_ref=customer_ref,
            status="pending",
            total=Decimal(proposal["total"]),
            quoted_total=Decimal(proposal["total"]),
            shipping_amount=(shipping.amount if (shipping := order_shipping.shipping_of(proposal)) else None),
            currency=proposal["currency"],
            **_customer_columns(proposal),
        )
        .on_conflict_do_nothing(index_elements=[Order.id])
        .returning(Order.id)
    )
    if claimed is None:
        return False
    session.add_all(
        OrderItem(
            order_id=order_id,
            product_id=uuid.UUID(line["product_id"]),
            product_name=line["name"],
            quantity=line["quantity"],
            unit_price=Decimal(line["unit_price"]),
            variant_external_id=line.get("variant_external_id"),
            variant_label=line.get("variant_label"),
        )
        for line in proposal["lines"]
    )
    await session.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id, Conversation.tenant_id == tenant_id)
        .values(order_id=order_id)
    )
    return True


def _is_stale_pending(order: Order) -> bool:
    return order.status == "pending" and datetime.now(UTC) - order.created_at > STALE_PENDING_AFTER


async def _load_order(session: AsyncSession, tenant_id: uuid.UUID, order_id: uuid.UUID) -> Order:
    order = await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.tenant_id == tenant_id)
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise RuntimeError("Order id is already used by another tenant")
    return order


async def _discard_unplaced(
    session: AsyncSession, tenant_id: uuid.UUID, conversation_id: uuid.UUID, order_id: uuid.UUID
) -> None:
    await session.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id, Conversation.order_id == order_id)
        .values(order_id=None)
    )
    await session.execute(
        delete(Order).where(Order.id == order_id, Order.tenant_id == tenant_id, Order.status == "pending")
    )
    await session.commit()


async def place_order(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    customer_ref: str,
    proposal: dict[str, Any],
) -> PlacedOrder:
    """Persists the order once, pushes it to the tenant's store and records the outcome.

    Safe to call repeatedly or concurrently with the same proposal: only the caller that
    creates the row pushes it, and a stale `pending` row (crashed push) is retried using
    the same Idempotency-Key.
    """
    order_id = uuid.UUID(proposal["order_id"])
    if await session.scalar(
        select(Order.id).where(Order.id == order_id, Order.tenant_id == tenant_id)
    ) is None:
        # Before anything is persisted; raises when the store disagrees (nothing is placed).
        await order_verify.verify_before_confirm(session, tenant_id, proposal)
    created = await _insert_order_once(
        session,
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        customer_ref=customer_ref,
        proposal=proposal,
    )
    await session.commit()

    order = await _load_order(session, tenant_id, order_id)
    if not created and not _is_stale_pending(order):
        return _placed(order)

    outcome = await order_push.push_proposal(session, tenant_id, proposal)
    if outcome.correction_body is not None:
        correction = await order_verify.correction_from_rejection(
            session, tenant_id, proposal, outcome.correction_body
        )
        if correction is not None:
            # Not created in the store: forget our copy; the customer confirms the corrected figures.
            await _discard_unplaced(session, tenant_id, conversation_id, order_id)
            raise correction
    await order_push.record_outcome(session, tenant_id, order_id, outcome, order.push_attempts or 0)
    return _placed(await _load_order(session, tenant_id, order_id))
