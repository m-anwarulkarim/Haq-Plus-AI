import type { Metadata } from "next"
import Link from "next/link"
import { Plus } from "lucide-react"

import { buttonVariants } from "@/components/ui/button"
import { listProducts } from "@/features/admin/catalog/api/product-queries"
import { ProductFilters } from "@/features/admin/catalog/components/product-filters"
import { ProductsTable } from "@/features/admin/catalog/components/products-table"
import { hasProductListFilters, parseProductListFilters, productListQuery } from "@/features/admin/catalog/filters"
import { ACTIVE_FILTERS } from "@/features/admin/catalog/types"
import { listCategories } from "@/features/admin/catalog/api/product-queries"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { enumParam, textParam, uuidParam } from "@/features/admin/shared/params"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { listTenantOptions } from "@/features/admin/tenants/api/tenant-queries"
import { buildQuery, parsePage } from "@/lib/search-params"

export const metadata: Metadata = { title: "Products | Platform admin" }

export default async function AdminProductsPage({ searchParams }: PageProps<"/admin/products">) {
  const params = await searchParams
  const tenantId = uuidParam(params.tenant)
  const search = textParam(params.search)
  const active = enumParam(params.active, ACTIVE_FILTERS) ?? "all"
  const filters = parseProductListFilters(params)
  const page = parsePage(params.page)

  const [result, tenants, categories] = await Promise.all([
    listProducts({ tenantId, search, active, page, ...filters }),
    listTenantOptions(),
    tenantId ? listCategories(tenantId) : Promise.resolve(undefined),
  ])

  return (
    <>
      <AdminPageHeader
        title="Products"
        description="Every catalog on the platform."
        crumbs={[{ label: "Products" }]}
        actions={
          <Link
            href={`/admin/products/new${buildQuery({ tenant: tenantId })}`}
            className={buttonVariants()}
          >
            <Plus aria-hidden />
            Add product
          </Link>
        }
      />
      <ProductFilters action="/admin/products" tenants={tenants} tenantId={tenantId} search={search ?? ""} active={active} filters={filters} categories={categories} />
      <ProductsTable
        products={result.items}
        showTenant
        filtered={Boolean(tenantId || search) || active !== "all" || hasProductListFilters(filters)}
        addHref={`/admin/products/new${buildQuery({ tenant: tenantId })}`}
      />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) =>
          `/admin/products${buildQuery({ tenant: tenantId, search, ...productListQuery(filters), active: active === "all" ? undefined : active, page: next > 1 ? next : undefined })}`
        }
      />
    </>
  )
}
