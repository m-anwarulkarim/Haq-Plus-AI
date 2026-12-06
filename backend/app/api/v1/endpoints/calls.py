"""Multi-tenant Website-to-Admin & Admin-to-Visitor LiveKit voice calling + Web Push wakeup."""

import json
import time
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urlparse, urlunparse

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select, update

from app.api.deps import (
    AdminTenant,
    SessionDep,
    SettingsDep,
    StorefrontTenant,
    check_live_call_enabled,
    enforce_storefront_rate_limit,
)
from app.api.v1.endpoints.push import dispatch_push_rows, is_vapid_configured
from app.models.call_session import CallSession
from app.models.push_subscription import PushSubscription
from app.services.livekit_token import create_livekit_token

router = APIRouter(prefix="/calls", tags=["calls"])

RINGING_TIMEOUT_SECONDS = 45
CALLER_HEARTBEAT_TIMEOUT_SECONDS = 10
ACTIVE_CALL_STALE_SECONDS = 25
ADMIN_ONLINE_WINDOW_SECONDS = 20
VISITOR_ONLINE_WINDOW_SECONDS = 15

# Per-tenant in-memory admin heartbeat timestamp (updated whenever /calls/incoming is polled)
_admin_last_seen: dict[uuid.UUID, float] = {}
# Per-call participant heartbeat timestamp
_caller_last_seen: dict[uuid.UUID, float] = {}
# Calls woken via Web Push (allowed full RINGING_TIMEOUT_SECONDS while device wakes up)
_push_woken_calls: set[uuid.UUID] = set()
# Per-(tenant_id, visitor_id) storefront presence heartbeat + latest page URL
_visitor_last_seen: dict[tuple[uuid.UUID, str], float] = {}
_visitor_last_page: dict[tuple[uuid.UUID, str], str] = {}


def _is_admin_online(tenant_id: uuid.UUID) -> bool:
    last = _admin_last_seen.get(tenant_id, 0.0)
    return (time.monotonic() - last) <= ADMIN_ONLINE_WINDOW_SECONDS


def _is_visitor_online(tenant_id: uuid.UUID, visitor_id: str | None) -> bool:
    if not visitor_id:
        return False
    last = _visitor_last_seen.get((tenant_id, visitor_id), 0.0)
    return (time.monotonic() - last) <= VISITOR_ONLINE_WINDOW_SECONDS


def _append_query_param(base_url: str | None, key: str, value: str, fallback_path: str = "/") -> str:
    if not base_url:
        return f"{fallback_path}?{urlencode({key: value})}"
    try:
        p = urlparse(base_url)
        if p.scheme in ("http", "https") and p.netloc:
            q = f"{p.query}&{urlencode({key: value})}" if p.query else urlencode({key: value})
            return urlunparse((p.scheme, p.netloc, p.path or "/", "", q, ""))
    except Exception:
        pass
    return f"{fallback_path}?{urlencode({key: value})}"


class StartCallRequest(BaseModel):
    caller_name: str | None = Field(default=None, max_length=120)
    caller_phone: str | None = Field(default=None, max_length=40)
    caller_page_url: str | None = Field(default=None, max_length=500)
    caller_orders_count: int = Field(default=0, ge=0, le=100000)
    visitor_id: str | None = Field(default=None, max_length=64)


class StartCallResponse(BaseModel):
    call_id: uuid.UUID
    room_name: str
    livekit_url: str
    token: str
    status: str
    queue_position: int
    admin_online: bool


class CallbackStartRequest(BaseModel):
    visitor_id: str = Field(..., min_length=6, max_length=64)
    caller_name: str | None = Field(default=None, max_length=120)
    caller_phone: str | None = Field(default=None, max_length=40)
    caller_page_url: str | None = Field(default=None, max_length=500)
    admin_name: str | None = Field(default="কাস্টমার সাপোর্ট", max_length=120)


class CallbackStartResponse(BaseModel):
    call_id: uuid.UUID
    room_name: str
    livekit_url: str
    token: str
    status: str
    via_push: bool = False


class VisitorActionRequest(BaseModel):
    visitor_id: str | None = Field(default=None, max_length=64)


