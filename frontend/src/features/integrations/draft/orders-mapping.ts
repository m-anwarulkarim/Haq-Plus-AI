import type { JsonObject } from "@/features/integrations/types"
import { FULFILLMENT_STATUSES, PAYMENT_STATUSES } from "@/features/orders/types"
import {
  asObject,
  parsePositiveNumber,
  pickText,
  readFields,
  rowsFromObject,
  rowsToObject,
  type Converted,
  type FieldMeta,
  type Row,
} from "@/features/integrations/draft/shared"

export const ORDER_FIELD_KEYS = [
  "items_path", "id", "reference", "status", "payment_status", "total", "currency", "default_currency",
  "price_divisor", "created_at", "updated_at", "customer_name", "customer_phone", "customer_email",
  "shipping_address", "tracking_number", "tracking_url",
] as const
export type OrderFieldKey = (typeof ORDER_FIELD_KEYS)[number]

export const ORDER_ITEM_KEYS = [
  "path", "product_id", "name", "quantity", "unit_price", "variant_id", "variant_label",
] as const
export type OrderItemKey = (typeof ORDER_ITEM_KEYS)[number]

export type OrdersMappingDraft = {
  fields: Record<OrderFieldKey, string>
  items: { enabled: boolean; fields: Record<OrderItemKey, string> }
  statusMap: Row[]
  paymentMap: Row[]
}

export const ORDER_GROUPS: ReadonlyArray<{ title: string; description: string; fields: readonly FieldMeta[] }> = [
  {
    title: "Order list and identity",
    description: "Paths into your orders payload. Same syntax as the products mapping.",
    fields: [
      { key: "items_path", label: "Items path", hint: "Path to the list of orders. Empty = the response itself.", placeholder: "data.orders" },
      { key: "id", label: "Order id / number", hint: "Required. Unique per tenant.", placeholder: "number" },
      { key: "reference", label: "HaqPlus reference", hint: "Optional. Matches chat orders by the reference we sent when pushing.", placeholder: "meta.reference" },
      { key: "created_at", label: "Created at", hint: "ISO-8601 or Unix seconds/milliseconds.", placeholder: "created" },
      { key: "updated_at", label: "Updated at", hint: "Used for incremental reads.", placeholder: "updated" },
    ],
  },
  {
    title: "Status and totals",
    description: "Raw status text is always kept. Map it to a fulfilment and payment status below.",
    fields: [
      { key: "status", label: "Status", hint: "Your order status text.", placeholder: "status" },
      { key: "payment_status", label: "Payment status", hint: "Your payment status text.", placeholder: "payment" },
      { key: "total", label: "Total", hint: "Default: total. Summed from items when absent.", placeholder: "total_cents" },
      { key: "price_divisor", label: "Price divisor", hint: "Divides totals and item prices, e.g. 100 for cents.", placeholder: "100" },
      { key: "currency", label: "Currency path", hint: "", placeholder: "currency" },
      { key: "default_currency", label: "Default currency", hint: "Fallback code. Default: BDT.", placeholder: "BDT" },
    ],
  },
  {
    title: "Customer and delivery",
    description: "Contact details are stored encrypted; platform admins only see masked values.",
    fields: [
      { key: "customer_name", label: "Customer name", hint: "", placeholder: "customer.name" },
      { key: "customer_phone", label: "Customer phone", hint: "", placeholder: "customer.phone" },
      { key: "customer_email", label: "Customer email", hint: "", placeholder: "customer.email" },
      { key: "shipping_address", label: "Shipping address", hint: "A text path, a list, or an object (flattened to one line).", placeholder: "ship" },
      { key: "tracking_number", label: "Tracking number", hint: "", placeholder: "tracking.number" },
      { key: "tracking_url", label: "Tracking URL", hint: "", placeholder: "tracking.url" },
    ],
  },
]

export const ORDER_ITEM_FIELDS: readonly FieldMeta[] = [
  { key: "path", label: "Items path", hint: "From the order to its line items. Required.", placeholder: "lines" },
  { key: "product_id", label: "Product id", hint: "Your product id.", placeholder: "sku_id" },
  { key: "name", label: "Name", hint: "Default: name.", placeholder: "title" },
  { key: "quantity", label: "Quantity", hint: "Default: quantity.", placeholder: "qty" },
  { key: "unit_price", label: "Unit price", hint: "Default: price.", placeholder: "price_cents" },
  { key: "variant_id", label: "Variant id", hint: "", placeholder: "variant" },
  { key: "variant_label", label: "Variant label", hint: "", placeholder: "variant_title" },
]

export function ordersMappingFromSaved(saved: JsonObject | null): OrdersMappingDraft {
  const source = asObject(saved)
  const items = asObject(source?.items)
  return {
    fields: readFields(source, ORDER_FIELD_KEYS),
    items: { enabled: items !== null, fields: readFields(items, ORDER_ITEM_KEYS) },
    statusMap: rowsFromObject(source?.status_map, "status"),
    paymentMap: rowsFromObject(source?.payment_status_map, "payment"),
  }
}

function mapPayload(
  rows: readonly Row[],
  label: string,
  allowed: readonly string[],
): Converted<Record<string, string>> {
  const converted = rowsToObject(rows, label)
  if (!converted.ok) return converted
  const invalid = Object.entries(converted.value).find(([, target]) => !allowed.includes(target))
  if (invalid) return { ok: false, error: `${label}: "${invalid[1]}" is not one of ${allowed.join(", ")}.` }
  return converted
}

/** Builds the API `orders_mapping`: empty values are omitted. */
export function ordersMappingToPayload(draft: OrdersMappingDraft): Converted<JsonObject | null> {
  const payload: JsonObject = pickText(draft.fields, ORDER_FIELD_KEYS.filter((key) => key !== "price_divisor"))

  const divisor = parsePositiveNumber(draft.fields.price_divisor, "Price divisor")
  if (!divisor.ok) return divisor
  if (divisor.value !== null) payload.price_divisor = divisor.value

  const currency = draft.fields.default_currency.trim()
  if (currency && !/^[A-Za-z]{3}$/.test(currency)) {
    return { ok: false, error: "Default currency must be a 3-letter code such as BDT." }
  }
  if (currency) payload.default_currency = currency.toUpperCase()

  if (draft.items.enabled) {
    if (!draft.items.fields.path.trim()) return { ok: false, error: "Order items: set the items path, or turn it off." }
    payload.items = pickText(draft.items.fields, ORDER_ITEM_KEYS)
  }

  const statusMap = mapPayload(draft.statusMap, "Status map", FULFILLMENT_STATUSES)
  if (!statusMap.ok) return statusMap
  if (Object.keys(statusMap.value).length > 0) payload.status_map = statusMap.value

  const paymentMap = mapPayload(draft.paymentMap, "Payment status map", PAYMENT_STATUSES)
  if (!paymentMap.ok) return paymentMap
  if (Object.keys(paymentMap.value).length > 0) payload.payment_status_map = paymentMap.value

  return { ok: true, value: Object.keys(payload).length > 0 ? payload : null }
}
