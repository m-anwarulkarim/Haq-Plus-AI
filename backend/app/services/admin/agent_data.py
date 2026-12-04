"""Best-effort removal of LangGraph state (checkpoints, long-term memories) owned by a tenant."""

import logging
import uuid
from collections.abc import Iterable

from app.agents.runtime import ChatRuntime

logger = logging.getLogger(__name__)

MEMORY_PAGE = 100
MAX_MEMORY_PAGES = 1000


def thread_id(tenant_id: uuid.UUID, conversation_id: uuid.UUID) -> str:
    return f"{tenant_id}:{conversation_id}"


async def delete_threads(
    runtime: ChatRuntime, tenant_id: uuid.UUID, conversation_ids: Iterable[uuid.UUID]
) -> int:
    """Deletes conversation checkpoints. Returns how many threads were removed; never raises."""
    removed = 0
    for conversation_id in conversation_ids:
        try:
            await runtime.checkpointer.adelete_thread(thread_id(tenant_id, conversation_id))
            removed += 1
        except Exception:
            logger.exception("Could not delete thread for conversation %s", conversation_id)
    return removed


async def delete_memories(runtime: ChatRuntime, tenant_id: uuid.UUID) -> int:
    """Deletes every long-term memory under ("memories", tenant_id, ...). Never raises."""
    if runtime.store is None:
        return 0
    prefix = ("memories", str(tenant_id))
    removed = 0
    try:
        for _ in range(MAX_MEMORY_PAGES):
            items = await runtime.store.asearch(prefix, limit=MEMORY_PAGE)
            if not items:
                break
            for item in items:
                await runtime.store.adelete(item.namespace, item.key)
                removed += 1
    except Exception:
        logger.exception("Could not delete memories for tenant %s", tenant_id)
    return removed


async def delete_customer_memories(runtime: ChatRuntime, tenant_id: uuid.UUID, customer_ref: str) -> int:
    """Deletes the long-term memories of ONE customer of a tenant. Never raises."""
    if runtime.store is None:
        return 0
    namespace = ("memories", str(tenant_id), customer_ref)
    removed = 0
    try:
        for _ in range(MAX_MEMORY_PAGES):
            items = await runtime.store.asearch(namespace, limit=MEMORY_PAGE)
            if not items:
                break
            for item in items:
                await runtime.store.adelete(item.namespace, item.key)
                removed += 1
    except Exception:
        logger.exception("Could not delete memories of a customer of tenant %s", tenant_id)
    return removed
