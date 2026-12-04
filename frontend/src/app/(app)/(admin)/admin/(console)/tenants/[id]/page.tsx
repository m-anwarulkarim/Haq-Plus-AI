import { getTenantDetail } from "@/features/admin/tenants/api/tenant-queries"
import { TenantOverview } from "@/features/admin/tenants/components/tenant-overview"

export default async function TenantOverviewPage({ params }: PageProps<"/admin/tenants/[id]">) {
  const { id } = await params
  return <TenantOverview tenant={await getTenantDetail(id)} />
}
