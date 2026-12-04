import type { OrderCore } from "@/features/orders/types"
import type { TenantRef } from "@/features/admin/shared/types"

export type AdminOrderListItem = OrderCore & {
  tenant: TenantRef
  items_count: number
  contact_masked?: boolean
}

export type AdminOrderItem = {
  id: string
  product_id: string | null
  product_name: string
  quantity: number
  unit_price: string
  line_total: string
  variant_label?: string | null
}

export type AdminOrderDetail = AdminOrderListItem & {
  items: AdminOrderItem[]
}

export type OrderPii = {
  customer_name: string | null
  customer_phone: string | null
  customer_email: string | null
  shipping_address: string | null
  shipping_address_parts: Record<string, unknown> | null
  pii_erased_at: string | null
}

export const FAILURE_REASON_MAX_LENGTH = 2000
export const EXTERNAL_ID_MAX_LENGTH = 200
export const TRACKING_NUMBER_MAX_LENGTH = 200
export const TRACKING_URL_MAX_LENGTH = 1000
