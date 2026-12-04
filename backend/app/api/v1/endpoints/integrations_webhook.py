from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import AdminTenant, SessionDep
from app.schemas.webhook import WebhookEventOut, WebhookSecretOut, WebhookStatusOut
from app.services import webhook_settings

router = APIRouter(prefix="/integrations/webhook", tags=["integrations"])


def _translate(exc: Exception) -> HTTPException:
    if isinstance(exc, webhook_settings.WebhookNotConfiguredError):
        return HTTPException(status.HTTP_409_CONFLICT, "Configure your store API first")
    return HTTPException(status.HTTP_409_CONFLICT, "Generate a signing secret first (POST /rotate)")


@router.get("", response_model=WebhookStatusOut)
async def read_webhook(ctx: AdminTenant, session: SessionDep) -> WebhookStatusOut:
    return await webhook_settings.read_status(session, ctx.tenant_id)


@router.post("/rotate", response_model=WebhookSecretOut)
async def rotate_secret(ctx: AdminTenant, session: SessionDep) -> WebhookSecretOut:
    try:
        return WebhookSecretOut(secret=await webhook_settings.rotate_secret(session, ctx.tenant_id))
    except webhook_settings.WebhookNotConfiguredError as exc:
        raise _translate(exc) from exc


@router.post("/enable", response_model=WebhookStatusOut)
async def enable_webhook(ctx: AdminTenant, session: SessionDep) -> WebhookStatusOut:
    try:
        await webhook_settings.set_enabled(session, ctx.tenant_id, True)
    except (webhook_settings.WebhookNotConfiguredError, webhook_settings.WebhookSecretMissingError) as exc:
        raise _translate(exc) from exc
    return await webhook_settings.read_status(session, ctx.tenant_id)


@router.post("/disable", response_model=WebhookStatusOut)
async def disable_webhook(ctx: AdminTenant, session: SessionDep) -> WebhookStatusOut:
    try:
        await webhook_settings.set_enabled(session, ctx.tenant_id, False)
    except webhook_settings.WebhookNotConfiguredError as exc:
        raise _translate(exc) from exc
    return await webhook_settings.read_status(session, ctx.tenant_id)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook_secret(ctx: AdminTenant, session: SessionDep) -> Response:
    try:
        await webhook_settings.remove_secret(session, ctx.tenant_id)
    except webhook_settings.WebhookNotConfiguredError as exc:
        raise _translate(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/events", response_model=list[WebhookEventOut])
async def list_webhook_events(
    ctx: AdminTenant, session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 50
) -> list[WebhookEventOut]:
    events = await webhook_settings.list_events(session, ctx.tenant_id, limit)
    return [WebhookEventOut.model_validate(e) for e in events]
