"""Customer-facing failures of the chat assistant: a stable machine-readable `code` next to `detail`.

Never carries provider text; the real cause is logged where it happens.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

BUSY_DETAIL = "The assistant is busy right now. Please try again in a moment."
UNAVAILABLE_DETAIL = "The assistant is temporarily unavailable"
NOT_CONFIGURED_DETAIL = "The assistant is not configured"


class AssistantError(Exception):
    def __init__(self, status_code: int, detail: str, code: str, retry_after: int | None = None) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code
        self.retry_after = retry_after


def assistant_busy(retry_after: int) -> AssistantError:
    return AssistantError(status.HTTP_503_SERVICE_UNAVAILABLE, BUSY_DETAIL, "assistant_busy", retry_after)


def assistant_unavailable() -> AssistantError:
    return AssistantError(status.HTTP_502_BAD_GATEWAY, UNAVAILABLE_DETAIL, "assistant_unavailable")


def assistant_not_configured() -> AssistantError:
    return AssistantError(
        status.HTTP_503_SERVICE_UNAVAILABLE, NOT_CONFIGURED_DETAIL, "assistant_not_configured"
    )


async def _handle(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AssistantError)  # noqa: S101 - registered for AssistantError only
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
    return JSONResponse({"detail": exc.detail, "code": exc.code}, status_code=exc.status_code, headers=headers)


def register_assistant_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AssistantError, _handle)
