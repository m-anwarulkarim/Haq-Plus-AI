import { RUN_KINDS } from "@/features/integrations/components/sync-runs-table"
import { HistorySection } from "@/features/integrations/sections/history-section"
import { enumParam } from "@/features/admin/shared/params"

export default async function IntegrationHistoryPage({
  searchParams,
}: PageProps<"/settings/integrations/history">) {
  const params = await searchParams
  return (
    <HistorySection
      scope={{ kind: "tenant" }}
      basePath="/settings/integrations"
      kind={enumParam(params.kind, RUN_KINDS)}
    />
  )
}