class CallSessionOut(BaseModel):
    call_id: uuid.UUID
    room_name: str
    caller_name: str | None = None
    caller_phone: str | None = None
    caller_page_url: str | None = None
    caller_orders_count: int = 0
    visitor_id: str | None = None
    visitor_online: bool = False
    visitor_has_push: bool = False
    direction: str = "inbound"
    status: str
    answered_by: str | None = None
    created_at: datetime
    answered_at: datetime | None = None
    ended_at: datetime | None = None
    duration_sec: int = 0


class VisitorPollResponse(BaseModel):
    live_call_enabled: bool = True
    web_push_enabled: bool = False
    vapid_public_key: str | None = None
    incoming_call: CallSessionOut | None = None


class AcceptCallRequest(BaseModel):
    admin_name: str | None = Field(default="Store Admin", max_length=120)


class AcceptCallResponse(BaseModel):
    call_id: uuid.UUID
    room_name: str
    livekit_url: str
    token: str
    caller_name: str | None = None
    caller_phone: str | None = None
    caller_page_url: str | None = None
    caller_orders_count: int = 0


class IncomingCallsResponse(BaseModel):
    livekit_configured: bool
    live_call_enabled: bool = True
    web_push_enabled: bool = False
    vapid_public_key: str | None = None
    admin_online: bool
    ringing: list[CallSessionOut]
    recent: list[CallSessionOut]


def _require_livekit(settings: SettingsDep) -> tuple[str, str, str]:
    url = (settings.livekit_url or "").strip()
    key = (settings.livekit_api_key or "").strip()
    secret = (settings.livekit_api_secret or "").strip()
    if not url or not key or not secret:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Live voice calling is not configured on this server yet.",
        )
    return url, key, secret


async def _expire_stale_calls(session: SessionDep, tenant_id: uuid.UUID) -> None:
    now_dt = datetime.now(UTC)
    now_mono = time.monotonic()
    cutoff = now_dt - timedelta(seconds=RINGING_TIMEOUT_SECONDS)

    open_rows = (
        await session.scalars(
            select(CallSession).where(
                CallSession.tenant_id == tenant_id,
                CallSession.status.in_(["calling", "ringing", "active"]),
            )
        )
    ).all()

    for r in open_rows:
        last_caller = _caller_last_seen.get(r.id)
        if r.status in ("calling", "ringing"):
            if r.direction == "outbound":
                visitor_alive = _is_visitor_online(tenant_id, r.visitor_id) or (r.id in _push_woken_calls)
                if r.created_at < cutoff or not visitor_alive:
                    r.status = "missed"
                    r.ended_at = now_dt
                    _caller_last_seen.pop(r.id, None)
                    _push_woken_calls.discard(r.id)
            else:
                caller_gone = (
                    last_caller is not None
                    and (now_mono - last_caller) > CALLER_HEARTBEAT_TIMEOUT_SECONDS
                )
                age_sec = (now_dt - r.created_at).total_seconds()
                if (
                    r.created_at < cutoff
                    or caller_gone
                    or (last_caller is None and age_sec > CALLER_HEARTBEAT_TIMEOUT_SECONDS)
                ):
                    r.status = "missed"
                    r.ended_at = now_dt
                    _caller_last_seen.pop(r.id, None)
                    _push_woken_calls.discard(r.id)
        elif r.status == "active":
            ans_age = (now_dt - (r.answered_at or r.created_at)).total_seconds()
            caller_gone_active = (
                (last_caller is not None and (now_mono - last_caller) > ACTIVE_CALL_STALE_SECONDS)
                or (last_caller is None and ans_age > ACTIVE_CALL_STALE_SECONDS)
            )
            if caller_gone_active:
                r.status = "ended"
                r.ended_at = now_dt
                if r.answered_at:
                    r.duration_sec = max(0, int((now_dt - r.answered_at).total_seconds()))
                _caller_last_seen.pop(r.id, None)
                _push_woken_calls.discard(r.id)


