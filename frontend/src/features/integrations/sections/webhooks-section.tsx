import { ErrorState } from "@/components/shared/error-state"
import { getIntegration, getWebhookEvents, getWebhookStatus } from "@/features/integrations/api/get-integration"
import { NotConfigured } from "@/features/integrations/components/not-configured"
import { SectionHeading } from "@/features/integrations/components/section-heading"
import { WebhookEventsTable } from "@/features/integrations/components/webhook-events-table"
import { WebhookPanel } from "@/features/integrations/components/webhook-panel"
import { WebhookReference } from "@/features/integrations/components/webhook-reference"
import type { IntegrationScope, WebhookEvent, WebhookStatus } from "@/features/integrations/types"
import { messageOrRethrow } from "@/lib/api-server"

type SectionProps = { scope: IntegrationScope; basePath: string; guideHref: string }

export async function WebhooksSection({ scope, basePath, guideHref }: SectionProps) {
  let status: WebhookStatus | null = null
  let events: WebhookEvent[] = []
  try {
    const integration = await getIntegration(scope)
    if (integration) [status, events] = await Promise.all([getWebhookStatus(scope), getWebhookEvents(scope)])
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <div className="flex flex-col gap-5">
      <SectionHeading
        title="Webhooks"
        description="Let your store push product, stock and order changes the moment they happen, instead of waiting for the next sync."
      />
      {status ? (
        <>
          <WebhookPanel scope={scope} status={status} />
          <WebhookReference guideHref={guideHref} />
          <div className="flex flex-col gap-3">
            <h3 className="text-base font-semibold">Recent events</h3>
            <WebhookEventsTable events={events} />
          </div>
        </>
      ) : (
        <NotConfigured basePath={basePath} what="Webhooks" />
      )}
    </div>
  )
}
