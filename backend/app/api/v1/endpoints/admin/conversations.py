import uuid

from fastapi import APIRouter, Depends, Response, status

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.api.deps import SessionDep
from app.api.v1.endpoints.admin.params import PageDep
from app.schemas.admin.common import Page
from app.schemas.admin.conversations import ConversationDetail, ConversationListItem
from app.services.admin import conversations as conversation_admin

router = APIRouter(prefix="/conversations", tags=["admin"])


@router.get("", response_model=Page[ConversationListItem])
async def list_conversations(
    session: SessionDep, params: PageDep, tenant_id: uuid.UUID | None = None
) -> Page[ConversationListItem]:
    items, total = await conversation_admin.list_conversations(session, params, tenant_id=tenant_id)
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def read_conversation(
    conversation_id: uuid.UUID,
    session: SessionDep,
    runtime: ChatRuntime = Depends(get_chat_runtime),
) -> ConversationDetail:
    return await conversation_admin.get_conversation(session, runtime, conversation_id)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    session: SessionDep,
    runtime: ChatRuntime = Depends(get_chat_runtime),
) -> Response:
    await conversation_admin.delete_conversation(session, runtime, conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
