"""Admin wrappers around webhook settings: tenant existence checks and audit rows (never the secret)."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import WebhookEvent
from app.schemas.webhook import WebhookStatusOut
from app.services import webhook_settings
from app.services.admin import audit
from app.services.admin.errors import ConflictError
from app.services.admin.tenants import get_tenant


def _conflict(exc: Exception) -> ConflictError:
    if isinstance(exc, webhook_settings.WebhookNotConfiguredError):
        return ConflictError("Configure the store API first")
    return ConflictError("Generate a signing secret first (rotate)")


def _record(session: AsyncSession, tenant_id: uuid.UUID, action: str, summary: str) -> None:
    audit.record(
        session,
        action=action,
        entity_type="integration",
        tenant_id=tenant_id,
        summary=summary,
        details={"webhook": action.split(".")[1]},
    )


async def read_status(session: AsyncSession, tenant_id: uuid.UUID) -> WebhookStatusOut:
    await get_tenant(session, tenant_id)
    return await webhook_settings.read_status(session, tenant_id)


async def rotate(session: AsyncSession, tenant_id: uuid.UUID) -> str:
    await get_tenant(session, tenant_id)
    try:
        secret = await webhook_settings.rotate_secret(session, tenant_id)
    except webhook_settings.WebhookNotConfiguredError as exc:
        raise _conflict(exc) from exc
    _record(session, tenant_id, "webhook.rotate", "Rotated the webhook signing secret")
    await session.commit()
    return secret


async def set_enabled(session: AsyncSession, tenant_id: uuid.UUID, enabled: bool) -> WebhookStatusOut:
    await get_tenant(session, tenant_id)
    try:
        await webhook_settings.set_enabled(session, tenant_id, enabled)
    except (webhook_settings.WebhookNotConfiguredError, webhook_settings.WebhookSecretMissingError) as exc:
        raise _conflict(exc) from exc
    _record(session, tenant_id, "webhook.enable" if enabled else "webhook.disable",
            "Enabled the webhook" if enabled else "Disabled the webhook")  # fmt: skip
    await session.commit()
    return await webhook_settings.read_status(session, tenant_id)


async def remove_secret(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    await get_tenant(session, tenant_id)
    try:
        await webhook_settings.remove_secret(session, tenant_id)
    except webhook_settings.WebhookNotConfiguredError as exc:
        raise _conflict(exc) from exc
    _record(session, tenant_id, "webhook.disable", "Removed the webhook secret and disabled it")
    await session.commit()


async def list_events(session: AsyncSession, tenant_id: uuid.UUID, limit: int) -> list[WebhookEvent]:
    await get_tenant(session, tenant_id)
    return await webhook_settings.list_events(session, tenant_id, limit)
