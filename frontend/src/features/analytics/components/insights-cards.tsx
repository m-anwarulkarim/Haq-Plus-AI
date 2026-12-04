import Link from "next/link"
import { AlertTriangle } from "lucide-react"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { TopCategory, TopProduct } from "@/features/analytics/types"
import { FulfillmentBadge } from "@/features/orders/components/status-badges"
import { FULFILLMENT_STATUSES } from "@/features/orders/types"
import { formatMoney } from "@/lib/format"

type RankRow = { key: string; name: string; quantity: number; revenue: string; href?: string }

function RankTable({ rows, currency, empty }: { rows: readonly RankRow[]; currency: string; empty: string }) {
  if (rows.length === 0) return <p className="text-sm text-muted-foreground">{empty}</p>
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Name</TableHead>
          <TableHead className="text-right">Sold</TableHead>
          <TableHead className="text-right">Revenue</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.key}>
            <TableCell className="max-w-56 truncate">
              {row.href ? <Link href={row.href} className="hover:underline">{row.name}</Link> : row.name}
            </TableCell>
            <TableCell className="text-right tabular-nums">{row.quantity}</TableCell>
            <TableCell className="text-right tabular-nums">{formatMoney(row.revenue, currency)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export function TopProductsCard({ products, currency }: { products: readonly TopProduct[]; currency: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Top products</CardTitle>
        <CardDescription>Best sellers among confirmed orders.</CardDescription>
      </CardHeader>
      <CardContent>
        <RankTable
          currency={currency}
          empty="No confirmed sales yet."
          rows={products.map((product, index) => ({
            key: product.product_id ?? `${product.name}-${index}`,
            name: product.name,
            quantity: product.quantity,
            revenue: product.revenue,
            href: product.product_id ? `/products/${product.product_id}` : undefined,
          }))}
        />
      </CardContent>
    </Card>
  )
}

export function TopCategoriesCard({ categories, currency }: { categories: readonly TopCategory[]; currency: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Top categories</CardTitle>
        <CardDescription>Where the revenue comes from.</CardDescription>
      </CardHeader>
      <CardContent>
        <RankTable
          currency={currency}
          empty="No categorised sales yet."
          rows={categories.map((category) => ({
            key: category.category_id,
            name: category.name,
            quantity: category.quantity,
            revenue: category.revenue,
            href: `/products?category=${encodeURIComponent(category.category_id)}`,
          }))}
        />
      </CardContent>
    </Card>
  )
}

export function FulfillmentCard({ counts, overdue }: { counts: Readonly<Record<string, number>>; overdue: number }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Orders by fulfilment</CardTitle>
        <CardDescription>All orders, grouped by delivery progress.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {overdue > 0 ? (
          <Link
            href="/orders?fulfillment=unfulfilled"
            className="flex items-center gap-2 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-950"
          >
            <AlertTriangle className="size-4 shrink-0" aria-hidden />
            {overdue} confirmed {overdue === 1 ? "order is" : "orders are"} still unfulfilled or processing after 48 hours.
          </Link>
        ) : (
          <p className="text-sm text-muted-foreground">No confirmed order is waiting longer than 48 hours.</p>
        )}
        <ul className="flex flex-col gap-2">
          {FULFILLMENT_STATUSES.map((status) => (
            <li key={status} className="flex items-center justify-between">
              <Link href={`/orders?fulfillment=${status}`} className="hover:opacity-80">
                <FulfillmentBadge status={status} />
              </Link>
              <span className="text-sm tabular-nums">{counts[status] ?? 0}</span>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}
