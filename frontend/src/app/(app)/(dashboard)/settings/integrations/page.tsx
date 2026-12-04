import { OverviewSection } from "@/features/integrations/sections/overview-section"

export default function IntegrationsPage() {
  return (
    <OverviewSection scope={{ kind: "tenant" }} basePath="/settings/integrations" guideHref="/settings/guide" />
  )
}
