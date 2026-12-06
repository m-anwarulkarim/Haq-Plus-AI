from dataclasses import dataclass
from urllib.parse import urlparse

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import SystemSetting

LLM_SETTING_KEY = "llm"


@dataclass(frozen=True)
class LlmConfig:
    llm_model: str
    llm_fallback_models: list[str]
    ollama_base_url: str
    source: str = "env"


def validate_model_spec(spec: str) -> str:
    cleaned = spec.strip()
    provider, sep, model = cleaned.partition(":")
    if not sep or not provider or not model:
        raise ValueError(f"Model '{spec}' must look like provider:model")
    return cleaned


def validate_ollama_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Ollama base URL must be a valid http:// or https:// URL")
    return cleaned


async def load_llm_config(session: AsyncSession) -> LlmConfig:
    settings = get_settings()
    row = await session.get(SystemSetting, LLM_SETTING_KEY)
    if row is None or not isinstance(row.value, dict) or not row.value.get("llm_model"):
        return LlmConfig(
            llm_model=settings.llm_model,
            llm_fallback_models=list(settings.llm_fallback_models),
            ollama_base_url=settings.ollama_base_url,
            source="env",
        )
    data = row.value
    fallbacks = data.get("llm_fallback_models") or []
    return LlmConfig(
        llm_model=str(data["llm_model"]),
        llm_fallback_models=[str(m) for m in fallbacks if isinstance(m, str) and m.strip()],
        ollama_base_url=str(data.get("ollama_base_url") or settings.ollama_base_url),
        source="database",
    )


async def save_llm_config(
    session: AsyncSession,
    *,
    llm_model: str,
    llm_fallback_models: list[str],
    ollama_base_url: str,
) -> LlmConfig:
    clean_model = validate_model_spec(llm_model)
    clean_fallbacks = list(dict.fromkeys(validate_model_spec(m) for m in llm_fallback_models if m.strip()))
    clean_url = validate_ollama_url(ollama_base_url)

    payload = {
        "llm_model": clean_model,
        "llm_fallback_models": clean_fallbacks,
        "ollama_base_url": clean_url,
    }
    row = await session.get(SystemSetting, LLM_SETTING_KEY)
    if row is None:
        session.add(SystemSetting(key=LLM_SETTING_KEY, value=payload))
    else:
        row.value = payload
    await session.commit()
    return LlmConfig(
        llm_model=clean_model,
        llm_fallback_models=clean_fallbacks,
        ollama_base_url=clean_url,
        source="database",
    )


async def probe_ollama_models(base_url: str) -> tuple[bool, list[str]]:
    """Check whether Ollama is reachable at `base_url` and list pulled model names."""
    try:
        clean_url = validate_ollama_url(base_url)
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(f"{clean_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return False, []
    models = data.get("models") if isinstance(data, dict) else None
    if not isinstance(models, list):
        return True, []
    names = [str(m["name"]) for m in models if isinstance(m, dict) and m.get("name")]
    return True, names
