import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_resilience import LlmBusyError, LlmUnavailableError
from app.agents.runtime import ChatRuntime, LlmNotConfiguredError
from app.api import assistant_errors
from app.schemas.chat import ChatResponse, OrderOutcome, ProductCardOut
from app.services import chat_service

logger = logging.getLogger(__name__)


async def run_chat_turn(
    *,
    session: AsyncSession,
    runtime: ChatRuntime,
    tenant_id: uuid.UUID,
    customer_ref: str,
    conversation_id: uuid.UUID | None,
    message: str,
    customer_profile: dict[str, str | None] | None = None,
) -> ChatResponse:
    """Runs one agent turn and maps failures to HTTP errors (shared by /chat and /chat/image)."""
    try:
        result = await chat_service.run_turn(
            session=session,
            runtime=runtime,
            tenant_id=tenant_id,
            customer_ref=customer_ref,
            conversation_id=conversation_id,
            message=message,
            customer_profile=customer_profile,
        )
    except chat_service.ConversationNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found") from exc
    except LlmNotConfiguredError as exc:
        raise assistant_errors.assistant_not_configured() from exc
    except LlmBusyError as exc:
        logger.warning("Chat turn rejected: every model is busy (retry after %ss)", exc.retry_after)
        raise assistant_errors.assistant_busy(exc.retry_after) from exc
    except LlmUnavailableError as exc:
        raise assistant_errors.assistant_unavailable() from exc
    except Exception as exc:
        logger.exception("Chat turn failed")
        raise assistant_errors.assistant_unavailable() from exc

    return ChatResponse(
        conversation_id=result.conversation_id,
        reply=result.reply,
        order=OrderOutcome(**result.order) if result.order else None,
        products=[ProductCardOut(**p) for p in result.products],
    )
