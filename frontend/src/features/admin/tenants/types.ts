import type { Integration } from "@/features/integrations/types"
import type { CurrencyAmount } from "@/features/admin/shared/types"

export type TenantListItem = {
  id: string
  name: string
  slug: string
  is_active: boolean
  contact_email: string | null
  created_at: string
  products_count: number
  orders_count: number
  conversations_count: number
  last_order_at: string | null
  integration_configured: boolean
  last_sync_at: string | null
}

export type KeysSummary = {
  total: number
  active: number
  last_used_at: string | null
}

export type TenantDetail = {
  id: string
  name: string
  slug: string
  is_active: boolean
  contact_email: string | null
  notes: string | null
  chat_enabled: boolean
  image_search_enabled: boolean
  live_call_enabled: boolean
  web_push_enabled: boolean
  merchant_ai_enabled: boolean
  plan_name: string
  monthly_fee_bdt: number
  subscription_expires_at: string | null
  merchant_ai_features: Record<string, boolean>
  portal_menus: string[]
  assistant_instructions: string | null
  pii_retention_days: number | null
  created_at: string
  updated_at: string
  products_count: number
  orders_count: number
  conversations_count: number
  last_order_at: string | null
  integration: Integration | null
  keys: KeysSummary
  sales_30d: CurrencyAmount[]
  confirmed_orders_30d: number
  order_status_breakdown: Record<string, number>
}

export type TenantCreated = {
  tenant: { id: string; name: string; slug: string }
  public_key: string
  secret_key: string
}

export const TENANT_STATUS_FILTERS = ["all", "active", "suspended"] as const
export type TenantStatusFilter = (typeof TENANT_STATUS_FILTERS)[number]

export const TENANT_SORTS = [
  { value: "created_desc", label: "Newest first" },
  { value: "name_asc", label: "Name A-Z" },
  { value: "sales_desc", label: "Top sales" },
] as const
export type TenantSort = (typeof TENANT_SORTS)[number]["value"]

export const INSTRUCTIONS_MAX_LENGTH = 2000
export const NOTES_MAX_LENGTH = 5000
export const SLUG_PATTERN = /^[a-z0-9][a-z0-9-]{1,98}$/

export type TenantPatch = Partial<{
  name: string
  slug: string
  contact_email: string | null
  notes: string | null
  is_active: boolean
  chat_enabled: boolean
  image_search_enabled: boolean
  live_call_enabled: boolean
  web_push_enabled: boolean
  merchant_ai_enabled: boolean
  plan_name: string
  monthly_fee_bdt: number
  subscription_expires_at: string | null
  merchant_ai_features: Record<string, boolean>
  portal_menus: string[]
  assistant_instructions: string | null
  pii_retention_days: number | null
}>

export const PII_RETENTION_MIN_DAYS = 30
export const PII_RETENTION_MAX_DAYS = 3650
export const ERASE_CONFIRMATION = "ERASE"
export const ERASE_IDENTIFIERS = ["phone", "email", "customer_ref"] as const
export type EraseIdentifier = (typeof ERASE_IDENTIFIERS)[number]

export type EraseCounts = {
  orders_erased: number
  conversations_cleared: number
  memories_removed: number
}
