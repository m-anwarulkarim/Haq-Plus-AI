"""Maps connect-assist service errors to HTTP responses (shared by tenant and admin routers)."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runtime import ChatRuntime, LlmNotConfiguredError
from app.core.rate_limit import get_suggest_limiter
from app.integrations.errors import IntegrationError
from app.integrations.ssrf import UnsafeUrlError
from app.schemas.integration import ConnectionTestIn, PreviewOut, SuggestionOut
from app.services import connect_assist, integration_service, suggest_mapping


@asynccontextmanager
async def _translated() -> AsyncIterator[None]:
    try:
        yield
    except UnsafeUrlError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except connect_assist.NoSavedConnectionError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "No saved connection to take the token from"
        ) from exc
    except IntegrationError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc


async def preview(session: AsyncSession, tenant_id: uuid.UUID, body: ConnectionTestIn) -> PreviewOut:
    saved = await integration_service.get_integration(session, tenant_id)
    async with _translated():
        return await connect_assist.build_preview(body, saved)


async def suggest(
    session: AsyncSession, tenant_id: uuid.UUID, body: ConnectionTestIn, runtime: ChatRuntime
) -> SuggestionOut:
    retry_after = get_suggest_limiter().retry_after(str(tenant_id))
    if retry_after is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many suggestions, try again shortly",
            headers={"Retry-After": str(retry_after)},
        )
    try:
        llm = runtime.get_llm()
    except LlmNotConfiguredError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The AI assistant is not configured on this server (no LLM API key)",
        ) from exc
    saved = await integration_service.get_integration(session, tenant_id)
    try:
        async with _translated():
            return await suggest_mapping.suggest_mapping(llm, body, saved)
    except suggest_mapping.SuggestionError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