def _to_out(row: CallSession, *, pushed_visitors: set[str] | None = None) -> CallSessionOut:
    vid = row.visitor_id
    return CallSessionOut(
        call_id=row.id,
        room_name=row.room_name,
        caller_name=row.caller_name,
        caller_phone=row.caller_phone,
        caller_page_url=_visitor_last_page.get((row.tenant_id, vid), row.caller_page_url)
        if vid
        else row.caller_page_url,
        caller_orders_count=row.caller_orders_count,
        visitor_id=vid,
        visitor_online=_is_visitor_online(row.tenant_id, vid),
        visitor_has_push=bool(vid and pushed_visitors and vid in pushed_visitors),
        direction=row.direction or "inbound",
        status=row.status,
        answered_by=row.answered_by,
        created_at=row.created_at,
        answered_at=row.answered_at,
        ended_at=row.ended_at,
        duration_sec=row.duration_sec,
    )


@router.post("/start", response_model=StartCallResponse, status_code=status.HTTP_201_CREATED)
async def start_call(
    body: StartCallRequest,
    ctx: StorefrontTenant,
    session: SessionDep,
    settings: SettingsDep,
    _: None = Depends(enforce_storefront_rate_limit),
) -> StartCallResponse:
    """Customer initiates a live voice call from the storefront (X-Public-Key)."""
    check_live_call_enabled(ctx)
    lk_url, lk_key, lk_secret = _require_livekit(settings)
    await _expire_stale_calls(session, ctx.tenant_id)

    call_id = uuid.uuid4()
    room_name = f"hp-{ctx.tenant_id.hex[:8]}-{call_id.hex[:10]}"
    caller_name = (body.caller_name or "").strip() or "ওয়েবসাইট ভিজিটর"
    caller_phone = (body.caller_phone or "").strip() or None
    caller_page = (body.caller_page_url or "").strip() or None
    visitor_id = (body.visitor_id or "").strip()[:64] or None

    if visitor_id:
        _visitor_last_seen[(ctx.tenant_id, visitor_id)] = time.monotonic()
        if caller_page:
            _visitor_last_page[(ctx.tenant_id, visitor_id)] = caller_page

    admin_online = _is_admin_online(ctx.tenant_id)
    admin_push_rows: list[PushSubscription] = []
    if ctx.web_push_enabled and is_vapid_configured(settings):
        admin_push_rows = list(
            (
                await session.scalars(
                    select(PushSubscription).where(
                        PushSubscription.tenant_id == ctx.tenant_id,
                        PushSubscription.role == "admin",
                    )
                )
            ).all()
        )

    if not admin_online and not admin_push_rows:
        missed_call = CallSession(
            id=call_id,
            tenant_id=ctx.tenant_id,
            room_name=room_name,
            caller_name=caller_name,
            caller_phone=caller_phone,
            caller_page_url=caller_page,
            caller_orders_count=body.caller_orders_count,
            visitor_id=visitor_id,
            direction="inbound",
            status="missed",
            ended_at=datetime.now(UTC),
        )
        session.add(missed_call)
        await session.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ADMIN_OFFLINE")

    active_existing = await session.scalar(
        select(CallSession).where(
            CallSession.tenant_id == ctx.tenant_id,
            CallSession.status == "active",
        )
    )
    if active_existing is not None:
        busy_call = CallSession(
            id=call_id,
            tenant_id=ctx.tenant_id,
            room_name=room_name,
            caller_name=caller_name,
            caller_phone=caller_phone,
            caller_page_url=caller_page,
            caller_orders_count=body.caller_orders_count,
            visitor_id=visitor_id,
            direction="inbound",
            status="missed",
            ended_at=datetime.now(UTC),
        )
        session.add(busy_call)
        await session.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "ADMIN_BUSY")

    pending_rows = (
        await session.scalars(
            select(CallSession).where(
                CallSession.tenant_id == ctx.tenant_id,
                CallSession.direction == "inbound",
                CallSession.status.in_(["calling", "ringing"]),
            )
        )
    ).all()

    call = CallSession(
        id=call_id,
        tenant_id=ctx.tenant_id,
        room_name=room_name,
        caller_name=caller_name,
        caller_phone=caller_phone,
        caller_page_url=caller_page,
        caller_orders_count=body.caller_orders_count,
        visitor_id=visitor_id,
        direction="inbound",
        status="calling",
    )
    session.add(call)
    await session.commit()
    _caller_last_seen[call_id] = time.monotonic()

    # Wake up any subscribed admin browsers/phones immediately via Web Push
    if admin_push_rows:
        sent = await dispatch_push_rows(
            session,
            settings,
            admin_push_rows,
            {
                "title": f"📞 ইনকামিং কল: {caller_name}",
                "body": f"{caller_phone or 'ওয়েবসাইট ভিজিটর'} — রিসিভ করতে ট্যাপ করুন",
                "tag": f"haqplus-call-{call_id}",
                "call_id": str(call_id),
                "role": "admin",
                "url": f"/admin?accept_call={call_id}",
            },
        )
        if sent > 0 and not admin_online:
            call.status = "ringing"
            await session.commit()
        elif sent == 0 and not admin_online:
            call.status = "missed"
            call.ended_at = datetime.now(UTC)
            _caller_last_seen.pop(call_id, None)
            await session.commit()
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ADMIN_OFFLINE")

    token = create_livekit_token(
        api_key=lk_key,
        api_secret=lk_secret,
        identity=f"customer-{call_id.hex[:8]}",
        room=room_name,
        name=caller_name,
        metadata=json.dumps({"role": "customer", "phone": caller_phone or ""}),
    )

    return StartCallResponse(
        call_id=call_id,
        room_name=room_name,
        livekit_url=lk_url,
        token=token,
        status=call.status,
        queue_position=len(pending_rows) + 1,
        admin_online=True,
    )


