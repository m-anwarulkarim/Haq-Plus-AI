import Link from "next/link"
import { Plus } from "lucide-react"

import { buttonVariants } from "@/components/ui/button"
import { listProducts } from "@/features/admin/catalog/api/product-queries"
import { ProductFilters } from "@/features/admin/catalog/components/product-filters"
import { ProductsTable } from "@/features/admin/catalog/components/products-table"
import { hasProductListFilters, parseProductListFilters, productListQuery } from "@/features/admin/catalog/filters"
import { ACTIVE_FILTERS } from "@/features/admin/catalog/types"
import { listCategories } from "@/features/admin/catalog/api/product-queries"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { enumParam, textParam } from "@/features/admin/shared/params"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { buildQuery, parsePage } from "@/lib/search-params"
import { requireUuid } from "@/lib/uuid"

export default async function TenantProductsPage({
  params,
  searchParams,
}: PageProps<"/admin/tenants/[id]/products">) {
  const { id } = await params
  const query = await searchParams
  const tenantId = requireUuid(id)
  const search = textParam(query.search)
  const active = enumParam(query.active, ACTIVE_FILTERS) ?? "all"
  const filters = parseProductListFilters(query)
  const page = parsePage(query.page)
  const base = `/admin/tenants/${tenantId}/products`
  const addHref = `/admin/products/new?tenant=${tenantId}`

  const [result, categories] = await Promise.all([
    listProducts({ tenantId, search, active, page, ...filters }),
    listCategories(tenantId),
  ])

  return (
    <div className="flex flex-col gap-4">
      <div className="flex justify-end">
        <Link href={addHref} className={buttonVariants()}>
          <Plus aria-hidden />
          Add product
        </Link>
      </div>
      <ProductFilters action={base} search={search ?? ""} active={active} filters={filters} categories={categories} />
      <ProductsTable products={result.items} showTenant={false} filtered={Boolean(search) || active !== "all" || hasProductListFilters(filters)} addHref={addHref} />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) =>
          `${base}${buildQuery({ search, ...productListQuery(filters), active: active === "all" ? undefined : active, page: next > 1 ? next : undefined })}`
        }
      />
    </div>
  )
}
