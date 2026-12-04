import type { Metadata } from "next"
import Link from "next/link"
import { Trash2 } from "lucide-react"

import { deleteConversationAction } from "@/features/admin/conversations/actions/conversation-actions"
import { getConversation } from "@/features/admin/conversations/api/conversation-queries"
import { Transcript } from "@/features/admin/conversations/components/transcript"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { ConfirmActionButton } from "@/features/admin/shared/components/confirm-action-button"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { formatDateTime } from "@/lib/format"

export const metadata: Metadata = { title: "Conversation | Platform admin" }

export default async function AdminConversationPage({ params }: PageProps<"/admin/conversations/[id]">) {
  const { id } = await params
  const conversation = await getConversation(id)

  return (
    <>
      <AdminPageHeader
        title="Conversation"
        description={conversation.customer_ref}
        crumbs={[{ label: "Conversations", href: "/admin/conversations" }, { label: conversation.customer_ref }]}
        actions={
          <ConfirmActionButton
            variant="destructive"
            title="Delete this conversation?"
            description="The transcript is removed permanently. Any order placed in it is kept."
            confirmLabel="Delete conversation"
            action={deleteConversationAction.bind(null, conversation.id)}
          >
            <Trash2 aria-hidden />
            Delete
          </ConfirmActionButton>
        }
      />
      <div className="grid gap-5 lg:grid-cols-[1fr_20rem]">
        <section className="rounded-lg border bg-card p-4">
          <Transcript messages={conversation.messages} />
        </section>
        <aside className="h-fit rounded-lg border bg-card p-4">
          <KeyValueList
            items={[
              {
                label: "Tenant",
                value: (
                  <Link href={`/admin/tenants/${conversation.tenant.id}`} className="hover:underline">
                    {conversation.tenant.name}
                  </Link>
                ),
              },
              { label: "Customer", value: <span className="break-all">{conversation.customer_ref}</span> },
              { label: "Messages", value: conversation.message_count },
              { label: "Started", value: formatDateTime(conversation.created_at) },
              { label: "Last message", value: formatDateTime(conversation.last_message_at) },
              {
                label: "Order",
                value: conversation.order_id ? (
                  <Link href={`/admin/orders/${conversation.order_id}`} className="underline underline-offset-4">
                    {conversation.order_reference}
                  </Link>
                ) : (
                  "None"
                ),
              },
            ]}
          />
        </aside>
      </div>
    </>
  )
}
