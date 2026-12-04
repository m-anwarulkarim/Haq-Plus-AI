import { cache } from "react"

import { apiServer } from "@/lib/api-server"
import { buildQuery } from "@/lib/search-params"
import type { Category, Product, ProductFilters } from "@/features/products/types"

export const PRODUCTS_PAGE_SIZE = 20
const SCAN_PAGE_SIZE = 100
const SCAN_MAX_PAGES = 20

type ProductsQuery = ProductFilters & { page: number }

export function filtersToParams(filters: ProductFilters): Record<string, string | undefined> {
  return {
    query: filters.query,
    category: filters.category,
    in_stock: filters.inStock ? "true" : undefined,
    min_price: filters.minPrice,
    max_price: filters.maxPrice,
  }
}

export async function getProducts({ page, ...filters }: ProductsQuery): Promise<{ products: Product[]; hasNext: boolean }> {
  const rows = await apiServer<Product[]>(
    `/products${buildQuery({
      ...filtersToParams(filters),
      limit: PRODUCTS_PAGE_SIZE + 1,
      offset: (page - 1) * PRODUCTS_PAGE_SIZE,
    })}`,
  )
  return { products: rows.slice(0, PRODUCTS_PAGE_SIZE), hasNext: rows.length > PRODUCTS_PAGE_SIZE }
}

export const getCategories = cache((): Promise<Category[]> => apiServer<Category[]>("/categories"))

/**
 * The tenant API has no single-product endpoint, so the product is found by paging the
 * list (bounded). Returns null when it is not among the first SCAN_MAX_PAGES pages.
 */
export const findProduct = cache(async (productId: string): Promise<Product | null> => {
  for (let page = 0; page < SCAN_MAX_PAGES; page += 1) {
    const rows = await apiServer<Product[]>(
      `/products${buildQuery({ limit: SCAN_PAGE_SIZE, offset: page * SCAN_PAGE_SIZE })}`,
    )
    const match = rows.find((row) => row.id === productId)
    if (match) return match
    if (rows.length < SCAN_PAGE_SIZE) return null
  }
  return null
})
