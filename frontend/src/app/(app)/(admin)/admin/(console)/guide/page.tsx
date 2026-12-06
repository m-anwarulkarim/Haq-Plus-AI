import type { Metadata } from "next"

import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { IntegrationGuide } from "@/features/guide/components/integration-guide"

export const metadata: Metadata = { title: "Documentation hub | Platform admin" }

type Props = {
  searchParams: Promise<{ page?: string }>
}

export default async function AdminGuidePage({ searchParams }: Props) {
  const { page } = await searchParams
  return (
    <>
      <AdminPageHeader
        title="Documentation hub"
        description="Modular feature documentation shared with tenants, plus the admin-only VPS migration guide."
        crumbs={[{ label: "Documentation hub" }]}
      />
      <IntegrationGuide pageSlug={page} basePath="/admin/guide" isAdmin={true} />
    </>
  )
}
