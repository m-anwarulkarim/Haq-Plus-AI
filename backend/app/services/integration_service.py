import asyncio
import logging
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt
from app.integrations.errors import IntegrationError
from app.integrations.feed import read_categories_feed, read_products_feed, wraps_single
from app.integrations.mapping import ExtractionReport, extract_pages_report
from app.integrations.mapping_spec import MappingSpec, dump_mapping, resolve_mapping
from app.integrations.orders_mapping import dump_orders_mapping
from app.integrations.pagination import FeedRead, PaginationConfig
from app.integrations.ssrf import UnsafeUrlError, assert_public_url
from app.models import Integration
from app.schemas.integration import IntegrationIn, SyncResultOut
from app.services import catalog_sync, sync_runs
from app.services.sync_lock import tenant_sync_lock
from app.services.sync_schedule import jitter_for, next_sync_time

logger = logging.getLogger(__name__)

STOP_MESSAGES = {
    "deadline": "stopped at the time limit",
    "max_pages": "stopped at the page limit",
    "max_items": "stopped at the item limit",
    "repeated_page": "the store returned the same page twice",
    "page_error": "a later page failed",
    "unsafe_link": "a pagination link was refused",
}


class IntegrationNotConfiguredError(Exception):
    pass


def auth_headers(integration: Integration) -> dict[str, str]:
    if not integration.auth_token_encrypted:
        return {}
    return {integration.auth_header_name: decrypt(integration.auth_token_encrypted)}


async def get_integration(session: AsyncSession, tenant_id: uuid.UUID) -> Integration | None:
    return await session.scalar(select(Integration).where(Integration.tenant_id == tenant_id))


async def validate_public_urls(urls: Iterable[str | None]) -> None:
    """Raises UnsafeUrlError unless every URL is http(s) and resolves to public addresses."""
    allow_private = get_settings().allow_private_integration_urls
    for url in urls:
        if url:
            await assert_public_url(url, allow_private=allow_private)


async def save_integration(
    session: AsyncSession, tenant_id: uuid.UUID, data: IntegrationIn, *, commit: bool = True
) -> Integration:
    categories_url = str(data.categories_url) if data.categories_url else None
    orders_sync_url = str(data.orders_sync_url) if data.orders_sync_url else None
    validate_url = str(data.validate_url) if data.validate_url else None
    await validate_public_urls(
        [str(data.products_url), str(data.orders_url), categories_url, orders_sync_url, validate_url]
    )

    integration = await get_integration(session, tenant_id) or Integration(tenant_id=tenant_id)
    previous_interval = integration.sync_interval_minutes
    integration.products_url = str(data.products_url)
    integration.orders_url = str(data.orders_url)
    integration.auth_header_name = data.auth_header_name
    integration.products_mapping = dump_mapping(data.products_mapping) if data.products_mapping else None
    integration.response_format = data.response_format
    integration.pagination = (
        data.pagination.model_dump(mode="json", exclude_none=True) if data.pagination else None
    )
    integration.categories_url = categories_url
    integration.sync_interval_minutes = data.sync_interval_minutes
    if data.sync_interval_minutes is None:
        integration.next_sync_at = None
    elif previous_interval != data.sync_interval_minutes or integration.next_sync_at is None:
        integration.next_sync_at = datetime.now(UTC)  # first automatic sync is due right away
    if data.auth_token is not None:
        integration.auth_token_encrypted = encrypt(data.auth_token) if data.auth_token else None
    integration.validate_url = validate_url
    _apply_orders_feed_settings(integration, data, orders_sync_url)

    session.add(integration)
    if commit:
        await session.commit()
    else:
        await session.flush()
    await session.refresh(integration)
    return integration


def _apply_orders_feed_settings(
    integration: Integration, data: IntegrationIn, orders_sync_url: str | None
) -> None:
    """The order status feed settings (a full replace, like the rest of the PUT)."""
    previous_interval = integration.orders_sync_interval_minutes
    integration.orders_sync_url = orders_sync_url
    integration.orders_mapping = (
        dump_orders_mapping(data.orders_mapping) if data.orders_mapping else None
    )
    integration.orders_pagination = (
        data.orders_pagination.model_dump(mode="json", exclude_none=True)
        if data.orders_pagination
        else None
    )
    integration.orders_updated_since_param = data.orders_updated_since_param
    integration.orders_sync_interval_minutes = data.orders_sync_interval_minutes
    if data.orders_sync_interval_minutes is None:
        integration.next_orders_sync_at = None
    elif (
        previous_interval != data.orders_sync_interval_minutes
        or integration.next_orders_sync_at is None
    ):
        integration.next_orders_sync_at = datetime.now(UTC)


def _status_error(read: FeedRead, categories_error: str | None) -> tuple[str, str | None]:
    """(status, human message) for a run that produced data."""
    notes: list[str] = []
    if not read.complete:
        reason = STOP_MESSAGES.get(read.stop_reason or "", "the read was incomplete")
        detail = f": {read.error}" if read.error else ""
        notes.append(f"Partial sync, {reason} after {read.pages} page(s){detail}")
    if categories_error:
        notes.append(f"Categories feed failed: {categories_error}")
    return ("partial", "; ".join(notes)) if notes else ("success", None)


