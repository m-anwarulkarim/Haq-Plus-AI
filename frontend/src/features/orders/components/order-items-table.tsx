import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { ReactNode } from "react"
import { formatMoney } from "@/lib/format"

export type ItemRow = {
  key: string
  name: ReactNode
  variantLabel?: string | null
  quantity: number
  unitPrice: string
}

/** Line items with variant labels and a computed total row (decimal-safe via integer minor units). */
const toMinor = (amount: string): number => Math.round(Number(amount) * 100)

type TotalsProps = { total: string; shippingAmount?: string | null; quotedTotal?: string | null; currency: string }

/** True when the customer was quoted a different total than the store's final one. */
export function quoteDiffers(total: string, quotedTotal: string | null | undefined): quotedTotal is string {
  return quotedTotal != null && Number.isFinite(Number(quotedTotal)) && toMinor(quotedTotal) !== toMinor(total)
}

function TotalsRows({ total, shippingAmount, currency }: TotalsProps) {
  const hasShipping = shippingAmount != null && Number.isFinite(Number(shippingAmount))
  return (
    <>
      {hasShipping ? (
        <>
          <TableRow>
            <TableCell colSpan={3} className="text-right text-muted-foreground">Subtotal</TableCell>
            <TableCell className="text-right tabular-nums">{formatMoney((toMinor(total) - toMinor(shippingAmount)) / 100, currency)}</TableCell>
          </TableRow>
          <TableRow>
            <TableCell colSpan={3} className="text-right text-muted-foreground">Delivery charge</TableCell>
            <TableCell className="text-right tabular-nums">{formatMoney(shippingAmount, currency)}</TableCell>
          </TableRow>
        </>
      ) : null}
      <TableRow>
        <TableCell colSpan={3} className="text-right font-medium">{hasShipping ? "Grand total" : "Total"}</TableCell>
        <TableCell className="text-right font-semibold tabular-nums">{formatMoney(total, currency)}</TableCell>
      </TableRow>
    </>
  )
}

export function OrderItemsTable({ items, total, shippingAmount, quotedTotal, currency }: { items: readonly ItemRow[] } & TotalsProps) {
  return (
    <>
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Product</TableHead>
          <TableHead className="text-right">Qty</TableHead>
          <TableHead className="text-right">Unit price</TableHead>
          <TableHead className="text-right">Line total</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((item) => (
          <TableRow key={item.key}>
            <TableCell className="whitespace-normal">
              {item.name}
              {item.variantLabel ? <p className="text-xs text-muted-foreground">{item.variantLabel}</p> : null}
            </TableCell>
            <TableCell className="text-right tabular-nums">{item.quantity}</TableCell>
            <TableCell className="text-right tabular-nums">{formatMoney(item.unitPrice, currency)}</TableCell>
            <TableCell className="text-right tabular-nums">
              {formatMoney((Math.round(Number(item.unitPrice) * 100) * item.quantity) / 100, currency)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
      <TableFooter>
        <TotalsRows total={total} shippingAmount={shippingAmount} currency={currency} />
      </TableFooter>
    </Table>
    {quoteDiffers(total, quotedTotal) ? (
      <p role="note" className="mt-3 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">
        Customer was quoted {formatMoney(quotedTotal, currency)}; the store&apos;s final total is {formatMoney(total, currency)}.
      </p>
    ) : null}
    </>
  )
}
