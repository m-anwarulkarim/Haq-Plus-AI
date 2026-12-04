"use server"

import { revalidatePath } from "next/cache"

import { ApiRequestError, apiServer } from "@/lib/api-server"
import type { SyncResult, SyncState } from "@/features/products/types"

export async function syncProductsAction(): Promise<SyncState> {
  const nonce = Date.now()
  try {
    const result = await apiServer<SyncResult>("/integrations/sync", { method: "POST" })
    revalidatePath("/products")
    revalidatePath("/dashboard")
    return {
      status: "success",
      nonce,
      message: `Sync complete: ${result.created} new, ${result.updated} updated, ${result.skipped} skipped, ${result.deactivated} deactivated.`,
    }
  } catch (error) {
    if (error instanceof ApiRequestError) {
      const message =
        error.status === 409
          ? "No integration configured yet. Set it up under Settings > Integrations."
          : error.message
      return { status: "error", nonce, message }
    }
    throw error
  }
}
