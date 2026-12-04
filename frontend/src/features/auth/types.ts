export type Tenant = {
  id: string
  name: string
  slug: string
  public_key: string | null
}

export type LoginState = {
  error?: string
}
