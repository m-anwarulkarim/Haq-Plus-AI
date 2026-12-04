import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import { CoverageBars, HttpSummary, PreviewWarnings, RawSample } from "@/features/integrations/components/preview-parts"
import type { PreviewResult, ProductPreview } from "@/features/integrations/types"
import { formatMoney } from "@/lib/format"

function stockBadge(product: ProductPreview) {
  if (typeof product.stock_quantity === "number") {
    return <span className="tabular-nums">{product.stock_quantity}</span>
  }
  if (product.in_stock === true) return <ToneBadge tone="green">In stock</ToneBadge>
  if (product.in_stock === false) return <ToneBadge tone="red">Out of stock</ToneBadge>
  return <ToneBadge tone="neutral">Unknown</ToneBadge>
}

export function ProductsPreviewTable({ products }: { products: readonly ProductPreview[] }) {
  if (products.length === 0) {
    return <p className="text-sm text-muted-foreground">No products could be read with this configuration.</p>
  }
  return (
    <div className="overflow-x-auto rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Name</TableHead>
            <TableHead className="text-right">Price</TableHead>
            <TableHead>SKU</TableHead>
            <TableHead>Stock</TableHead>
            <TableHead>Categories</TableHead>
            <TableHead className="text-right">Variants</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {products.map((product) => (
            <TableRow key={product.external_id}>
              <TableCell className="max-w-56 whitespace-normal font-medium">{product.name}</TableCell>
              <TableCell className="text-right tabular-nums">
                {formatMoney(product.price, product.currency || undefined)}
              </TableCell>
              <TableCell className="font-mono text-xs">{product.sku ?? "-"}</TableCell>
              <TableCell>{stockBadge(product)}</TableCell>
              <TableCell className="max-w-48 whitespace-normal text-xs">
                {product.categories && product.categories.length > 0
                  ? product.categories.map((category) => category.name).join(", ")
                  : "-"}
              </TableCell>
              <TableCell className="text-right tabular-nums">{product.variants?.length ?? 0}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

/** Read-only result of a preview or of an AI suggestion's verification run. Nothing here was saved. */
export function ProductsPreview({ result, heading }: { result: PreviewResult; heading?: string }) {
  return (
    <div className="flex flex-col gap-4">
      {heading ? <h3 className="text-sm font-medium">{heading}</h3> : null}
      <PreviewWarnings warnings={result.warnings} />
      <HttpSummary
        status={result.http_status}
        contentType={result.content_type}
        count={result.detected_items_count}
        extra={typeof result.categories_count === "number" ? `${result.categories_count} categories in feed` : undefined}
      />
      <ProductsPreviewTable products={result.parsed} />
      <CoverageBars coverage={result.coverage} />
      <RawSample sample={result.sample_raw} />
    </div>
  )
}
