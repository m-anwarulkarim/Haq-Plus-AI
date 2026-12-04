import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { SalesChart } from "@/features/analytics/components/sales-chart"
import { formatMoney } from "@/lib/format"
import type { DailySales } from "@/features/analytics/types"

type SalesTrendCardProps = {
  data: readonly DailySales[]
  currency: string
}

export function SalesTrendCard({ data, currency }: SalesTrendCardProps) {
  const total = data.reduce((sum, day) => sum + Number(day.sales), 0)
  const orders = data.reduce((sum, day) => sum + day.orders, 0)

  return (
    <Card>
      <CardHeader>
        <CardTitle>Sales, last {data.length} days</CardTitle>
        <CardDescription>
          {formatMoney(total, currency)} from {orders} {orders === 1 ? "order" : "orders"}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {orders === 0 ? (
          <p className="py-16 text-center text-sm text-muted-foreground">
            No confirmed sales in this period yet.
          </p>
        ) : (
          <SalesChart data={data} currency={currency} />
        )}
      </CardContent>
    </Card>
  )
}
