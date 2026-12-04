import type { AuditEntry } from "@/features/admin/audit/types"
import type { CurrencyAmount } from "@/features/admin/shared/types"

export type DailyStat = {
  date: string
  orders: number
  sales: string
  sales_by_currency: CurrencyAmount[]
}

export type TopTenant = {
  id: string
  name: string
  orders: number
  sales: string
  currency: string
}

export type PlatformProblem = {
  order_id: string
  reference: string
  tenant_id: string
  tenant_name: string
  reason: string | null
  total: string
  currency: string
  created_at: string
}

export type Overview = {
  tenants_total: number
  tenants_active: number
  tenants_suspended: number
  today_orders: number
  today_sales_by_currency: CurrencyAmount[]
  pending_orders: number
  failed_orders_total: number
  conversations_today: number
  products_total: number
  chart_currency: string
  daily: DailyStat[]
  top_tenants: TopTenant[]
  recent_problems: PlatformProblem[]
  recent_audit: AuditEntry[]
}
