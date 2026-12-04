"""Customer-data retention and erasure for orders."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, or_, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import SessionFactory
from app.models import Order, Tenant, WebhookEvent
from app.models.order import PII_COLUMNS
from app.services.pii import erase_values

logger = logging.getLogger(__name__)

WEBHOOK_EVENT_RETENTION = timedelta(days=30)


def _has_pii():
    return or_(*(getattr(Order, column).is_not(None) for column in PII_COLUMNS))


async def purge_expired(session: AsyncSession, now: datetime | None = None) -> int:
    """Wipes contact details of orders older than their tenant's retention. Returns the order count."""
    now = now or datetime.now(UTC)
    age_reference = func.coalesce(Order.store_created_at, Order.created_at)
    expired = (
        Tenant.id == Order.tenant_id,
        Tenant.pii_retention_days.is_not(None),
        age_reference < now - func.make_interval(0, 0, 0, Tenant.pii_retention_days),
        _has_pii(),
    )
    result = await session.execute(
        update(Order).where(*expired).values(**erase_values(), pii_erased_at=now)
    )
    await session.commit()
    return result.rowcount or 0


async def purge_old_webhook_events(session: AsyncSession, now: datetime | None = None) -> int:
    cutoff = (now or datetime.now(UTC)) - WEBHOOK_EVENT_RETENTION
    result = await session.execute(delete(WebhookEvent).where(WebhookEvent.received_at < cutoff))
    await session.commit()
    return result.rowcount or 0


async def run_maintenance(
    session_factory: async_sessionmaker[AsyncSession] = SessionFactory, now: datetime | None = None
) -> tuple[int, int]:
    """Daily job: PII retention purge and old webhook-event cleanup."""
    async with session_factory() as session:
        purged = await purge_expired(session, now)
    async with session_factory() as session:
        events = await purge_old_webhook_events(session, now)
    if purged:
        logger.info("Erased customer data of %s expired order(s)", purged)
    return purged, events


