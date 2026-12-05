from fastapi import APIRouter, Depends, Response

from app.api.deps import AdminTenant, SessionDep, StorefrontTenant, enforce_storefront_rate_limit
from app.schemas.widget import PublicWidgetConfig, WidgetSettingsIn, WidgetSettingsOut
from app.services import widget_settings

router = APIRouter(prefix="/widget", tags=["widget"])

PUBLIC_CACHE = "public, max-age=60"


@router.get("/config", response_model=PublicWidgetConfig)
async def read_public_config(
    response: Response,
    ctx: StorefrontTenant,
    session: SessionDep,
    _: None = Depends(enforce_storefront_rate_limit),
) -> PublicWidgetConfig:
    """What the storefront widget needs to render itself (X-Public-Key)."""
    response.headers["Cache-Control"] = PUBLIC_CACHE
    return await widget_settings.get_public_config(session, ctx.tenant_id)


@router.get("/settings", response_model=WidgetSettingsOut)
async def read_settings(ctx: AdminTenant, session: SessionDep) -> WidgetSettingsOut:
    return await widget_settings.get_settings(session, ctx.tenant_id)


@router.put("/settings", response_model=WidgetSettingsOut)
async def replace_settings(
    body: WidgetSettingsIn, ctx: AdminTenant, session: SessionDep
) -> WidgetSettingsOut:
    return await widget_settings.replace_settings(session, ctx.tenant_id, body)
