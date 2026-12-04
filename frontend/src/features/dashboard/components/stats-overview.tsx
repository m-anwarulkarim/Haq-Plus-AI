import { StatCard } from "@/features/analytics/components/stat-card"
import { currencyOf } from "@/features/analytics/currency"
import { formatMoney, formatPercent } from "@/lib/format"
import type { AnalyticsSummary } from "@/features/analytics/types"

export function StatsOverview({ summary }: { summary: AnalyticsSummary }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <StatCard label="Today's sales" value={formatMoney(summary.today_sales, currencyOf(summary))} />
      <StatCard label="Today's orders" value={summary.today_orders} />
      <StatCard label="Pending orders" value={summary.pending_orders} />
      <StatCard
        label="Failed orders"
        value={summary.failed_orders_total}
        hint="All time, needs a look"
      />
      <StatCard label="Conversations today" value={summary.conversations_today} />
      <StatCard label="Conversion today" value={formatPercent(summary.conversion_rate_today)} />
      <StatCard label="Active products" value={summary.active_products} />
    </div>
  )
}
