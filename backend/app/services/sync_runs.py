import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SyncRun

MAX_ERROR_CHARS = 500
MAX_LIST_LIMIT = 100


async def start_run(
    session: AsyncSession, tenant_id: uuid.UUID, trigger: str, kind: str = "products"
) -> uuid.UUID:
    """Records a 'running' row and commits, so the attempt is visible even if the sync crashes."""
    run = SyncRun(tenant_id=tenant_id, trigger=trigger, kind=kind, status="running")
    session.add(run)
    await session.commit()
    return run.id


async def record_completed_run(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    trigger: str,
    kind: str,
    counts: dict[str, Any],
) -> None:
    """Adds an already-finished successful run to the caller's transaction (no commit)."""
    now = datetime.now(UTC)
    session.add(
        SyncRun(
            tenant_id=tenant_id,
            trigger=trigger,
            kind=kind,
            status="success",
            started_at=now,
            finished_at=now,
            counts=counts,
        )
    )


async def finish_run(
    session: AsyncSession,
    run_id: uuid.UUID,
    *,
    status: str,
    counts: dict[str, Any] | None = None,
    error: str | None = None,
) -> None:
    await session.execute(
        update(SyncRun)
        .where(SyncRun.id == run_id)
        .values(
            status=status,
            finished_at=datetime.now(UTC),
            counts=counts,
            error=error[:MAX_ERROR_CHARS] if error else None,
        )
    )
    await session.commit()


async def list_runs(
    session: AsyncSession, tenant_id: uuid.UUID, limit: int = 20, kind: str | None = None
) -> list[SyncRun]:
    limit = max(1, min(limit, MAX_LIST_LIMIT))
    stmt = select(SyncRun).where(SyncRun.tenant_id == tenant_id)
    if kind:
        stmt = stmt.where(SyncRun.kind == kind)
    result = await session.scalars(stmt.order_by(SyncRun.started_at.desc(), SyncRun.id).limit(limit))
    return list(result)
