import "server-only"

import { redirect } from "next/navigation"

import {
  ApiRequestError,
  readJson,
  sendRequest,
  type HttpMethod,
} from "@/lib/http"
import { getSecretKey, getTenantId } from "@/lib/session"

export { ApiRequestError }

export const SESSION_EXPIRED_PATH = "/session-expired"

type RequestOptions = {
  method?: HttpMethod
  body?: unknown
  /** Explicit key (used by login before a cookie exists). */
  secretKey?: string
}

type TenantAuth =
  | { kind: "secret"; headers: Record<string, string>; explicit: boolean }
  | { kind: "open"; headers: Record<string, string> }

async function resolveAuth(secretKey: string | undefined): Promise<TenantAuth> {
  const key = secretKey ?? (await getSecretKey())
  if (key) {
    return { kind: "secret", headers: { Authorization: `Bearer ${key}` }, explicit: secretKey !== undefined }
  }
  const tenantId = await getTenantId()
  if (!tenantId) redirect("/login")
  return { kind: "open", headers: { "X-Open-Tenant": tenantId } }
}

/**
 * Calls the backend as a tenant. Server-only.
 * A secret key (cookie) wins; otherwise the open-access `X-Open-Tenant` header is used.
 * A rejected cookie-based session goes through /session-expired, which clears
 * the stale cookies and returns the user to /login.
 */
export async function apiServer<T>(
  path: string,
  { method = "GET", body, secretKey }: RequestOptions = {},
): Promise<T> {
  const auth = await resolveAuth(secretKey)
  const response = await sendRequest({ path, method, headers: auth.headers, body })

  const rejected = response.status === 401 || (auth.kind === "open" && response.status === 404)
  if (rejected && !(auth.kind === "secret" && auth.explicit)) {
    redirect(SESSION_EXPIRED_PATH)
  }
  return readJson<T>(response)
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiRequestError
    ? error.message
    : "Something went wrong. Please try again."
}

/**
 * For pages: turns an API failure into a displayable message, while letting
 * framework control-flow errors (redirect/notFound) keep propagating.
 */
export function messageOrRethrow(error: unknown): string {
  if (error instanceof ApiRequestError) return error.message
  throw error
}
