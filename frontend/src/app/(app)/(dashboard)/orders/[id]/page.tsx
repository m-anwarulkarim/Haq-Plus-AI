import Link from "next/link"
import { notFound } from "next/navigation"

import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { buttonVariants } from "@/components/ui/button"
import { retryOrderPushAction } from "@/features/orders/actions/retry-push"
import { findOrder } from "@/features/orders/api/get-orders"
import { ContactCard, OrderItemsCard, OrderStatusCard } from "@/features/orders/components/order-detail"
import { RetryPushButton } from "@/features/orders/components/retry-push-button"
import type { Order } from "@/features/orders/types"
import { messageOrRethrow } from "@/lib/api-server"
import { isUuid } from "@/lib/uuid"

export default async function OrderPage({ params }: PageProps<"/orders/[id]">) {
  const { id } = await params
  if (!isUuid(id)) notFound()

  let order: Order | null
  try {
    order = await findOrder(id)
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }
  if (!order) notFound()

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader title={`Order ${order.external_order_id ?? order.reference}`} description={`Reference ${order.reference}`} />
        <div className="flex items-center gap-2">
          {order.status === "failed" ? (
            <RetryPushButton onRetry={retryOrderPushAction.bind(null, order.id)} permanent={order.failure_kind === "permanent"} />
          ) : null}
          <Link href="/orders" className={buttonVariants({ variant: "outline", size: "sm" })}>Back to orders</Link>
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_24rem]">
        <div className="flex flex-col gap-4">
          <OrderItemsCard order={order} />
          <ContactCard order={order} />
        </div>
        <OrderStatusCard order={order} />
      </div>
    </>
  )
}
