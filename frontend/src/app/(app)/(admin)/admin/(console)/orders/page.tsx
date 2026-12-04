import type { Metadata } from "next"

import { listOrders } from "@/features/admin/orders/api/order-queries"
import { AdminOrderFilters } from "@/features/admin/orders/components/order-filters"
import { OrdersTable } from "@/features/admin/orders/components/orders-table"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { dateParam, textParam, uuidParam } from "@/features/admin/shared/params"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { listTenantOptions } from "@/features/admin/tenants/api/tenant-queries"
import { hasOrderFilters, orderFilterQuery, parseOrderFilters } from "@/features/orders/filters"
import { buildQuery, parsePage } from "@/lib/search-params"

export const metadata: Metadata = { title: "Orders | Platform admin" }

export default async function AdminOrdersPage({ searchParams }: PageProps<"/admin/orders">) {
  const params = await searchParams
  const tenantId = uuidParam(params.tenant)
  const filters = parseOrderFilters(params)
  const search = textParam(params.search)
  const dateFrom = dateParam(params.from)
  const dateTo = dateParam(params.to)
  const page = parsePage(params.page)

  const [result, tenants] = await Promise.all([
    listOrders({ tenantId, ...filters, search, dateFrom, dateTo, page }),
    listTenantOptions(),
  ])

  return (
    <>
      <AdminPageHeader title="Orders" description="Every order placed through the assistant." crumbs={[{ label: "Orders" }]} />
      <AdminOrderFilters
        action="/admin/orders"
        tenants={tenants}
        tenantId={tenantId}
        filters={filters}
        search={search ?? ""}
        dateFrom={dateFrom}
        dateTo={dateTo}
      />
      <OrdersTable
        orders={result.items}
        showTenant
        filtered={Boolean(tenantId || search || dateFrom || dateTo) || hasOrderFilters(filters)}
      />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) =>
          `/admin/orders${buildQuery({ tenant: tenantId, ...orderFilterQuery(filters), search, from: dateFrom, to: dateTo, page: next > 1 ? next : undefined })}`
        }
      />
    </>
  )
}
