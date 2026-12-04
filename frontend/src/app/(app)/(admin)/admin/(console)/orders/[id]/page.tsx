import type { Metadata } from "next"
import { Trash2 } from "lucide-react"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { findConversationIdForOrder } from "@/features/admin/conversations/api/conversation-queries"
import { adminRetryPushAction, deleteOrderAction } from "@/features/admin/orders/actions/order-actions"
import { getOrder } from "@/features/admin/orders/api/order-queries"
import { OrderItemsCard, OrderSummaryCard } from "@/features/admin/orders/components/order-detail"
import { OrderEditForm } from "@/features/admin/orders/components/order-edit-form"
import { OrderPiiCard } from "@/features/admin/orders/components/order-pii-card"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { ConfirmActionButton } from "@/features/admin/shared/components/confirm-action-button"
import { OrderStatusCard } from "@/features/orders/components/order-detail"
import { RetryPushButton } from "@/features/orders/components/retry-push-button"

export const metadata: Metadata = { title: "Order | Platform admin" }

export default async function AdminOrderPage({ params }: PageProps<"/admin/orders/[id]">) {
  const { id } = await params
  const order = await getOrder(id)
  const conversationId = await findConversationIdForOrder(order.tenant.id, order.id)
  const title = order.external_order_id ?? order.reference

  return (
    <>
      <AdminPageHeader
        title={`Order ${title}`}
        crumbs={[{ label: "Orders", href: "/admin/orders" }, { label: title }]}
        actions={
          <>
            {order.status === "failed" ? (
              <RetryPushButton onRetry={adminRetryPushAction.bind(null, order.id)} permanent={order.failure_kind === "permanent"} />
            ) : null}
            <ConfirmActionButton
              variant="destructive"
              title={`Delete order ${title}?`}
              description="The order and its line items are removed permanently. Use this only for mistaken or abusive orders."
              confirmLabel="Delete order"
              action={deleteOrderAction.bind(null, order.id)}
            >
              <Trash2 aria-hidden />
              Delete
            </ConfirmActionButton>
          </>
        }
      />
      <div className="grid gap-4 lg:grid-cols-[1fr_24rem]">
        <div className="flex flex-col gap-4">
          <OrderItemsCard order={order} />
          <OrderPiiCard order={order} />
          <OrderStatusCard order={order} />
          <OrderSummaryCard order={order} conversationId={conversationId} />
        </div>
        <Card className="h-fit">
          <CardHeader>
            <CardTitle>Edit order</CardTitle>
            <CardDescription>Corrections are recorded in the audit log. Store-synced values are overwritten by the next orders sync.</CardDescription>
          </CardHeader>
          <CardContent>
            <OrderEditForm order={order} />
          </CardContent>
        </Card>
      </div>
    </>
  )
}
