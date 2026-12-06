import os
from importlib import metadata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text

from app.agents.runtime import ChatRuntime, configured_llm_models, get_chat_runtime
from app.api.deps import SessionDep, SettingsDep
from app.schemas.admin.system import LlmSettingsUpdate, OllamaModelsOut, SystemInfo
from app.services.llm_settings_service import load_llm_config, probe_ollama_models, save_llm_config

router = APIRouter(tags=["admin"])


def _version() -> str:
    try:
        return metadata.version("haqplus-ai-backend")
    except metadata.PackageNotFoundError:
        return "unknown"


def _api_keys_status() -> dict[str, bool]:
    return {
        "google_genai": bool(os.environ.get("GOOGLE_API_KEY")),
        "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY")),
    }


async def _build_system_info(session: SessionDep, settings: SettingsDep) -> SystemInfo:
    try:
        await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    llm_cfg = await load_llm_config(session)
    return SystemInfo(
        environment=settings.environment,
        open_access=settings.open_access,
        llm_model=llm_cfg.llm_model,
        llm_fallback_models=llm_cfg.llm_fallback_models,
        llm_configured=bool(configured_llm_models(llm_cfg.llm_model, llm_cfg.llm_fallback_models)),
        llm_source=llm_cfg.source,
        ollama_base_url=llm_cfg.ollama_base_url,
        api_keys_configured=_api_keys_status(),
        business_timezone=settings.business_timezone,
        storefront_rate_limit_per_minute=settings.storefront_rate_limit_per_minute,
        max_image_upload_bytes=settings.max_image_upload_bytes,
        allow_private_integration_urls=settings.allow_private_integration_urls,
        db_ok=db_ok,
        version=_version(),
    )


@router.get("/system", response_model=SystemInfo)
async def read_system(session: SessionDep, settings: SettingsDep) -> SystemInfo:
    return await _build_system_info(session, settings)


@router.put("/system/llm", response_model=SystemInfo)
async def update_llm_settings(
    body: LlmSettingsUpdate,
    session: SessionDep,
    settings: SettingsDep,
    runtime: ChatRuntime = Depends(get_chat_runtime),
) -> SystemInfo:
    try:
        await save_llm_config(
            session,
            llm_model=body.llm_model,
            llm_fallback_models=body.llm_fallback_models,
            ollama_base_url=body.ollama_base_url,
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    runtime.invalidate_llm()
    return await _build_system_info(session, settings)


@router.get("/system/ollama-models", response_model=OllamaModelsOut)
async def list_ollama_models(
    session: SessionDep,
    base_url: str | None = Query(default=None, max_length=250),
) -> OllamaModelsOut:
    cfg = await load_llm_config(session)
    target_url = (base_url or cfg.ollama_base_url).strip()
    reachable, models = await probe_ollama_models(target_url)
    return OllamaModelsOut(reachable=reachable, base_url=target_url, models=models)
