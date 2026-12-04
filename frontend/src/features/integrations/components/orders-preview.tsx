import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { CoverageBars, HttpSummary, PreviewWarnings, RawSample } from "@/features/integrations/components/preview-parts"
import { FulfillmentBadge, PaymentBadge } from "@/features/orders/components/status-badges"
import type { OrdersPreviewResult } from "@/features/integrations/types"
import { formatDateTime, formatMoney } from "@/lib/format"

export function OrdersPreview({ result }: { result: OrdersPreviewResult }) {
  return (
    <div className="flex flex-col gap-4">
      <PreviewWarnings warnings={result.warnings} />
      <HttpSummary status={result.http_status} contentType={result.content_type} count={result.detected_items_count} />
      {result.parsed.length === 0 ? (
        <p className="text-sm text-muted-foreground">No orders could be read with this configuration.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Order</TableHead>
                <TableHead>Fulfilment</TableHead>
                <TableHead>Payment</TableHead>
                <TableHead>Store status</TableHead>
                <TableHead className="text-right">Total</TableHead>
                <TableHead>Customer (masked)</TableHead>
                <TableHead className="text-right">Items</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {result.parsed.map((order) => (
                <TableRow key={order.external_id}>
                  <TableCell className="font-mono text-xs">{order.external_id}</TableCell>
                  <TableCell>{order.fulfillment_status ? <FulfillmentBadge status={order.fulfillment_status} /> : "-"}</TableCell>
                  <TableCell>{order.payment_status ? <PaymentBadge status={order.payment_status} /> : "-"}</TableCell>
                  <TableCell className="text-xs">{order.external_status_text ?? "-"}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {order.total ? formatMoney(order.total, order.currency) : "-"}
                  </TableCell>
                  <TableCell className="text-xs">
                    {[order.customer_name, order.customer_phone, order.customer_email].filter(Boolean).join(" | ") || "-"}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{order.items.length}</TableCell>
                  <TableCell className="text-xs">{order.store_created_at ? formatDateTime(order.store_created_at) : "-"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      <CoverageBars coverage={result.coverage} />
      <RawSample sample={result.sample_raw} />
    </div>
  )
}
