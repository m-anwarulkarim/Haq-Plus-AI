import "server-only"

import { readJson, sendRequest } from "@/lib/http"

export type OpenTenant = {
  id: string
  name: string
  slug: string
  is_active: boolean
}

/** True when the platform runs without passwords. Unreachable backend counts as secured. */
export async function isOpenAccess(): Promise<boolean> {
  try {
    const response = await sendRequest({ path: "/access", method: "GET", headers: {} })
    const data = await readJson<{ open_access: boolean }>(response)
    return data.open_access === true
  } catch {
    return false
  }
}

export async function getOpenTenants(): Promise<OpenTenant[]> {
  const response = await sendRequest({ path: "/open/tenants", method: "GET", headers: {} })
  return readJson<OpenTenant[]>(response)
}
