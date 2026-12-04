import type { TenantRef } from "@/features/admin/shared/types"

export type ConversationListItem = {
  id: string
  tenant: TenantRef
  customer_ref: string
  message_count: number
  created_at: string
  last_message_at: string
  order_id: string | null
  order_reference: string | null
}

export type TranscriptMessage = {
  role: "user" | "assistant"
  content: string
  at: string | null
}

export type ConversationDetail = ConversationListItem & {
  messages: TranscriptMessage[]
}