async def _read_catalog(
    integration: Integration, spec: MappingSpec
) -> tuple[FeedRead, ExtractionReport, str | None]:
    """Fetches and normalises the feed. Returns (read, report, categories_feed_error)."""
    headers = auth_headers(integration)
    fmt = integration.response_format
    try:
        pagination = (
            PaginationConfig.model_validate(integration.pagination) if integration.pagination else None
        )
    except ValidationError as exc:
        raise IntegrationError("The saved pagination settings are invalid") from exc
    read = await read_products_feed(
        integration.products_url, headers, response_format=fmt, pagination=pagination, spec=spec
    )
    category_payload: Any = None
    categories_error: str | None = None
    if integration.categories_url and spec.category_feed:
        try:
            category_payload = await read_categories_feed(
                integration.categories_url, headers, response_format=fmt, spec=spec
            )
        except (IntegrationError, UnsafeUrlError) as exc:
            categories_error = str(exc)
    report = await asyncio.to_thread(
        extract_pages_report,
        read.payloads,
        spec,
        wrap_single=wraps_single(fmt),
        category_payload=category_payload,
    )
    return read, report, categories_error


def check_report_usable(report: ExtractionReport, skipped_manual: int = 0) -> None:
    if report.lists_found == 0:
        raise IntegrationError("No product list found in the response; check items_path in the mapping")
    if not report.products and (report.skipped or skipped_manual):
        raise IntegrationError("No valid products found; check the field mapping")


def _reschedule(integration: Integration, *, failed: bool) -> None:
    integration.sync_failure_count = (integration.sync_failure_count or 0) + 1 if failed else 0
    if integration.sync_interval_minutes:
        integration.next_sync_at = next_sync_time(
            datetime.now(UTC),
            integration.sync_interval_minutes,
            integration.sync_failure_count,
            jitter_for(integration.sync_interval_minutes),
        )
    else:
        integration.next_sync_at = None  # manual-only; also clears a webhook/lease request


async def _record_failure(
    session: AsyncSession, tenant_id: uuid.UUID, run_id: uuid.UUID, message: str
) -> None:
    await session.rollback()
    integration = await get_integration(session, tenant_id)
    if integration is not None:
        integration.last_sync_error = message[: sync_runs.MAX_ERROR_CHARS]
        _reschedule(integration, failed=True)
    await sync_runs.finish_run(session, run_id, status="failed", error=message)


async def sync_products(
    session: AsyncSession, tenant_id: uuid.UUID, *, trigger: str = "manual"
) -> SyncResultOut:
    """Full catalog sync, one at a time per tenant (raises SyncAlreadyRunningError otherwise)."""
    async with tenant_sync_lock(tenant_id, "products"):
        return await _sync_products(session, tenant_id, trigger)


async def _sync_products(session: AsyncSession, tenant_id: uuid.UUID, trigger: str) -> SyncResultOut:
    """Reads the whole feed, upserts it, and records the run.

    Products missing from the feed are deactivated only after a COMPLETE read that found at
    least one valid product.
    """
    integration = await get_integration(session, tenant_id)
    if integration is None:
        raise IntegrationNotConfiguredError
    run_id = await sync_runs.start_run(session, tenant_id, trigger)

    try:
        spec = resolve_mapping(integration.products_mapping)
        read, report, categories_error = await _read_catalog(integration, spec)
        _, skipped_manual = catalog_sync.drop_manual(report.products)
        check_report_usable(report, skipped_manual)
        persisted = await catalog_sync.persist_report(
            session,
            tenant_id,
            report,
            synced_at=datetime.now(UTC),
            sync_categories=bool(spec.categories or spec.category_feed),
            sync_variants=spec.variants is not None,
            deactivate_missing=read.complete,
        )
    except (IntegrationError, UnsafeUrlError) as exc:
        await _record_failure(session, tenant_id, run_id, str(exc))
        raise
    except Exception:
        logger.exception("Unexpected error while syncing tenant %s", tenant_id)
        await _record_failure(session, tenant_id, run_id, "Unexpected error during sync")
        raise

    result = SyncResultOut(
        created=persisted.created,
        updated=persisted.updated,
        skipped=report.skipped + persisted.skipped_manual,
        deactivated=persisted.deactivated,
        categories=persisted.categories,
        variants=persisted.variants,
        pages=read.pages,
        complete=read.complete,
    )
    status, message = _status_error(read, categories_error)
    integration.last_sync_at = datetime.now(UTC)
    integration.last_sync_error = message
    if read.complete and status == "success":
        integration.last_full_sync_at = integration.last_sync_at
    _reschedule(integration, failed=False)
    await session.commit()
    await sync_runs.finish_run(session, run_id, status=status, counts=result.model_dump(), error=message)
    return result
