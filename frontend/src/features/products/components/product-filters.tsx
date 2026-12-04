import Link from "next/link"
import { Search } from "lucide-react"

import { Button, buttonVariants } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import type { Category, ProductFilters } from "@/features/products/types"

type Props = { filters: ProductFilters; categories: readonly Category[] }

export function ProductFiltersBar({ filters, categories }: Props) {
  const active = Boolean(filters.query || filters.category || filters.inStock || filters.minPrice || filters.maxPrice)
  return (
    <form action="/products" method="get" role="search" aria-label="Filter products" className="flex flex-wrap items-end gap-3">
      <div className="flex min-w-56 flex-1 flex-col gap-1.5">
        <Label htmlFor="product-query" className="text-xs text-muted-foreground">Search</Label>
        <Input id="product-query" name="query" type="search" defaultValue={filters.query ?? ""} placeholder="Name, SKU, brand or description" />
      </div>
      <div className="flex min-w-44 flex-col gap-1.5">
        <Label htmlFor="product-category" className="text-xs text-muted-foreground">Category</Label>
        <NativeSelect id="product-category" name="category" defaultValue={filters.category ?? ""}>
          <option value="">All categories</option>
          {categories.map((category) => (
            <option key={category.id} value={category.id}>{category.name}</option>
          ))}
        </NativeSelect>
      </div>
      <div className="flex w-28 flex-col gap-1.5">
        <Label htmlFor="product-min" className="text-xs text-muted-foreground">Min price</Label>
        <Input id="product-min" name="min_price" inputMode="decimal" defaultValue={filters.minPrice ?? ""} placeholder="0" />
      </div>
      <div className="flex w-28 flex-col gap-1.5">
        <Label htmlFor="product-max" className="text-xs text-muted-foreground">Max price</Label>
        <Input id="product-max" name="max_price" inputMode="decimal" defaultValue={filters.maxPrice ?? ""} placeholder="any" />
      </div>
      <label className="flex h-8 items-center gap-2 text-sm">
        <input type="checkbox" name="in_stock" value="1" defaultChecked={filters.inStock} className="size-4" />
        In stock only
      </label>
      <Button type="submit" variant="outline">
        <Search aria-hidden />
        Apply
      </Button>
      {active ? <Link href="/products" className={buttonVariants({ variant: "ghost" })}>Reset</Link> : null}
    </form>
  )
}