@router.get("/visitor/poll", response_model=VisitorPollResponse)
async def poll_visitor_callbacks(
    ctx: StorefrontTenant,
    session: SessionDep,
    settings: SettingsDep,
    visitor_id: str = Query(..., min_length=6, max_length=64),
    page_url: str | None = Query(default=None, max_length=500),
    _: None = Depends(enforce_storefront_rate_limit),
) -> VisitorPollResponse:
    """Storefront visitor heartbeat + checks if admin initiated a live callback."""
    push_ready = is_vapid_configured(settings) and ctx.web_push_enabled and ctx.live_call_enabled
    if not ctx.live_call_enabled:
        return VisitorPollResponse(
            live_call_enabled=False,
            web_push_enabled=False,
            vapid_public_key=None,
            incoming_call=None,
        )

    vid = visitor_id.strip()[:64]
    _visitor_last_seen[(ctx.tenant_id, vid)] = time.monotonic()
    if page_url:
        _visitor_last_page[(ctx.tenant_id, vid)] = page_url.strip()[:500]

    await _expire_stale_calls(session, ctx.tenant_id)

    outbound = await session.scalar(
        select(CallSession)
        .where(
            CallSession.tenant_id == ctx.tenant_id,
            CallSession.visitor_id == vid,
            CallSession.direction == "outbound",
            CallSession.status.in_(["calling", "ringing"]),
        )
        .order_by(desc(CallSession.created_at))
    )
    if outbound is not None and outbound.status == "calling":
        outbound.status = "ringing"
    await session.commit()

    return VisitorPollResponse(
        live_call_enabled=True,
        web_push_enabled=push_ready,
        vapid_public_key=settings.vapid_public_key.strip() if push_ready else None,
        incoming_call=_to_out(outbound) if outbound else None,
    )


