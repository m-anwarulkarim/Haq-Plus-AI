import {
  RESPONSE_FORMATS,
  type ConnectionPatch,
  type ConnectionTestInput,
  type Integration,
  type OrdersFeedPatch,
  type OrdersPreviewInput,
  type ResponseFormat,
} from "@/features/integrations/types"
import { asObject } from "@/features/integrations/draft/shared"
import { ordersMappingFromSaved, ordersMappingToPayload, type OrdersMappingDraft } from "@/features/integrations/draft/orders-mapping"
import { paginationFromSaved, paginationToPayload, type PaginationDraft } from "@/features/integrations/draft/pagination"
import { productsMappingFromSaved, productsMappingToPayload, type ProductsMappingDraft } from "@/features/integrations/draft/products-mapping"
import type { Converted } from "@/features/integrations/draft/shared"

export const DEFAULT_AUTH_HEADER = "Authorization"

export type ConnectionDraft = {
  products_url: string
  orders_url: string
  auth_header_name: string
  /** Write-only: blank keeps the saved token. */
  auth_token: string
  clear_token: boolean
  response_format: ResponseFormat
  categories_url: string
  validate_url: string
  sync_interval: string
  pagination: PaginationDraft
  mapping: ProductsMappingDraft
}

export type OrdersFeedDraft = {
  orders_sync_url: string
  orders_updated_since_param: string
  orders_sync_interval: string
  pagination: PaginationDraft
  mapping: OrdersMappingDraft
}

function formatOf(value: string | undefined): ResponseFormat {
  return RESPONSE_FORMATS.find((candidate) => candidate === value) ?? "json"
}

function intervalText(minutes: number | null | undefined): string {
  return minutes === null || minutes === undefined ? "" : String(minutes)
}

export function connectionFromSaved(saved: Integration | null): ConnectionDraft {
  return {
    products_url: saved?.products_url ?? "",
    orders_url: saved?.orders_url ?? "",
    auth_header_name: saved?.auth_header_name ?? DEFAULT_AUTH_HEADER,
    auth_token: "",
    clear_token: false,
    response_format: formatOf(saved?.response_format),
    categories_url: saved?.categories_url ?? "",
    validate_url: saved?.validate_url ?? "",
    sync_interval: intervalText(saved?.sync_interval_minutes),
    pagination: paginationFromSaved(asObject(saved?.pagination)),
    mapping: productsMappingFromSaved(asObject(saved?.products_mapping)),
  }
}

export function ordersFeedFromSaved(saved: Integration | null): OrdersFeedDraft {
  return {
    orders_sync_url: saved?.orders_sync_url ?? "",
    orders_updated_since_param: saved?.orders_updated_since_param ?? "",
    orders_sync_interval: intervalText(saved?.orders_sync_interval_minutes),
    pagination: paginationFromSaved(asObject(saved?.orders_pagination)),
    mapping: ordersMappingFromSaved(asObject(saved?.orders_mapping)),
  }
}

function checkUrl(value: string, label: string, required: boolean): Converted<string | null> {
  const text = value.trim()
  if (!text) return required ? { ok: false, error: `${label} is required.` } : { ok: true, value: null }
  try {
    const { protocol } = new URL(text)
    if (protocol === "http:" || protocol === "https:") return { ok: true, value: text }
  } catch {
    // Falls through to the shared message below.
  }
  return { ok: false, error: `${label} must be a full URL starting with http:// or https://` }
}

function intervalValue(text: string): number | null {
  return text ? Number(text) : null
}

function headerName(draft: ConnectionDraft): Converted<string> {
  const name = draft.auth_header_name.trim()
  if (!/^[A-Za-z0-9-]+$/.test(name)) {
    return { ok: false, error: "Auth header name may only contain letters, numbers and hyphens." }
  }
  return { ok: true, value: name }
}

/** The token field maps to: undefined (keep), "" (remove) or the new value. */
function tokenValue(draft: ConnectionDraft): string | undefined {
  if (draft.clear_token) return ""
  return draft.auth_token === "" ? undefined : draft.auth_token
}

