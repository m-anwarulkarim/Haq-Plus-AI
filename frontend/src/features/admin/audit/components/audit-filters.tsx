import { AUDIT_ACTIONS, AUDIT_ENTITY_TYPES } from "@/features/admin/audit/types"
import { FilterBar, FilterField } from "@/features/admin/shared/components/filter-bar"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import type { TenantRef } from "@/features/admin/shared/types"

type AuditFiltersProps = {
  tenants: readonly TenantRef[]
  tenantId?: string
  entityType?: string
  action?: string
}

export function AuditFilters({ tenants, tenantId, entityType, action }: AuditFiltersProps) {
  return (
    <FilterBar action="/admin/audit" label="Filter audit log" active={Boolean(tenantId || entityType || action)}>
      <FilterField id="audit-tenant" label="Tenant">
        <NativeSelect id="audit-tenant" name="tenant" defaultValue={tenantId ?? ""}>
          <option value="">All tenants</option>
          {tenants.map((tenant) => (
            <option key={tenant.id} value={tenant.id}>
              {tenant.name}
            </option>
          ))}
        </NativeSelect>
      </FilterField>
      <FilterField id="audit-entity" label="Entity type">
        <NativeSelect id="audit-entity" name="entity" defaultValue={entityType ?? ""}>
          <option value="">All types</option>
          {AUDIT_ENTITY_TYPES.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </NativeSelect>
      </FilterField>
      <FilterField id="audit-action" label="Action">
        <NativeSelect id="audit-action" name="action" defaultValue={action ?? ""}>
          <option value="">All actions</option>
          {AUDIT_ACTIONS.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </NativeSelect>
      </FilterField>
    </FilterBar>
  )
}
