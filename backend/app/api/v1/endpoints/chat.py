from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.api.deps import (
    SessionDep,
    StorefrontTenant,
    enforce_storefront_rate_limit,
    require_chat_enabled,
)
from app.api.v1.chat_support import run_chat_turn
from app.schemas.chat import (
    CUSTOMER_REF_PATTERN,
    ChatRequest,
    ChatResponse,
    CustomerOrderOut,
)
from app.services import order_status

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    ctx: StorefrontTenant,
    session: SessionDep,
    runtime: ChatRuntime = Depends(get_chat_runtime),
    _: None = Depends(enforce_storefront_rate_limit),
    __: None = Depends(require_chat_enabled),
) -> ChatResponse:
    return await run_chat_turn(
        session=session,
        runtime=runtime,
        tenant_id=ctx.tenant_id,
        customer_ref=body.customer_ref,
        conversation_id=body.conversation_id,
        message=body.message,
        customer_profile=body.customer_profile.model_dump() if body.customer_profile else None,
    )


@router.get("/chat/orders", response_model=list[CustomerOrderOut])
async def chat_orders(
    ctx: StorefrontTenant,
    session: SessionDep,
    customer_ref: Annotated[str, Query(pattern=CUSTOMER_REF_PATTERN)],
    limit: Annotated[int, Query(ge=1, le=order_status.MAX_ORDERS)] = 5,
    _: None = Depends(enforce_storefront_rate_limit),
) -> list[CustomerOrderOut]:
    """Orders this browser placed through the widget, with status and tracking link (X-Public-Key)."""
    if order_status.is_rate_limited(ctx.tenant_id, customer_ref):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests", headers={"Retry-After": "60"}
        )
    return await order_status.list_chat_orders(session, ctx.tenant_id, customer_ref, limit)
