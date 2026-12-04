import Link from "next/link"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ProductThumb } from "@/features/admin/catalog/components/product-thumb"
import type { AdminProduct } from "@/features/admin/catalog/types"
import { EmptyPanel } from "@/features/admin/shared/components/empty-panel"
import { Badge } from "@/components/ui/badge"
import { StockBadge } from "@/features/products/components/stock-badge"
import { ActiveBadge, ToneBadge } from "@/features/admin/shared/components/status-badges"
import { CELL_CLASS, HEAD_CLASS, TableShell } from "@/features/admin/shared/components/table-shell"
import { formatDateTime, formatMoney } from "@/lib/format"

type ProductsTableProps = {
  products: readonly AdminProduct[]
  showTenant: boolean
  filtered: boolean
  /** Where "Add product" leads when the catalog is empty. */
  addHref: string
}

export function ProductsTable({ products, showTenant, filtered, addHref }: ProductsTableProps) {
  if (products.length === 0) {
    return filtered ? (
      <EmptyPanel title="No matching products" description="Try a different search term or clear the filters." />
    ) : (
      <EmptyPanel
        title="No products yet"
        description="Add products by hand, or connect the store's API under Integration and sync."
        action={{ label: "Add product", href: addHref }}
      />
    )
  }

  return (
    <TableShell>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40">
            <TableHead className="w-12">
              <span className="sr-only">Image</span>
            </TableHead>
            <TableHead className={HEAD_CLASS}>Product</TableHead>
            {showTenant ? <TableHead className={HEAD_CLASS}>Tenant</TableHead> : null}
            <TableHead className={HEAD_CLASS}>SKU / brand</TableHead>
            <TableHead className={HEAD_CLASS}>Categories</TableHead>
            <TableHead className={`${HEAD_CLASS} text-right`}>Price</TableHead>
            <TableHead className={HEAD_CLASS}>Stock</TableHead>
            <TableHead className={`${HEAD_CLASS} text-right`}>Variants</TableHead>
            <TableHead className={HEAD_CLASS}>Source</TableHead>
            <TableHead className={HEAD_CLASS}>Status</TableHead>
            <TableHead className={HEAD_CLASS}>Updated</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {products.map((product) => (
            <TableRow key={product.id}>
              <TableCell className={CELL_CLASS}>
                <ProductThumb imageUrl={product.image_url} name={product.name} />
              </TableCell>
              <TableCell className={`${CELL_CLASS} whitespace-normal`}>
                <Link href={`/admin/products/${product.id}`} className="font-medium hover:underline">
                  {product.name}
                </Link>
                {product.description ? (
                  <p className="line-clamp-1 max-w-sm text-xs text-muted-foreground">{product.description}</p>
                ) : null}
              </TableCell>
              {showTenant ? (
                <TableCell className={CELL_CLASS}>
                  <Link href={`/admin/tenants/${product.tenant_id}`} className="hover:underline">
                    {product.tenant_name}
                  </Link>
                </TableCell>
              ) : null}
              <TableCell className={`${CELL_CLASS} whitespace-normal text-xs`}>
                <p className="font-mono">{product.sku ?? "-"}</p>
                <p className="text-muted-foreground">{product.brand ?? ""}</p>
              </TableCell>
              <TableCell className={`${CELL_CLASS} whitespace-normal`}>
                <div className="flex max-w-44 flex-wrap gap-1">
                  {(product.categories ?? []).map((category) => (
                    <Badge key={category.id} variant="outline">{category.name}</Badge>
                  ))}
                </div>
              </TableCell>
              <TableCell className={`${CELL_CLASS} text-right tabular-nums`}>
                {formatMoney(product.price, product.currency)}
                {product.compare_at_price ? (
                  <p className="text-xs text-muted-foreground line-through">{formatMoney(product.compare_at_price, product.currency)}</p>
                ) : null}
              </TableCell>
              <TableCell className={CELL_CLASS}>
                <StockBadge stockQuantity={product.stock_quantity} inStock={product.in_stock} />
              </TableCell>
              <TableCell className={`${CELL_CLASS} text-right tabular-nums`}>{product.variants?.length ?? 0}</TableCell>
              <TableCell className={CELL_CLASS}>
                <ToneBadge tone={product.is_manual ? "amber" : "neutral"}>
                  {product.is_manual ? "Manual" : "Synced"}
                </ToneBadge>
              </TableCell>
              <TableCell className={CELL_CLASS}>
                <ActiveBadge active={product.is_active} />
              </TableCell>
              <TableCell className={`${CELL_CLASS} text-muted-foreground`}>{formatDateTime(product.updated_at)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableShell>
  )
}
