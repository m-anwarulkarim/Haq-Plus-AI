"""Multi-tenant Web Push (RFC 8291/8292 VAPID) configuration, subscription, and dispatch."""

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from app.api.deps import (
    SessionDep,
    SettingsDep,
    TenantContext,
    get_admin_tenant,
    get_storefront_tenant,
)
from app.models.push_subscription import PushSubscription
from app.services.web_push import send_web_push

router = APIRouter(prefix="/push", tags=["push"])

SERVICE_WORKER_JS = """/* HaqPlus Multi-Tenant Web Push Service Worker (Call & Order Wakeup) */
self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('push', (event) => {
  if (!event.data) return;
  let data = {};
  try {
    data = event.data.json();
  } catch {
    data = { title: 'নতুন কল এসেছে', body: event.data.text() };
  }

  const title = data.title || '📞 ইনকামিং কল';
  const options = {
    body: data.body || 'কথা বলতে রিসিভ করুন বাটনে ট্যাপ করুন',
    tag: data.tag || 'haqplus-live-call',
    renotify: true,
    requireInteraction: true,
    vibrate: [350, 150, 350, 150, 500, 200, 350],
    data: {
      url: data.url || '/',
      call_id: data.call_id || null,
      role: data.role || 'visitor'
    },
    actions: [
      { action: 'accept', title: '📞 রিসিভ করুন' },
      { action: 'dismiss', title: '✖ কেটে দিন' }
    ]
  };

  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  if (event.action === 'dismiss') return;

  const targetUrl = (event.notification.data && event.notification.data.url) || '/';
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
      const fullTarget = new URL(targetUrl, self.location.origin).href;
      const targetOrigin = new URL(fullTarget).origin;

      for (const client of windowClients) {
        try {
          const cu = new URL(client.url);
          if (cu.origin === targetOrigin && 'navigate' in client) {
            return client.navigate(fullTarget).then((c) => c && c.focus());
          }
        } catch {}
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(fullTarget);
      }
    })
  );
});
"""


class PushConfigResponse(BaseModel):
    enabled: bool
    live_call_enabled: bool
    vapid_public_key: str | None = None


class PushKeysIn(BaseModel):
    p256dh: str = Field(..., min_length=16, max_length=256)
    auth: str = Field(..., min_length=8, max_length=128)


class PushSubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=16, max_length=2048)
    keys: PushKeysIn
    visitor_id: str | None = Field(default=None, max_length=64)


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=16, max_length=2048)


async def _resolve_any_tenant(
    session: SessionDep,
    settings: SettingsDep,
    x_public_key: str | None,
    authorization: str | None,
    x_open_tenant: str | None,
) -> tuple[TenantContext, str]:
    """Authenticate either a store admin (Bearer sk_...) or a storefront visitor (X-Public-Key)."""
    if authorization or x_open_tenant:
        ctx = await get_admin_tenant(session, settings, authorization, x_open_tenant)
        return ctx, "admin"
    if x_public_key:
        ctx = await get_storefront_tenant(session, x_public_key)
        return ctx, "visitor"
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing API key")


def is_vapid_configured(settings: SettingsDep) -> bool:
    return bool((settings.vapid_public_key or "").strip() and (settings.vapid_private_key or "").strip())


