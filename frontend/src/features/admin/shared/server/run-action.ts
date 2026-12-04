import "server-only"

import { revalidatePath } from "next/cache"

import { ApiRequestError } from "@/lib/http"
import type { ActionResult } from "@/features/admin/shared/action-result"

type Success = Omit<ActionResult, "status" | "nonce"> & { message: string }

/**
 * Runs an admin mutation and converts API failures into a displayable result.
 * Framework control flow (redirect/notFound) keeps propagating.
 */
export async function runAction<Extra extends object = object>(
  task: () => Promise<Success & Extra>,
): Promise<ActionResult & Partial<Extra>> {
  const nonce = Date.now()
  try {
    const result = await task()
    revalidatePath("/admin", "layout")
    return { ...result, status: "success", nonce }
  } catch (error) {
    if (error instanceof ApiRequestError) {
      return { status: "error", message: error.message, nonce } as ActionResult & Partial<Extra>
    }
    throw error
  }
}

export function failure(message: string, fieldErrors?: Record<string, string>): ActionResult {
  return { status: "error", message, fieldErrors, nonce: Date.now() }
}
