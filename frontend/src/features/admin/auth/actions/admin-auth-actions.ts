"use server"

import { redirect } from "next/navigation"
import { z } from "zod"

import { adminApi, ApiRequestError } from "@/lib/admin-api"
import { isOpenAccess } from "@/lib/access"
import { getDemoAdminSecret, verifyDemoCredentials } from "@/lib/demo-auth"
import {
  ADMIN_OPEN_VALUE,
  clearAdminCredential,
  clearSecretKey,
  setAdminCredential,
  setTenantId,
} from "@/lib/session"

export type AdminLoginState = { error?: string }

const secretSchema = z
  .string()
  .trim()
  .min(1, "Enter the admin secret.")
  .max(500, "That does not look like the admin secret.")

/** Open-access mode: enter the admin console without a password. */
export async function enterAdminOpenAction(): Promise<void> {
  if (!(await isOpenAccess())) redirect("/admin/login")
  await setAdminCredential(ADMIN_OPEN_VALUE)
  redirect("/admin")
}

export async function adminLoginAction(
  _previous: AdminLoginState,
  formData: FormData,
): Promise<AdminLoginState> {
  const mode = String(formData.get("mode") ?? "secret")
  let secretToUse = ""

  if (mode === "demo") {
    const email = String(formData.get("email") ?? "")
    const password = String(formData.get("password") ?? "")
    if (!email.trim() || !password) {
      return { error: "Enter both Gmail and password." }
    }
    if (!verifyDemoCredentials(email, password)) {
      return { error: "Invalid Gmail or password." }
    }
    const demoSecret = getDemoAdminSecret()
    if (!demoSecret) {
      return { error: "ADMIN_SECRET is not configured on the server." }
    }
    secretToUse = demoSecret
  } else {
    const parsed = secretSchema.safeParse(formData.get("secret"))
    if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? "Invalid secret." }
    if (parsed.data === ADMIN_OPEN_VALUE) return { error: "That secret was not recognised." }
    secretToUse = parsed.data
  }

  try {
    await adminApi("/admin/system", { secret: secretToUse })
  } catch (error) {
    if (error instanceof ApiRequestError && (error.status === 401 || error.status === 403)) {
      return { error: "That admin secret was not recognised." }
    }
    return { error: "Could not reach the server. Please try again shortly." }
  }

  await setAdminCredential(secretToUse)
  redirect("/admin")
}

export async function adminSignOutAction(): Promise<void> {
  await clearAdminCredential()
  redirect((await isOpenAccess()) ? "/login" : "/admin/login")
}

/** Open-access mode only: jump from the admin console into a tenant's own dashboard. */
export async function openAsTenantAction(tenantId: string): Promise<void> {
  const parsed = z.uuid().safeParse(tenantId)
  if (!parsed.success || !(await isOpenAccess())) redirect("/admin")
  await clearSecretKey()
  await setTenantId(parsed.data)
  redirect("/dashboard")
}

