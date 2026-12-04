import type { Metadata } from "next"

import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { getSystemInfo } from "@/features/admin/system/api/system-queries"
import { SystemPanels } from "@/features/admin/system/components/system-panels"

export const metadata: Metadata = { title: "System | Platform admin" }

export default async function AdminSystemPage() {
  const system = await getSystemInfo()

  return (
    <>
      <AdminPageHeader
        title="System"
        description="Runtime configuration and health of the platform."
        crumbs={[{ label: "System" }]}
      />
      <SystemPanels system={system} />
    </>
  )
}
