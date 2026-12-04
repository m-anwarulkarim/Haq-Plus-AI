import type { Metadata } from "next"

import { createProductAction } from "@/features/admin/catalog/actions/product-actions"
import { ProductForm } from "@/features/admin/catalog/components/product-form"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { uuidParam } from "@/features/admin/shared/params"
import { listTenantOptions } from "@/features/admin/tenants/api/tenant-queries"

export const metadata: Metadata = { title: "Add product | Platform admin" }

export default async function NewProductPage({ searchParams }: PageProps<"/admin/products/new">) {
  const params = await searchParams
  const tenants = await listTenantOptions()
  const requested = uuidParam(params.tenant)
  const defaultTenantId = tenants.some((tenant) => tenant.id === requested) ? requested : undefined

  return (
    <>
      <AdminPageHeader
        title="Add product"
        description="Manual products stay until you delete them; the store sync never overwrites them."
        crumbs={[{ label: "Products", href: "/admin/products" }, { label: "New" }]}
      />
      <ProductForm
        action={createProductAction}
        submitLabel="Create product"
        tenants={tenants}
        defaultTenantId={defaultTenantId}
      />
    </>
  )
}
