import Link from "next/link"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { AdminOrderDetail } from "@/features/admin/orders/types"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { OrderItemsTable } from "@/features/orders/components/order-items-table"

export function OrderItemsCard({ order }: { order: AdminOrderDetail }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Items</CardTitle>
      </CardHeader>
      <CardContent>
        <OrderItemsTable
          currency={order.currency}
          total={order.total}
          shippingAmount={order.shipping_amount}
          quotedTotal={order.quoted_total}
          items={order.items.map((item) => ({
            key: item.id,
            name: item.product_id ? (
              <Link href={`/admin/products/${item.product_id}`} className="hover:underline">{item.product_name}</Link>
            ) : (
              item.product_name
            ),
            variantLabel: item.variant_label,
            quantity: item.quantity,
            unitPrice: item.unit_price,
          }))}
        />
      </CardContent>
    </Card>
  )
}

export function OrderSummaryCard({ order, conversationId }: { order: AdminOrderDetail; conversationId: string | null }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Summary</CardTitle>
      </CardHeader>
      <CardContent>
        <KeyValueList
          items={[
            {
              label: "Tenant",
              value: <Link href={`/admin/tenants/${order.tenant.id}`} className="hover:underline">{order.tenant.name}</Link>,
            },
            { label: "Reference", value: <span className="break-all font-mono text-xs">{order.reference}</span> },
            { label: "Chat visitor", value: <span className="break-all">{order.customer_ref}</span> },
            {
              label: "Conversation",
              value: conversationId ? (
                <Link href={`/admin/conversations/${conversationId}`} className="underline underline-offset-4">View transcript</Link>
              ) : (
                "Not found"
              ),
            },
          ]}
        />
      </CardContent>
    </Card>
  )
}
