"""Imports an uploaded CSV/JSON/XML product file through the same normalise/upsert path as a sync.

An import never deactivates anything unless `replace` is set (and the file had valid products).
"""

import asyncio
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.errors import IntegrationError
from app.integrations.feed import wraps_single
from app.integrations.mapping import extract_pages_report
from app.integrations.mapping_spec import MappingSpec, resolve_mapping
from app.integrations.parsers import parse_payload
from app.schemas.integration import SyncResultOut
from app.services import catalog_sync, sync_runs
from app.services.integration_service import check_report_usable, get_integration

logger = logging.getLogger(__name__)


async def _fail(session: AsyncSession, run_id: uuid.UUID, message: str) -> None:
    await session.rollback()
    await sync_runs.finish_run(session, run_id, status="failed", error=message)


async def import_bytes(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    data: bytes,
    *,
    response_format: str | None,
    mapping: MappingSpec | None,
    replace: bool,
) -> SyncResultOut:
    """Raises IntegrationError when the file cannot be used (bad format, no valid products)."""
    saved = await get_integration(session, tenant_id)
    fmt = response_format or (saved.response_format if saved else "json")
    spec = mapping or resolve_mapping(saved.products_mapping if saved else None)
    run_id = await sync_runs.start_run(session, tenant_id, "import")
    try:
        payload = await asyncio.to_thread(parse_payload, data, fmt)
        report = await asyncio.to_thread(
            extract_pages_report, [payload], spec, wrap_single=wraps_single(fmt)
        )
        _, skipped_manual = catalog_sync.drop_manual(report.products)
        check_report_usable(report, skipped_manual)
        persisted = await catalog_sync.persist_report(
            session,
            tenant_id,
            report,
            synced_at=datetime.now(UTC),
            sync_categories=bool(spec.categories),
            sync_variants=spec.variants is not None,
            deactivate_missing=replace,
        )
        await session.commit()
    except IntegrationError as exc:
        await _fail(session, run_id, str(exc))
        raise
    except Exception:
        logger.exception("Unexpected error while importing for tenant %s", tenant_id)
        await _fail(session, run_id, "Unexpected error during import")
        raise

    result = SyncResultOut(
        created=persisted.created,
        updated=persisted.updated,
        skipped=report.skipped + persisted.skipped_manual,
        deactivated=persisted.deactivated,
        categories=persisted.categories,
        variants=persisted.variants,
        pages=1,
        complete=True,
    )
    await sync_runs.finish_run(session, run_id, status="success", counts=result.model_dump())
    return result
