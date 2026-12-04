import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { getAnalyticsSummary } from "@/features/analytics/api/get-summary"
import { AnalyticsOverview } from "@/features/analytics/components/analytics-overview"
import { messageOrRethrow } from "@/lib/api-server"
import type { AnalyticsSummary } from "@/features/analytics/types"

export default async function AnalyticsPage() {
  let summary: AnalyticsSummary
  try {
    summary = await getAnalyticsSummary()
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <>
      <PageHeader title="Analytics" description="Sales, problems and AI performance." />
      <AnalyticsOverview summary={summary} />
    </>
  )
}
