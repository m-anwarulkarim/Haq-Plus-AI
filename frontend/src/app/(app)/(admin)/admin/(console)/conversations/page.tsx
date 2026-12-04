import type { Metadata } from "next"

import { listConversations } from "@/features/admin/conversations/api/conversation-queries"
import { ConversationsTable } from "@/features/admin/conversations/components/conversations-table"
import { TenantOnlyFilter } from "@/features/admin/conversations/components/tenant-only-filter"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { uuidParam } from "@/features/admin/shared/params"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { listTenantOptions } from "@/features/admin/tenants/api/tenant-queries"
import { buildQuery, parsePage } from "@/lib/search-params"

export const metadata: Metadata = { title: "Conversations | Platform admin" }

export default async function AdminConversationsPage({ searchParams }: PageProps<"/admin/conversations">) {
  const params = await searchParams
  const tenantId = uuidParam(params.tenant)
  const page = parsePage(params.page)
  const [result, tenants] = await Promise.all([listConversations(tenantId, page), listTenantOptions()])

  return (
    <>
      <AdminPageHeader
        title="Conversations"
        description="Every chat between visitors and the assistant."
        crumbs={[{ label: "Conversations" }]}
      />
      <TenantOnlyFilter action="/admin/conversations" tenants={tenants} tenantId={tenantId} />
      <ConversationsTable conversations={result.items} showTenant />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) => `/admin/conversations${buildQuery({ tenant: tenantId, page: next > 1 ? next : undefined })}`}
      />
    </>
  )
}
