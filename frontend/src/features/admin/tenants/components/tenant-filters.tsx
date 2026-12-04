import { Input } from "@/components/ui/input"
import { FilterBar, FilterField } from "@/features/admin/shared/components/filter-bar"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import {
  TENANT_SORTS,
  TENANT_STATUS_FILTERS,
  type TenantSort,
  type TenantStatusFilter,
} from "@/features/admin/tenants/types"

type TenantFiltersProps = {
  search: string
  status: TenantStatusFilter
  sort: TenantSort
}

export function TenantFilters({ search, status, sort }: TenantFiltersProps) {
  const active = Boolean(search) || status !== "all" || sort !== "created_desc"

  return (
    <FilterBar action="/admin/tenants" label="Filter tenants" active={active}>
      <FilterField id="tenant-search" label="Search" className="min-w-56 flex-1">
        <Input id="tenant-search" name="search" type="search" defaultValue={search} placeholder="Name or slug" />
      </FilterField>
      <FilterField id="tenant-status" label="Status">
        <NativeSelect id="tenant-status" name="status" defaultValue={status}>
          {TENANT_STATUS_FILTERS.map((value) => (
            <option key={value} value={value}>
              {value === "all" ? "All statuses" : value.charAt(0).toUpperCase() + value.slice(1)}
            </option>
          ))}
        </NativeSelect>
      </FilterField>
      <FilterField id="tenant-sort" label="Sort by">
        <NativeSelect id="tenant-sort" name="sort" defaultValue={sort}>
          {TENANT_SORTS.map(({ value, label }) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </NativeSelect>
      </FilterField>
    </FilterBar>
  )
}
