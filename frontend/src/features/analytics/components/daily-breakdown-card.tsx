import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatDay, formatMoney } from "@/lib/format"
import type { DailySales } from "@/features/analytics/types"

type DailyBreakdownCardProps = {
  data: readonly DailySales[]
  currency: string
}

export function DailyBreakdownCard({ data, currency }: DailyBreakdownCardProps) {
  const rows = [...data].reverse()

  return (
    <Card>
      <CardHeader>
        <CardTitle>Daily breakdown</CardTitle>
        <CardDescription>Newest first.</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Day</TableHead>
              <TableHead className="text-right">Orders</TableHead>
              <TableHead className="text-right">Sales</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((day) => (
              <TableRow key={day.date}>
                <TableCell>{formatDay(day.date)}</TableCell>
                <TableCell className="text-right tabular-nums">{day.orders}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatMoney(day.sales, currency)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
