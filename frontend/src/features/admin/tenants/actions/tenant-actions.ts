"use server"

import { z } from "zod"

import { adminApi } from "@/lib/admin-api"
import { requireUuid } from "@/lib/uuid"
import { failure, runAction } from "@/features/admin/shared/server/run-action"
import type { ActionResult } from "@/features/admin/shared/action-result"
import {
  ERASE_CONFIRMATION,
  ERASE_IDENTIFIERS,
  INSTRUCTIONS_MAX_LENGTH,
  NOTES_MAX_LENGTH,
  PII_RETENTION_MAX_DAYS,
  PII_RETENTION_MIN_DAYS,
  type EraseCounts,
  SLUG_PATTERN,
  type TenantCreated,
  type TenantPatch,
} from "@/features/admin/tenants/types"

const profileSchema = z.object({
  name: z.string().trim().min(1, "Name is required.").max(200, "Name is too long."),
  slug: z
    .string()
    .trim()
    .regex(SLUG_PATTERN, "Use 2-99 lowercase letters, numbers or hyphens, starting with a letter or number."),
  contact_email: z
    .string()
    .trim()
    .max(320, "Email is too long.")
    .refine((value) => value === "" || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value), "Enter a valid email address."),
  notes: z.string().trim().max(NOTES_MAX_LENGTH, `Notes can be up to ${NOTES_MAX_LENGTH} characters.`),
})

function profileInput(formData: FormData) {
  const text = (key: string) => String(formData.get(key) ?? "")
  return profileSchema.safeParse({
    name: text("name"),
    slug: text("slug"),
    contact_email: text("contact_email"),
    notes: text("notes"),
  })
}

function firstErrors(error: z.ZodError): Record<string, string> {
  const errors: Record<string, string> = {}
  for (const issue of error.issues) {
    errors[String(issue.path[0] ?? "form")] ??= issue.message
  }
  return errors
}

export type TenantCredentials = {
  tenantId: string
  name: string
  publicKey: string
  secretKey: string
}

export type CreateTenantResult = ActionResult & { credentials?: TenantCredentials }

export async function createTenantAction(
  _previous: CreateTenantResult,
  formData: FormData,
): Promise<CreateTenantResult> {
  const parsed = profileInput(formData)
  if (!parsed.success) return failure("Please fix the highlighted fields.", firstErrors(parsed.error))
  const { contact_email, notes, ...rest } = parsed.data

  return runAction<{ credentials: TenantCredentials }>(async () => {
    const created = await adminApi<TenantCreated>("/admin/tenants", {
      method: "POST",
      body: { ...rest, contact_email: contact_email || null, notes: notes || null },
    })
    return {
      message: `Tenant ${created.tenant.name} created.`,
      credentials: {
        tenantId: created.tenant.id,
        name: created.tenant.name,
        publicKey: created.public_key,
        secretKey: created.secret_key,
      },
    }
  })
}

async function patchTenant(tenantId: string, patch: TenantPatch, message: string): Promise<ActionResult> {
  return runAction(async () => {
    await adminApi(`/admin/tenants/${requireUuid(tenantId)}`, { method: "PATCH", body: patch })
    return { message }
  })
}

export async function saveTenantProfileAction(
  tenantId: string,
  _previous: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const parsed = profileInput(formData)
  if (!parsed.success) return failure("Please fix the highlighted fields.", firstErrors(parsed.error))
  const { contact_email, notes, ...rest } = parsed.data
  return patchTenant(
    tenantId,
    { ...rest, contact_email: contact_email || null, notes: notes || null },
    "Tenant details saved.",
  )
}

export async function saveAssistantInstructionsAction(
  tenantId: string,
  _previous: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const text = String(formData.get("assistant_instructions") ?? "").trim()
  if (text.length > INSTRUCTIONS_MAX_LENGTH) {
    return failure(`Instructions can be up to ${INSTRUCTIONS_MAX_LENGTH} characters.`)
  }
  return patchTenant(tenantId, { assistant_instructions: text || null }, "Assistant instructions saved.")
}

