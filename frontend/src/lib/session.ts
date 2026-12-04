import "server-only"

import { cookies } from "next/headers"

/** httpOnly cookie holding the tenant secret key. Never readable by client JS. */
export const SESSION_COOKIE = "haqplus_sk"
/** httpOnly cookie holding the tenant id chosen in open-access mode. */
export const TENANT_COOKIE = "haqplus_tenant"
/** httpOnly cookie holding the admin secret, or the literal `open` in open-access mode. */
export const ADMIN_COOKIE = "haqplus_admin"
export const ADMIN_OPEN_VALUE = "open"

const SESSION_SECONDS = 60 * 60 * 24 * 7

function cookieOptions() {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production" && process.env.COOKIE_SECURE !== "false",
    path: "/",
    maxAge: SESSION_SECONDS,
  }
}

async function readCookie(name: string): Promise<string | null> {
  const store = await cookies()
  return store.get(name)?.value ?? null
}

async function writeCookie(name: string, value: string): Promise<void> {
  const store = await cookies()
  store.set(name, value, cookieOptions())
}

async function removeCookie(name: string): Promise<void> {
  const store = await cookies()
  store.delete(name)
}

export const getSecretKey = () => readCookie(SESSION_COOKIE)
export const setSecretKey = (secretKey: string) => writeCookie(SESSION_COOKIE, secretKey)
export const clearSecretKey = () => removeCookie(SESSION_COOKIE)

export const getTenantId = () => readCookie(TENANT_COOKIE)
export const setTenantId = (tenantId: string) => writeCookie(TENANT_COOKIE, tenantId)
export const clearTenantId = () => removeCookie(TENANT_COOKIE)

export const getAdminCredential = () => readCookie(ADMIN_COOKIE)
export const setAdminCredential = (value: string) => writeCookie(ADMIN_COOKIE, value)
export const clearAdminCredential = () => removeCookie(ADMIN_COOKIE)
