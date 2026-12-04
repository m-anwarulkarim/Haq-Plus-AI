import { listOrders } from "@/features/admin/orders/api/order-queries"
import { AdminOrderFilters } from "@/features/admin/orders/components/order-filters"
import { OrdersTable } from "@/features/admin/orders/components/orders-table"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { dateParam, textParam } from "@/features/admin/shared/params"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { hasOrderFilters, orderFilterQuery, parseOrderFilters } from "@/features/orders/filters"
import { buildQuery, parsePage } from "@/lib/search-params"
import { requireUuid } from "@/lib/uuid"

export default async function TenantOrdersPage({ params, searchParams }: PageProps<"/admin/tenants/[id]/orders">) {
  const { id } = await params
  const query = await searchParams
  const tenantId = requireUuid(id)
  const filters = parseOrderFilters(query)
  const search = textParam(query.search)
  const dateFrom = dateParam(query.from)
  const dateTo = dateParam(query.to)
  const page = parsePage(query.page)
  const base = `/admin/tenants/${tenantId}/orders`

  const result = await listOrders({ tenantId, ...filters, search, dateFrom, dateTo, page })

  return (
    <div className="flex flex-col gap-4">
      <AdminOrderFilters action={base} filters={filters} search={search ?? ""} dateFrom={dateFrom} dateTo={dateTo} />
      <OrdersTable orders={result.items} showTenant={false} filtered={Boolean(search || dateFrom || dateTo) || hasOrderFilters(filters)} />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) =>
          `${base}${buildQuery({ ...orderFilterQuery(filters), search, from: dateFrom, to: dateTo, page: next > 1 ? next : undefined })}`
        }
      />
    </div>
  )
}
