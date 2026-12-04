import { ErrorState } from "@/components/shared/error-state"
import { getSyncRuns } from "@/features/integrations/api/get-integration"
import { SectionHeading } from "@/features/integrations/components/section-heading"
import { KindFilter, SyncRunsTable, type RunKind } from "@/features/integrations/components/sync-runs-table"
import type { IntegrationScope, SyncRun } from "@/features/integrations/types"
import { messageOrRethrow } from "@/lib/api-server"

type HistorySectionProps = { scope: IntegrationScope; basePath: string; kind: RunKind | undefined }

export async function HistorySection({ scope, basePath, kind }: HistorySectionProps) {
  let runs: SyncRun[]
  try {
    runs = await getSyncRuns(scope, kind)
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <div className="flex flex-col gap-4">
      <SectionHeading
        title="Sync history"
        description="The most recent runs for products and orders: manual, scheduled, webhook and file import."
      />
      <KindFilter basePath={`${basePath}/history`} active={kind} />
      <SyncRunsTable runs={runs} />
    </div>
  )
}
