import type { Metadata } from "next"
import Link from "next/link"
import { Plus } from "lucide-react"

import { buttonVariants } from "@/components/ui/button"
import { SalesTrendCard } from "@/features/analytics/components/sales-trend-card"
import { AuditList } from "@/features/admin/audit/components/audit-list"
import { getOverview } from "@/features/admin/overview/api/overview-queries"
import { KpiGrid } from "@/features/admin/overview/components/kpi-grid"
import { ProblemsCard, TopTenantsCard } from "@/features/admin/overview/components/overview-lists"
import { StatusStrip } from "@/features/admin/overview/components/status-strip"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { getSystemInfo } from "@/features/admin/system/api/system-queries"

export const metadata: Metadata = { title: "Overview | Platform admin" }

export default async function AdminOverviewPage() {
  const [overview, system] = await Promise.all([getOverview(), getSystemInfo()])

  return (
    <>
      <AdminPageHeader
        title="Platform overview"
        description="Health and activity across every tenant."
        actions={
          <Link href="/admin/tenants/new" className={buttonVariants()}>
            <Plus aria-hidden />
            New tenant
          </Link>
        }
      />
      <StatusStrip system={system} />
      <KpiGrid overview={overview} />
      <SalesTrendCard data={overview.daily} currency={overview.chart_currency} />
      <div className="grid gap-4 lg:grid-cols-2">
        <TopTenantsCard tenants={overview.top_tenants} />
        <ProblemsCard problems={overview.recent_problems} />
      </div>
      <section className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Recent activity</h2>
          <Link href="/admin/audit" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
            View audit log
          </Link>
        </div>
        <AuditList entries={overview.recent_audit} />
      </section>
    </>
  )
}
