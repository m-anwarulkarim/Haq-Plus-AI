"""Owner/admin management of a tenant's webhook: secret, on/off switch, URL and recent events."""

import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt
from app.models import ApiKey, Integration, WebhookEvent
from app.schemas.webhook import WebhookStatusOut
from app.services.integration_service import get_integration

SECRET_PREFIX = "whsec_"  # noqa: S105 - a format prefix, not a credential
WEBHOOK_PATH = "/api/v1/webhooks/store/"
RECENT_WINDOW = timedelta(hours=24)
MAX_EVENTS = 100


class WebhookNotConfiguredError(Exception):
    """The tenant has no store connection, so there is nowhere to keep a webhook secret."""


class WebhookSecretMissingError(Exception):
    """Enabling needs a secret; rotate first."""


async def _require(session: AsyncSession, tenant_id: uuid.UUID) -> Integration:
    integration = await get_integration(session, tenant_id)
    if integration is None:
        raise WebhookNotConfiguredError
    return integration


async def _public_key(session: AsyncSession, tenant_id: uuid.UUID) -> str | None:
    return await session.scalar(
        select(ApiKey.public_key)
        .where(ApiKey.tenant_id == tenant_id, ApiKey.is_active.is_(True))
        .order_by(ApiKey.created_at, ApiKey.id)
        .limit(1)
    )


async def read_status(session: AsyncSession, tenant_id: uuid.UUID) -> WebhookStatusOut:
    integration = await get_integration(session, tenant_id)
    public_key = await _public_key(session, tenant_id)
    count, last = (
        await session.execute(
            select(
                func.count().filter(WebhookEvent.received_at >= datetime.now(UTC) - RECENT_WINDOW),
                func.max(WebhookEvent.received_at),
            ).where(WebhookEvent.tenant_id == tenant_id)
        )
    ).one()
    return WebhookStatusOut(
        enabled=bool(integration and integration.webhook_enabled),
        url=f"{WEBHOOK_PATH}{public_key}" if public_key else None,
        has_secret=bool(integration and integration.webhook_secret_encrypted),
        events_last_24h=count,
        last_event_at=last,
    )


async def rotate_secret(session: AsyncSession, tenant_id: uuid.UUID) -> str:
    """New signing secret (returned once, stored encrypted); also enables the webhook."""
    integration = await _require(session, tenant_id)
    secret = SECRET_PREFIX + secrets.token_urlsafe(32)
    integration.webhook_secret_encrypted = encrypt(secret)
    integration.webhook_enabled = True
    await session.commit()
    return secret


async def set_enabled(session: AsyncSession, tenant_id: uuid.UUID, enabled: bool) -> None:
    integration = await _require(session, tenant_id)
    if enabled and not integration.webhook_secret_encrypted:
        raise WebhookSecretMissingError
    integration.webhook_enabled = enabled
    await session.commit()


async def remove_secret(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """Forgets the secret and disables the webhook."""
    integration = await _require(session, tenant_id)
    integration.webhook_secret_encrypted = None
    integration.webhook_enabled = False
    await session.commit()


async def list_events(
    session: AsyncSession, tenant_id: uuid.UUID, limit: int = 50
) -> list[WebhookEvent]:
    limit = max(1, min(limit, MAX_EVENTS))
    rows = await session.scalars(
        select(WebhookEvent)
        .where(WebhookEvent.tenant_id == tenant_id)
        .order_by(WebhookEvent.received_at.desc(), WebhookEvent.id)
        .limit(limit)
    )
    return list(rows)
