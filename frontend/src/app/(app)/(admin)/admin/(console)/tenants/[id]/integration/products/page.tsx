import { ProductsSection } from "@/features/integrations/sections/products-section"
import { requireUuid } from "@/lib/uuid"

export default async function TenantIntegrationProductsPage({
  params,
}: PageProps<"/admin/tenants/[id]/integration/products">) {
  const tenantId = requireUuid((await params).id)
  return <ProductsSection scope={{ kind: "admin", tenantId }} />
}
