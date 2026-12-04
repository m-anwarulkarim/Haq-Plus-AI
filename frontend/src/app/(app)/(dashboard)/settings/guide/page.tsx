import { PageHeader } from "@/components/shared/page-header"
import { IntegrationGuide } from "@/features/guide/components/integration-guide"

export default function GuidePage() {
  return (
    <>
      <PageHeader title="Integration guide" description="Everything a developer needs to connect your store's backend to HaqPlus." />
      <IntegrationGuide />
    </>
  )
}
