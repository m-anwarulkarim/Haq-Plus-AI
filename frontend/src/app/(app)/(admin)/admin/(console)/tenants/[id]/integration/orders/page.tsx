import { OrdersSection } from "@/features/integrations/sections/orders-section"
import { requireUuid } from "@/lib/uuid"

export default async function TenantIntegrationOrdersPage({
  params,
}: PageProps<"/admin/tenants/[id]/integration/orders">) {
  const tenantId = requireUuid((await params).id)
  return <OrdersSection scope={{ kind: "admin", tenantId }} basePath={`/admin/tenants/${tenantId}/integration`} />
}
