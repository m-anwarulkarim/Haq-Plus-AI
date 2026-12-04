import uuid
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, Tenant
from app.schemas.admin.audit import AuditLogOut
from app.services.admin.pagination import PageParams, paginate

SECRET_HINTS = ("token", "secret", "password", "hash")
MAX_VALUE_LENGTH = 1000
SUMMARY_LENGTH = 300


def _jsonable(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(k): _redact(str(k), v) for k, v in value.items()}
    if isinstance(value, list | tuple | set):
        return [_jsonable(item) for item in value]
    if isinstance(value, Decimal | uuid.UUID):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, str):
        return value if len(value) <= MAX_VALUE_LENGTH else value[:MAX_VALUE_LENGTH] + "..."
    return value


def _redact(key: str, value: Any) -> Any:
    if any(hint in key.lower() for hint in SECRET_HINTS):
        return "[redacted]"
    return _jsonable(value)


def changes(before: Mapping[str, Any], after: Mapping[str, Any], fields: Iterable[str]) -> dict[str, Any]:
    """{field: {"old": ..., "new": ...}} for fields whose value differs."""
    return {
        field: {"old": before.get(field), "new": after.get(field)}
        for field in fields
        if before.get(field) != after.get(field)
    }


def record(
    session: AsyncSession,
    *,
    action: str,
    entity_type: str,
    summary: str,
    entity_id: str | uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    details: Mapping[str, Any] | None = None,
) -> AuditLog:
    """Adds an audit row to the caller's transaction; the caller commits. Secret-looking keys are redacted."""
    entry = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        tenant_id=tenant_id,
        summary=summary[:SUMMARY_LENGTH],
        details=_jsonable(details) if details is not None else None,
    )
    session.add(entry)
    return entry


async def list_logs(
    session: AsyncSession,
    params: PageParams,
    *,
    tenant_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    action: str | None = None,
) -> tuple[list[tuple[AuditLog, str | None]], int]:
    stmt = (
        select(AuditLog, Tenant.name)
        .outerjoin(Tenant, Tenant.id == AuditLog.tenant_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
    )
    if tenant_id:
        stmt = stmt.where(AuditLog.tenant_id == tenant_id)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    rows, total = await paginate(session, stmt, params)
    return [(row[0], row[1]) for row in rows], total


def to_out(entry: AuditLog, tenant_name: str | None) -> AuditLogOut:
    return AuditLogOut(
        id=entry.id,
        created_at=entry.created_at,
        actor=entry.actor,
        action=entry.action,
        entity_type=entry.entity_type,
        entity_id=entry.entity_id,
        tenant_id=entry.tenant_id,
        tenant_name=tenant_name,
        summary=entry.summary,
        details=entry.details,
    )
