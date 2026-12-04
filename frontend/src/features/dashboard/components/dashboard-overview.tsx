import { IntegrationHealthCard } from "@/features/analytics/components/integration-health-card"
import { FulfillmentCard, TopProductsCard } from "@/features/analytics/components/insights-cards"
import { ProblemsCard } from "@/features/analytics/components/problems-card"
import { SalesTrendCard } from "@/features/analytics/components/sales-trend-card"
import { currencyOf } from "@/features/analytics/currency"
import { StatsOverview } from "@/features/dashboard/components/stats-overview"
import type { AnalyticsSummary } from "@/features/analytics/types"

export function DashboardOverview({ summary }: { summary: AnalyticsSummary }) {
  return (
    <div className="flex flex-col gap-6">
      <StatsOverview summary={summary} />
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <SalesTrendCard data={summary.daily_sales} currency={currencyOf(summary)} />
        </div>
        <IntegrationHealthCard health={summary.integration} />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <TopProductsCard products={summary.top_products ?? []} currency={currencyOf(summary)} />
        <FulfillmentCard counts={summary.orders_by_fulfillment ?? {}} overdue={summary.unfulfilled_over_48h ?? 0} />
      </div>
      <ProblemsCard problems={summary.recent_problems} />
    </div>
  )
}
