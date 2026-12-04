import { Input } from "@/components/ui/input"
import { FilterBar, FilterField } from "@/features/admin/shared/components/filter-bar"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import type { TenantRef } from "@/features/admin/shared/types"
import { OrderFilterFields } from "@/features/orders/components/order-filter-fields"
import { hasOrderFilters, type OrderFilters } from "@/features/orders/filters"

type OrderFiltersProps = {
  action: string
  tenants?: readonly TenantRef[]
  tenantId?: string
  filters: OrderFilters
  search: string
  dateFrom?: string
  dateTo?: string
}

export function AdminOrderFilters({ action, tenants, tenantId, filters, search, dateFrom, dateTo }: OrderFiltersProps) {
  const active = Boolean(tenantId || search || dateFrom || dateTo) || hasOrderFilters(filters)

  return (
    <FilterBar action={action} label="Filter orders" active={active}>
      {tenants ? (
        <FilterField id="order-tenant" label="Tenant">
          <NativeSelect id="order-tenant" name="tenant" defaultValue={tenantId ?? ""}>
            <option value="">All tenants</option>
            {tenants.map((tenant) => (
              <option key={tenant.id} value={tenant.id}>{tenant.name}</option>
            ))}
          </NativeSelect>
        </FilterField>
      ) : null}
      <OrderFilterFields filters={filters} />
      <FilterField id="order-search" label="Search" className="min-w-48 flex-1">
        <Input id="order-search" name="search" type="search" defaultValue={search} placeholder="Order no., phone or email (exact)" />
      </FilterField>
      <FilterField id="order-from" label="From">
        <Input id="order-from" name="from" type="date" defaultValue={dateFrom ?? ""} />
      </FilterField>
      <FilterField id="order-to" label="To">
        <Input id="order-to" name="to" type="date" defaultValue={dateTo ?? ""} />
      </FilterField>
    </FilterBar>
  )
}
