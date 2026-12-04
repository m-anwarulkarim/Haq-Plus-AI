import { FilterField } from "@/features/admin/shared/components/filter-bar"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import type { OrderFilters } from "@/features/orders/filters"
import {
  FULFILLMENT_LABELS,
  FULFILLMENT_STATUSES,
  ORDER_SOURCES,
  ORDER_STATUSES,
  PAYMENT_LABELS,
  PAYMENT_STATUSES,
  SOURCE_LABELS,
} from "@/features/orders/types"

const cap = (value: string) => value.charAt(0).toUpperCase() + value.slice(1)

/** The four order filters shared by the tenant and admin order lists. */
export function OrderFilterFields({ filters }: { filters: OrderFilters }) {
  return (
    <>
      <FilterField id="order-status" label="Order status">
        <NativeSelect id="order-status" name="status" defaultValue={filters.status ?? ""}>
          <option value="">All</option>
          {ORDER_STATUSES.map((value) => <option key={value} value={value}>{cap(value)}</option>)}
        </NativeSelect>
      </FilterField>
      <FilterField id="order-fulfillment" label="Fulfilment">
        <NativeSelect id="order-fulfillment" name="fulfillment" defaultValue={filters.fulfillment ?? ""}>
          <option value="">All</option>
          {FULFILLMENT_STATUSES.map((value) => <option key={value} value={value}>{FULFILLMENT_LABELS[value]}</option>)}
        </NativeSelect>
      </FilterField>
      <FilterField id="order-payment" label="Payment">
        <NativeSelect id="order-payment" name="payment" defaultValue={filters.payment ?? ""}>
          <option value="">All</option>
          {PAYMENT_STATUSES.map((value) => <option key={value} value={value}>{PAYMENT_LABELS[value]}</option>)}
        </NativeSelect>
      </FilterField>
      <FilterField id="order-source" label="Source">
        <NativeSelect id="order-source" name="source" defaultValue={filters.source ?? ""}>
          <option value="">All</option>
          {ORDER_SOURCES.map((value) => <option key={value} value={value}>{SOURCE_LABELS[value]}</option>)}
        </NativeSelect>
      </FilterField>
    </>
  )
}
