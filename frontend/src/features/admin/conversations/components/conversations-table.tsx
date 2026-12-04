import Link from "next/link"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { ConversationListItem } from "@/features/admin/conversations/types"
import { EmptyPanel } from "@/features/admin/shared/components/empty-panel"
import { CELL_CLASS, HEAD_CLASS, TableShell } from "@/features/admin/shared/components/table-shell"
import { formatDateTime } from "@/lib/format"

type ConversationsTableProps = {
  conversations: readonly ConversationListItem[]
  showTenant: boolean
}

export function ConversationsTable({ conversations, showTenant }: ConversationsTableProps) {
  if (conversations.length === 0) {
    return (
      <EmptyPanel
        title="No conversations yet"
        description="Chats between storefront visitors and the AI assistant will appear here."
      />
    )
  }

  return (
    <TableShell>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40">
            <TableHead className={HEAD_CLASS}>Customer</TableHead>
            {showTenant ? <TableHead className={HEAD_CLASS}>Tenant</TableHead> : null}
            <TableHead className={`${HEAD_CLASS} text-right`}>Messages</TableHead>
            <TableHead className={HEAD_CLASS}>Order</TableHead>
            <TableHead className={HEAD_CLASS}>Started</TableHead>
            <TableHead className={HEAD_CLASS}>Last message</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {conversations.map((conversation) => (
            <TableRow key={conversation.id}>
              <TableCell className={`${CELL_CLASS} max-w-48 truncate`}>
                <Link href={`/admin/conversations/${conversation.id}`} className="font-medium hover:underline">
                  {conversation.customer_ref}
                </Link>
              </TableCell>
              {showTenant ? (
                <TableCell className={CELL_CLASS}>
                  <Link href={`/admin/tenants/${conversation.tenant.id}`} className="hover:underline">
                    {conversation.tenant.name}
                  </Link>
                </TableCell>
              ) : null}
              <TableCell className={`${CELL_CLASS} text-right tabular-nums`}>{conversation.message_count}</TableCell>
              <TableCell className={CELL_CLASS}>
                {conversation.order_id ? (
                  <Link href={`/admin/orders/${conversation.order_id}`} className="font-mono text-xs hover:underline">
                    {conversation.order_reference}
                  </Link>
                ) : (
                  <span className="text-muted-foreground">None</span>
                )}
              </TableCell>
              <TableCell className={`${CELL_CLASS} text-muted-foreground`}>{formatDateTime(conversation.created_at)}</TableCell>
              <TableCell className={`${CELL_CLASS} text-muted-foreground`}>{formatDateTime(conversation.last_message_at)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableShell>
  )
}
