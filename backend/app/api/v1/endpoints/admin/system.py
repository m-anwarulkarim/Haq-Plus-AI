from importlib import metadata

from fastapi import APIRouter
from sqlalchemy import text

from app.agents.runtime import configured_llm_models
from app.api.deps import SessionDep, SettingsDep
from app.schemas.admin.system import SystemInfo

router = APIRouter(tags=["admin"])


def _version() -> str:
    try:
        return metadata.version("haqplus-ai-backend")
    except metadata.PackageNotFoundError:
        return "unknown"


@router.get("/system", response_model=SystemInfo)
async def read_system(session: SessionDep, settings: SettingsDep) -> SystemInfo:
    try:
        await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return SystemInfo(
        environment=settings.environment,
        open_access=settings.open_access,
        llm_model=settings.llm_model,
        llm_fallback_models=settings.llm_fallback_models,
        llm_configured=bool(configured_llm_models(settings.llm_model, settings.llm_fallback_models)),
        business_timezone=settings.business_timezone,
        storefront_rate_limit_per_minute=settings.storefront_rate_limit_per_minute,
        max_image_upload_bytes=settings.max_image_upload_bytes,
        allow_private_integration_urls=settings.allow_private_integration_urls,
        db_ok=db_ok,
        version=_version(),
    )
