import { ExternalLink } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { StockBadge } from "@/features/products/components/stock-badge"
import { VariantsTable } from "@/features/products/components/variants-table"
import type { Product } from "@/features/products/types"
import { formatDateTime, formatMoney } from "@/lib/format"

function ProductImage({ product }: { product: Product }) {
  if (!product.image_url) {
    return <div className="flex aspect-square w-full items-center justify-center rounded-lg border bg-muted text-sm text-muted-foreground">No image</div>
  }
  return (
    // Store images come from arbitrary hosts, so next/image is not used.
    // eslint-disable-next-line @next/next/no-img-element
    <img src={product.image_url} alt={product.name} referrerPolicy="no-referrer" className="aspect-square w-full rounded-lg border object-cover" />
  )
}

function safeHref(url: string | null | undefined): string | null {
  return url && /^https?:\/\//i.test(url) ? url : null
}

export function ProductDetail({ product }: { product: Product }) {
  const attributes = Object.entries(product.attributes ?? {})
  const variants = product.variants ?? []
  const source = safeHref(product.url)

  return (
    <div className="flex flex-col gap-6">
      <div className="grid gap-6 md:grid-cols-[16rem_1fr]">
        <ProductImage product={product} />
        <Card>
          <CardHeader>
            <CardTitle>Details</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <KeyValueList
              items={[
                {
                  label: "Price",
                  value: (
                    <span className="tabular-nums">
                      {formatMoney(product.price, product.currency)}
                      {product.compare_at_price ? (
                        <span className="ml-2 text-muted-foreground line-through">{formatMoney(product.compare_at_price, product.currency)}</span>
                      ) : null}
                    </span>
                  ),
                },
                { label: "Stock", value: <StockBadge stockQuantity={product.stock_quantity} inStock={product.in_stock} /> },
                { label: "SKU", value: product.sku ?? "-" },
                { label: "Brand", value: product.brand ?? "-" },
                { label: "Store id", value: <code className="font-mono text-xs">{product.external_id}</code> },
                { label: "Status", value: <Badge variant={product.is_active ? "secondary" : "outline"}>{product.is_active ? "Active" : "Inactive"}</Badge> },
                {
                  label: "Categories",
                  value: product.categories && product.categories.length > 0 ? (
                    <span className="flex flex-wrap gap-1">{product.categories.map((c) => <Badge key={c.id} variant="outline">{c.name}</Badge>)}</span>
                  ) : "-",
                },
                {
                  label: "Tags",
                  value: product.tags && product.tags.length > 0 ? (
                    <span className="flex flex-wrap gap-1">{product.tags.map((tag) => <Badge key={tag} variant="secondary">{tag}</Badge>)}</span>
                  ) : "-",
                },
                {
                  label: "Source page",
                  value: source ? (
                    <a href={source} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline underline-offset-4">
                      Open on your store <ExternalLink className="size-3" aria-hidden />
                    </a>
                  ) : "-",
                },
                { label: "Last synced", value: product.last_synced_at ? formatDateTime(product.last_synced_at) : "-" },
              ]}
            />
            {product.description ? <p className="whitespace-pre-line text-sm text-muted-foreground">{product.description}</p> : null}
          </CardContent>
        </Card>
      </div>

      {attributes.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Attributes</CardTitle>
          </CardHeader>
          <CardContent>
            <KeyValueList items={attributes.map(([label, value]) => ({ label, value: String(value) }))} />
          </CardContent>
        </Card>
      ) : null}

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Variants ({variants.length})</h2>
        {variants.length > 0 ? (
          <VariantsTable variants={variants} currency={product.currency} productPrice={product.price} />
        ) : (
          <p className="text-sm text-muted-foreground">This product has no variants.</p>
        )}
      </section>
    </div>
  )
}
