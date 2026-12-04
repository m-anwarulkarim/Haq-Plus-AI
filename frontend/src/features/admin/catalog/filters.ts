import { textParam } from "@/features/admin/shared/params"
import type { ProductListFilters } from "@/features/admin/catalog/types"
import { firstParam, type RawSearchParams } from "@/lib/search-params"

const PRICE_PATTERN = /^\d{1,12}(\.\d{1,2})?$/

function price(value: string | string[] | undefined): string | undefined {
  const text = firstParam(value)?.trim()
  return text && PRICE_PATTERN.test(text) ? text : undefined
}

export function parseProductListFilters(params: RawSearchParams): ProductListFilters {
  return {
    category: textParam(params.category, 300),
    inStock: firstParam(params.in_stock) === "1" || undefined,
    minPrice: price(params.min_price),
    maxPrice: price(params.max_price),
  }
}

export function productListQuery(filters: ProductListFilters): Record<string, string | undefined> {
  return {
    category: filters.category,
    in_stock: filters.inStock ? "1" : undefined,
    min_price: filters.minPrice,
    max_price: filters.maxPrice,
  }
}

export function hasProductListFilters(filters: ProductListFilters): boolean {
  return Object.values(filters).some(Boolean)
}
