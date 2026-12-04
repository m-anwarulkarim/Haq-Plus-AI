"""Sending an order to the store and recovering from failures.

A push ends `confirmed`, or `failed` with a kind: `permanent` (the store answered 4xx; retrying
the same request cannot help) or `retryable` (5xx, timeout, transport; retried automatically with
backoff). Every push carries Idempotency-Key = our order id, so retries never duplicate an order.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import SessionFactory
from app.integrations.client import (
    IntegrationError,
    StoreRejectedError,
    StoreUnavailableError,
    post_json,
)
from app.integrations.ssrf import UnsafeUrlError
from app.models import Integration, Order, OrderItem, Product, Tenant
from app.services import order_shipping, pii
from app.services.integration_service import auth_headers, get_integration

logger = logging.getLogger(__name__)

RETRY_DELAYS = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=6),
)
RETRY_LEASE = timedelta(minutes=15)  # how long a claimed retry is invisible to other workers
RETRY_BATCH_SIZE = 20
EXTERNAL_ID_KEYS = ("order_id", "orderId", "id")
MAX_REASON_CHARS = 500
CONFLICT_STATUS = 409


class OrderNotFoundError(Exception):
    pass


class OrderNotRetryableError(Exception):
    """Only `failed` orders can be pushed again."""


class OrderRebuildError(Exception):
    """The push payload cannot be rebuilt from the stored order (e.g. customer data was erased)."""


@dataclass(frozen=True)
class PushOutcome:
    status: str  # confirmed | failed
    external_id: str | None = None
    reason: str | None = None
    kind: str | None = None  # permanent | retryable (failed only)
    correction_body: Any = None  # a 409 reply that may carry corrected delivery/total/stock figures


def retry_delay(attempts_made: int) -> timedelta | None:
    """Wait before the next automatic retry after `attempts_made` pushes, None when exhausted.

    The first push is attempt 1; up to len(RETRY_DELAYS) automatic retries follow it.
    """
    index = attempts_made - 1
    return RETRY_DELAYS[index] if 0 <= index < len(RETRY_DELAYS) else None


def outcome_values(outcome: PushOutcome, attempts_before: int) -> dict[str, Any]:
    """Order column values recording a finished push."""
    attempts = attempts_before + 1
    delay = retry_delay(attempts) if outcome.kind == "retryable" else None
    return {
        "status": outcome.status,
        "external_order_id": outcome.external_id,
        "failure_reason": outcome.reason,
        "failure_kind": outcome.kind,
        "push_attempts": attempts,
        "next_push_at": datetime.now(UTC) + delay if delay else None,
    }


async def record_outcome(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    order_id: uuid.UUID,
    outcome: PushOutcome,
    attempts_before: int,
) -> None:
    """Stores a finished push on the still-pending order and commits.

    A store that hands out an order id already used by another of this tenant's orders must not
    break placement: the order stays confirmed, just without that (unusable) external id.
    """
    values = outcome_values(outcome, attempts_before)
    statement = update(Order).where(
        Order.id == order_id, Order.tenant_id == tenant_id, Order.status == "pending"
    )
    try:
        async with session.begin_nested():
            await session.execute(statement.values(**values))
    except IntegrityError:
        logger.warning("Store reused an order id for order %s; keeping it without an external id", order_id)
        await session.execute(statement.values(**{**values, "external_order_id": None}))
    await session.commit()


def _external_order_id(response: Any) -> str | None:
    if not isinstance(response, dict):
        return None
    for key in EXTERNAL_ID_KEYS:
        if response.get(key) is not None:
            return str(response[key])[:200]
    return None


def store_item(line: dict[str, Any]) -> dict[str, Any]:
    item = {
        "product_id": line["external_id"],
        "name": line["name"],
        "quantity": line["quantity"],
        "unit_price": line["unit_price"],
    }
    if line.get("variant_external_id"):  # additive: only present when a variant was chosen
        item["variant_id"] = line["variant_external_id"]
        item["variant_label"] = line.get("variant_label")
    return item


def store_payload(proposal: dict[str, Any]) -> dict[str, Any]:
    return {
        "reference": proposal["order_id"],
        "customer": proposal["customer"],
        "items": [store_item(line) for line in proposal["lines"]],
        "total": proposal["total"],  # grand total, delivery included when the store reported it
        "currency": proposal["currency"],
        **order_shipping.payload_fields(proposal),
    }


async def push_proposal(
    session: AsyncSession, tenant_id: uuid.UUID, proposal: dict[str, Any]
) -> PushOutcome:
    """Pushes one proposal-shaped order to the store. Never raises."""
    order_id = proposal["order_id"]
    try:
        integration = await get_integration(session, tenant_id)
        if integration is None:
            raise IntegrationError("Store API is not connected")
        url, headers = integration.orders_url, auth_headers(integration)
        await session.commit()  # release the DB connection during network I/O
        response = await post_json(
            url, headers, store_payload(proposal), idempotency_key=order_id
        )
        return PushOutcome("confirmed", _external_order_id(response))
    except StoreUnavailableError as exc:
        return PushOutcome("failed", None, str(exc)[:MAX_REASON_CHARS], "retryable")
    except StoreRejectedError as exc:
        body = exc.body if exc.status_code == CONFLICT_STATUS else None
        return PushOutcome("failed", None, str(exc)[:MAX_REASON_CHARS], "permanent", body)
    except (IntegrationError, UnsafeUrlError) as exc:
        return PushOutcome("failed", None, str(exc)[:MAX_REASON_CHARS], "permanent")
    except Exception:
        logger.exception("Unexpected error while pushing order %s", order_id)
        return PushOutcome("failed", None, "Unexpected error while contacting the store", "retryable")


async def proposal_from_order(session: AsyncSession, order: Order) -> dict[str, Any]:
    """Rebuilds the exact proposal that was first pushed, from the stored order."""
    contact = pii.read_contact(order)
    if not (contact.name and contact.phone and contact.address):
        raise OrderRebuildError("Customer details are not stored for this order, so it cannot be re-sent")
    rows = (
        await session.execute(
            select(OrderItem, Product.external_id)
            .outerjoin(Product, Product.id == OrderItem.product_id)
            .where(OrderItem.order_id == order.id)
            .order_by(OrderItem.id)
        )
    ).all()
    if not rows:
        raise OrderRebuildError("The order has no items")
    lines = []
    for item, product_external_id in rows:
        if product_external_id is None:
            raise OrderRebuildError("A product on this order no longer exists in the catalog")
        lines.append(
            {
                "external_id": product_external_id,
                "name": item.product_name,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
                "variant_external_id": item.variant_external_id,
                "variant_label": item.variant_label,
            }
        )
    shipping = (
        {"amount": str(order.shipping_amount), "label": None} if order.shipping_amount is not None else None
    )
    return {
        "order_id": str(order.id),
        "lines": lines,
        "subtotal": str(order.total - (order.shipping_amount or 0)),
        "shipping": shipping,
        "total": str(order.total),
        "currency": order.currency,
        "customer": {"name": contact.name, "phone": contact.phone, "address": contact.address},
    }


def _claimable(now: datetime, *, manual: bool) -> Any:
    """Orders a retry may take over: failed ones (due, retryable) and pending ones whose lease expired."""
    failed = Order.status == "failed"
    if not manual:
        failed = and_(failed, Order.failure_kind == "retryable", Order.next_push_at <= now)
    return or_(failed, and_(Order.status == "pending", Order.next_push_at <= now))


async def _claim(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    order_id: uuid.UUID,
    *,
    manual: bool,
    now: datetime | None = None,
) -> Order | None:
    """Atomically moves the order to `pending` with a lease; None when someone else got it."""
    now = now or datetime.now(UTC)
    claimed = await session.scalar(
        update(Order)
        .where(Order.id == order_id, Order.tenant_id == tenant_id, _claimable(now, manual=manual))
        .values(status="pending", next_push_at=now + RETRY_LEASE)
        .returning(Order.id)
    )
    await session.commit()
    if claimed is None:
        return None
    return await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.tenant_id == tenant_id)
        .execution_options(populate_existing=True)
    )


async def _run_claimed(session: AsyncSession, order: Order) -> Order:
    attempts = order.push_attempts or 0
    try:
        proposal = await proposal_from_order(session, order)
        outcome = await push_proposal(session, order.tenant_id, proposal)
    except OrderRebuildError as exc:
        outcome = PushOutcome("failed", None, str(exc), "permanent")
    await record_outcome(session, order.tenant_id, order.id, outcome, attempts)
    return await session.scalar(
        select(Order)
        .where(Order.id == order.id, Order.tenant_id == order.tenant_id)
        .execution_options(populate_existing=True)
    )  # type: ignore[return-value]


async def retry_push(session: AsyncSession, tenant_id: uuid.UUID, order_id: uuid.UUID) -> Order:
    """Manual retry of a `failed` order (any failure kind). Returns the updated order."""
    exists = await session.scalar(
        select(Order.status).where(Order.id == order_id, Order.tenant_id == tenant_id)
    )
    if exists is None:
        raise OrderNotFoundError
    claimed = await _claim(session, tenant_id, order_id, manual=True)
    if claimed is None:
        raise OrderNotRetryableError
    return await _run_claimed(session, claimed)


async def due_order_ids(session: AsyncSession, now: datetime, limit: int = RETRY_BATCH_SIZE) -> list[
    tuple[uuid.UUID, uuid.UUID]
]:
    """(tenant id, order id) of retries due now. Suspended tenants and removed integrations are skipped."""
    rows = await session.execute(
        select(Order.tenant_id, Order.id)
        .join(Tenant, Tenant.id == Order.tenant_id)
        .join(Integration, Integration.tenant_id == Order.tenant_id)
        .where(Tenant.is_active.is_(True), _claimable(now, manual=False))
        .order_by(Order.next_push_at)
        .limit(limit)
    )
    return [(tenant_id, order_id) for tenant_id, order_id in rows]


async def retry_due_once(
    session_factory: async_sessionmaker[AsyncSession] = SessionFactory, now: datetime | None = None
) -> int:
    """One scheduler pass: re-sends due retryable orders. Returns how many were attempted."""
    now = now or datetime.now(UTC)
    async with session_factory() as session:
        due = await due_order_ids(session, now)
    attempted = 0
    for tenant_id, order_id in due:
        try:
            async with session_factory() as session:
                claimed = await _claim(session, tenant_id, order_id, manual=False, now=now)
                if claimed is not None:
                    await _run_claimed(session, claimed)
                    attempted += 1
        except Exception:
            logger.exception("Retrying order %s failed", order_id)
    return attempted
