"""Inbound store webhooks. No tenant key: the tenant is located by the public key in the URL and
the request is authenticated by an HMAC signature over the raw body."""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status

from app.api.deps import SessionDep, SettingsDep
from app.integrations import webhook_signing
from app.schemas.webhook import WebhookAckOut
from app.services import webhook_service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

UNAUTHORIZED = "Invalid webhook request"


async def _read_body(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise HTTPException(413, "Request body is too large")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > limit:
            raise HTTPException(413, "Request body is too large")
    return bytes(body)


@router.post("/store/{public_key}", response_model=WebhookAckOut)
async def receive_store_event(
    public_key: str,
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    signature: Annotated[str | None, Header(alias=webhook_signing.SIGNATURE_HEADER)] = None,
    timestamp: Annotated[str | None, Header(alias=webhook_signing.TIMESTAMP_HEADER)] = None,
    event_id: Annotated[str | None, Header(alias=webhook_signing.EVENT_ID_HEADER)] = None,
) -> WebhookAckOut:
    body = await _read_body(request, settings.max_webhook_bytes)
    try:
        outcome = await webhook_service.receive(
            session,
            webhook_service.WebhookRequest(public_key, body, signature, timestamp, event_id),
        )
    except webhook_service.WebhookUnauthorizedError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, UNAUTHORIZED) from exc
    except webhook_service.WebhookRateLimitedError as exc:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many requests",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
    except webhook_service.WebhookInvalidError as exc:
        raise HTTPException(422, exc.message) from exc
    return WebhookAckOut(status=outcome)  # type: ignore[arg-type]
