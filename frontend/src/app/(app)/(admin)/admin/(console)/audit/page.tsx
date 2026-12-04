import type { Metadata } from "next"

import { listAudit } from "@/features/admin/audit/api/audit-queries"
import { AuditFilters } from "@/features/admin/audit/components/audit-filters"
import { AuditList } from "@/features/admin/audit/components/audit-list"
import { AUDIT_ACTIONS, AUDIT_ENTITY_TYPES } from "@/features/admin/audit/types"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { enumParam, uuidParam } from "@/features/admin/shared/params"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { listTenantOptions } from "@/features/admin/tenants/api/tenant-queries"
import { buildQuery, parsePage } from "@/lib/search-params"

export const metadata: Metadata = { title: "Audit log | Platform admin" }

export default async function AdminAuditPage({ searchParams }: PageProps<"/admin/audit">) {
  const params = await searchParams
  const tenantId = uuidParam(params.tenant)
  const entityType = enumParam(params.entity, AUDIT_ENTITY_TYPES)
  const action = enumParam(params.action, AUDIT_ACTIONS)
  const page = parsePage(params.page)

  const [result, tenants] = await Promise.all([
    listAudit({ tenantId, entityType, action, page }),
    listTenantOptions(),
  ])

  return (
    <>
      <AdminPageHeader
        title="Audit log"
        description="Every change made through the admin dashboard. Open a row to see what changed."
        crumbs={[{ label: "Audit log" }]}
      />
      <AuditFilters tenants={tenants} tenantId={tenantId} entityType={entityType} action={action} />
      <AuditList entries={result.items} />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) =>
          `/admin/audit${buildQuery({ tenant: tenantId, entity: entityType, action, page: next > 1 ? next : undefined })}`
        }
      />
    </>
  )
}
