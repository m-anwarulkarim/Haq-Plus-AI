"""Multi-tenant Website-to-Admin LiveKit voice calling endpoints."""

import json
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

RINGING_TIMEOUT_SECONDS = 90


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


async def _expire_stale_ringing(session: SessionDep, tenant_id: uuid.UUID) -> None:
    cutoff = datetime.now(UTC) - timedelta(seconds=RINGING_TIMEOUT_SECONDS)
    await session.execute(
        update(CallSession)
        .where(
            CallSession.tenant_id == tenant_id,
            CallSession.status == "ringing",
            CallSession.created_at < cutoff,
        )
        .values(status="missed", ended_at=datetime.now(UTC))
    )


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
    """Customer initiates a live voice call from the storefront (authenticated by X-Public-Key)."""
    lk_url, lk_key, lk_secret = _require_livekit(settings)
    await _expire_stale_ringing(session, ctx.tenant_id)

    ringing_rows = (
        await session.scalars(
            select(CallSession).where(
                CallSession.tenant_id == ctx.tenant_id,
                CallSession.status == "ringing",
            )
        )
    ).all()

    call_id = uuid.uuid4()
    room_name = f"hp-{ctx.tenant_id.hex[:8]}-{call_id.hex[:10]}"
    caller_name = (body.caller_name or "").strip() or "ওয়েবসাইট ভিজিটর"
    caller_phone = (body.caller_phone or "").strip() or None
    caller_page = (body.caller_page_url or "").strip() or None

    call = CallSession(
        id=call_id,
        tenant_id=ctx.tenant_id,
        room_name=room_name,
        caller_name=caller_name,
        caller_phone=caller_phone,
        caller_page_url=caller_page,
        caller_orders_count=body.caller_orders_count,
        status="ringing",
    )
    session.add(call)
    await session.commit()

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
        status="ringing",
        queue_position=len(ringing_rows) + 1,
    )


@router.get("/{call_id}/status", response_model=CallSessionOut)
async def get_call_status(
    call_id: uuid.UUID,
    ctx: StorefrontTenant,
    session: SessionDep,
    _: None = Depends(enforce_storefront_rate_limit),
) -> CallSessionOut:
    """Customer polls call status (ringing -> active / rejected / missed / ended)."""
    await _expire_stale_ringing(session, ctx.tenant_id)
    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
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
    if row.status == "ringing":
        row.status = "missed"
        row.ended_at = now
    elif row.status == "active":
        row.status = "ended"
        row.ended_at = now
        if row.answered_at:
            row.duration_sec = max(0, int((now - row.answered_at).total_seconds()))
    await session.commit()
    return _to_out(row)


@router.get("/incoming", response_model=IncomingCallsResponse)
async def list_incoming_calls(
    ctx: AdminTenant,
    session: SessionDep,
    settings: SettingsDep,
) -> IncomingCallsResponse:
    """Admin polls incoming ringing calls and recent call logs for this tenant."""
    await _expire_stale_ringing(session, ctx.tenant_id)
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
            .limit(20)
        )
    ).all()

    configured = bool(
        (settings.livekit_url or "").strip()
        and (settings.livekit_api_key or "").strip()
        and (settings.livekit_api_secret or "").strip()
    )
    return IncomingCallsResponse(
        livekit_configured=configured,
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
    lk_url, lk_key, lk_secret = _require_livekit(settings)
    await _expire_stale_ringing(session, ctx.tenant_id)

    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    if row.status not in ("ringing", "active"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Call is already {row.status}")

    admin_name = (body.admin_name or "").strip() or "Store Admin"
    if row.status == "ringing":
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
    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    if row.status == "ringing":
        row.status = "rejected"
        row.ended_at = datetime.now(UTC)
    await session.commit()
    return _to_out(row)


@router.post("/{call_id}/end", response_model=CallSessionOut)
async def end_call(
    call_id: uuid.UUID,
    ctx: AdminTenant,
    session: SessionDep,
) -> CallSessionOut:
    """Admin ends an active call."""
    row = await session.scalar(
        select(CallSession).where(
            CallSession.id == call_id,
            CallSession.tenant_id == ctx.tenant_id,
        )
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call session not found")
    now = datetime.now(UTC)
    if row.status in ("ringing", "active"):
        row.status = "ended" if row.status == "active" else "rejected"
        row.ended_at = now
        if row.answered_at:
            row.duration_sec = max(0, int((now - row.answered_at).total_seconds()))
    await session.commit()
    return _to_out(row)
