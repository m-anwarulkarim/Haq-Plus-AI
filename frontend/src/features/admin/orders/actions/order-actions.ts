"use server"

import { z } from "zod"

import { adminApi } from "@/lib/admin-api"
import { ApiRequestError } from "@/lib/http"
import { requireUuid } from "@/lib/uuid"
import { failure, runAction } from "@/features/admin/shared/server/run-action"
import type { ActionResult } from "@/features/admin/shared/action-result"
import {
  EXTERNAL_ID_MAX_LENGTH,
  FAILURE_REASON_MAX_LENGTH,
  TRACKING_NUMBER_MAX_LENGTH,
  TRACKING_URL_MAX_LENGTH,
  type AdminOrderDetail,
  type OrderPii,
} from "@/features/admin/orders/types"
import type { Outcome } from "@/features/integrations/types"
import { FULFILLMENT_STATUSES, ORDER_STATUSES, PAYMENT_STATUSES } from "@/features/orders/types"
import { revalidatePath } from "next/cache"

const updateSchema = z.object({
  status: z.enum(ORDER_STATUSES, "Choose a status."),
  fulfillment_status: z.enum(FULFILLMENT_STATUSES, "Choose a fulfilment status."),
  payment_status: z.enum(PAYMENT_STATUSES, "Choose a payment status."),
  failure_reason: z.string().trim().max(FAILURE_REASON_MAX_LENGTH, "Reason is too long."),
  external_order_id: z.string().trim().max(EXTERNAL_ID_MAX_LENGTH, "External ID is too long."),
  tracking_number: z.string().trim().max(TRACKING_NUMBER_MAX_LENGTH, "Tracking number is too long."),
  tracking_url: z
    .string()
    .trim()
    .max(TRACKING_URL_MAX_LENGTH, "Tracking URL is too long.")
    .refine((value) => value === "" || /^https?:\/\/\S+$/.test(value), "Use a full http:// or https:// URL."),
})

export async function updateOrderAction(
  orderId: string,
  _previous: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const text = (key: string) => String(formData.get(key) ?? "")
  const parsed = updateSchema.safeParse({
    status: formData.get("status"),
    fulfillment_status: formData.get("fulfillment_status"),
    payment_status: formData.get("payment_status"),
    failure_reason: text("failure_reason"),
    external_order_id: text("external_order_id"),
    tracking_number: text("tracking_number"),
    tracking_url: text("tracking_url"),
  })
  if (!parsed.success) {
    const errors: Record<string, string> = {}
    for (const issue of parsed.error.issues) errors[String(issue.path[0])] ??= issue.message
    return failure("Please fix the highlighted fields.", errors)
  }

  return runAction(async () => {
    await adminApi(`/admin/orders/${requireUuid(orderId)}`, {
      method: "PATCH",
      body: {
        ...parsed.data,
        failure_reason: parsed.data.failure_reason || null,
        external_order_id: parsed.data.external_order_id || null,
        tracking_number: parsed.data.tracking_number || null,
        tracking_url: parsed.data.tracking_url || null,
      },
    })
    return { message: "Order updated." }
  })
}

export async function deleteOrderAction(orderId: string): Promise<ActionResult> {
  return runAction(async () => {
    await adminApi(`/admin/orders/${requireUuid(orderId)}`, { method: "DELETE" })
    return { message: "Order deleted.", redirectTo: "/admin/orders" }
  })
}

/** Explicit, audited reveal of the decrypted contact details. Called only from a button click. */
export async function revealOrderPiiAction(orderId: string): Promise<Outcome<OrderPii>> {
  try {
    const data = await adminApi<OrderPii>(`/admin/orders/${requireUuid(orderId)}/pii`)
    return { ok: true, message: "Contact details revealed. This view was recorded in the audit log.", data }
  } catch (error) {
    if (error instanceof ApiRequestError) return { ok: false, status: error.status, message: error.message }
    throw error
  }
}

export async function adminRetryPushAction(orderId: string): Promise<Outcome> {
  try {
    const order = await adminApi<AdminOrderDetail>(`/admin/orders/${requireUuid(orderId)}/retry-push`, { method: "POST" })
    revalidatePath("/admin", "layout")
    const message = order.status === "confirmed" ? "Order sent to the store." : `Retry finished: the order is ${order.status}.`
    return { ok: true, message, data: undefined }
  } catch (error) {
    if (error instanceof ApiRequestError) return { ok: false, status: error.status, message: error.message }
    throw error
  }
}