export function connectionToPatch(draft: ConnectionDraft): Converted<ConnectionPatch> {
  const productsUrl = checkUrl(draft.products_url, "Products URL", true)
  if (!productsUrl.ok) return productsUrl
  const ordersUrl = checkUrl(draft.orders_url, "Orders push URL", true)
  if (!ordersUrl.ok) return ordersUrl
  const categoriesUrl = checkUrl(draft.categories_url, "Categories feed URL", false)
  if (!categoriesUrl.ok) return categoriesUrl
  const validateUrl = checkUrl(draft.validate_url, "Validate URL", false)
  if (!validateUrl.ok) return validateUrl
  const header = headerName(draft)
  if (!header.ok) return header
  const pagination = paginationToPayload(draft.pagination, "Product pagination")
  if (!pagination.ok) return pagination
  const mapping = productsMappingToPayload(draft.mapping)
  if (!mapping.ok) return mapping

  const token = tokenValue(draft)
  return {
    ok: true,
    value: {
      products_url: productsUrl.value ?? "",
      orders_url: ordersUrl.value ?? "",
      auth_header_name: header.value,
      ...(token === undefined ? {} : { auth_token: token }),
      response_format: draft.response_format,
      pagination: pagination.value,
      categories_url: categoriesUrl.value,
      products_mapping: mapping.value,
      sync_interval_minutes: intervalValue(draft.sync_interval),
      validate_url: validateUrl.value,
    },
  }
}

/** Unsaved values for preview / suggest-mapping. The saved token is used when the field is blank. */
export function connectionToTestInput(draft: ConnectionDraft, hasSavedToken: boolean): Converted<ConnectionTestInput> {
  const productsUrl = checkUrl(draft.products_url, "Products URL", true)
  if (!productsUrl.ok) return productsUrl
  const categoriesUrl = checkUrl(draft.categories_url, "Categories feed URL", false)
  if (!categoriesUrl.ok) return categoriesUrl
  const header = headerName(draft)
  if (!header.ok) return header
  const pagination = paginationToPayload(draft.pagination, "Product pagination")
  if (!pagination.ok) return pagination
  const mapping = productsMappingToPayload(draft.mapping)
  if (!mapping.ok) return mapping

  const typed = draft.auth_token !== ""
  return {
    ok: true,
    value: {
      products_url: productsUrl.value ?? "",
      auth_header_name: header.value,
      ...(typed ? { auth_token: draft.auth_token } : {}),
      use_saved_token: !typed && !draft.clear_token && hasSavedToken,
      response_format: draft.response_format,
      pagination: pagination.value,
      categories_url: categoriesUrl.value,
      mapping: mapping.value,
    },
  }
}

export function ordersFeedToPatch(draft: OrdersFeedDraft): Converted<OrdersFeedPatch> {
  const url = checkUrl(draft.orders_sync_url, "Orders sync URL", false)
  if (!url.ok) return url
  const pagination = paginationToPayload(draft.pagination, "Orders pagination")
  if (!pagination.ok) return pagination
  const mapping = ordersMappingToPayload(draft.mapping)
  if (!mapping.ok) return mapping
  if (url.value && (!mapping.value || !draft.mapping.fields.id.trim())) {
    return { ok: false, error: "The orders mapping needs at least the order id path when a sync URL is set." }
  }
  const param = draft.orders_updated_since_param.trim()
  if (param && !/^[A-Za-z0-9_.-]+$/.test(param)) {
    return { ok: false, error: "Updated-since parameter may only contain letters, numbers, dots, hyphens and underscores." }
  }
  return {
    ok: true,
    value: {
      orders_sync_url: url.value,
      orders_mapping: mapping.value,
      orders_pagination: pagination.value,
      orders_sync_interval_minutes: url.value ? intervalValue(draft.orders_sync_interval) : null,
      orders_updated_since_param: param || null,
    },
  }
}

export function ordersFeedToPreviewInput(
  draft: OrdersFeedDraft,
  saved: Integration,
): Converted<OrdersPreviewInput> {
  const url = checkUrl(draft.orders_sync_url, "Orders sync URL", true)
  if (!url.ok) return url
  const pagination = paginationToPayload(draft.pagination, "Orders pagination")
  if (!pagination.ok) return pagination
  const mapping = ordersMappingToPayload(draft.mapping)
  if (!mapping.ok) return mapping
  return {
    ok: true,
    value: {
      orders_sync_url: url.value ?? "",
      auth_header_name: saved.auth_header_name,
      use_saved_token: saved.has_auth_token,
      response_format: formatOf(saved.response_format),
      orders_pagination: pagination.value,
      mapping: mapping.value,
    },
  }
}
