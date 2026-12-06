import "server-only"

import { timingSafeEqual } from "node:crypto"

function safeEquals(a: string, b: string): boolean {
  const bufA = Buffer.from(a, "utf8")
  const bufB = Buffer.from(b, "utf8")
  if (bufA.length !== bufB.length) return false
  return timingSafeEqual(bufA, bufB)
}

export function isDemoLoginEnabled(): boolean {
  return Boolean(
    process.env.DEMO_LOGIN_EMAIL?.trim() && process.env.DEMO_LOGIN_PASSWORD?.trim(),
  )
}

export function getDemoEmailHint(): string | null {
  const email = process.env.DEMO_LOGIN_EMAIL?.trim()
  return email || null
}

export function verifyDemoCredentials(email: string, password: string): boolean {
  const expectedEmail = process.env.DEMO_LOGIN_EMAIL?.trim().toLowerCase()
  const expectedPassword = process.env.DEMO_LOGIN_PASSWORD?.trim()
  if (!expectedEmail || !expectedPassword) return false
  return (
    safeEquals(email.trim().toLowerCase(), expectedEmail) &&
    safeEquals(password, expectedPassword)
  )
}

export function getDemoAdminSecret(): string | null {
  return process.env.ADMIN_SECRET?.trim() || null
}

export function getDemoTenantSecretKey(): string | null {
  return process.env.DEMO_TENANT_SECRET_KEY?.trim() || null
}
