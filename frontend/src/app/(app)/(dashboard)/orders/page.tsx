import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { PaginationLinks } from "@/components/shared/pagination-links"
import { FilterBar } from "@/features/admin/shared/components/filter-bar"
import { getOrders } from "@/features/orders/api/get-orders"
import { OrderFilterFields } from "@/features/orders/components/order-filter-fields"
import { OrdersList } from "@/features/orders/components/orders-list"
import { hasOrderFilters, orderFilterQuery, parseOrderFilters } from "@/features/orders/filters"
import type { Order } from "@/features/orders/types"
import { PrivacyNote } from "@/features/integrations/components/privacy-note"
import { messageOrRethrow } from "@/lib/api-server"
import { buildQuery, parsePage } from "@/lib/search-params"

export default async function OrdersPage({ searchParams }: PageProps<"/orders">) {
  const params = await searchParams
  const filters = parseOrderFilters(params)
  const page = parsePage(params.page)

  let result: { orders: Order[]; hasNext: boolean }
  try {
    result = await getOrders({ ...filters, page })
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <>
      <PageHeader title="Orders" description="Orders placed through the AI assistant and imported from your store." />
      <FilterBar action="/orders" label="Filter orders" active={hasOrderFilters(filters)}>
        <OrderFilterFields filters={filters} />
      </FilterBar>
      <OrdersList orders={result.orders} filtered={hasOrderFilters(filters)} />
      <PaginationLinks
        page={page}
        hasNext={result.hasNext}
        hrefForPage={(next) => `/orders${buildQuery({ ...orderFilterQuery(filters), page: next > 1 ? next : undefined })}`}
      />
      <PrivacyNote />
    </>
  )
}
