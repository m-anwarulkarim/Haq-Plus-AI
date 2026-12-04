export const ORDER_STATUSES = ["pending", "confirmed", "failed", "cancelled"] as const
export type OrderStatus = (typeof ORDER_STATUSES)[number]

export const FULFILLMENT_STATUSES = [
  "unfulfilled",
  "processing",
  "shipped",
  "delivered",
  "cancelled",
  "returned",
] as const
export type FulfillmentStatus = (typeof FULFILLMENT_STATUSES)[number]

export const PAYMENT_STATUSES = ["unpaid", "paid", "partially_paid", "refunded"] as const
export type PaymentStatus = (typeof PAYMENT_STATUSES)[number]

export const ORDER_SOURCES = ["chat", "store"] as const
export type OrderSource = (typeof ORDER_SOURCES)[number]

export type FailureKind = "permanent" | "retryable"

export type OrderItem = {
  product_name: string
  quantity: number
  unit_price: string
  variant_label?: string | null
}

/** Fields shared by tenant and admin order payloads. */
export type OrderCore = {
  id: string
  reference: string
  customer_ref: string
  status: OrderStatus
  fulfillment_status: FulfillmentStatus
  payment_status: PaymentStatus
  source: OrderSource
  external_status_text: string | null
  tracking_number: string | null
  tracking_url: string | null
  store_created_at: string | null
  store_updated_at: string | null
  failure_reason: string | null
  failure_kind: FailureKind | null
  push_attempts: number
  next_push_at: string | null
  pii_erased_at: string | null
  total: string
  /** Delivery charge included in `total`; null when the store has not reported one. */
  shipping_amount: string | null
  /** Total the customer was shown in chat; null when no quote was recorded. */
  quoted_total: string | null
  currency: string
  external_order_id: string | null
  created_at: string
  customer_name?: string | null
  customer_phone?: string | null
  customer_email?: string | null
  shipping_address?: string | null
}

export type Order = OrderCore & {
  items: OrderItem[]
}

export const FULFILLMENT_LABELS: Record<FulfillmentStatus, string> = {
  unfulfilled: "Unfulfilled",
  processing: "Processing",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
  returned: "Returned",
}

export const PAYMENT_LABELS: Record<PaymentStatus, string> = {
  unpaid: "Unpaid",
  paid: "Paid",
  partially_paid: "Partially paid",
  refunded: "Refunded",
}

export const SOURCE_LABELS: Record<OrderSource, string> = {
  chat: "Chat",
  store: "Store",
}
