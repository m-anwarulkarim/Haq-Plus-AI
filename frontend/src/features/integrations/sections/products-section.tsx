import { ErrorState } from "@/components/shared/error-state"
import { getIntegration } from "@/features/integrations/api/get-integration"
import { ConnectionForm } from "@/features/integrations/components/connection-form"
import { SectionHeading } from "@/features/integrations/components/section-heading"
import type { IntegrationScope } from "@/features/integrations/types"
import { messageOrRethrow } from "@/lib/api-server"

export async function ProductsSection({ scope }: { scope: IntegrationScope }) {
  let integration
  try {
    integration = await getIntegration(scope)
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <div className="flex flex-col gap-5">
      <SectionHeading
        title="Connection and products feed"
        description="Your store's endpoints, how to authenticate, and where each product field lives. Test the feed before saving, or let the AI suggest a mapping."
      />
      <ConnectionForm scope={scope} integration={integration} />
    </div>
  )
}
