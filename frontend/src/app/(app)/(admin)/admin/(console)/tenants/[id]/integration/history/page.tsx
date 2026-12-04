import { enumParam } from "@/features/admin/shared/params"
import { RUN_KINDS } from "@/features/integrations/components/sync-runs-table"
import { HistorySection } from "@/features/integrations/sections/history-section"
import { requireUuid } from "@/lib/uuid"

export default async function TenantIntegrationHistoryPage({
  params,
  searchParams,
}: PageProps<"/admin/tenants/[id]/integration/history">) {
  const tenantId = requireUuid((await params).id)
  const query = await searchParams
  return (
    <HistorySection
      scope={{ kind: "admin", tenantId }}
      basePath={`/admin/tenants/${tenantId}/integration`}
      kind={enumParam(query.kind, RUN_KINDS)}
    />
  )
}
