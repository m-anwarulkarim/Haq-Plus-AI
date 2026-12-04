import type { Metadata } from "next"
import Link from "next/link"
import { Plus } from "lucide-react"

import { buttonVariants } from "@/components/ui/button"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { enumParam, textParam } from "@/features/admin/shared/params"
import { listTenants } from "@/features/admin/tenants/api/tenant-queries"
import { TenantFilters } from "@/features/admin/tenants/components/tenant-filters"
import { TenantTable } from "@/features/admin/tenants/components/tenant-table"
import {
  TENANT_SORTS,
  TENANT_STATUS_FILTERS,
} from "@/features/admin/tenants/types"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { buildQuery, parsePage } from "@/lib/search-params"

export const metadata: Metadata = { title: "Tenants | Platform admin" }

export default async function AdminTenantsPage({ searchParams }: PageProps<"/admin/tenants">) {
  const params = await searchParams
  const search = textParam(params.search)
  const status = enumParam(params.status, TENANT_STATUS_FILTERS) ?? "all"
  const sort = enumParam(params.sort, TENANT_SORTS.map((option) => option.value)) ?? "created_desc"
  const page = parsePage(params.page)

  const result = await listTenants({ search, status, sort, page })
  const filtered = Boolean(search) || status !== "all"

  return (
    <>
      <AdminPageHeader
        title="Tenants"
        description="Every store on the platform."
        crumbs={[{ label: "Tenants" }]}
        actions={
          <Link href="/admin/tenants/new" className={buttonVariants()}>
            <Plus aria-hidden />
            New tenant
          </Link>
        }
      />
      <TenantFilters search={search ?? ""} status={status} sort={sort} />
      <TenantTable tenants={result.items} filtered={filtered} />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) =>
          `/admin/tenants${buildQuery({ search, status: status === "all" ? undefined : status, sort: sort === "created_desc" ? undefined : sort, page: next > 1 ? next : undefined })}`
        }
      />
    </>
  )
}
