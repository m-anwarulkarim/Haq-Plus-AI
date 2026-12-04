import type { Metadata } from "next"

import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { CreateTenantForm } from "@/features/admin/tenants/components/create-tenant-form"

export const metadata: Metadata = { title: "New tenant | Platform admin" }

export default function NewTenantPage() {
  return (
    <>
      <AdminPageHeader
        title="New tenant"
        description="Creates the store and issues its first API key pair."
        crumbs={[{ label: "Tenants", href: "/admin/tenants" }, { label: "New" }]}
      />
      <CreateTenantForm />
    </>
  )
}
