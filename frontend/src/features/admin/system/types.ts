export type SystemInfo = {
  environment: string
  open_access: boolean
  llm_model: string
  llm_fallback_models: string[]
  llm_configured: boolean
  llm_source?: string
  ollama_base_url?: string
  api_keys_configured?: Record<string, boolean>
  business_timezone: string
  storefront_rate_limit_per_minute: number
  max_image_upload_bytes: number
  allow_private_integration_urls: boolean
  db_ok: boolean
  version: string
}

export type OllamaModelsResponse = {
  reachable: boolean
  base_url: string
  models: string[]
}
