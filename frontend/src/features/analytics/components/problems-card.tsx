import { CheckCircle2 } from "lucide-react"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatDateTime, formatMoney } from "@/lib/format"
import type { RecentProblem } from "@/features/analytics/types"

export function ProblemsCard({ problems }: { problems: readonly RecentProblem[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Needs attention</CardTitle>
        <CardDescription>Recent orders that failed to reach your store.</CardDescription>
      </CardHeader>
      <CardContent>
        {problems.length === 0 ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <CheckCircle2 className="size-4" aria-hidden />
            No failed orders. Everything looks healthy.
          </p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Order</TableHead>
                <TableHead>Reason</TableHead>
                <TableHead className="text-right">Total</TableHead>
                <TableHead>When</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {problems.map((problem) => (
                <TableRow key={problem.reference}>
                  <TableCell className="font-mono text-xs">{problem.reference}</TableCell>
                  <TableCell className="max-w-xs whitespace-normal">
                    {problem.reason ?? "No reason recorded"}
                  </TableCell>
                  <TableCell className="text-right">
                    {formatMoney(problem.total, problem.currency)}
                  </TableCell>
                  <TableCell>{formatDateTime(problem.created_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  )
}
