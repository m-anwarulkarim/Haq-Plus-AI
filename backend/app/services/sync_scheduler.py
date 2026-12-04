"""Background jobs: auto-sync of catalogs and order feeds, retries of failed order pushes and
daily customer-data maintenance. Tolerates several replicas.

Each poll claims due rows with SELECT ... FOR UPDATE SKIP LOCKED and pushes `next_sync_at`
forward by a lease before doing any work, so two replicas never run the same tenant. After a
sync, the normal rescheduling (interval, jitter, failure backoff) overwrites the lease.
"""

import asyncio
import contextlib
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.db.session import SessionFactory
from app.integrations.client import IntegrationError
from app.integrations.image_embedder import ImageEmbedder, get_image_embedder
from app.integrations.ssrf import UnsafeUrlError
from app.models import Integration, Tenant
from app.services import (
    image_search_service,
    integration_service,
    order_push,
    orders_sync,
    pii_retention,
)
from app.services.sync_lock import SyncAlreadyRunningError
from app.services.sync_schedule import CLAIM_LEASE

logger = logging.getLogger(__name__)

CLAIM_BATCH_SIZE = 20
SCHEDULE_COLUMNS = {
    "products": (Integration.sync_interval_minutes, Integration.next_sync_at),
    "orders": (Integration.orders_sync_interval_minutes, Integration.next_orders_sync_at),
}

SyncRunner = Callable[[uuid.UUID], Awaitable[None]]


async def claim_due_tenants(
    session: AsyncSession, now: datetime, limit: int = CLAIM_BATCH_SIZE, kind: str = "products"
) -> list[uuid.UUID]:
    """Atomically claims integrations that are due (for `kind`) and returns their tenant ids."""
    interval, next_at = SCHEDULE_COLUMNS[kind]
    rows = (
        await session.execute(
            select(Integration.id, Integration.tenant_id)
            .join(Tenant, Tenant.id == Integration.tenant_id)
            .where(
                interval.is_not(None),
                next_at <= now,
                Tenant.is_active.is_(True),
            )
            .order_by(next_at)
            .limit(limit)
            .with_for_update(of=Integration, skip_locked=True)
        )
    ).all()
    if rows:
        await session.execute(
            update(Integration)
            .where(Integration.id.in_([row.id for row in rows]))
            .values({next_at.key: now + CLAIM_LEASE})
        )
    await session.commit()
    return [row.tenant_id for row in rows]


async def sync_tenant(
    tenant_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession] = SessionFactory,
    embedder: ImageEmbedder | None = None,
) -> None:
    """One scheduled sync; failures are already recorded by the sync itself."""
    try:
        async with session_factory() as session:
            await integration_service.sync_products(session, tenant_id, trigger="scheduled")
    except SyncAlreadyRunningError:
        logger.info("Scheduled sync for tenant %s skipped: one is already running", tenant_id)
        return
    except (IntegrationError, UnsafeUrlError, integration_service.IntegrationNotConfiguredError) as exc:
        logger.info("Scheduled sync for tenant %s failed: %s", tenant_id, exc)
        return
    except Exception:
        logger.exception("Scheduled sync crashed for tenant %s", tenant_id)
        return
    await image_search_service.run_background_indexing(tenant_id, embedder or get_image_embedder())


async def sync_tenant_orders(
    tenant_id: uuid.UUID, session_factory: async_sessionmaker[AsyncSession] = SessionFactory
) -> None:
    """One scheduled orders-feed sync; failures are already recorded by the sync itself."""
    try:
        async with session_factory() as session:
            await orders_sync.sync_orders(session, tenant_id, trigger="scheduled")
    except SyncAlreadyRunningError:
        logger.info("Scheduled orders sync for tenant %s skipped: one is already running", tenant_id)
    except (IntegrationError, UnsafeUrlError, orders_sync.OrdersFeedNotConfiguredError) as exc:
        logger.info("Scheduled orders sync for tenant %s failed: %s", tenant_id, exc)
    except Exception:
        logger.exception("Scheduled orders sync crashed for tenant %s", tenant_id)


async def run_due_once(
    session_factory: async_sessionmaker[AsyncSession] = SessionFactory,
    runner: SyncRunner = sync_tenant,
    *,
    concurrency: int = 3,
    now: datetime | None = None,
    kind: str = "products",
) -> int:
    """Claims due integrations and syncs them with bounded concurrency. Returns how many ran."""
    async with session_factory() as session:
        due = await claim_due_tenants(session, now or datetime.now(UTC), kind=kind)
    gate = asyncio.Semaphore(concurrency)

    async def guarded(tenant_id: uuid.UUID) -> None:
        async with gate:
            try:
                await runner(tenant_id)
            except Exception:
                logger.exception("Sync runner failed for tenant %s", tenant_id)

    await asyncio.gather(*(guarded(tenant_id) for tenant_id in due))
    return len(due)


async def _guarded(stage: str, job: Awaitable[object]) -> None:
    try:
        await job
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Scheduler stage '%s' failed", stage)


async def scheduler_loop() -> None:
    """Polls forever; a failing stage never stops the others (except cancellation on shutdown)."""
    settings = get_settings()
    logger.info("Background scheduler started (poll every %ss)", settings.sync_poll_seconds)
    maintenance_every = settings.pii_maintenance_interval_hours * 3600
    last_maintenance = float("-inf")
    while True:
        await _guarded("catalog sync", run_due_once(concurrency=settings.sync_concurrency))
        await _guarded(
            "orders sync",
            run_due_once(
                runner=sync_tenant_orders, concurrency=settings.sync_concurrency, kind="orders"
            ),
        )
        await _guarded("order push retries", order_push.retry_due_once())
        if time.monotonic() - last_maintenance >= maintenance_every:
            await _guarded("customer data maintenance", pii_retention.run_maintenance())
            last_maintenance = time.monotonic()
        await asyncio.sleep(settings.sync_poll_seconds)


def start_scheduler() -> asyncio.Task[None] | None:
    settings = get_settings()
    if settings.environment == "test" or not settings.sync_scheduler_enabled:
        return None
    return asyncio.create_task(scheduler_loop(), name="background-scheduler")


async def stop_scheduler(task: asyncio.Task[None] | None) -> None:
    if task is None:
        return
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
