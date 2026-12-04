import logging
import uuid
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runtime import ChatRuntime
from app.models import Conversation, Tenant
from app.schemas.admin.common import TenantRef
from app.schemas.admin.conversations import (
    ConversationDetail,
    ConversationListItem,
    TranscriptMessage,
)
from app.services.admin import agent_data, audit
from app.services.admin.errors import NotFoundError
from app.services.admin.pagination import PageParams, paginate

logger = logging.getLogger(__name__)


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text", "")))
    return "".join(parts).strip()


def transcript_from(messages: list[BaseMessage]) -> list[TranscriptMessage]:
    """Customer and assistant text turns only: tool calls/results and empty content are dropped."""
    turns: list[TranscriptMessage] = []
    for message in messages:
        if isinstance(message, HumanMessage):
            role = "user"
        elif isinstance(message, AIMessage):
            role = "assistant"
        else:
            continue
        if text := _text(message.content):
            turns.append(TranscriptMessage(role=role, content=text))
    return turns


async def read_transcript(
    runtime: ChatRuntime, tenant_id: uuid.UUID, conversation_id: uuid.UUID
) -> list[TranscriptMessage]:
    config = {"configurable": {"thread_id": agent_data.thread_id(tenant_id, conversation_id)}}
    try:
        saved = await runtime.checkpointer.aget_tuple(config)
    except Exception:
        logger.exception("Could not read the transcript of conversation %s", conversation_id)
        return []
    if saved is None:
        return []
    messages = saved.checkpoint.get("channel_values", {}).get("messages", [])
    return transcript_from([m for m in messages if isinstance(m, BaseMessage)])


def _item(conversation: Conversation, tenant_name: str, order_id: uuid.UUID | None) -> dict[str, Any]:
    return {
        "id": conversation.id,
        "tenant": TenantRef(id=conversation.tenant_id, name=tenant_name),
        "customer_ref": conversation.customer_ref,
        "message_count": conversation.message_count,
        "created_at": conversation.created_at,
        "last_message_at": conversation.last_message_at,
        "order_id": order_id,
        "order_reference": str(order_id)[:8].upper() if order_id else None,
    }


async def list_conversations(
    session: AsyncSession, params: PageParams, *, tenant_id: uuid.UUID | None
) -> tuple[list[ConversationListItem], int]:
    stmt = (
        select(Conversation, Tenant.name)
        .join(Tenant, Tenant.id == Conversation.tenant_id)
        .order_by(Conversation.last_message_at.desc(), Conversation.id)
    )
    if tenant_id:
        stmt = stmt.where(Conversation.tenant_id == tenant_id)
    count = select(func.count()).select_from(
        stmt.with_only_columns(Conversation.id).order_by(None).subquery()
    )
    rows, total = await paginate(session, stmt, params, count)
    return [ConversationListItem(**_item(r[0], r[1], r[0].order_id)) for r in rows], total


async def _load(session: AsyncSession, conversation_id: uuid.UUID) -> tuple[Conversation, str]:
    row = (
        await session.execute(
            select(Conversation, Tenant.name)
            .join(Tenant, Tenant.id == Conversation.tenant_id)
            .where(Conversation.id == conversation_id)
        )
    ).first()
    if row is None:
        raise NotFoundError("Conversation")
    return row[0], row[1]


async def get_conversation(
    session: AsyncSession, runtime: ChatRuntime, conversation_id: uuid.UUID
) -> ConversationDetail:
    conversation, tenant_name = await _load(session, conversation_id)
    messages = await read_transcript(runtime, conversation.tenant_id, conversation.id)
    return ConversationDetail(
        **_item(conversation, tenant_name, conversation.order_id), messages=messages
    )


async def delete_conversation(
    session: AsyncSession, runtime: ChatRuntime, conversation_id: uuid.UUID
) -> None:
    conversation, tenant_name = await _load(session, conversation_id)
    tenant_id = conversation.tenant_id
    audit.record(
        session,
        action="conversation.delete",
        entity_type="conversation",
        entity_id=conversation.id,
        tenant_id=tenant_id,
        summary=f"Deleted conversation of {tenant_name}",
        details={"customer_ref": conversation.customer_ref, "message_count": conversation.message_count},
    )
    await session.delete(conversation)
    await session.commit()
    await agent_data.delete_threads(runtime, tenant_id, [conversation_id])
