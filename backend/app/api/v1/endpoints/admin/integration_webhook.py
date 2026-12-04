import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import SessionDep
from app.schemas.webhook import WebhookEventOut, WebhookSecretOut, WebhookStatusOut
from app.services.admin import webhook as webhook_admin

router = APIRouter(prefix="/tenants/{tenant_id}/integration/webhook", tags=["admin"])


@router.get("", response_model=WebhookStatusOut)
async def read_webhook(tenant_id: uuid.UUID, session: SessionDep) -> WebhookStatusOut:
    return await webhook_admin.read_status(session, tenant_id)


@router.post("/rotate", response_model=WebhookSecretOut)
async def rotate_secret(tenant_id: uuid.UUID, session: SessionDep) -> WebhookSecretOut:
    return WebhookSecretOut(secret=await webhook_admin.rotate(session, tenant_id))


@router.post("/enable", response_model=WebhookStatusOut)
async def enable_webhook(tenant_id: uuid.UUID, session: SessionDep) -> WebhookStatusOut:
    return await webhook_admin.set_enabled(session, tenant_id, True)


@router.post("/disable", response_model=WebhookStatusOut)
async def disable_webhook(tenant_id: uuid.UUID, session: SessionDep) -> WebhookStatusOut:
    return await webhook_admin.set_enabled(session, tenant_id, False)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook_secret(tenant_id: uuid.UUID, session: SessionDep) -> Response:
    await webhook_admin.remove_secret(session, tenant_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/events", response_model=list[WebhookEventOut])
async def list_webhook_events(
    tenant_id: uuid.UUID, session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 50
) -> list[WebhookEventOut]:
    events = await webhook_admin.list_events(session, tenant_id, limit)
    return [WebhookEventOut.model_validate(e) for e in events]
