import Link from "next/link"

import { EmptyState } from "@/components/shared/empty-state"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { FailureInfo } from "@/features/orders/components/failure-info"
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge"
import { FulfillmentBadge, PaymentBadge, SourceBadge } from "@/features/orders/components/status-badges"
import { TrackingLink } from "@/features/orders/components/tracking-link"
import { formatDateTime, formatMoney } from "@/lib/format"
import type { Order } from "@/features/orders/types"

type OrdersListProps = { orders: readonly Order[]; filtered: boolean }

export function OrdersList({ orders, filtered }: OrdersListProps) {
  if (orders.length === 0) {
    return (
      <EmptyState
        title={filtered ? "No matching orders" : "No orders yet"}
        description={filtered ? "Try different filters." : "Orders placed through the AI assistant, and orders imported from your store, appear here."}
      />
    )
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Order</TableHead>
          <TableHead>Source</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Fulfilment</TableHead>
          <TableHead>Payment</TableHead>
          <TableHead>Tracking</TableHead>
          <TableHead className="text-right">Items</TableHead>
          <TableHead className="text-right">Total</TableHead>
          <TableHead>Placed</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {orders.map((order) => (
          <TableRow key={order.id}>
            <TableCell>
              <Link href={`/orders/${order.id}`} className="font-mono text-xs font-medium hover:underline">
                {order.external_order_id ?? order.reference}
              </Link>
            </TableCell>
            <TableCell><SourceBadge source={order.source} /></TableCell>
            <TableCell className="whitespace-normal">
              <div className="flex flex-col gap-1">
                <OrderStatusBadge status={order.status} />
                <FailureInfo order={order} />
              </div>
            </TableCell>
            <TableCell className="whitespace-normal">
              <FulfillmentBadge status={order.fulfillment_status} />
              {order.external_status_text ? <p className="mt-1 text-xs text-muted-foreground">Store: {order.external_status_text}</p> : null}
            </TableCell>
            <TableCell><PaymentBadge status={order.payment_status} /></TableCell>
            <TableCell><TrackingLink number={order.tracking_number} url={order.tracking_url} /></TableCell>
            <TableCell className="text-right tabular-nums">{order.items.length}</TableCell>
            <TableCell className="text-right tabular-nums">{formatMoney(order.total, order.currency)}</TableCell>
            <TableCell className="whitespace-nowrap">{formatDateTime(order.store_created_at ?? order.created_at)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
