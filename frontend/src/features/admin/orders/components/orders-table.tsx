import Link from "next/link"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { AdminOrderListItem } from "@/features/admin/orders/types"
import { EmptyPanel } from "@/features/admin/shared/components/empty-panel"
import { CELL_CLASS, HEAD_CLASS, TableShell } from "@/features/admin/shared/components/table-shell"
import { FailureInfo } from "@/features/orders/components/failure-info"
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge"
import { FulfillmentBadge, PaymentBadge, SourceBadge } from "@/features/orders/components/status-badges"
import { TrackingLink } from "@/features/orders/components/tracking-link"
import { formatDateTime, formatMoney } from "@/lib/format"

type OrdersTableProps = {
  orders: readonly AdminOrderListItem[]
  showTenant: boolean
  filtered: boolean
}

export function OrdersTable({ orders, showTenant, filtered }: OrdersTableProps) {
  if (orders.length === 0) {
    return (
      <EmptyPanel
        title={filtered ? "No matching orders" : "No orders yet"}
        description={filtered ? "Try different filters, a date range or search term." : "Orders placed through the assistant or imported from a store appear here."}
      />
    )
  }

  return (
    <TableShell>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40">
            <TableHead className={HEAD_CLASS}>Order</TableHead>
            {showTenant ? <TableHead className={HEAD_CLASS}>Tenant</TableHead> : null}
            <TableHead className={HEAD_CLASS}>Source</TableHead>
            <TableHead className={HEAD_CLASS}>Status</TableHead>
            <TableHead className={HEAD_CLASS}>Fulfilment</TableHead>
            <TableHead className={HEAD_CLASS}>Payment</TableHead>
            <TableHead className={HEAD_CLASS}>Tracking</TableHead>
            <TableHead className={`${HEAD_CLASS} text-right`}>Total</TableHead>
            <TableHead className={HEAD_CLASS}>Placed</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {orders.map((order) => (
            <TableRow key={order.id}>
              <TableCell className={CELL_CLASS}>
                <Link href={`/admin/orders/${order.id}`} className="font-mono text-xs font-medium hover:underline">
                  {order.external_order_id ?? order.reference}
                </Link>
                <p className="text-[11px] text-muted-foreground">{order.items_count} items</p>
              </TableCell>
              {showTenant ? (
                <TableCell className={CELL_CLASS}>
                  <Link href={`/admin/tenants/${order.tenant.id}`} className="hover:underline">{order.tenant.name}</Link>
                </TableCell>
              ) : null}
              <TableCell className={CELL_CLASS}><SourceBadge source={order.source} /></TableCell>
              <TableCell className={`${CELL_CLASS} whitespace-normal`}>
                <OrderStatusBadge status={order.status} />
                <div className="mt-1"><FailureInfo order={order} /></div>
              </TableCell>
              <TableCell className={`${CELL_CLASS} whitespace-normal`}>
                <FulfillmentBadge status={order.fulfillment_status} />
                {order.external_status_text ? <p className="mt-1 text-xs text-muted-foreground">Store: {order.external_status_text}</p> : null}
              </TableCell>
              <TableCell className={CELL_CLASS}><PaymentBadge status={order.payment_status} /></TableCell>
              <TableCell className={CELL_CLASS}><TrackingLink number={order.tracking_number} url={order.tracking_url} /></TableCell>
              <TableCell className={`${CELL_CLASS} text-right tabular-nums`}>{formatMoney(order.total, order.currency)}</TableCell>
              <TableCell className={`${CELL_CLASS} whitespace-nowrap text-muted-foreground`}>{formatDateTime(order.store_created_at ?? order.created_at)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableShell>
  )
}
