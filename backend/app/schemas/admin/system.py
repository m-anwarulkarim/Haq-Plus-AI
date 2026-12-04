from pydantic import BaseModel


class SystemInfo(BaseModel):
    environment: str
    open_access: bool
    llm_model: str
    llm_fallback_models: list[str] = []
    llm_configured: bool
    business_timezone: str
    storefront_rate_limit_per_minute: int
    max_image_upload_bytes: int
    allow_private_integration_urls: bool
    db_ok: bool
    version: str
