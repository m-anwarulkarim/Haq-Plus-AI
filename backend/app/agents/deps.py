import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.llm_resilience import ChatLlm


@dataclass(frozen=True)
class AgentDeps:
    """Per-request dependencies. Tenant scope is bound here so the model can never choose it."""

    tenant_id: uuid.UUID
    tenant_name: str
    customer_ref: str
    conversation_id: uuid.UUID
    session_factory: async_sessionmaker[AsyncSession]
    llm: ChatLlm
    assistant_instructions: str | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
    customer_email: str | None = None
