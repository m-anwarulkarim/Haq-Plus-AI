import "server-only"

import { cache } from "react"

import { adminApi } from "@/lib/admin-api"
import { buildQuery } from "@/lib/search-params"
import { requireUuid } from "@/lib/uuid"
import { DEFAULT_PAGE_SIZE, type Page } from "@/features/admin/shared/types"
import type { ConversationDetail, ConversationListItem } from "@/features/admin/conversations/types"

export function listConversations(tenantId: string | undefined, page: number): Promise<Page<ConversationListItem>> {
  return adminApi(
    `/admin/conversations${buildQuery({ tenant_id: tenantId, page, page_size: DEFAULT_PAGE_SIZE })}`,
  )
}

export const getConversation = cache((conversationId: string): Promise<ConversationDetail> =>
  adminApi<ConversationDetail>(`/admin/conversations/${requireUuid(conversationId)}`, { notFoundOn404: true }),
)

const LOOKUP_PAGE_SIZE = 100

/**
 * The API has no order filter on conversations, so the link is found among the
 * tenant's 100 most recent conversations. Older orders show no link.
 */
export async function findConversationIdForOrder(tenantId: string, orderId: string): Promise<string | null> {
  const page = await adminApi<Page<ConversationListItem>>(
    `/admin/conversations${buildQuery({ tenant_id: tenantId, page: 1, page_size: LOOKUP_PAGE_SIZE })}`,
  )
  return page.items.find((conversation) => conversation.order_id === orderId)?.id ?? null
}
