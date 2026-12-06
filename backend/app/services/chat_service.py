import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any
from weakref import WeakValueDictionary

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, RemoveMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from langgraph.graph import START
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.deps import AgentDeps
from app.agents.graph import build_order_graph
from app.agents.runtime import ChatRuntime
from app.db.session import SessionFactory
from app.models import Conversation, Tenant
from app.services.llm_settings_service import load_llm_config

logger = logging.getLogger(__name__)

RECURSION_LIMIT = 12
FALLBACK_REPLY = "Sorry, I couldn't complete that. Could you rephrase or try again?"

# Serialises turns of the same conversation inside this process so checkpoints never fork.
# Multiple API replicas need sticky routing per conversation (or a distributed lock).
_turn_locks: WeakValueDictionary[uuid.UUID, asyncio.Lock] = WeakValueDictionary()


class ConversationNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class ChatResult:
    conversation_id: uuid.UUID
    reply: str
    order: dict[str, Any] | None
    products: list[dict[str, Any]] = field(default_factory=list)


def _turn_lock(conversation_id: uuid.UUID) -> asyncio.Lock:
    lock = _turn_locks.get(conversation_id)
    if lock is None:
        lock = _turn_locks[conversation_id] = asyncio.Lock()
    return lock


def _text_of(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content.strip()
    return "".join(
        block.get("text", "")
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    ).strip()


def _reply_of(messages: list[BaseMessage]) -> str:
    """Last assistant text produced after the newest customer message."""
    last_human = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
    return next(
        (
            text
            for m in reversed(messages[last_human + 1 :])
            if isinstance(m, AIMessage) and (text := _text_of(m))
        ),
        "",
    )


def _products_of(messages: list[BaseMessage], *, limit: int = 12) -> list[dict[str, Any]]:
    """Unique product views returned by search/detail tools during the latest customer turn."""
    last_human = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for msg in messages[last_human + 1 :]:
        if not isinstance(msg, ToolMessage) or msg.name not in ("search_products", "get_product_details"):
            continue
        if not isinstance(msg.content, str):
            continue
        try:
            parsed = json.loads(msg.content)
        except (ValueError, TypeError):
            continue
        candidates = parsed if isinstance(parsed, list) else ([parsed] if isinstance(parsed, dict) else [])
        for entry in candidates:
            if not isinstance(entry, dict):
                continue
            pid = entry.get("product_id")
            if not pid or pid in seen:
                continue
            seen.add(pid)
            items.append(entry)
            if len(items) >= limit:
                return items
    return items


async def _load_or_create_conversation(
    session: AsyncSession, tenant_id: uuid.UUID, customer_ref: str, conversation_id: uuid.UUID | None
) -> Conversation:
    if conversation_id is None:
        conversation = Conversation(tenant_id=tenant_id, customer_ref=customer_ref)
        session.add(conversation)
        await session.flush()
        return conversation

    conversation = await session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.tenant_id == tenant_id,
            Conversation.customer_ref == customer_ref,
        )
    )
    if conversation is None:
        raise ConversationNotFoundError
    return conversation


async def _record_turn(tenant_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
    async with SessionFactory() as session:
        await session.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id, Conversation.tenant_id == tenant_id)
            .values(message_count=Conversation.message_count + 2, last_message_at=func.now())
        )
        await session.commit()


async def _thread_messages(graph: CompiledStateGraph, config: dict[str, Any]) -> list[BaseMessage]:
    snapshot = await graph.aget_state(config)
    return list((snapshot.values or {}).get("messages", []))


async def _discard_unanswered_message(
    graph: CompiledStateGraph, config: dict[str, Any], known_ids: set[str | None]
) -> None:
    """After a failed turn, drops the customer's message if nothing else happened in it.

    The widget restores the draft so the customer retries the same text; keeping the failed copy
    would put it in the history twice. A turn that already ran tools is left alone: its results
    (e.g. a placed order) must stay visible to the model.
    """
    try:
        added = [m for m in await _thread_messages(graph, config) if m.id not in known_ids]
        if len(added) == 1 and isinstance(added[0], HumanMessage) and added[0].id:
            await graph.aupdate_state(config, {"messages": [RemoveMessage(id=added[0].id)]}, as_node=START)
    except Exception:
        logger.exception("Could not discard the unanswered message of a failed turn")


async def _invoke_agent(deps: AgentDeps, runtime: ChatRuntime, message: str) -> dict[str, Any]:
    graph = build_order_graph(deps, checkpointer=runtime.checkpointer, store=runtime.store)
    config = {
        "configurable": {"thread_id": f"{deps.tenant_id}:{deps.conversation_id}"},
        "recursion_limit": RECURSION_LIMIT,
    }
    known_ids = {m.id for m in await _thread_messages(graph, config)}
    try:
        return await graph.ainvoke({"messages": [HumanMessage(message)], "order_result": None}, config)
    except GraphRecursionError:
        logger.warning("Agent hit the recursion limit for conversation %s", deps.conversation_id)
        return {"messages": [AIMessage(FALLBACK_REPLY)], "order_result": None}
    except Exception:
        await _discard_unanswered_message(graph, config, known_ids)
        raise


async def run_turn(
    *,
    session: AsyncSession,
    runtime: ChatRuntime,
    tenant_id: uuid.UUID,
    customer_ref: str,
    conversation_id: uuid.UUID | None,
    message: str,
    customer_profile: dict[str, str | None] | None = None,
) -> ChatResult:
    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        raise ConversationNotFoundError
    llm_cfg = await load_llm_config(session)
    llm = runtime.get_llm(
        llm_model=llm_cfg.llm_model,
        llm_fallback_models=llm_cfg.llm_fallback_models,
        ollama_base_url=llm_cfg.ollama_base_url,
    )
    conversation = await _load_or_create_conversation(session, tenant_id, customer_ref, conversation_id)
    if customer_profile:
        if name := (customer_profile.get("name") or "").strip():
            conversation.customer_name = name[:120]
        if phone := (customer_profile.get("phone") or "").strip():
            conversation.customer_phone = phone[:40]
        if email := (customer_profile.get("email") or "").strip():
            conversation.customer_email = email[:160]
    customer_name = conversation.customer_name
    customer_phone = conversation.customer_phone
    customer_email = conversation.customer_email
    await session.commit()  # free the pooled connection before the (slow) LLM call

    deps = AgentDeps(
        tenant_id=tenant_id,
        tenant_name=tenant.name,
        customer_ref=customer_ref,
        conversation_id=conversation.id,
        session_factory=SessionFactory,
        llm=llm,
        assistant_instructions=tenant.assistant_instructions,
        customer_name=customer_name,
        customer_phone=customer_phone,
        customer_email=customer_email,
    )
    async with _turn_lock(conversation.id):
        final = await _invoke_agent(deps, runtime, message)
    await _record_turn(tenant_id, conversation.id)

    return ChatResult(
        conversation_id=conversation.id,
        reply=_reply_of(final["messages"]),
        order=final.get("order_result"),
        products=_products_of(final["messages"]),
    )
