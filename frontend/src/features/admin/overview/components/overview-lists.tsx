import Link from "next/link"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import type { PlatformProblem, TopTenant } from "@/features/admin/overview/types"
import { formatDateTime, formatMoney } from "@/lib/format"

export function TopTenantsCard({ tenants }: { tenants: readonly TopTenant[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Top tenants</CardTitle>
        <CardDescription>By confirmed sales, last 30 days.</CardDescription>
      </CardHeader>
      <CardContent>
        {tenants.length === 0 ? (
          <p className="text-sm text-muted-foreground">No confirmed sales yet.</p>
        ) : (
          <ol className="flex flex-col divide-y">
            {tenants.map((tenant) => (
              <li key={tenant.id} className="flex items-center justify-between gap-3 py-2">
                <Link href={`/admin/tenants/${tenant.id}`} className="min-w-0 truncate text-sm font-medium hover:underline">
                  {tenant.name}
                </Link>
                <span className="shrink-0 text-right text-sm tabular-nums">
                  {formatMoney(tenant.sales, tenant.currency)}
                  <span className="block text-xs text-muted-foreground">{tenant.orders} orders</span>
                </span>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  )
}

export function ProblemsCard({ problems }: { problems: readonly PlatformProblem[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent problems</CardTitle>
        <CardDescription>Failed orders across the platform.</CardDescription>
      </CardHeader>
      <CardContent>
        {problems.length === 0 ? (
          <p className="text-sm text-muted-foreground">No failed orders. Everything is flowing.</p>
        ) : (
          <ul className="flex flex-col divide-y">
            {problems.map((problem) => (
              <li key={problem.order_id} className="flex flex-col gap-0.5 py-2">
                <div className="flex items-center justify-between gap-3">
                  <Link href={`/admin/orders/${problem.order_id}`} className="font-mono text-xs font-medium hover:underline">
                    {problem.reference}
                  </Link>
                  <span className="text-xs tabular-nums">{formatMoney(problem.total, problem.currency)}</span>
                </div>
                <p className="text-xs text-destructive">{problem.reason ?? "No reason recorded"}</p>
                <p className="text-xs text-muted-foreground">
                  {problem.tenant_name} · {formatDateTime(problem.created_at)}
                </p>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
