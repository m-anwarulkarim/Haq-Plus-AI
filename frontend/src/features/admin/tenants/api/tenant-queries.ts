import "server-only"

import { cache } from "react"

import { adminApi } from "@/lib/admin-api"
import { buildQuery } from "@/lib/search-params"
import { requireUuid } from "@/lib/uuid"
import { DEFAULT_PAGE_SIZE, type Page, type TenantRef } from "@/features/admin/shared/types"
import type {
  TenantDetail,
  TenantListItem,
  TenantSort,
  TenantStatusFilter,
} from "@/features/admin/tenants/types"

type TenantListQuery = {
  search?: string
  status: TenantStatusFilter
  sort: TenantSort
  page: number
}

export function listTenants({ search, status, sort, page }: TenantListQuery): Promise<Page<TenantListItem>> {
  return adminApi(`/admin/tenants${buildQuery({ search, status, sort, page, page_size: DEFAULT_PAGE_SIZE })}`)
}

/** Deduplicated per request: the tenant layout and its pages share one fetch. */
export const getTenantDetail = cache((tenantId: string): Promise<TenantDetail> =>
  adminApi<TenantDetail>(`/admin/tenants/${requireUuid(tenantId)}`, { notFoundOn404: true }),
)

const OPTIONS_LIMIT = 100

/** Tenants for filter dropdowns (first 100 by name). */
export async function listTenantOptions(): Promise<TenantRef[]> {
  const page = await adminApi<Page<TenantListItem>>(
    `/admin/tenants${buildQuery({ sort: "name_asc", page_size: OPTIONS_LIMIT })}`,
  )
  return page.items.map(({ id, name }) => ({ id, name }))
}
