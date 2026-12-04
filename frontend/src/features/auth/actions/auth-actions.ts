"use server"

import { redirect } from "next/navigation"
import { z } from "zod"

import { ApiRequestError, apiServer } from "@/lib/api-server"
import { getOpenTenants, isOpenAccess } from "@/lib/access"
import {
  clearSecretKey,
  clearTenantId,
  setSecretKey,
  setTenantId,
} from "@/lib/session"
import type { LoginState, Tenant } from "@/features/auth/types"

const loginSchema = z.object({
  secretKey: z
    .string()
    .trim()
    .min(1, "Enter your secret key.")
    .max(200, "That does not look like a secret key.")
    .regex(/^sk_/, "Secret keys start with sk_."),
})

export async function loginAction(
  _previous: LoginState,
  formData: FormData,
): Promise<LoginState> {
  const parsed = loginSchema.safeParse({ secretKey: formData.get("secretKey") })
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? "Invalid key." }
  }

  try {
    await apiServer<Tenant>("/me", { secretKey: parsed.data.secretKey })
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 401) {
      return { error: "That secret key was not recognised." }
    }
    return { error: "Could not reach the server. Please try again shortly." }
  }

  await clearTenantId()
  await setSecretKey(parsed.data.secretKey)
  redirect("/dashboard")
}

/** Open-access mode: pick a tenant account without a password. */
export async function openTenantAction(formData: FormData): Promise<void> {
  const tenantId = z.uuid().safeParse(formData.get("tenantId"))
  if (!tenantId.success || !(await isOpenAccess())) redirect("/login")

  const known = (await getOpenTenants()).some((tenant) => tenant.id === tenantId.data)
  if (!known) redirect("/login")

  await clearSecretKey()
  await setTenantId(tenantId.data)
  redirect("/dashboard")
}

export async function logoutAction(): Promise<void> {
  await clearSecretKey()
  await clearTenantId()
  redirect("/login")
}
