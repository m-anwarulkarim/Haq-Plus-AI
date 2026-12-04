import { ImportSection } from "@/features/integrations/sections/import-section"
import { requireUuid } from "@/lib/uuid"

export default async function TenantIntegrationImportPage({
  params,
}: PageProps<"/admin/tenants/[id]/integration/import">) {
  const tenantId = requireUuid((await params).id)
  return <ImportSection scope={{ kind: "admin", tenantId }} />
}
