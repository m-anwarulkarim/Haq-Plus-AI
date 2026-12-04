import { ErrorState } from "@/components/shared/error-state"
import { getIntegration } from "@/features/integrations/api/get-integration"
import { NotConfigured } from "@/features/integrations/components/not-configured"
import { OrdersFeedForm } from "@/features/integrations/components/orders-feed-form"
import { PrivacyNote } from "@/features/integrations/components/privacy-note"
import { SectionHeading } from "@/features/integrations/components/section-heading"
import { SyncNowPanel } from "@/features/integrations/components/sync-panel"
import type { IntegrationScope } from "@/features/integrations/types"
import { messageOrRethrow } from "@/lib/api-server"

export async function OrdersSection({ scope, basePath }: { scope: IntegrationScope; basePath: string }) {
  let integration
  try {
    integration = await getIntegration(scope)
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <div className="flex flex-col gap-5">
      <SectionHeading
        title="Orders feed"
        description="Import your order history and status changes so customers can ask where their order is, and the dashboard can show fulfilment."
      />
      {integration ? (
        <>
          <div className="flex flex-col gap-2 rounded-lg border p-4">
            <p className="text-sm font-medium">Sync orders now</p>
            <SyncNowPanel
              scope={scope}
              kind="orders"
              disabled={!integration.orders_sync_url}
              disabledHint="Save an orders sync URL first."
            />
          </div>
          <OrdersFeedForm scope={scope} integration={integration} />
        </>
      ) : (
        <NotConfigured basePath={basePath} what="The orders feed" />
      )}
      <PrivacyNote />
    </div>
  )
}
