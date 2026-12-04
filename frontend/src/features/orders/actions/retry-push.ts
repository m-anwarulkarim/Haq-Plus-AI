"use server"

import { revalidatePath } from "next/cache"

import { apiServer } from "@/lib/api-server"
import { ApiRequestError } from "@/lib/http"
import { isUuid } from "@/lib/uuid"
import type { Outcome } from "@/features/integrations/types"
import type { Order } from "@/features/orders/types"

export async function retryOrderPushAction(orderId: string): Promise<Outcome> {
  if (!isUuid(orderId)) return { ok: false, status: 422, message: "Unknown order." }
  try {
    const order = await apiServer<Order>(`/orders/${orderId}/retry-push`, { method: "POST" })
    revalidatePath("/orders")
    revalidatePath(`/orders/${orderId}`)
    const message =
      order.status === "confirmed" ? "Order sent to your store." : `Retry finished: the order is ${order.status}.`
    return { ok: true, message, data: undefined }
  } catch (error) {
    if (error instanceof ApiRequestError) return { ok: false, status: error.status, message: error.message }
    throw error
  }
}
