import { FilterBar, FilterField } from "@/features/admin/shared/components/filter-bar"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import type { TenantRef } from "@/features/admin/shared/types"

export function TenantOnlyFilter({ action, tenants, tenantId }: { action: string; tenants: readonly TenantRef[]; tenantId?: string }) {
  return (
    <FilterBar action={action} label="Filter conversations" active={Boolean(tenantId)}>
      <FilterField id="conversation-tenant" label="Tenant">
        <NativeSelect id="conversation-tenant" name="tenant" defaultValue={tenantId ?? ""}>
          <option value="">All tenants</option>
          {tenants.map((tenant) => (
            <option key={tenant.id} value={tenant.id}>
              {tenant.name}
            </option>
          ))}
        </NativeSelect>
      </FilterField>
    </FilterBar>
  )
}
