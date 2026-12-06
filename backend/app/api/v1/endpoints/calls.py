"""Multi-tenant Website-to-Admin LiveKit voice calling endpoints with real admin presence."""

import json
import time
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select, update

from app.api.deps import (
    AdminTenant,
    SessionDep,
    SettingsDep,
    StorefrontTenant,
    enforce_storefront_rate_limit,
)
from app.models.call_session import CallSession
from app.services.livekit_token import create_livekit_token

router = APIRouter(prefix="/calls", tags=["calls"])

RINGING_TIMEOUT_SECONDS = 45
CALLER_HEARTBEAT_TIMEOUT_SECONDS = 9
ACTIVE_CALL_STALE_SECONDS = 25
ADMIN_ONLINE_WINDOW_SECONDS = 20

# Per-tenant in-memory admin heartbeat timestamp (updated whenever /calls/incoming is polled)
_admin_last_seen: dict[uuid.UUID, float] = {}
# Per-call caller heartbeat timestamp (updated on /calls/start and /calls/{id}/status)
_caller_last_seen: dict[uuid.UUID, float] = {}


def _is_admin_online(tenant_id: uuid.UUID) -> bool:
    last = _admin_last_seen.get(tenant_id, 0.0)
    return (time.monotonic() - last) <= ADMIN_ONLINE_WINDOW_SECONDS


class StartCallRequest(BaseModel):
    caller_name: str | None = Field(default=None, max_length=120)
    caller_phone: str | None = Field(default=None, max_length=40)
    caller_page_url: str | None = Field(default=None, max_length=500)
    caller_orders_count: int = Field(default=0, ge=0, le=100000)


class StartCallResponse(BaseModel):
    call_id: uuid.UUID
    room_name: str
    livekit_url: str
    token: str
    status: str
    queue_position: int
    admin_online: bool


class CallSessionOut(BaseModel):
    call_id: uuid.UUID
    room_name: str
    caller_name: str | None = None
    caller_phone: str | None = None
    caller_page_url: str | None = None
    caller_orders_count: int = 0
    status: str
    answered_by: str | None = None
    created_at: datetime
    answered_at: datetime | None = None
    ended_at: datetime | None = None
    duration_sec: int = 0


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
            caller_gone = (
                last_caller is not None
                and (now_mono - last_caller) > CALLER_HEARTBEAT_TIMEOUT_SECONDS
            )
            age_sec = (now_dt - r.created_at).total_seconds()
            if r.created_at < cutoff or caller_gone or (last_caller is None and age_sec > CALLER_HEARTBEAT_TIMEOUT_SECONDS):
                r.status = "missed"
                r.ended_at = now_dt
                _caller_last_seen.pop(r.id, None)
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


def _to_out(row: CallSession) -> CallSessionOut:
    return CallSessionOut(
        call_id=row.id,
        room_name=row.room_name,
        caller_name=row.caller_name,
        caller_phone=row.caller_phone,
        caller_page_url=row.caller_page_url,
        caller_orders_count=row.caller_orders_count,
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
    """Customer initiates a live voice call from the storefront (X-Public-Key).

    Checks real admin presence first so customers never hear a fake ring when nobody is online.
    """
    lk_url, lk_key, lk_secret = _require_livekit(settings)
    await _expire_stale_calls(session, ctx.tenant_id)

    call_id = uuid.uuid4()
    room_name = f"hp-{ctx.tenant_id.hex[:8]}-{call_id.hex[:10]}"
    caller_name = (body.caller_name or "").strip() or "ওয়েবসাইট ভিজিটর"
    caller_phone = (body.caller_phone or "").strip() or None
    caller_page = (body.caller_page_url or "").strip() or None

    if not _is_admin_online(ctx.tenant_id):
        # Record missed call attempt so the store admin sees it in Call History
        missed_call = CallSession(
            id=call_id,
            tenant_id=ctx.tenant_id,
            room_name=room_name,
            caller_name=caller_name,
            caller_phone=caller_phone,
            caller_page_url=caller_page,
            caller_orders_count=body.caller_orders_count,
            status="missed",
            ended_at=datetime.now(UTC),
        )
        session.add(missed_call)
        await session.commit()
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "ADMIN_OFFLINE",
        )

    # Check if admin is currently on an active call (single-line busy check)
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
            status="missed",
            ended_at=datetime.now(UTC),
        )
        session.add(busy_call)
        await session.commit()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "ADMIN_BUSY",
        )

    pending_rows = (
        await session.scalars(
            select(CallSession).where(
                CallSession.tenant_id == ctx.tenant_id,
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
        status="calling",
    )
    session.add(call)
    await session.commit()
    _caller_last_seen[call_id] = time.monotonic()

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
        status="calling",
        queue_position=len(pending_rows) + 1,
        admin_online=True,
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
        row.status = "missed"
        row.ended_at = now
    elif row.status == "active":
        row.status = "ended"
        row.ended_at = now
        if row.answered_at:
            row.duration_sec = max(0, int((now - row.answered_at).total_seconds()))
    _caller_last_seen.pop(call_id, None)
    await session.commit()
    return _to_out(row)


@router.get("/incoming", response_model=IncomingCallsResponse)
async def list_incoming_calls(
    ctx: AdminTenant,
    session: SessionDep,
    settings: SettingsDep,
) -> IncomingCallsResponse:
    """Admin polls incoming calls and marks this tenant's admin presence online.

    Any call in `calling` state is promoted to `ringing` here, confirming to the customer
    that the call has genuinely reached the admin panel.
    """
    _admin_last_seen[ctx.tenant_id] = time.monotonic()
    await _expire_stale_calls(session, ctx.tenant_id)

    # Promote newly placed `calling` sessions to `ringing` now that an admin panel received them
    await session.execute(
        update(CallSession)
        .where(CallSession.tenant_id == ctx.tenant_id, CallSession.status == "calling")
        .values(status="ringing")
    )
    await session.commit()

    ringing = (
        await session.scalars(
            select(CallSession)
            .where(CallSession.tenant_id == ctx.tenant_id, CallSession.status == "ringing")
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

    configured = bool(
        (settings.livekit_url or "").strip()
        and (settings.livekit_api_key or "").strip()
        and (settings.livekit_api_secret or "").strip()
    )
    return IncomingCallsResponse(
        livekit_configured=configured,
        admin_online=True,
        ringing=[_to_out(r) for r in ringing],
        recent=[_to_out(r) for r in recent],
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
    await session.commit()
    return _to_out(row)


@router.post("/{call_id}/end", response_model=CallSessionOut)
async def end_call(
    call_id: uuid.UUID,
    ctx: AdminTenant,
    session: SessionDep,
) -> CallSessionOut:
    """Admin ends an active call."""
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
        row.status = "ended" if row.status == "active" else "rejected"
        row.ended_at = now
        if row.answered_at:
            row.duration_sec = max(0, int((now - row.answered_at).total_seconds()))
    _caller_last_seen.pop(call_id, None)
    await session.commit()
    return _to_out(row)
