import { OrderStatusBadge } from "@/features/orders/components/order-status-badge"
import { FulfillmentBadge, PaymentBadge, SourceBadge } from "@/features/orders/components/status-badges"
import type { OrderCore } from "@/features/orders/types"

/** Placement, fulfilment, payment and source badges for one order. */
export function OrderBadgesRow({ order }: { order: Pick<OrderCore, "status" | "fulfillment_status" | "payment_status" | "source"> }) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <OrderStatusBadge status={order.status} />
      <FulfillmentBadge status={order.fulfillment_status} />
      <PaymentBadge status={order.payment_status} />
      <SourceBadge source={order.source} />
    </div>
  )
}
