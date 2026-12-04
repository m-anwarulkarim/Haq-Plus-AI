import { apiServer } from "@/lib/api-server"
import type { AnalyticsSummary } from "@/features/analytics/types"

export function getAnalyticsSummary(): Promise<AnalyticsSummary> {
  return apiServer<AnalyticsSummary>("/analytics/summary")
}