const toggleSchema = z.enum([
  "is_active",
  "chat_enabled",
  "image_search_enabled",
  "live_call_enabled",
  "web_push_enabled",
  "merchant_ai_enabled",
])
const TOGGLE_MESSAGES = {
  is_active: ["Tenant suspended.", "Tenant reactivated."],
  chat_enabled: ["Chat disabled.", "Chat enabled."],
  image_search_enabled: ["Image search disabled.", "Image search enabled."],
  live_call_enabled: ["Live voice calling disabled.", "Live voice calling enabled."],
  web_push_enabled: ["Web Push call wakeup disabled.", "Web Push call wakeup enabled."],
  merchant_ai_enabled: ["Merchant Admin AI suite disabled.", "Merchant Admin AI suite enabled."],
} as const

export async function setTenantFlagAction(
  tenantId: string,
  flag: string,
  value: boolean,
): Promise<ActionResult> {
  const parsed = toggleSchema.safeParse(flag)
  if (!parsed.success) return failure("Unknown setting.")
  const [off, on] = TOGGLE_MESSAGES[parsed.data]
  return patchTenant(tenantId, { [parsed.data]: value }, value ? on : off)
}

export async function saveTenantAiSubscriptionAction(
  tenantId: string,
  payload: {
    plan_name: string
    monthly_fee_bdt: number
    subscription_expires_at: string | null
    merchant_ai_features: Record<string, boolean>
    portal_menus: string[]
  },
): Promise<ActionResult> {
  const planName = payload.plan_name.trim() || "Enterprise AI"
  const fee = Math.max(0, Math.min(500000, Math.round(Number(payload.monthly_fee_bdt) || 0)))
  return patchTenant(
    tenantId,
    {
      plan_name: planName,
      monthly_fee_bdt: fee,
      subscription_expires_at: payload.subscription_expires_at || null,
      merchant_ai_features: payload.merchant_ai_features,
      portal_menus: payload.portal_menus,
    },
    "AI subscription plan, menu locks & granular AI features saved.",
  )
}

export async function deleteTenantAction(tenantId: string, confirmSlug: string): Promise<ActionResult> {
  if (!confirmSlug) return failure("Type the tenant slug to confirm.")
  return runAction(async () => {
    await adminApi(
      `/admin/tenants/${requireUuid(tenantId)}?confirm_slug=${encodeURIComponent(confirmSlug)}`,
      { method: "DELETE" },
    )
    return { message: "Tenant deleted with all of its data.", redirectTo: "/admin/tenants" }
  })
}

export async function saveRetentionAction(
  tenantId: string,
  _previous: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const text = String(formData.get("pii_retention_days") ?? "").trim()
  if (text === "") {
    return patchTenant(tenantId, { pii_retention_days: null }, "Customer details are now kept until erased manually.")
  }
  const days = Number(text)
  if (!Number.isInteger(days) || days < PII_RETENTION_MIN_DAYS || days > PII_RETENTION_MAX_DAYS) {
    return failure("Please fix the highlighted fields.", {
      pii_retention_days: `Enter a whole number between ${PII_RETENTION_MIN_DAYS} and ${PII_RETENTION_MAX_DAYS}, or leave empty to keep forever.`,
    })
  }
  return patchTenant(tenantId, { pii_retention_days: days }, `Customer details are erased after ${days} days.`)
}

const eraseSchema = z.object({
  identifier: z.enum(ERASE_IDENTIFIERS, "Choose what to search by."),
  value: z.string().trim().min(1, "Enter the value to erase.").max(320, "Value is too long."),
  confirmation: z.literal(ERASE_CONFIRMATION, `Type ${ERASE_CONFIRMATION} to confirm.`),
})

export async function eraseCustomerDataAction(
  tenantId: string,
  identifier: string,
  value: string,
  confirmation: string,
): Promise<ActionResult & { counts?: EraseCounts }> {
  const parsed = eraseSchema.safeParse({ identifier, value, confirmation })
  if (!parsed.success) return failure(parsed.error.issues[0]?.message ?? "Check the form.")

  return runAction<{ counts: EraseCounts }>(async () => {
    const counts = await adminApi<EraseCounts>(`/admin/tenants/${requireUuid(tenantId)}/erase-customer-data`, {
      method: "POST",
      body: { [parsed.data.identifier]: parsed.data.value },
    })
    return {
      message: `Erased ${counts.orders_erased} orders, cleared ${counts.conversations_cleared} conversations, removed ${counts.memories_removed} memories.`,
      counts,
    }
  })
}
