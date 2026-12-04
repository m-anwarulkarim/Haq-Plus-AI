import type { ReactNode } from "react"

import { PageHeader } from "@/components/shared/page-header"
import { IntegrationSubnav } from "@/features/integrations/components/integration-subnav"

export default function IntegrationsLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <PageHeader
        title="Integrations"
        description="Connect your store's catalog, orders, webhooks and order status."
      />
      <IntegrationSubnav basePath="/settings/integrations" />
      {children}
    </>
  )
}
