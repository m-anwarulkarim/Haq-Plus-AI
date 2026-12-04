import { cache } from "react"

import { apiServer } from "@/lib/api-server"
import { buildQuery } from "@/lib/search-params"
import { orderFilterApiQuery, type OrderFilters } from "@/features/orders/filters"
import type { Order } from "@/features/orders/types"

export const ORDERS_PAGE_SIZE = 20
const SCAN_PAGE_SIZE = 100
const SCAN_MAX_PAGES = 20

type OrdersQuery = OrderFilters & { page: number }

/** Fetches one extra row so the caller can tell whether a next page exists. */
export async function getOrders({ page, ...filters }: OrdersQuery): Promise<{ orders: Order[]; hasNext: boolean }> {
  const rows = await apiServer<Order[]>(
    `/orders${buildQuery({
      ...orderFilterApiQuery(filters),
      limit: ORDERS_PAGE_SIZE + 1,
      offset: (page - 1) * ORDERS_PAGE_SIZE,
    })}`,
  )
  return { orders: rows.slice(0, ORDERS_PAGE_SIZE), hasNext: rows.length > ORDERS_PAGE_SIZE }
}

/** The tenant API has no single-order endpoint: page the list (bounded) to find one order. */
export const findOrder = cache(async (orderId: string): Promise<Order | null> => {
  for (let page = 0; page < SCAN_MAX_PAGES; page += 1) {
    const rows = await apiServer<Order[]>(`/orders${buildQuery({ limit: SCAN_PAGE_SIZE, offset: page * SCAN_PAGE_SIZE })}`)
    const match = rows.find((row) => row.id === orderId)
    if (match) return match
    if (rows.length < SCAN_PAGE_SIZE) return null
  }
  return null
})
