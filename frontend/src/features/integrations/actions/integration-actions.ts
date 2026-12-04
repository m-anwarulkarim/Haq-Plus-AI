"use server"

import { revalidatePath } from "next/cache"

import { ApiRequestError } from "@/lib/http"
import {
  callIntegration,
  callProducts,
} from "@/features/integrations/api/scope"
import {
  IMPORT_MAX_BYTES,
  PRODUCT_IMPORT_FORMATS,
  type ConnectionPatch,
  type ConnectionTestInput,
  type IndexResult,
  type Integration,
  type IntegrationPayload,
  type IntegrationScope,
  type OrdersFeedPatch,
  type OrdersPreviewInput,
  type OrdersPreviewResult,
  type OrdersSyncResult,
  type Outcome,
  type PreviewResult,
  type SuggestionResult,
  type SyncResult,
  type WebhookStatus,
} from "@/features/integrations/types"

function refresh(scope: IntegrationScope): void {
  if (scope.kind === "admin") {
    revalidatePath("/admin", "layout")
    return
  }
  for (const path of ["/settings/integrations", "/products", "/orders", "/dashboard", "/analytics"]) {
    revalidatePath(path, path === "/settings/integrations" ? "layout" : "page")
  }
}

function describe(error: ApiRequestError): string {
  if (error.status === 429) return "Too many requests. Wait a minute, then try again."
  if (error.status === 0) return "Could not reach the HaqPlus backend. Try again shortly."
  return error.message
}

/** Runs an API call and turns API failures into a displayable outcome. Control-flow errors propagate. */
async function guarded<T>(task: () => Promise<{ message: string; data: T }>): Promise<Outcome<T>> {
  try {
    const result = await task()
    return { ok: true, ...result }
  } catch (error) {
    if (error instanceof ApiRequestError) {
      return { ok: false, message: describe(error), status: error.status }
    }
    throw error
  }
}

const NOT_CONFIGURED = "Save the store connection first (Settings > Integrations > Connection)."

/** Rebuilds the complete PUT body from the stored config; the token is kept unless a new one is sent. */
function fullPayload(current: Integration): IntegrationPayload {
  return {
    products_url: current.products_url,
    orders_url: current.orders_url,
    auth_header_name: current.auth_header_name,
    response_format: current.response_format === "csv" || current.response_format === "xml" ? current.response_format : "json",
    pagination: current.pagination,
    categories_url: current.categories_url,
    products_mapping: current.products_mapping,
    sync_interval_minutes: current.sync_interval_minutes,
    validate_url: current.validate_url,
    orders_sync_url: current.orders_sync_url,
    orders_mapping: current.orders_mapping,
    orders_pagination: current.orders_pagination,
    orders_sync_interval_minutes: current.orders_sync_interval_minutes,
    orders_updated_since_param: current.orders_updated_since_param,
  }
}

async function put(scope: IntegrationScope, body: IntegrationPayload): Promise<Integration> {
  return callIntegration<Integration>(scope, "", { method: "PUT", body })
}

export async function saveConnectionAction(
  scope: IntegrationScope,
  patch: ConnectionPatch,
): Promise<Outcome<Integration>> {
  const outcome = await guarded(async () => {
    const current = await callIntegration<Integration | null>(scope, "")
    const base = current ? fullPayload(current) : emptyPayload()
    const saved = await put(scope, { ...base, ...patch })
    return { message: "Connection saved.", data: saved }
  })
  if (outcome.ok) refresh(scope)
  return outcome
}

function emptyPayload(): IntegrationPayload {
  return {
    products_url: "",
    orders_url: "",
    auth_header_name: "Authorization",
    response_format: "json",
    pagination: null,
    categories_url: null,
    products_mapping: null,
    sync_interval_minutes: null,
    validate_url: null,
    orders_sync_url: null,
    orders_mapping: null,
    orders_pagination: null,
    orders_sync_interval_minutes: null,
    orders_updated_since_param: null,
  }
}

export async function saveOrdersFeedAction(
  scope: IntegrationScope,
  patch: OrdersFeedPatch,
): Promise<Outcome<Integration>> {
  const outcome = await guarded(async () => {
    const current = await callIntegration<Integration | null>(scope, "")
    if (!current) throw new ApiRequestError(409, NOT_CONFIGURED)
    const saved = await put(scope, { ...fullPayload(current), ...patch })
    return { message: "Orders feed saved.", data: saved }
  })
  if (outcome.ok) refresh(scope)
  return outcome
}

export async function previewProductsAction(
  scope: IntegrationScope,
  input: ConnectionTestInput,
): Promise<Outcome<PreviewResult>> {
  return guarded(async () => ({
    message: "Preview ready.",
    data: await callIntegration<PreviewResult>(scope, "/preview", { method: "POST", body: input }),
  }))
}

function suggestionMessage(status: number, fallback: string): string {
  if (status === 503) return "AI mapping suggestion is not available: the server has no AI model configured."
  if (status === 502) return `The AI model or your store returned an error. ${fallback}`
  return fallback
}

