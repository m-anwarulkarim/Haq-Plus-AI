import { ImportSection } from "@/features/integrations/sections/import-section"

export default function IntegrationImportPage() {
  return <ImportSection scope={{ kind: "tenant" }} />
}
