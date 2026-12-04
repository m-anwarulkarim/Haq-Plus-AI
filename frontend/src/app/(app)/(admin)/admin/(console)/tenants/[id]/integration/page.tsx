import { OverviewSection } from "@/features/integrations/sections/overview-section"
import { requireUuid } from "@/lib/uuid"

export default async function TenantIntegrationPage({ params }: PageProps<"/admin/tenants/[id]/integration">) {
  const tenantId = requireUuid((await params).id)
  return (
    <OverviewSection
      scope={{ kind: "admin", tenantId }}
      basePath={`/admin/tenants/${tenantId}/integration`}
      guideHref="/admin/guide"
    />
  )
}
