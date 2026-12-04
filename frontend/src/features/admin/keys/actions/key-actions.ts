"use server"

import { z } from "zod"

import { adminApi } from "@/lib/admin-api"
import { requireUuid } from "@/lib/uuid"
import { failure, runAction } from "@/features/admin/shared/server/run-action"
import type { ActionResult } from "@/features/admin/shared/action-result"
import type { IssuedKey } from "@/features/admin/keys/types"

const labelSchema = z.string().trim().min(1, "Give the key a label.").max(100, "Label is too long.")

export async function createKeyAction(
  tenantId: string,
  _previous: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const label = labelSchema.safeParse(formData.get("label"))
  if (!label.success) return failure(label.error.issues[0]?.message ?? "Invalid label.", { label: label.error.issues[0]?.message ?? "Invalid label." })

  return runAction(async () => {
    const issued = await adminApi<IssuedKey>(`/admin/tenants/${requireUuid(tenantId)}/keys`, {
      method: "POST",
      body: { label: label.data },
    })
    return {
      message: `Key "${issued.key.label}" created.`,
      secret: {
        title: "New API key",
        description: `Key "${issued.key.label}" is ready to use.`,
        publicKey: issued.key.public_key,
        secretKey: issued.secret_key,
      },
    }
  })
}

export async function setKeyActiveAction(keyId: string, isActive: boolean): Promise<ActionResult> {
  return runAction(async () => {
    await adminApi(`/admin/keys/${requireUuid(keyId)}`, { method: "PATCH", body: { is_active: isActive } })
    return { message: isActive ? "Key activated." : "Key deactivated." }
  })
}

export async function rotateKeyAction(keyId: string): Promise<ActionResult> {
  return runAction(async () => {
    const issued = await adminApi<IssuedKey>(`/admin/keys/${requireUuid(keyId)}/rotate`, { method: "POST" })
    return {
      message: "Key rotated. The old secret no longer works.",
      secret: {
        title: "Rotated API key",
        description: `New credentials for "${issued.key.label}". The previous secret was revoked.`,
        publicKey: issued.key.public_key,
        secretKey: issued.secret_key,
      },
    }
  })
}

export async function deleteKeyAction(keyId: string): Promise<ActionResult> {
  return runAction(async () => {
    await adminApi(`/admin/keys/${requireUuid(keyId)}`, { method: "DELETE" })
    return { message: "Key deleted." }
  })
}
