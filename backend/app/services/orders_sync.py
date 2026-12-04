"""Scheduled/manual import of the store's order history and status feed."""

import asyncio
import logging
import uuid
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.errors import IntegrationError
from app.integrations.orders_extract import extract_orders_pages
from app.integrations.orders_feed import incremental_url, read_orders_feed
from app.integrations.orders_mapping import resolve_orders_mapping
from app.integrations.pagination import PaginationConfig
from app.integrations.ssrf import UnsafeUrlError
from app.models import Integration, Tenant
from app.schemas.orders_sync import OrdersSyncResultOut
from app.services import order_import, sync_runs
from app.services.integration_service import STOP_MESSAGES, auth_headers, get_integration
from app.services.sync_lock import tenant_sync_lock
from app.services.sync_schedule import jitter_for, next_sync_time

logger = logging.getLogger(__name__)


class OrdersFeedNotConfiguredError(Exception):
    """No orders feed (URL + mapping) is configured for the tenant."""


def _reschedule(integration: Integration, *, failed: bool) -> None:
    integration.orders_sync_failure_count = (
        (integration.orders_sync_failure_count or 0) + 1 if failed else 0
    )
    interval = integration.orders_sync_interval_minutes
    integration.next_orders_sync_at = (
        next_sync_time(
            datetime.now(UTC), interval, integration.orders_sync_failure_count, jitter_for(interval)
        )
        if interval
        else None
    )


async def _record_failure(
    session: AsyncSession, tenant_id: uuid.UUID, run_id: uuid.UUID, message: str
) -> None:
    await session.rollback()
    integration = await get_integration(session, tenant_id)
    if integration is not None:
        integration.last_orders_sync_error = message[: sync_runs.MAX_ERROR_CHARS]
        _reschedule(integration, failed=True)
    await sync_runs.finish_run(session, run_id, status="failed", error=message)


def _pagination(integration: Integration) -> PaginationConfig | None:
    try:
        stored = integration.orders_pagination
        return PaginationConfig.model_validate(stored) if stored else None
    except ValidationError as exc:
        raise IntegrationError("The saved orders pagination settings are invalid") from exc


async def sync_orders(
    session: AsyncSession, tenant_id: uuid.UUID, *, trigger: str = "manual"
) -> OrdersSyncResultOut:
    """Reads the orders feed and upserts it; one orders sync per tenant at a time."""
    async with tenant_sync_lock(tenant_id, "orders"):
        return await _sync_orders(session, tenant_id, trigger)


async def _sync_orders(session: AsyncSession, tenant_id: uuid.UUID, trigger: str) -> OrdersSyncResultOut:
    integration = await get_integration(session, tenant_id)
    if integration is None or not integration.orders_sync_url or not integration.orders_mapping:
        raise OrdersFeedNotConfiguredError
    run_id = await sync_runs.start_run(session, tenant_id, trigger, kind="orders")
    started = datetime.now(UTC)
    try:
        spec = resolve_orders_mapping(integration.orders_mapping)
        fmt = integration.response_format
        read = await read_orders_feed(
            incremental_url(
                integration.orders_sync_url,
                integration.orders_updated_since_param,
                integration.last_orders_sync_at,
            ),
            auth_headers(integration),
            response_format=fmt,
            pagination=_pagination(integration),
            spec=spec,
        )
        report = await asyncio.to_thread(
            extract_orders_pages, read.payloads, spec, wrap_single=fmt == "xml"
        )
        if report.lists_found == 0:
            raise IntegrationError("No order list found in the response; check items_path in the orders mapping")
        tenant = await session.get(Tenant, tenant_id)
        upserted = await order_import.upsert_orders(
            session,
            tenant_id,
            report.orders,
            pii_retention_days=tenant.pii_retention_days if tenant else None,
        )
    except (IntegrationError, UnsafeUrlError) as exc:
        await _record_failure(session, tenant_id, run_id, str(exc))
        raise
    except Exception:
        logger.exception("Unexpected error while syncing orders of tenant %s", tenant_id)
        await _record_failure(session, tenant_id, run_id, "Unexpected error during orders sync")
        raise

    result = OrdersSyncResultOut(
        created=upserted.created,
        updated=upserted.updated,
        skipped=upserted.skipped + report.skipped,
        pages=read.pages,
        complete=read.complete,
    )
    note = (
        None
        if read.complete
        else f"Partial sync, {STOP_MESSAGES.get(read.stop_reason or '', 'the read was incomplete')} "
        f"after {read.pages} page(s)"
    )
    if read.complete:  # an incomplete read must not advance the incremental cursor
        integration.last_orders_sync_at = started
    integration.last_orders_sync_error = note
    _reschedule(integration, failed=False)
    await session.commit()
    await sync_runs.finish_run(
        session, run_id, status="success" if read.complete else "partial",
        counts=result.model_dump(), error=note,
    )  # fmt: skip
    return result