@router.post("/visitor/{call_id}/accept", response_model=AcceptCallResponse)
async def visitor_accept_callback(
    call_id: uuid.UUID,
    body: VisitorActionRequest,
    ctx: StorefrontTenant,
    session: SessionDep,
    settings: SettingsDep,
    _: None = Depends(enforce_storefront_rate_limit),
) -> AcceptCallResponse:
    """Storefront visitor accepts an incoming callback (either live tab or woken via Web Push)."""
    check_live_call_enabled(ctx)
    lk_url, lk_key, lk_secret = _require_livekit(settings)
    vid = (body.visitor_id or "").strip()[:64] or None
    if vid:
        _visitor_last_seen[(ctx.tenant_id, vid)] = time.monotonic()

    stmt = select(CallSession).where(
        CallSession.id == call_id,
        CallSession.tenant_id == ctx.tenant_id,
        CallSession.direction == "outbound",
    )
    if vid:
        stmt = stmt.where(CallSession.visitor_id == vid)

    row = await session.scalar(stmt)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    if row.status not in ("calling", "ringing", "active"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Call is already {row.status}")

    if row.status in ("calling", "ringing"):
        row.status = "active"
        row.answered_at = datetime.now(UTC)
    _caller_last_seen[call_id] = time.monotonic()
    _push_woken_calls.discard(call_id)
    await session.commit()

    cname = row.caller_name or "ওয়েবসাইট ভিজিটর"
    token = create_livekit_token(
        api_key=lk_key,
        api_secret=lk_secret,
        identity=f"customer-{call_id.hex[:8]}",
        room=row.room_name,
        name=cname,
        metadata=json.dumps({"role": "customer", "phone": row.caller_phone or ""}),
    )

    return AcceptCallResponse(
        call_id=row.id,
        room_name=row.room_name,
        livekit_url=lk_url,
        token=token,
        caller_name=row.caller_name,
        caller_phone=row.caller_phone,
        caller_page_url=row.caller_page_url,
        caller_orders_count=row.caller_orders_count,
    )


@router.post("/visitor/{call_id}/reject", response_model=CallSessionOut)
async def visitor_reject_callback(
    call_id: uuid.UUID,
    body: VisitorActionRequest,
    ctx: StorefrontTenant,
    session: SessionDep,
    _: None = Depends(enforce_storefront_rate_limit),
) -> CallSessionOut:
    """Storefront visitor declines an incoming callback from the store admin."""
    vid = (body.visitor_id or "").strip()[:64] or None
    stmt = select(CallSession).where(
        CallSession.id == call_id,
        CallSession.tenant_id == ctx.tenant_id,
        CallSession.direction == "outbound",
    )
    if vid:
        stmt = stmt.where(CallSession.visitor_id == vid)

    row = await session.scalar(stmt)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    if row.status in ("calling", "ringing"):
        row.status = "rejected"
        row.ended_at = datetime.now(UTC)
    _caller_last_seen.pop(call_id, None)
    _push_woken_calls.discard(call_id)
    await session.commit()
    return _to_out(row)


@router.post("/callback", response_model=CallbackStartResponse, status_code=status.HTTP_201_CREATED)
async def admin_start_callback(
    body: CallbackStartRequest,
    ctx: AdminTenant,
    session: SessionDep,
    settings: SettingsDep,
) -> CallbackStartResponse:
    """Admin initiates a live WebRTC callback to an online OR Web-Push-subscribed visitor."""
    check_live_call_enabled(ctx)
    _admin_last_seen[ctx.tenant_id] = time.monotonic()
    lk_url, lk_key, lk_secret = _require_livekit(settings)
    await _expire_stale_calls(session, ctx.tenant_id)

    vid = body.visitor_id.strip()[:64]
    visitor_online = _is_visitor_online(ctx.tenant_id, vid)
    visitor_push_rows: list[PushSubscription] = []
    if ctx.web_push_enabled and is_vapid_configured(settings):
        visitor_push_rows = list(
            (
                await session.scalars(
                    select(PushSubscription).where(
                        PushSubscription.tenant_id == ctx.tenant_id,
                        PushSubscription.role == "visitor",
                        PushSubscription.visitor_id == vid,
                    )
                )
            ).all()
        )

    if not visitor_online and not visitor_push_rows:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "VISITOR_OFFLINE")

    open_existing = await session.scalar(
        select(CallSession).where(
            CallSession.tenant_id == ctx.tenant_id,
            CallSession.status.in_(["calling", "ringing", "active"]),
        )
    )
    if open_existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "CALL_ALREADY_IN_PROGRESS")

    call_id = uuid.uuid4()
    room_name = f"hp-{ctx.tenant_id.hex[:8]}-{call_id.hex[:10]}"
    caller_name = (body.caller_name or "").strip() or "ওয়েবসাইট ভিজিটর"
    caller_phone = (body.caller_phone or "").strip() or None
    page_url = _visitor_last_page.get((ctx.tenant_id, vid)) or (body.caller_page_url or "").strip() or None
    admin_name = (body.admin_name or "").strip() or ctx.tenant_name or "কাস্টমার সাপোর্ট"
    store_label = ctx.tenant_name or admin_name

    call = CallSession(
        id=call_id,
        tenant_id=ctx.tenant_id,
        room_name=room_name,
        caller_name=caller_name,
        caller_phone=caller_phone,
        caller_page_url=page_url,
        visitor_id=vid,
        direction="outbound",
        status="calling",
        answered_by=admin_name,
    )
    session.add(call)
    await session.commit()
    _caller_last_seen[call_id] = time.monotonic()

    via_push = False
    if visitor_push_rows:
        target_url = _append_query_param(page_url, "accept_call", str(call_id), "/")
        sent = await dispatch_push_rows(
            session,
            settings,
            visitor_push_rows,
            {
                "title": f"📞 {store_label} থেকে কল আসছে",
                "body": "কথা বলতে রিসিভ করুন বাটনে ট্যাপ করুন",
                "tag": f"haqplus-cb-{call_id}",
                "call_id": str(call_id),
                "role": "visitor",
                "url": target_url,
            },
        )
        if sent > 0:
            via_push = True
            _push_woken_calls.add(call_id)
            if not visitor_online:
                call.status = "ringing"
                await session.commit()
        elif not visitor_online:
            call.status = "missed"
            call.ended_at = datetime.now(UTC)
            _caller_last_seen.pop(call_id, None)
            await session.commit()
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "VISITOR_OFFLINE")

    token = create_livekit_token(
        api_key=lk_key,
        api_secret=lk_secret,
        identity=f"admin-{uuid.uuid4().hex[:8]}",
        room=room_name,
        name=admin_name,
        metadata=json.dumps({"role": "admin"}),
    )

    return CallbackStartResponse(
        call_id=call_id,
        room_name=room_name,
        livekit_url=lk_url,
        token=token,
        status=call.status,
        via_push=via_push,
    )


