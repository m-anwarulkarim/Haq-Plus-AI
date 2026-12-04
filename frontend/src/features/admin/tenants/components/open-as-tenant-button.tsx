import { ExternalLink } from "lucide-react"

import { Button } from "@/components/ui/button"
import { openAsTenantAction } from "@/features/admin/auth/actions/admin-auth-actions"

/** Open-access mode only: switches to this tenant's own dashboard. */
export function OpenAsTenantButton({ tenantId }: { tenantId: string }) {
  return (
    <form action={openAsTenantAction.bind(null, tenantId)}>
      <Button type="submit" variant="outline">
        <ExternalLink aria-hidden />
        Open as tenant
      </Button>
    </form>
  )
}
