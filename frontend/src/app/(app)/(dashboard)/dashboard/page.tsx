import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { getAnalyticsSummary } from "@/features/analytics/api/get-summary"
import { DashboardOverview } from "@/features/dashboard/components/dashboard-overview"
import { messageOrRethrow } from "@/lib/api-server"
import type { AnalyticsSummary } from "@/features/analytics/types"

export default async function DashboardPage() {
  let summary: AnalyticsSummary
  try {
    summary = await getAnalyticsSummary()
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="What is happening in your store right now."
      />
      <DashboardOverview summary={summary} />
    </>
  )
}
