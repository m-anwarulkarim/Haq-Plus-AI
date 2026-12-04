import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { PaginationLinks } from "@/components/shared/pagination-links"
import { getIntegration } from "@/features/integrations/api/get-integration"
import { getCategories, getProducts } from "@/features/products/api/get-products"
import { ProductFiltersBar } from "@/features/products/components/product-filters"
import { ProductsList } from "@/features/products/components/products-list"
import { SyncButton } from "@/features/products/components/sync-button"
import { filterQuery, parseProductFilters } from "@/features/products/filters"
import type { Category, Product } from "@/features/products/types"
import { messageOrRethrow } from "@/lib/api-server"
import { buildQuery, parsePage } from "@/lib/search-params"

export default async function ProductsPage({ searchParams }: PageProps<"/products">) {
  const params = await searchParams
  const filters = parseProductFilters(params)
  const page = parsePage(params.page)

  let result: { products: Product[]; hasNext: boolean }
  let categories: Category[]
  let configured: boolean
  try {
    const [productsResult, integration, categoryList] = await Promise.all([
      getProducts({ ...filters, page }),
      getIntegration(),
      getCategories(),
    ])
    result = productsResult
    categories = categoryList
    configured = integration !== null
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader title="Products" description="Catalog the AI can search and sell." />
        <SyncButton />
      </div>
      <ProductFiltersBar filters={filters} categories={categories} />
      <ProductsList
        products={result.products}
        searching={Object.values(filterQuery(filters)).some(Boolean)}
        integrationConfigured={configured}
      />
      <PaginationLinks
        page={page}
        hasNext={result.hasNext}
        hrefForPage={(next) => `/products${buildQuery({ ...filterQuery(filters), page: next > 1 ? next : undefined })}`}
      />
    </>
  )
}
