"use client"

import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"

import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import { formatDay, formatMoney } from "@/lib/format"
import type { DailySales } from "@/features/analytics/types"

const chartConfig = {
  sales: { label: "Sales", color: "var(--primary)" },
} satisfies ChartConfig

type SalesChartProps = {
  data: readonly DailySales[]
  currency: string
}

export function SalesChart({ data, currency }: SalesChartProps) {
  const points = data.map((day) => ({
    day: formatDay(day.date),
    sales: Number(day.sales),
    orders: day.orders,
  }))

  return (
    <ChartContainer
      config={chartConfig}
      className="h-64 w-full"
      role="img"
      aria-label={`Sales for the last ${points.length} days`}
    >
      <BarChart data={points} accessibilityLayer>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="day" tickLine={false} axisLine={false} tickMargin={8} />
        <YAxis
          width={56}
          tickLine={false}
          axisLine={false}
          tickFormatter={(value: number) => formatMoney(value, currency).replace(/\.00$/, "")}
        />
        <ChartTooltip
          content={
            <ChartTooltipContent
              formatter={(value, _name, item) => (
                <div className="flex w-full justify-between gap-4">
                  <span>{formatMoney(Number(value), currency)}</span>
                  <span className="text-muted-foreground">
                    {(item.payload as { orders: number }).orders} orders
                  </span>
                </div>
              )}
            />
          }
        />
        <Bar dataKey="sales" fill="var(--color-sales)" radius={4} />
      </BarChart>
    </ChartContainer>
  )
}
