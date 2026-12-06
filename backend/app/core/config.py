import json
from functools import lru_cache
from typing import Annotated, Any

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

MIN_ADMIN_SECRET_LENGTH = 24


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "HaqPlus AI"
    environment: str = "production"
    database_url: str
    db_pool_size: int = 5
    db_max_overflow: int = 5
    agent_pool_size: int = 5
    encryption_key: str
    cors_origins: list[str] = ["http://localhost:3000"]
    llm_model: str = "google_genai:gemini-3.5-flash"
    # Comma-separated `provider:model` list tried in order when the primary model is rate limited or down.
    llm_fallback_models: Annotated[list[str], NoDecode] = []
    ollama_base_url: str = "http://host.docker.internal:11434"
    business_timezone: str = "Asia/Dhaka"
    allow_private_integration_urls: bool = False
    storefront_rate_limit_per_minute: int = 60
    max_image_upload_bytes: int = 5_000_000
    max_import_bytes: int = 10_000_000
    sync_scheduler_enabled: bool = True
    sync_poll_seconds: int = 30
    sync_concurrency: int = 3
    sync_deadline_seconds: int = 300
    max_webhook_bytes: int = 1_000_000
    webhook_rate_limit_per_minute: int = 600
    webhook_max_skew_seconds: int = 300
    order_lookup_rate_limit_per_minute: int = 20
    order_lookup_tenant_rate_limit_per_minute: int = 120
    order_lookup_max_failed_attempts: int = 5
    pii_maintenance_interval_hours: int = 24
    open_access: bool = False
    admin_secret: str | None = None
    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:support@haqplus.com"

    @field_validator("llm_fallback_models", mode="before")
    @classmethod
    def _parse_fallback_models(cls, value: Any) -> Any:
        if value is None:
            return []
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("["):
                value = json.loads(value)
            else:
                value = value.split(",")
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]

    @field_validator("llm_fallback_models")
    @classmethod
    def _fallbacks_name_a_provider(cls, value: list[str]) -> list[str]:
        for item in value:
            provider, _, model = item.partition(":")
            if not provider or not model:
                raise ValueError(f"LLM_FALLBACK_MODELS entry '{item}' must look like provider:model")
        return list(dict.fromkeys(value))

    @field_validator("admin_secret", mode="before")
    @classmethod
    def _blank_secret_is_unset(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def _forbid_private_urls_in_production(self) -> "Settings":
        if self.environment == "production" and self.allow_private_integration_urls:
            raise ValueError("ALLOW_PRIVATE_INTEGRATION_URLS must be false in production")
        return self

    @model_validator(mode="after")
    def _require_admin_protection_in_production(self) -> "Settings":
        if not self.is_production:
            return self
        if self.open_access:
            raise ValueError("OPEN_ACCESS must be false in production")
        if self.admin_secret is None or len(self.admin_secret) < MIN_ADMIN_SECRET_LENGTH:
            raise ValueError(
                f"ADMIN_SECRET must be set (at least {MIN_ADMIN_SECRET_LENGTH} characters) in production"
            )
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
