import { WebhooksSection } from "@/features/integrations/sections/webhooks-section"
import { requireUuid } from "@/lib/uuid"

export default async function TenantIntegrationWebhooksPage({
  params,
}: PageProps<"/admin/tenants/[id]/integration/webhooks">) {
  const tenantId = requireUuid((await params).id)
  return (
    <WebhooksSection
      scope={{ kind: "admin", tenantId }}
      basePath={`/admin/tenants/${tenantId}/integration`}
      guideHref="/admin/guide"
    />
  )
}