@router.get("/{call_id}/status", response_model=CallSessionOut)
async def get_call_status(
    call_id: uuid.UUID,
    ctx: StorefrontTenant,
    session: SessionDep,
    _: None = Depends(enforce_storefront_rate_limit),
) -> CallSessionOut:
    """Customer polls call status (calling -> ringing -> active / rejected / missed / ended)."""
    await _expire_stale_calls(session, ctx.tenant_id)
    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    if row.status in ("calling", "ringing", "active"):
        _caller_last_seen[call_id] = time.monotonic()
        if row.visitor_id:
            _visitor_last_seen[(ctx.tenant_id, row.visitor_id)] = time.monotonic()
    await session.commit()
    return _to_out(row)


@router.post("/{call_id}/cancel", response_model=CallSessionOut)
async def cancel_call(
    call_id: uuid.UUID,
    ctx: StorefrontTenant,
    session: SessionDep,
    _: None = Depends(enforce_storefront_rate_limit),
) -> CallSessionOut:
    """Customer cancels or hangs up an active/ringing call."""
    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")

    now = datetime.now(UTC)
    if row.status in ("calling", "ringing"):
        row.status = "missed" if row.direction != "outbound" else "rejected"
        row.ended_at = now
    elif row.status == "active":
        row.status = "ended"
        row.ended_at = now
        if row.answered_at:
            row.duration_sec = max(0, int((now - row.answered_at).total_seconds()))
    _caller_last_seen.pop(call_id, None)
    _push_woken_calls.discard(call_id)
    await session.commit()
    return _to_out(row)