@router.get("/haqplus-push-sw.js", include_in_schema=True)
async def download_service_worker() -> Response:
    """Downloadable Service Worker script for external custom storefronts."""
    return Response(
        content=SERVICE_WORKER_JS,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.get("/config", response_model=PushConfigResponse)
async def get_push_config(
    session: SessionDep,
    settings: SettingsDep,
    x_public_key: Annotated[str | None, Header()] = None,
    authorization: Annotated[str | None, Header()] = None,
    x_open_tenant: Annotated[str | None, Header()] = None,
) -> PushConfigResponse:
    """Return Web Push availability and public VAPID key for either storefront or admin."""
    ctx, _ = await _resolve_any_tenant(session, settings, x_public_key, authorization, x_open_tenant)
    configured = is_vapid_configured(settings) and ctx.web_push_enabled and ctx.live_call_enabled
    return PushConfigResponse(
        enabled=configured,
        live_call_enabled=ctx.live_call_enabled,
        vapid_public_key=settings.vapid_public_key.strip() if configured else None,
    )


@router.post("/subscribe", status_code=status.HTTP_200_OK)
async def subscribe_push(
    body: PushSubscribeRequest,
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    x_public_key: Annotated[str | None, Header()] = None,
    authorization: Annotated[str | None, Header()] = None,
    x_open_tenant: Annotated[str | None, Header()] = None,
) -> dict:
    """Register or refresh a browser Web Push subscription for an admin or visitor."""
    ctx, role = await _resolve_any_tenant(session, settings, x_public_key, authorization, x_open_tenant)
    if not ctx.web_push_enabled or not ctx.live_call_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Web Push is disabled for this store")

    endpoint = body.endpoint.strip()
    if not endpoint.startswith("https://"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Push endpoint must use HTTPS")

    vid = (body.visitor_id or "").strip()[:64] or None if role == "visitor" else None
    if role == "visitor" and not vid:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "visitor_id is required for visitor push")

    ua = (request.headers.get("user-agent") or "")[:300] or None
    existing = await session.scalar(select(PushSubscription).where(PushSubscription.endpoint == endpoint))
    now = datetime.now(UTC)
    if existing is not None:
        existing.tenant_id = ctx.tenant_id
        existing.role = role
        existing.visitor_id = vid
        existing.p256dh = body.keys.p256dh.strip()
        existing.auth = body.keys.auth.strip()
        existing.user_agent = ua
        existing.last_used_at = now
    else:
        session.add(
            PushSubscription(
                id=uuid.uuid4(),
                tenant_id=ctx.tenant_id,
                role=role,
                visitor_id=vid,
                endpoint=endpoint,
                p256dh=body.keys.p256dh.strip(),
                auth=body.keys.auth.strip(),
                user_agent=ua,
                last_used_at=now,
            )
        )
    await session.commit()
    return {"ok": True, "role": role}


@router.post("/unsubscribe", status_code=status.HTTP_200_OK)
async def unsubscribe_push(
    body: PushUnsubscribeRequest,
    session: SessionDep,
    settings: SettingsDep,
    x_public_key: Annotated[str | None, Header()] = None,
    authorization: Annotated[str | None, Header()] = None,
    x_open_tenant: Annotated[str | None, Header()] = None,
) -> dict:
    """Remove a browser Web Push subscription (e.g., on admin logout)."""
    ctx, _ = await _resolve_any_tenant(session, settings, x_public_key, authorization, x_open_tenant)
    await session.execute(
        delete(PushSubscription).where(
            PushSubscription.tenant_id == ctx.tenant_id,
            PushSubscription.endpoint == body.endpoint.strip(),
        )
    )
    await session.commit()
    return {"ok": True}


async def dispatch_push_rows(
    session: SessionDep,
    settings: SettingsDep,
    rows: list[PushSubscription],
    payload: dict,
) -> int:
    """Send Web Push concurrently to subscriptions and prune expired 404/410 endpoints."""
    if not rows or not is_vapid_configured(settings):
        return 0

    results = await asyncio.gather(
        *(
            send_web_push(
                endpoint=r.endpoint,
                p256dh=r.p256dh,
                auth=r.auth,
                payload=payload,
                vapid_public_key=settings.vapid_public_key,
                vapid_private_key=settings.vapid_private_key,
                vapid_subject=settings.vapid_subject,
                ttl=60,
            )
            for r in rows
        ),
        return_exceptions=True,
    )

    gone_ids: list[uuid.UUID] = []
    sent_count = 0
    now = datetime.now(UTC)
    for row, res in zip(rows, results, strict=False):
        if res == "sent":
            sent_count += 1
            row.last_used_at = now
        elif res == "gone":
            gone_ids.append(row.id)

    if gone_ids:
        await session.execute(delete(PushSubscription).where(PushSubscription.id.in_(gone_ids)))
    await session.commit()
    return sent_count