export async function suggestMappingAction(
  scope: IntegrationScope,
  input: ConnectionTestInput,
): Promise<Outcome<SuggestionResult>> {
  const outcome = await guarded(async () => ({
    message: "Suggestion ready. Review it, apply it, then save.",
    data: await callIntegration<SuggestionResult>(scope, "/suggest-mapping", { method: "POST", body: input }),
  }))
  return outcome.ok ? outcome : { ...outcome, message: suggestionMessage(outcome.status, outcome.message) }
}

export async function previewOrdersAction(
  scope: IntegrationScope,
  input: OrdersPreviewInput,
): Promise<Outcome<OrdersPreviewResult>> {
  return guarded(async () => ({
    message: "Preview ready.",
    data: await callIntegration<OrdersPreviewResult>(scope, "/orders/preview", { method: "POST", body: input }),
  }))
}

export async function syncProductsAction(scope: IntegrationScope): Promise<Outcome<SyncResult>> {
  const outcome = await guarded(async () => ({
    message: "Product sync finished.",
    data: await callIntegration<SyncResult>(scope, "/sync", { method: "POST" }),
  }))
  refresh(scope)
  return outcome
}

export async function syncOrdersAction(scope: IntegrationScope): Promise<Outcome<OrdersSyncResult>> {
  const outcome = await guarded(async () => ({
    message: "Order sync finished.",
    data: await callIntegration<OrdersSyncResult>(scope, "/orders/sync", { method: "POST" }),
  }))
  refresh(scope)
  return outcome
}

const INDEX_BATCH_SIZE = 50

export async function indexImagesAction(scope: IntegrationScope): Promise<Outcome<IndexResult>> {
  const outcome = await guarded(async () => {
    const result = await callProducts<IndexResult>(scope, `/index-images?limit=${INDEX_BATCH_SIZE}`, { method: "POST" })
    return {
      message: `Indexed ${result.indexed} images, ${result.failed} failed, ${result.remaining} remaining.`,
      data: result,
    }
  })
  refresh(scope)
  return outcome
}

export async function removeIntegrationAction(scope: IntegrationScope): Promise<Outcome> {
  const outcome = await guarded(async () => {
    await callIntegration(scope, "", { method: "DELETE" })
    return { message: "Integration removed.", data: undefined }
  })
  if (outcome.ok) refresh(scope)
  return outcome
}

export async function setWebhookEnabledAction(
  scope: IntegrationScope,
  enabled: boolean,
): Promise<Outcome<WebhookStatus>> {
  const outcome = await guarded(async () => ({
    message: enabled ? "Webhook enabled." : "Webhook disabled.",
    data: await callIntegration<WebhookStatus>(scope, enabled ? "/webhook/enable" : "/webhook/disable", { method: "POST" }),
  }))
  if (outcome.ok) refresh(scope)
  return outcome
}

/** The returned secret is shown once by the caller and never stored by the frontend. */
export async function rotateWebhookSecretAction(scope: IntegrationScope): Promise<Outcome<{ secret: string }>> {
  const outcome = await guarded(async () => ({
    message: "New signing secret created.",
    data: await callIntegration<{ secret: string }>(scope, "/webhook/rotate", { method: "POST" }),
  }))
  if (outcome.ok) refresh(scope)
  return outcome
}

export async function deleteWebhookAction(scope: IntegrationScope): Promise<Outcome> {
  const outcome = await guarded(async () => {
    await callIntegration(scope, "/webhook", { method: "DELETE" })
    return { message: "Webhook secret removed and webhook disabled.", data: undefined }
  })
  if (outcome.ok) refresh(scope)
  return outcome
}

export async function importProductsAction(
  scope: IntegrationScope,
  formData: FormData,
): Promise<Outcome<SyncResult>> {
  const file = formData.get("file")
  if (!(file instanceof File) || file.size === 0) {
    return { ok: false, status: 422, message: "Choose a CSV, JSON or XML file to import." }
  }
  if (file.size > IMPORT_MAX_BYTES) {
    return { ok: false, status: 413, message: "The file is larger than 10 MB." }
  }
  const format = String(formData.get("format") ?? "")
  if (!PRODUCT_IMPORT_FORMATS.some((candidate) => candidate === format)) {
    return { ok: false, status: 422, message: "Unknown file format." }
  }

  const body = new FormData()
  body.set("file", file, file.name)
  if (format) body.set("format", format)
  if (formData.get("replace") === "on") body.set("replace", "true")
  // An empty mapping object means "default field names" instead of the saved mapping.
  if (formData.get("default_mapping") === "on") body.set("mapping", "{}")

  const outcome = await guarded(async () => ({
    message: "File imported.",
    data: await callProducts<SyncResult>(scope, "/import", { method: "POST", body }),
  }))
  if (outcome.ok) refresh(scope)
  return outcome
}
