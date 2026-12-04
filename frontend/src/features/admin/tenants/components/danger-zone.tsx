import { Trash2 } from "lucide-react"

import { ConfirmActionButton } from "@/features/admin/shared/components/confirm-action-button"
import { deleteTenantAction } from "@/features/admin/tenants/actions/tenant-actions"
import type { TenantDetail } from "@/features/admin/tenants/types"

export function DangerZone({ tenant }: { tenant: TenantDetail }) {
  return (
    <section
      aria-labelledby="danger-title"
      className="flex max-w-2xl flex-col gap-3 rounded-lg border border-destructive/40 p-4"
    >
      <div>
        <h2 id="danger-title" className="text-sm font-semibold text-destructive">
          Danger zone
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Deleting a tenant permanently removes its API keys, integration, products, orders and
          conversations. This cannot be undone. To stop access without losing data, suspend the
          tenant instead.
        </p>
      </div>
      <div>
        <ConfirmActionButton
          variant="destructive"
          title={`Delete ${tenant.name}?`}
          description="Everything belonging to this tenant is deleted permanently, including its orders and conversations."
          confirmLabel="Delete tenant forever"
          requireText={tenant.slug}
          action={deleteTenantAction.bind(null, tenant.id)}
        >
          <Trash2 aria-hidden />
          Delete tenant
        </ConfirmActionButton>
      </div>
    </section>
  )
}
