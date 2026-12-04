import { firstParam, type RawSearchParams } from "@/lib/search-params"
import type { ProductFilters } from "@/features/products/types"

const PRICE_PATTERN = /^\d{1,12}(\.\d{1,2})?$/

function price(value: string | string[] | undefined): string | undefined {
  const text = firstParam(value)?.trim()
  return text && PRICE_PATTERN.test(text) ? text : undefined
}

/** Reads product filters from URL search params, dropping anything malformed. */
export function parseProductFilters(params: RawSearchParams): ProductFilters {
  return {
    query: firstParam(params.query)?.trim().slice(0, 100) || undefined,
    category: firstParam(params.category)?.trim().slice(0, 300) || undefined,
    inStock: firstParam(params.in_stock) === "1" || undefined,
    minPrice: price(params.min_price),
    maxPrice: price(params.max_price),
  }
}

export function filterQuery(filters: ProductFilters): Record<string, string | undefined> {
  return {
    query: filters.query,
    category: filters.category,
    in_stock: filters.inStock ? "1" : undefined,
    min_price: filters.minPrice,
    max_price: filters.maxPrice,
  }
}
