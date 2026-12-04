"use server"

import { adminApi } from "@/lib/admin-api"
import { requireUuid } from "@/lib/uuid"
import { runAction } from "@/features/admin/shared/server/run-action"
import type { ActionResult } from "@/features/admin/shared/action-result"

export async function deleteConversationAction(conversationId: string): Promise<ActionResult> {
  return runAction(async () => {
    await adminApi(`/admin/conversations/${requireUuid(conversationId)}`, { method: "DELETE" })
    return { message: "Conversation deleted.", redirectTo: "/admin/conversations" }
  })
}
