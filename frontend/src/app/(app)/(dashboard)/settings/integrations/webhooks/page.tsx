import { WebhooksSection } from "@/features/integrations/sections/webhooks-section"

export default function IntegrationWebhooksPage() {
  return (
    <WebhooksSection scope={{ kind: "tenant" }} basePath="/settings/integrations" guideHref="/settings/guide" />
  )
}
