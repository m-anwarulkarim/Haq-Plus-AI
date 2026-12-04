import { DEFAULT_CURRENCY } from "@/lib/format"
import type { AnalyticsSummary } from "@/features/analytics/types"

export function currencyOf(summary: AnalyticsSummary): string {
  return summary.currency || DEFAULT_CURRENCY
}
