import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import { StockBadge } from "@/features/products/components/stock-badge"
import type { Variant } from "@/features/products/types"
import { formatMoney } from "@/lib/format"

export function optionsLabel(options: Variant["options"]): string {
  if (!options) return "-"
  const parts = Object.entries(options).map(([label, value]) => `${label}: ${String(value)}`)
  return parts.length > 0 ? parts.join(", ") : "-"
}

type VariantsTableProps = {
  variants: readonly Variant[]
  currency: string
  productPrice: string
}

export function VariantsTable({ variants, currency, productPrice }: VariantsTableProps) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Variant</TableHead>
            <TableHead>Options</TableHead>
            <TableHead>SKU</TableHead>
            <TableHead className="text-right">Price</TableHead>
            <TableHead>Availability</TableHead>
            <TableHead>Status</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {variants.map((variant) => (
            <TableRow key={variant.id}>
              <TableCell className="font-medium">{variant.title ?? variant.external_id}</TableCell>
              <TableCell className="whitespace-normal text-xs">{optionsLabel(variant.options)}</TableCell>
              <TableCell className="font-mono text-xs">{variant.sku ?? "-"}</TableCell>
              <TableCell className="text-right tabular-nums">
                {formatMoney(variant.price ?? productPrice, currency)}
                {variant.price === null ? <span className="block text-[11px] text-muted-foreground">product price</span> : null}
              </TableCell>
              <TableCell>
                <StockBadge stockQuantity={variant.stock_quantity} inStock={variant.in_stock} />
              </TableCell>
              <TableCell>
                <ToneBadge tone={variant.is_active ? "green" : "neutral"}>{variant.is_active ? "Active" : "Inactive"}</ToneBadge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
