import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import generate_key_pair, hash_secret
from app.models import ApiKey
from app.schemas.admin.keys import KeyCreate, KeyUpdate
from app.services.admin import audit
from app.services.admin.errors import NotFoundError
from app.services.admin.tenants import get_tenant


async def get_key(session: AsyncSession, key_id: uuid.UUID) -> ApiKey:
    key = await session.get(ApiKey, key_id)
    if key is None:
        raise NotFoundError("API key")
    return key


async def list_keys(session: AsyncSession, tenant_id: uuid.UUID) -> list[ApiKey]:
    await get_tenant(session, tenant_id)
    result = await session.scalars(
        select(ApiKey).where(ApiKey.tenant_id == tenant_id).order_by(ApiKey.created_at.desc())
    )
    return list(result)


def _record(session: AsyncSession, key: ApiKey, action: str, summary: str, details: dict | None = None) -> None:
    audit.record(
        session,
        action=action,
        entity_type="api_key",
        entity_id=key.id,
        tenant_id=key.tenant_id,
        summary=summary,
        details={"public_key": key.public_key, "label": key.label, **(details or {})},
    )


async def create_key(
    session: AsyncSession, tenant_id: uuid.UUID, data: KeyCreate
) -> tuple[ApiKey, str]:
    await get_tenant(session, tenant_id)
    public_key, secret_key = generate_key_pair()
    key = ApiKey(
        tenant_id=tenant_id,
        public_key=public_key,
        secret_hash=hash_secret(secret_key),
        label=data.label,
    )
    session.add(key)
    await session.flush()
    await session.refresh(key)
    _record(session, key, "key.create", f"Created API key '{key.label}'")
    await session.commit()
    return key, secret_key


async def update_key(session: AsyncSession, key_id: uuid.UUID, data: KeyUpdate) -> ApiKey:
    key = await get_key(session, key_id)
    requested = data.model_dump(exclude_unset=True)
    before = {"label": key.label, "is_active": key.is_active}
    for field, value in requested.items():
        setattr(key, field, value)
    diff = audit.changes(before, {"label": key.label, "is_active": key.is_active}, before)

    if "is_active" in diff:
        revoked = diff["is_active"]["new"] is False
        _record(
            session,
            key,
            "key.revoke" if revoked else "key.activate",
            f"{'Revoked' if revoked else 'Re-activated'} API key '{key.label}'",
        )
    if "label" in diff:
        _record(session, key, "key.update", "Renamed API key", {"changes": {"label": diff["label"]}})
    await session.commit()
    return key


async def delete_key(session: AsyncSession, key_id: uuid.UUID) -> None:
    key = await get_key(session, key_id)
    _record(session, key, "key.delete", f"Deleted API key '{key.label}'")
    await session.delete(key)
    await session.commit()


async def rotate_key(session: AsyncSession, key_id: uuid.UUID) -> tuple[ApiKey, str]:
    """Issues a new secret for the same key row; the old secret stops working immediately."""
    key = await get_key(session, key_id)
    _, secret_key = generate_key_pair()
    key.secret_hash = hash_secret(secret_key)
    _record(session, key, "key.rotate", f"Rotated secret of API key '{key.label}'")
    await session.commit()
    return key, secret_key
