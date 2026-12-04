import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { KeyValueList, type KeyValue } from "@/features/admin/shared/components/key-value-list"
import { FailureInfo } from "@/features/orders/components/failure-info"
import { OrderBadgesRow } from "@/features/orders/components/order-badges-row"
import { OrderItemsTable } from "@/features/orders/components/order-items-table"
import { TrackingLink } from "@/features/orders/components/tracking-link"
import type { OrderCore, OrderItem } from "@/features/orders/types"
import { formatDateTime } from "@/lib/format"

type OrderLike = OrderCore & { items: readonly OrderItem[] }

export function OrderItemsCard({ order }: { order: OrderLike }) {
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
          items={order.items.map((item, index) => ({
            key: `${item.product_name}-${index}`,
            name: item.product_name,
            variantLabel: item.variant_label,
            quantity: item.quantity,
            unitPrice: item.unit_price,
          }))}
        />
      </CardContent>
    </Card>
  )
}

/** Status, tracking and a dated timeline. Shared by the tenant and admin detail pages. */
export function OrderStatusCard({ order, extra = [] }: { order: OrderLike; extra?: readonly KeyValue[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Status</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <OrderBadgesRow order={order} />
        <FailureInfo order={order} detailed />
        <KeyValueList
          items={[
            { label: "Store status", value: order.external_status_text ?? "-" },
            { label: "Store order id", value: order.external_order_id ?? "Not set" },
            { label: "Tracking", value: <TrackingLink number={order.tracking_number} url={order.tracking_url} /> },
            ...extra,
          ]}
        />
        <div>
          <h3 className="mb-2 text-sm font-medium">Timeline</h3>
          <ol className="flex flex-col gap-1.5 border-l pl-4 text-sm">
            <li>Placed in HaqPlus: {formatDateTime(order.created_at)}</li>
            {order.store_created_at ? <li>Created in your store: {formatDateTime(order.store_created_at)}</li> : null}
            {order.store_updated_at ? <li>Last updated in your store: {formatDateTime(order.store_updated_at)}</li> : null}
            {order.pii_erased_at ? <li>Customer details erased: {formatDateTime(order.pii_erased_at)}</li> : null}
          </ol>
        </div>
      </CardContent>
    </Card>
  )
}

export function ContactCard({ order }: { order: OrderCore }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Customer and delivery</CardTitle>
      </CardHeader>
      <CardContent>
        {order.pii_erased_at ? (
          <p className="text-sm text-muted-foreground">Customer details were erased on {formatDateTime(order.pii_erased_at)}. The sale itself is kept.</p>
        ) : (
          <KeyValueList
            items={[
              { label: "Name", value: order.customer_name ?? "-" },
              { label: "Phone", value: order.customer_phone ?? "-" },
              { label: "Email", value: order.customer_email ?? "-" },
              { label: "Address", value: order.shipping_address ?? "-" },
              { label: "Chat visitor", value: <span className="break-all font-mono text-xs">{order.customer_ref}</span> },
            ]}
          />
        )}
      </CardContent>
    </Card>
  )
}
