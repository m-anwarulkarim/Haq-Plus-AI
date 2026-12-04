import { ConversionCard } from "@/features/analytics/components/conversion-card"
import { DailyBreakdownCard } from "@/features/analytics/components/daily-breakdown-card"
import { FulfillmentCard, TopCategoriesCard, TopProductsCard } from "@/features/analytics/components/insights-cards"
import { ProblemsCard } from "@/features/analytics/components/problems-card"
import { SalesTrendCard } from "@/features/analytics/components/sales-trend-card"
import { currencyOf } from "@/features/analytics/currency"
import type { AnalyticsSummary } from "@/features/analytics/types"

export function AnalyticsOverview({ summary }: { summary: AnalyticsSummary }) {
  const currency = currencyOf(summary)

  return (
    <div className="flex flex-col gap-6">
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <SalesTrendCard data={summary.daily_sales} currency={currency} />
        </div>
        <ConversionCard
          conversations={summary.conversations_today}
          orders={summary.today_orders}
          rate={summary.conversion_rate_today}
        />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <DailyBreakdownCard data={summary.daily_sales} currency={currency} />
        <ProblemsCard problems={summary.recent_problems} />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <TopProductsCard products={summary.top_products ?? []} currency={currency} />
        <TopCategoriesCard categories={summary.top_categories ?? []} currency={currency} />
        <FulfillmentCard counts={summary.orders_by_fulfillment ?? {}} overdue={summary.unfulfilled_over_48h ?? 0} />
      </div>
    </div>
  )
}
