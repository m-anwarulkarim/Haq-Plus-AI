import { AppearanceSection } from "@/features/widget/sections/appearance-section"

export default async function TenantWidgetPage({ params }: PageProps<"/admin/tenants/[id]/widget">) {
  const { id } = await params
  return <AppearanceSection scope={{ kind: "admin", tenantId: id }} />
}
