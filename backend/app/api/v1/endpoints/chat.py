from fastapi import APIRouter, Depends

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.api.deps import (
    SessionDep,
    StorefrontTenant,
    enforce_storefront_rate_limit,
    require_chat_enabled,
)
from app.api.v1.chat_support import run_chat_turn
from app.schemas.chat import ChatRequest, ChatResponse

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
    )
