import "server-only"

import { cache } from "react"

import { adminApi } from "@/lib/admin-api"
import { buildQuery } from "@/lib/search-params"
import { requireUuid } from "@/lib/uuid"
import { DEFAULT_PAGE_SIZE, type Page } from "@/features/admin/shared/types"
import type { AdminOrderDetail, AdminOrderListItem } from "@/features/admin/orders/types"
import { orderFilterApiQuery, type OrderFilters } from "@/features/orders/filters"

export type OrderListQuery = OrderFilters & {
  tenantId?: string
  search?: string
  dateFrom?: string
  dateTo?: string
  page: number
}

export function listOrders({
  tenantId,
  search,
  dateFrom,
  dateTo,
  page,
  ...filters
}: OrderListQuery): Promise<Page<AdminOrderListItem>> {
  return adminApi(
    `/admin/orders${buildQuery({
      tenant_id: tenantId,
      ...orderFilterApiQuery(filters),
      search,
      date_from: dateFrom,
      date_to: dateTo,
      page,
      page_size: DEFAULT_PAGE_SIZE,
    })}`,
  )
}

export const getOrder = cache((orderId: string): Promise<AdminOrderDetail> =>
  adminApi<AdminOrderDetail>(`/admin/orders/${requireUuid(orderId)}`, { notFoundOn404: true }),
)
