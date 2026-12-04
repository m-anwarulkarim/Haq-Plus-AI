import type { Metadata } from "next"

import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { IntegrationGuide } from "@/features/guide/components/integration-guide"

export const metadata: Metadata = { title: "Integration guide | Platform admin" }

export default function AdminGuidePage() {
  return (
    <>
      <AdminPageHeader
        title="Integration guide"
        description="The store-integration reference shared with tenants."
        crumbs={[{ label: "Integration guide" }]}
      />
      <IntegrationGuide />
    </>
  )
}
