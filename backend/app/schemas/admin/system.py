from pydantic import BaseModel, Field


class SystemInfo(BaseModel):
    environment: str
    open_access: bool
    llm_model: str
    llm_fallback_models: list[str] = []
    llm_configured: bool
    llm_source: str = "env"
    ollama_base_url: str = "http://host.docker.internal:11434"
    api_keys_configured: dict[str, bool] = Field(default_factory=dict)
    business_timezone: str
    storefront_rate_limit_per_minute: int
    max_image_upload_bytes: int
    allow_private_integration_urls: bool
    db_ok: bool
    version: str


class LlmSettingsUpdate(BaseModel):
    llm_model: str = Field(min_length=3, max_length=120)
    llm_fallback_models: list[str] = Field(default_factory=list, max_length=8)
    ollama_base_url: str = Field(min_length=7, max_length=250)


class OllamaModelsOut(BaseModel):
    reachable: bool
    base_url: str
    models: list[str] = Field(default_factory=list)
