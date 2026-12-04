import "server-only"

import { notFound, redirect } from "next/navigation"

import {
  ApiRequestError,
  readJson,
  sendRequest,
  type HttpMethod,
} from "@/lib/http"
import { ADMIN_OPEN_VALUE, getAdminCredential } from "@/lib/session"

export const ADMIN_SESSION_EXPIRED_PATH = "/admin/session-expired"

type AdminRequestOptions = {
  method?: HttpMethod
  body?: unknown
  /** Explicit admin secret (used by the sign-in form before a cookie exists). */
  secret?: string
  /** Turn a 404 into the framework not-found page (for entity pages). */
  notFoundOn404?: boolean
}

/**
 * Calls the platform-admin API. Server-only.
 * In open-access mode the cookie holds the literal `open` and no Authorization
 * header is sent. A 401/403 sends the user through /admin/session-expired.
 */
export async function adminApi<T>(
  path: string,
  { method = "GET", body, secret, notFoundOn404 = false }: AdminRequestOptions = {},
): Promise<T> {
  const credential = secret ?? (await getAdminCredential())
  if (!credential) redirect("/login")

  const headers: Record<string, string> =
    credential === ADMIN_OPEN_VALUE ? {} : { Authorization: `Bearer ${credential}` }
  const response = await sendRequest({ path, method, headers, body })

  if ((response.status === 401 || response.status === 403) && secret === undefined) {
    redirect(ADMIN_SESSION_EXPIRED_PATH)
  }
  if (response.status === 404 && notFoundOn404) notFound()
  return readJson<T>(response)
}

export { ApiRequestError }
