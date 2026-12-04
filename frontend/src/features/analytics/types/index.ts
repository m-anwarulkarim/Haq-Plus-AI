export type DailySales = {
  date: string
  sales: string
  orders: number
}

export type RecentProblem = {
  reference: string
  reason: string | null
  total: string
  currency: string
  created_at: string
}

export type IntegrationHealth = {
  configured: boolean
  last_sync_at: string | null
  last_sync_error: string | null
}

export type TopProduct = {
  product_id: string | null
  name: string
  quantity: number
  revenue: string
}

export type TopCategory = {
  category_id: string
  name: string
  quantity: number
  revenue: string
}

export type AnalyticsSummary = {
  currency: string
  today_sales: string
  today_orders: number
  pending_orders: number
  failed_orders_total: number
  conversations_today: number
  conversion_rate_today: number
  active_products: number
  daily_sales: DailySales[]
  recent_problems: RecentProblem[]
  integration: IntegrationHealth
  top_products?: TopProduct[]
  top_categories?: TopCategory[]
  orders_by_fulfillment?: Record<string, number>
  unfulfilled_over_48h?: number
}
