import { listConversations } from "@/features/admin/conversations/api/conversation-queries"
import { ConversationsTable } from "@/features/admin/conversations/components/conversations-table"
import { AdminPagination } from "@/features/admin/shared/components/admin-pagination"
import { DEFAULT_PAGE_SIZE } from "@/features/admin/shared/types"
import { buildQuery, parsePage } from "@/lib/search-params"
import { requireUuid } from "@/lib/uuid"

export default async function TenantConversationsPage({
  params,
  searchParams,
}: PageProps<"/admin/tenants/[id]/conversations">) {
  const { id } = await params
  const tenantId = requireUuid(id)
  const page = parsePage((await searchParams).page)
  const result = await listConversations(tenantId, page)

  return (
    <div className="flex flex-col gap-4">
      <ConversationsTable conversations={result.items} showTenant={false} />
      <AdminPagination
        page={page}
        pageSize={DEFAULT_PAGE_SIZE}
        total={result.total}
        hrefForPage={(next) => `/admin/tenants/${tenantId}/conversations${buildQuery({ page: next > 1 ? next : undefined })}`}
      />
    </div>
  )
}
