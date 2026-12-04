/** Which API the integration screens talk to: the signed-in tenant, or a tenant managed by an admin. */
export type IntegrationScope =
  | { kind: "tenant" }
  | { kind: "admin"; tenantId: string }

export type JsonObject = Record<string, unknown>

export const RESPONSE_FORMATS = ["json", "csv", "xml"] as const
export type ResponseFormat = (typeof RESPONSE_FORMATS)[number]

/** What `GET /integrations` returns (the token is never included). */
export type Integration = {
  products_url: string
  orders_url: string
  auth_header_name: string
  has_auth_token: boolean
  products_mapping: JsonObject | null
  response_format: string
  pagination: JsonObject | null
  categories_url: string | null
  sync_interval_minutes: number | null
  next_sync_at: string | null
  last_sync_at: string | null
  last_full_sync_at: string | null
  last_sync_error: string | null
  sync_failure_count: number
  validate_url: string | null
  webhook_enabled: boolean
  has_webhook_secret: boolean
  orders_sync_url: string | null
  orders_mapping: JsonObject | null
  orders_pagination: JsonObject | null
  orders_sync_interval_minutes: number | null
  orders_updated_since_param: string | null
  next_orders_sync_at: string | null
  last_orders_sync_at: string | null
  last_orders_sync_error: string | null
  orders_sync_failure_count: number
}

/** Body of `PUT /integrations` (a full replace). */
export type IntegrationPayload = {
  products_url: string
  orders_url: string
  auth_header_name: string
  auth_token?: string
  response_format: ResponseFormat
  pagination: JsonObject | null
  categories_url: string | null
  products_mapping: JsonObject | null
  sync_interval_minutes: number | null
  validate_url: string | null
  orders_sync_url: string | null
  orders_mapping: JsonObject | null
  orders_pagination: JsonObject | null
  orders_sync_interval_minutes: number | null
  orders_updated_since_param: string | null
}

/** The part of the payload the products/connection page owns. */
export type ConnectionPatch = Pick<
  IntegrationPayload,
  | "products_url"
  | "orders_url"
  | "auth_header_name"
  | "auth_token"
  | "response_format"
  | "pagination"
  | "categories_url"
  | "products_mapping"
  | "sync_interval_minutes"
  | "validate_url"
>

/** The part of the payload the orders page owns. */
export type OrdersFeedPatch = Pick<
  IntegrationPayload,
  | "orders_sync_url"
  | "orders_mapping"
  | "orders_pagination"
  | "orders_sync_interval_minutes"
  | "orders_updated_since_param"
>

/** Unsaved products configuration sent to preview / suggest-mapping. */
export type ConnectionTestInput = {
  products_url: string
  auth_header_name: string
  auth_token?: string
  use_saved_token: boolean
  response_format: ResponseFormat
  pagination: JsonObject | null
  categories_url: string | null
  mapping: JsonObject | null
}

export type OrdersPreviewInput = {
  orders_sync_url: string
  auth_header_name: string
  auth_token?: string
  use_saved_token: boolean
  response_format: ResponseFormat
  orders_pagination: JsonObject | null
  mapping: JsonObject | null
}

export type FieldCoverage = { present: number; total: number }

export type PreviewCategory = { external_id: string; name: string; parent_external_id?: string | null }
export type PreviewVariant = { external_id: string }

export type ProductPreview = {
  external_id: string
  name: string
  price: string
  currency?: string
  sku?: string | null
  brand?: string | null
  stock_quantity?: number | null
  in_stock?: boolean | null
  categories?: PreviewCategory[]
  variants?: PreviewVariant[]
}

export type PreviewResult = {
  http_status: number
  content_type: string
  sample_raw: unknown
  detected_items_count: number
  parsed: ProductPreview[]
  coverage: Record<string, FieldCoverage>
  warnings: string[]
  categories_count?: number | null
}

export type OrderPreview = {
  external_id: string
  fulfillment_status: string | null
  payment_status: string | null
  external_status_text: string | null
  total: string | null
  currency: string
  store_created_at: string | null
  customer_name: string | null
  customer_phone: string | null
  customer_email: string | null
  shipping_address: string | null
  tracking_number: string | null
  items: Array<{ name: string; quantity: number; unit_price: string }>
}

export type OrdersPreviewResult = Omit<PreviewResult, "parsed" | "categories_count"> & {
  parsed: OrderPreview[]
}

export type SuggestionConfidence = "high" | "medium" | "low"

export type SuggestionResult = {
  mapping: JsonObject
  pagination: JsonObject | null
  notes: string | null
  confidence: SuggestionConfidence
  examples: Record<string, unknown>
  preview: PreviewResult
}

export type SyncResult = {
  created: number
  updated: number
  skipped: number
  deactivated: number
  categories?: number
  variants?: number
  pages?: number
  complete?: boolean
}

export type OrdersSyncResult = {
  created: number
  updated: number
  skipped: number
  pages?: number
  complete?: boolean
}

export type SyncRun = {
  id: string
  kind: string
  trigger: string
  started_at: string
  finished_at: string | null
  status: string
  counts: JsonObject | null
  error: string | null
}

export type WebhookStatus = {
  enabled: boolean
  url: string | null
  has_secret: boolean
  events_last_24h: number
  last_event_at: string | null
}

export type WebhookEvent = {
  id: string
  event_id: string
  event_type: string
  status: string
  received_at: string
  error: string | null
}

export type IndexStatus = {
  indexed: number
  pending: number
  failed_or_without_image: number
}

export type IndexResult = {
  indexed: number
  failed: number
  remaining: number
}

/** What a server action returns to the client: never throws for API failures. */
export type Outcome<T = undefined> =
  | { ok: true; message: string; data: T }
  | { ok: false; message: string; status: number }

export const SYNC_INTERVAL_OPTIONS = [
  { value: "", label: "Manual only" },
  { value: "15", label: "Every 15 minutes" },
  { value: "30", label: "Every 30 minutes" },
  { value: "60", label: "Every hour" },
  { value: "180", label: "Every 3 hours" },
  { value: "360", label: "Every 6 hours" },
  { value: "1440", label: "Every 24 hours" },
] as const

export { FULFILLMENT_STATUSES, PAYMENT_STATUSES } from "@/features/orders/types"

export const WEBHOOK_EVENTS = [
  { name: "product.upserted", note: "Create or update products (mapped like a sync)." },
  { name: "product.deleted", note: "Deactivate products or one variant." },
  { name: "inventory.updated", note: "Update price, stock or availability only." },
  { name: "order.created", note: "Upsert orders through the orders mapping." },
  { name: "order.updated", note: "Update status, tracking and payment." },
  { name: "catalog.resync_requested", note: "Ask for a full sync within about a minute." },
] as const

export const PRODUCT_IMPORT_FORMATS = ["", "json", "csv", "xml"] as const
export const IMPORT_MAX_BYTES = 10 * 1024 * 1024
