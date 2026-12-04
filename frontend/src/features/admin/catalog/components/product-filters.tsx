import { Input } from "@/components/ui/input"
import { ACTIVE_FILTERS, type ActiveFilter, type ProductListFilters } from "@/features/admin/catalog/types"
import { hasProductListFilters } from "@/features/admin/catalog/filters"
import { FilterBar, FilterField } from "@/features/admin/shared/components/filter-bar"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import type { TenantRef } from "@/features/admin/shared/types"
import type { Category } from "@/features/products/types"

type ProductFiltersProps = {
  action: string
  tenants?: readonly TenantRef[]
  tenantId?: string
  search: string
  active: ActiveFilter
  filters: ProductListFilters
  /** Only available when the page is scoped to one tenant. */
  categories?: readonly Category[]
}

export function ProductFilters({ action, tenants, tenantId, search, active, filters, categories }: ProductFiltersProps) {
  const isFiltered = Boolean(tenantId) || Boolean(search) || active !== "all" || hasProductListFilters(filters)

  return (
    <FilterBar action={action} label="Filter products" active={isFiltered}>
      {tenants ? (
        <FilterField id="product-tenant" label="Tenant">
          <NativeSelect id="product-tenant" name="tenant" defaultValue={tenantId ?? ""}>
            <option value="">All tenants</option>
            {tenants.map((tenant) => (
              <option key={tenant.id} value={tenant.id}>{tenant.name}</option>
            ))}
          </NativeSelect>
        </FilterField>
      ) : null}
      <FilterField id="product-search" label="Search" className="min-w-56 flex-1">
        <Input id="product-search" name="search" type="search" defaultValue={search} placeholder="Name, SKU, brand or description" />
      </FilterField>
      {categories ? (
        <FilterField id="product-category" label="Category">
          <NativeSelect id="product-category" name="category" defaultValue={filters.category ?? ""}>
            <option value="">All categories</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </NativeSelect>
        </FilterField>
      ) : null}
      <FilterField id="product-min" label="Min price" className="w-28 min-w-0">
        <Input id="product-min" name="min_price" inputMode="decimal" defaultValue={filters.minPrice ?? ""} />
      </FilterField>
      <FilterField id="product-max" label="Max price" className="w-28 min-w-0">
        <Input id="product-max" name="max_price" inputMode="decimal" defaultValue={filters.maxPrice ?? ""} />
      </FilterField>
      <FilterField id="product-active" label="Status">
        <NativeSelect id="product-active" name="active" defaultValue={active}>
          {ACTIVE_FILTERS.map((value) => (
            <option key={value} value={value}>{value === "all" ? "All" : value.charAt(0).toUpperCase() + value.slice(1)}</option>
          ))}
        </NativeSelect>
      </FilterField>
      <label className="flex h-8 items-center gap-2 self-end text-sm">
        <input type="checkbox" name="in_stock" value="1" defaultChecked={filters.inStock} className="size-4" />
        In stock only
      </label>
    </FilterBar>
  )
}
