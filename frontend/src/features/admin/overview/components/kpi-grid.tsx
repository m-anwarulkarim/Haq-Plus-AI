import { StatTile } from "@/features/admin/shared/components/stat-tile"
import type { Overview } from "@/features/admin/overview/types"
import { formatMoney } from "@/lib/format"

export function KpiGrid({ overview }: { overview: Overview }) {
  const sales = overview.today_sales_by_currency

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <StatTile
        label="Tenants"
        value={overview.tenants_total}
        hint={`${overview.tenants_active} active, ${overview.tenants_suspended} suspended`}
        tone={overview.tenants_suspended > 0 ? "warning" : "default"}
      />
      <StatTile label="Orders today" value={overview.today_orders} />
      <StatTile
        label="Sales today"
        value={
          sales.length === 0 ? (
            formatMoney(0, overview.chart_currency)
          ) : (
            <ul className="flex flex-col text-lg leading-tight">
              {sales.map(({ currency, amount }) => (
                <li key={currency}>{formatMoney(amount, currency)}</li>
              ))}
            </ul>
          )
        }
        hint="Confirmed orders"
      />
      <StatTile label="Pending orders" value={overview.pending_orders} tone={overview.pending_orders > 0 ? "warning" : "default"} />
      <StatTile label="Failed orders" value={overview.failed_orders_total} tone={overview.failed_orders_total > 0 ? "danger" : "default"} hint="All time" />
      <StatTile label="Conversations today" value={overview.conversations_today} />
      <StatTile label="Products" value={overview.products_total} hint="Across all tenants" />
    </div>
  )
}
