"""Inbound store webhooks: tenant lookup, signature check, idempotency and dispatch.

Everything that can fail authentication answers the same way (`WebhookUnauthorizedError`), so a
caller cannot tell an unknown key from a suspended tenant, a disabled webhook or a bad signature.
"""

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import decrypt
from app.core.rate_limit import get_webhook_limiter
from app.core.security import PUBLIC_KEY_PREFIX
from app.integrations import webhook_signing
from app.models import ApiKey, Integration, Tenant, WebhookEvent
from app.services.webhook_handlers import HANDLERS, EventContext, HandlerResult, WebhookPayloadError

logger = logging.getLogger(__name__)

MAX_EVENT_ID_CHARS = 200
MAX_ERROR_CHARS = 500
MAX_EVENT_TYPE_CHARS = 100


class WebhookUnauthorizedError(Exception):
    """Unknown/inactive key, suspended tenant, disabled webhook, stale timestamp or bad signature."""


class WebhookRateLimitedError(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__("rate limited")
        self.retry_after = retry_after


class WebhookInvalidError(Exception):
    """Malformed request: mapped to 422."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class WebhookRequest:
    public_key: str
    body: bytes
    signature: str | None
    timestamp: str | None
    event_id: str | None


async def _resolve(session: AsyncSession, public_key: str) -> tuple[Tenant, Integration]:
    if not public_key.startswith(PUBLIC_KEY_PREFIX):
        raise WebhookUnauthorizedError
    row = (
        await session.execute(
            select(Tenant, Integration)
            .join(ApiKey, ApiKey.tenant_id == Tenant.id)
            .join(Integration, Integration.tenant_id == Tenant.id)
            .where(
                ApiKey.public_key == public_key,
                ApiKey.is_active.is_(True),
                Tenant.is_active.is_(True),
                Integration.webhook_enabled.is_(True),
                Integration.webhook_secret_encrypted.is_not(None),
            )
        )
    ).first()
    if row is None:
        raise WebhookUnauthorizedError
    return row[0], row[1]


def _check_signature(integration: Integration, request: WebhookRequest, now: float) -> None:
    if not request.signature or not request.timestamp:
        raise WebhookUnauthorizedError
    try:
        sent_at = int(request.timestamp)
    except ValueError as exc:
        raise WebhookUnauthorizedError from exc
    if abs(now - sent_at) > get_settings().webhook_max_skew_seconds:
        raise WebhookUnauthorizedError
    secret = decrypt(integration.webhook_secret_encrypted or "")
    if not webhook_signing.verify(secret, request.timestamp, request.body, request.signature):
        raise WebhookUnauthorizedError


def _parse_envelope(request: WebhookRequest) -> tuple[str, Any]:
    event_id = (request.event_id or "").strip()
    if not event_id or len(event_id) > MAX_EVENT_ID_CHARS or not event_id.isprintable():
        raise WebhookInvalidError(f"{webhook_signing.EVENT_ID_HEADER} header is required")
    try:
        envelope = json.loads(request.body)
    except ValueError as exc:
        raise WebhookInvalidError("Body is not valid JSON") from exc
    if not isinstance(envelope, dict) or not isinstance(envelope.get("event"), str):
        raise WebhookInvalidError('Body must be an object with an "event" string')
    body_event_id = envelope.get("event_id")
    if body_event_id is not None and str(body_event_id) != event_id:
        raise WebhookInvalidError("event_id in the body does not match the event id header")
    return envelope["event"][:MAX_EVENT_TYPE_CHARS], envelope.get("data")


async def _claim(
    session: AsyncSession, tenant_id: Any, event_id: str, event_type: str, payload_hash: str
) -> WebhookEvent | None:
    """The event row for this delivery, or None when it is a duplicate of a finished event.

    The unique (tenant, event id) index makes concurrent deliveries of one event wait for each
    other; a previously FAILED event may be delivered again and is reprocessed.
    """
    claimed = await session.scalar(
        insert(WebhookEvent)
        .values(
            tenant_id=tenant_id,
            event_id=event_id,
            event_type=event_type,
            status="processed",
            payload_hash=payload_hash,
        )
        .on_conflict_do_nothing(index_elements=["tenant_id", "event_id"])
        .returning(WebhookEvent.id)
    )
    row = await session.scalar(
        select(WebhookEvent)
        .where(WebhookEvent.tenant_id == tenant_id, WebhookEvent.event_id == event_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row is None or (claimed is None and row.status != "failed"):
        return None
    row.event_type, row.payload_hash, row.error = event_type, payload_hash, None
    return row


async def _finish(session: AsyncSession, event: WebhookEvent, status: str, error: str | None) -> None:
    event.status = status
    event.error = error[:MAX_ERROR_CHARS] if error else None
    await session.commit()


async def _record_failure(
    session: AsyncSession, request: WebhookRequest, tenant_id: Any, event_type: str, message: str
) -> None:
    """Persists a 'failed' row for a malformed delivery whose event id is usable."""
    event_id = (request.event_id or "").strip()
    if not event_id or len(event_id) > MAX_EVENT_ID_CHARS or not event_id.isprintable():
        return
    payload_hash = hashlib.sha256(request.body).hexdigest()
    event = await _claim(session, tenant_id, event_id, event_type, payload_hash)
    if event is not None:
        await _finish(session, event, "failed", message)


async def receive(session: AsyncSession, request: WebhookRequest, *, now: float | None = None) -> str:
    """Handles one delivery; returns 'processed', 'ignored' or 'duplicate'."""
    tenant, integration = await _resolve(session, request.public_key)
    retry_after = get_webhook_limiter().retry_after(str(tenant.id))
    if retry_after is not None:
        raise WebhookRateLimitedError(retry_after)
    _check_signature(integration, request, now if now is not None else time.time())
    tenant_id = tenant.id

    try:
        event_type, data = _parse_envelope(request)
    except WebhookInvalidError as exc:
        await _record_failure(session, request, tenant_id, "unknown", exc.message)
        raise

    payload_hash = hashlib.sha256(request.body).hexdigest()
    event = await _claim(session, tenant_id, request.event_id or "", event_type, payload_hash)
    if event is None:
        await session.rollback()
        return "duplicate"

    handler = HANDLERS.get(event_type)
    if handler is None:
        await _finish(session, event, "ignored", "Unknown event type")
        return "ignored"

    ctx = EventContext(session=session, tenant_id=tenant_id, integration=integration, data=data)
    try:
        async with session.begin_nested():
            result: HandlerResult = await handler(ctx)
    except WebhookPayloadError as exc:
        await _finish(session, event, "failed", str(exc))
        raise WebhookInvalidError(str(exc)) from exc
    except Exception:
        logger.exception("Webhook event %s (%s) crashed", request.event_id, event_type)
        await session.rollback()
        await _record_failure(session, request, tenant_id, event_type, "Internal error")
        raise
    await _finish(session, event, result.status, result.note)
    return result.status
