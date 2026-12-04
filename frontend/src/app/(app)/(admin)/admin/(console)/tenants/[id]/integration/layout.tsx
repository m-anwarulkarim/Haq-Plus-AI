import type { ReactNode } from "react"

import { IntegrationSubnav } from "@/features/integrations/components/integration-subnav"
import { requireUuid } from "@/lib/uuid"

export default async function TenantIntegrationLayout({
  children,
  params,
}: LayoutProps<"/admin/tenants/[id]/integration"> & { children: ReactNode }) {
  const { id } = await params
  return (
    <div className="flex flex-col gap-5">
      <IntegrationSubnav basePath={`/admin/tenants/${requireUuid(id)}/integration`} />
      {children}
    </div>
  )
}
