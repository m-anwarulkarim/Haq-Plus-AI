export type Tenant = {
  id: string
  name: string
  slug: string
  public_key: string | null
  plan_name?: string
  monthly_fee_bdt?: number
  subscription_expires_at?: string | null
  is_subscription_expired?: boolean
  portal_menus?: string[]
  merchant_ai_features?: Record<string, boolean>
}

export type LoginState = {
  error?: string
}
