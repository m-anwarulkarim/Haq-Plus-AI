import "server-only"

import { cache } from "react"

import { adminApi } from "@/lib/admin-api"
import { buildQuery } from "@/lib/search-params"
import { requireUuid } from "@/lib/uuid"
import { DEFAULT_PAGE_SIZE, type Page } from "@/features/admin/shared/types"
import type { ActiveFilter, AdminProduct, ProductListFilters } from "@/features/admin/catalog/types"
import type { Category } from "@/features/products/types"

type ProductListQuery = ProductListFilters & {
  tenantId?: string
  search?: string
  active: ActiveFilter
  page: number
}

export function listProducts({ tenantId, search, active, page, category, inStock, minPrice, maxPrice }: ProductListQuery): Promise<Page<AdminProduct>> {
  return adminApi(
    `/admin/products${buildQuery({
      tenant_id: tenantId,
      search,
      active: active === "all" ? undefined : String(active === "active"),
      category,
      in_stock: inStock ? "true" : undefined,
      min_price: minPrice,
      max_price: maxPrice,
      page,
      page_size: DEFAULT_PAGE_SIZE,
    })}`,
  )
}

export const getProduct = cache((productId: string): Promise<AdminProduct> =>
  adminApi<AdminProduct>(`/admin/products/${requireUuid(productId)}`, { notFoundOn404: true }),
)

/** Categories are tenant-scoped in the admin API: `tenant_id` is required. */
export function listCategories(tenantId: string): Promise<Category[]> {
  return adminApi<Category[]>(`/admin/categories${buildQuery({ tenant_id: requireUuid(tenantId) })}`)
}