@router.get("/incoming", response_model=IncomingCallsResponse)
async def list_incoming_calls(
    ctx: AdminTenant,
    session: SessionDep,
    settings: SettingsDep,
) -> IncomingCallsResponse:
    """Admin polls incoming calls and marks this tenant's admin presence online."""
    push_ready = is_vapid_configured(settings) and ctx.web_push_enabled and ctx.live_call_enabled
    if not ctx.live_call_enabled:
        return IncomingCallsResponse(
            livekit_configured=False,
            live_call_enabled=False,
            web_push_enabled=False,
            vapid_public_key=None,
            admin_online=False,
            ringing=[],
            recent=[],
        )

    _admin_last_seen[ctx.tenant_id] = time.monotonic()
    await _expire_stale_calls(session, ctx.tenant_id)

    await session.execute(
        update(CallSession)
        .where(
            CallSession.tenant_id == ctx.tenant_id,
            CallSession.direction == "inbound",
            CallSession.status == "calling",
        )
        .values(status="ringing")
    )
    await session.commit()

    ringing = (
        await session.scalars(
            select(CallSession)
            .where(
                CallSession.tenant_id == ctx.tenant_id,
                CallSession.direction == "inbound",
                CallSession.status == "ringing",
            )
            .order_by(CallSession.created_at.asc())
            .limit(10)
        )
    ).all()

    recent = (
        await session.scalars(
            select(CallSession)
            .where(CallSession.tenant_id == ctx.tenant_id)
            .order_by(desc(CallSession.created_at))
            .limit(25)
        )
    ).all()

    pushed_visitors: set[str] = set()
    if push_ready:
        vids = {r.visitor_id for r in recent if r.visitor_id}
        if vids:
            pushed_visitors = set(
                (
                    await session.scalars(
                        select(PushSubscription.visitor_id).where(
                            PushSubscription.tenant_id == ctx.tenant_id,
                            PushSubscription.role == "visitor",
                            PushSubscription.visitor_id.in_(vids),
                        )
                    )
                ).all()
            )

    configured = bool(
        (settings.livekit_url or "").strip()
        and (settings.livekit_api_key or "").strip()
        and (settings.livekit_api_secret or "").strip()
    )
    return IncomingCallsResponse(
        livekit_configured=configured,
        live_call_enabled=True,
        web_push_enabled=push_ready,
        vapid_public_key=settings.vapid_public_key.strip() if push_ready else None,
        admin_online=True,
        ringing=[_to_out(r, pushed_visitors=pushed_visitors) for r in ringing],
        recent=[_to_out(r, pushed_visitors=pushed_visitors) for r in recent],
    )


@router.post("/{call_id}/accept", response_model=AcceptCallResponse)
async def accept_call(
    call_id: uuid.UUID,
    body: AcceptCallRequest,
    ctx: AdminTenant,
    session: SessionDep,
    settings: SettingsDep,
) -> AcceptCallResponse:
    """Admin accepts an incoming ringing call and receives a LiveKit room token."""
    check_live_call_enabled(ctx)
    _admin_last_seen[ctx.tenant_id] = time.monotonic()
    lk_url, lk_key, lk_secret = _require_livekit(settings)
    await _expire_stale_calls(session, ctx.tenant_id)

    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    if row.status not in ("calling", "ringing", "active"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Call is already {row.status}")

    admin_name = (body.admin_name or "").strip() or "Store Admin"
    if row.status in ("calling", "ringing"):
        row.status = "active"
        row.answered_at = datetime.now(UTC)
        row.answered_by = admin_name
    await session.commit()

    token = create_livekit_token(
        api_key=lk_key,
        api_secret=lk_secret,
        identity=f"admin-{uuid.uuid4().hex[:8]}",
        room=row.room_name,
        name=admin_name,
        metadata=json.dumps({"role": "admin"}),
    )

    return AcceptCallResponse(
        call_id=row.id,
        room_name=row.room_name,
        livekit_url=lk_url,
        token=token,
        caller_name=row.caller_name,
        caller_phone=row.caller_phone,
        caller_page_url=row.caller_page_url,
        caller_orders_count=row.caller_orders_count,
    )


@router.post("/{call_id}/reject", response_model=CallSessionOut)
async def reject_call(
    call_id: uuid.UUID,
    ctx: AdminTenant,
    session: SessionDep,
) -> CallSessionOut:
    """Admin declines a ringing call."""
    _admin_last_seen[ctx.tenant_id] = time.monotonic()
    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    if row.status in ("calling", "ringing"):
        row.status = "rejected"
        row.ended_at = datetime.now(UTC)
    _caller_last_seen.pop(call_id, None)
    _push_woken_calls.discard(call_id)
    await session.commit()
    return _to_out(row)


@router.post("/{call_id}/end", response_model=CallSessionOut)
async def end_call(
    call_id: uuid.UUID,
    ctx: AdminTenant,
    session: SessionDep,
) -> CallSessionOut:
    """Admin ends an active or outbound ringing call."""
    _admin_last_seen[ctx.tenant_id] = time.monotonic()
    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    now = datetime.now(UTC)
    if row.status in ("calling", "ringing", "active"):
        if row.status == "active":
            row.status = "ended"
        else:
            row.status = "missed" if row.direction == "outbound" else "rejected"
        row.ended_at = now
        if row.answered_at:
            row.duration_sec = max(0, int((now - row.answered_at).total_seconds()))
    _caller_last_seen.pop(call_id, None)
    _push_woken_calls.discard(call_id)
    await session.commit()
    return _to_out(row)
