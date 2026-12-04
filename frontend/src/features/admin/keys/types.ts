export type ApiKey = {
  id: string
  tenant_id: string
  public_key: string
  label: string
  is_active: boolean
  created_at: string
  last_used_at: string | null
}

export type IssuedKey = {
  key: ApiKey
  secret_key: string
}
