"""Customer-facing order lookup for the chat assistant (security-critical).

Trust model: a widget `customer_ref` is a random browser id, so only orders placed THROUGH THIS CHAT
by the same ref are shown freely. Any other order needs proof: the phone or email used on it,
compared by keyed HMAC in constant time. Failures are uniform ("couldn't match those details"),
counted per conversation on the server (the model cannot reset or forge the counter), and rate
limited per customer and per tenant. The model only ever passes what the customer claims.
"""

import json
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, String, cast, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.crypto import hashes_match
from app.core.rate_limit import get_order_lookup_limiter, get_order_lookup_tenant_limiter
from app.models import Order, OrderLookupState
from app.services import pii
from app.services.order_lookup_view import order_view
from app.services.product_service import escape_like

NOT_MATCHED = "I couldn't match those details."
NEED_PROOF = (
    "To look up that order I need the phone number or email address that was used when it was placed."
)
LOCKED = (
    "Order lookups are locked for the rest of this conversation. "
    "Please contact the shop directly for help with that order."
)
RATE_LIMITED = "Too many order lookups right now. Please wait a minute and try again."
NO_ORDERS = (
    "No orders found from this chat. For an order placed elsewhere, give me the phone number or "
    "email address used on it."
)
MAX_LISTED = 10
_REFERENCE = re.compile(r"^[0-9a-fA-F-]{8,36}$")


@dataclass(frozen=True)
class LookupContext:
    session_factory: async_sessionmaker[AsyncSession]
    tenant_id: uuid.UUID
    conversation_id: uuid.UUID
    customer_ref: str


@dataclass(frozen=True)
class Claim:
    """The contact details the customer stated (hashes only) plus what this conversation proved."""

    phone: str | None
    email: str | None
    verified_phone: str | None
    verified_email: str | None
    attempted: bool  # the customer stated a phone or email in this call

    def proven_by_claim(self, order: Order) -> tuple[bool, bool]:
        """(phone, email) the customer stated in THIS call that match the order."""
        return (
            hashes_match(order.customer_phone_hash, self.phone),
            hashes_match(order.customer_email_hash, self.email),
        )

    def proven_earlier(self, order: Order) -> bool:
        """The order belongs to a phone/email this conversation already proved."""
        return hashes_match(order.customer_phone_hash, self.verified_phone) or hashes_match(
            order.customer_email_hash, self.verified_email
        )


def _rate_limited(ctx: LookupContext) -> bool:
    per_customer = get_order_lookup_limiter().retry_after(f"{ctx.tenant_id}:{ctx.customer_ref}")
    per_tenant = get_order_lookup_tenant_limiter().retry_after(str(ctx.tenant_id))
    return per_customer is not None or per_tenant is not None


async def _state(session: AsyncSession, ctx: LookupContext) -> OrderLookupState:
    await session.execute(
        insert(OrderLookupState)
        .values(tenant_id=ctx.tenant_id, conversation_id=ctx.conversation_id)
        .on_conflict_do_nothing()
    )
    state = await session.scalar(
        select(OrderLookupState)
        .where(
            OrderLookupState.tenant_id == ctx.tenant_id,
            OrderLookupState.conversation_id == ctx.conversation_id,
        )
        .execution_options(populate_existing=True)
    )
    assert state is not None  # noqa: S101 - just inserted
    return state


def _locked(state: OrderLookupState) -> bool:
    return state.failed_attempts >= get_settings().order_lookup_max_failed_attempts


def _claim(state: OrderLookupState, phone: str | None, email: str | None) -> Claim:
    return Claim(
        phone=pii.phone_hash(phone),
        email=pii.email_hash(email),
        verified_phone=state.verified_phone_hash,
        verified_email=state.verified_email_hash,
        attempted=bool((phone or "").strip() or (email or "").strip()),
    )


async def _record_failure(session: AsyncSession, ctx: LookupContext) -> None:
    await session.execute(
        update(OrderLookupState)
        .where(
            OrderLookupState.tenant_id == ctx.tenant_id,
            OrderLookupState.conversation_id == ctx.conversation_id,
        )
        .values(failed_attempts=OrderLookupState.failed_attempts + 1)
    )


async def _remember_verified(
    session: AsyncSession, ctx: LookupContext, claim: Claim, phone_ok: bool, email_ok: bool
) -> None:
    """Keeps only the hashes that actually matched an order, so later calls need no re-asking."""
    values: dict[str, str] = {}
    if phone_ok and claim.phone:
        values["verified_phone_hash"] = claim.phone
    if email_ok and claim.email:
        values["verified_email_hash"] = claim.email
    if values:
        await session.execute(
            update(OrderLookupState)
            .where(
                OrderLookupState.tenant_id == ctx.tenant_id,
                OrderLookupState.conversation_id == ctx.conversation_id,
            )
            .values(**values)
        )


