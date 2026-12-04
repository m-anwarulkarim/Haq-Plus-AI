import type { Metadata } from "next"

import { listCategories } from "@/features/admin/catalog/api/product-queries"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { EmptyPanel } from "@/features/admin/shared/components/empty-panel"
import { FilterBar, FilterField } from "@/features/admin/shared/components/filter-bar"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { uuidParam } from "@/features/admin/shared/params"
import { listTenantOptions } from "@/features/admin/tenants/api/tenant-queries"
import { CategoriesTree } from "@/features/products/components/categories-tree"

export const metadata: Metadata = { title: "Categories | Platform admin" }

export default async function AdminCategoriesPage({ searchParams }: PageProps<"/admin/categories">) {
  const params = await searchParams
  const tenants = await listTenantOptions()
  const requested = uuidParam(params.tenant)
  const tenantId = tenants.some((tenant) => tenant.id === requested) ? requested : undefined
  const categories = tenantId ? await listCategories(tenantId) : null

  return (
    <>
      <AdminPageHeader
        title="Categories"
        description="Category trees are per tenant. Choose a tenant to see its categories."
        crumbs={[{ label: "Categories" }]}
      />
      <FilterBar action="/admin/categories" label="Choose tenant" active={Boolean(tenantId)}>
        <FilterField id="category-tenant" label="Tenant" className="min-w-64">
          <NativeSelect id="category-tenant" name="tenant" defaultValue={tenantId ?? ""} required>
            <option value="" disabled>Choose a tenant</option>
            {tenants.map((tenant) => (
              <option key={tenant.id} value={tenant.id}>{tenant.name}</option>
            ))}
          </NativeSelect>
        </FilterField>
      </FilterBar>
      {categories ? (
        <CategoriesTree
          categories={categories}
          productsHref={(id) => `/admin/tenants/${tenantId}/products?category=${encodeURIComponent(id)}`}
        />
      ) : (
        <EmptyPanel title="No tenant selected" description="Pick a tenant above to list its categories and product counts." />
      )}
    </>
  )
}
