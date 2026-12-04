import Link from "next/link"
import { ImageOff } from "lucide-react"

import { EmptyState } from "@/components/shared/empty-state"
import { Badge } from "@/components/ui/badge"
import { StockBadge } from "@/features/products/components/stock-badge"
import { buttonVariants } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatMoney } from "@/lib/format"
import type { Product } from "@/features/products/types"

const THUMB_SIZE = 40

function Thumbnail({ product }: { product: Product }) {
  if (!product.image_url) {
    return (
      <span
        className="flex size-10 items-center justify-center rounded-md bg-muted text-muted-foreground"
        role="img"
        aria-label="No image"
      >
        <ImageOff className="size-4" aria-hidden />
      </span>
    )
  }
  return (
    // Remote store images come from arbitrary hosts, so next/image is not used.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={product.image_url}
      alt={product.name}
      width={THUMB_SIZE}
      height={THUMB_SIZE}
      loading="lazy"
      referrerPolicy="no-referrer"
      className="size-10 rounded-md object-cover"
    />
  )
}

type ProductsListProps = {
  products: readonly Product[]
  searching: boolean
  integrationConfigured: boolean
}

function ProductsEmpty({ searching, integrationConfigured }: Omit<ProductsListProps, "products">) {
  if (searching) {
    return <EmptyState title="No matching products" description="Try different filters or a different search term." />
  }
  if (!integrationConfigured) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-12 text-center">
        <p className="font-medium">No integration configured</p>
        <p className="max-w-md text-sm text-muted-foreground">
          Add your store&apos;s products URL under Settings, save it, then sync, or import a product file.
        </p>
        <Link href="/settings/integrations" className={buttonVariants({ variant: "outline", size: "sm" })}>
          Open integration settings
        </Link>
      </div>
    )
  }
  return (
    <EmptyState
      title="No products synced yet"
      description="Press Sync now to import products from your store."
    />
  )
}

export function ProductsList({ products, searching, integrationConfigured }: ProductsListProps) {
  if (products.length === 0) {
    return <ProductsEmpty searching={searching} integrationConfigured={integrationConfigured} />
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="w-14">
            <span className="sr-only">Image</span>
          </TableHead>
          <TableHead>Name</TableHead>
          <TableHead>SKU / brand</TableHead>
          <TableHead>Categories</TableHead>
          <TableHead className="text-right">Price</TableHead>
          <TableHead>Stock</TableHead>
          <TableHead className="text-right">Variants</TableHead>
          <TableHead>Status</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {products.map((product) => (
          <TableRow key={product.id}>
            <TableCell>
              <Thumbnail product={product} />
            </TableCell>
            <TableCell className="whitespace-normal">
              <Link href={`/products/${product.id}`} className="font-medium hover:underline">
                {product.name}
              </Link>
              {product.description ? (
                <p className="line-clamp-2 max-w-md text-xs text-muted-foreground">
                  {product.description}
                </p>
              ) : null}
            </TableCell>
            <TableCell className="whitespace-normal text-xs">
              <p className="font-mono">{product.sku ?? "-"}</p>
              <p className="text-muted-foreground">{product.brand ?? ""}</p>
            </TableCell>
            <TableCell className="whitespace-normal">
              <div className="flex max-w-48 flex-wrap gap-1">
                {(product.categories ?? []).map((category) => (
                  <Badge key={category.id} variant="outline">{category.name}</Badge>
                ))}
              </div>
            </TableCell>
            <TableCell className="text-right tabular-nums">
              {formatMoney(product.price, product.currency)}
              {product.compare_at_price ? (
                <p className="text-xs text-muted-foreground line-through">
                  {formatMoney(product.compare_at_price, product.currency)}
                </p>
              ) : null}
            </TableCell>
            <TableCell>
              <StockBadge stockQuantity={product.stock_quantity} inStock={product.in_stock} />
            </TableCell>
            <TableCell className="text-right tabular-nums">{product.variants?.length ?? 0}</TableCell>
            <TableCell>
              <Badge variant={product.is_active ? "secondary" : "outline"}>
                {product.is_active ? "Active" : "Inactive"}
              </Badge>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