def _is_own_chat_order(order: Order, ctx: LookupContext) -> bool:
    return order.source == "chat" and order.customer_ref == ctx.customer_ref


def own_chat_orders_filter(tenant_id: uuid.UUID, customer_ref: str) -> tuple[ColumnElement[bool], ...]:
    """SQL form of `_is_own_chat_order`: orders placed through chat by this browser id (no proof needed)."""
    return (
        Order.tenant_id == tenant_id,
        Order.source == "chat",
        Order.customer_ref == customer_ref,
    )


async def _find_order(session: AsyncSession, ctx: LookupContext, reference: str) -> Order | None:
    """The tenant's order for a reference or store order number; ambiguous matches count as none."""
    ref = reference.strip().lstrip("#").strip()[:200]
    if not ref:
        return None
    base = select(Order).where(Order.tenant_id == ctx.tenant_id).options(selectinload(Order.items))
    by_number = (
        await session.scalars(base.where(func.lower(Order.external_order_id) == ref.lower()).limit(2))
    ).all()
    if len(by_number) == 1:
        return by_number[0]
    if by_number or not _REFERENCE.match(ref):
        return None
    prefix = f"{escape_like(ref.lower())}%"
    by_id = (
        await session.scalars(
            base.where(cast(Order.id, String).ilike(prefix, escape="\\")).limit(2)
        )
    ).all()
    return by_id[0] if len(by_id) == 1 else None


async def lookup_order(
    ctx: LookupContext, reference: str, phone: str | None = None, email: str | None = None
) -> str:
    if _rate_limited(ctx):
        return RATE_LIMITED
    async with ctx.session_factory() as session:
        state = await _state(session, ctx)
        claim = _claim(state, phone, email)
        order = await _find_order(session, ctx, reference)
        try:
            if order is not None and _is_own_chat_order(order, ctx):
                return json.dumps(order_view(order), ensure_ascii=False)
            if _locked(state):
                return LOCKED
            if not claim.attempted and not (claim.verified_phone or claim.verified_email):
                return NEED_PROOF  # identical whether or not the order exists
            phone_ok, email_ok = claim.proven_by_claim(order) if order is not None else (False, False)
            if order is None or not (phone_ok or email_ok or claim.proven_earlier(order)):
                await _record_failure(session, ctx)
                return NOT_MATCHED
            await _remember_verified(session, ctx, claim, phone_ok, email_ok)
            return json.dumps(order_view(order), ensure_ascii=False)
        finally:
            await session.commit()


async def _matching_orders(
    session: AsyncSession, ctx: LookupContext, phones: list[str], emails: list[str]
) -> list[Order]:
    conditions = []
    if phones:
        conditions.append(Order.customer_phone_hash.in_(phones))
    if emails:
        conditions.append(Order.customer_email_hash.in_(emails))
    if not conditions:
        return []
    rows = await session.scalars(
        select(Order)
        .where(Order.tenant_id == ctx.tenant_id, or_(*conditions))
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
        .limit(MAX_LISTED)
    )
    return list(rows)


async def list_my_orders(ctx: LookupContext, phone: str | None = None, email: str | None = None) -> str:
    if _rate_limited(ctx):
        return RATE_LIMITED
    async with ctx.session_factory() as session:
        state = await _state(session, ctx)
        claim = _claim(state, phone, email)
        try:
            if claim.attempted and _locked(state):
                return LOCKED
            claimed = await _matching_orders(
                session, ctx, [h for h in (claim.phone,) if h], [h for h in (claim.email,) if h]
            )
            if claim.attempted and not claimed:
                await _record_failure(session, ctx)
                return NOT_MATCHED
            if claimed:
                hits = [claim.proven_by_claim(order) for order in claimed]
                await _remember_verified(
                    session, ctx, claim, any(h[0] for h in hits), any(h[1] for h in hits)
                )
            earlier = await _matching_orders(
                session,
                ctx,
                [h for h in (claim.verified_phone,) if h],
                [h for h in (claim.verified_email,) if h],
            )
            matched = [*claimed, *earlier]
            own = list(
                await session.scalars(
                    select(Order)
                    .where(*own_chat_orders_filter(ctx.tenant_id, ctx.customer_ref))
                    .options(selectinload(Order.items))
                    .order_by(Order.created_at.desc())
                    .limit(MAX_LISTED)
                )
            )
            unique = {order.id: order for order in [*own, *matched]}
            ordered = sorted(unique.values(), key=lambda o: o.created_at, reverse=True)[:MAX_LISTED]
            if not ordered:
                return NO_ORDERS
            return json.dumps([order_view(o) for o in ordered], ensure_ascii=False)
        finally:
            await session.commit()
