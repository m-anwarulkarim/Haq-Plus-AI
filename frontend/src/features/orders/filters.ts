import { enumParam } from "@/features/admin/shared/params"
import type { RawSearchParams } from "@/lib/search-params"
import {
  FULFILLMENT_STATUSES,
  ORDER_SOURCES,
  ORDER_STATUSES,
  PAYMENT_STATUSES,
  type FulfillmentStatus,
  type OrderSource,
  type OrderStatus,
  type PaymentStatus,
} from "@/features/orders/types"

export type OrderFilters = {
  status?: OrderStatus
  fulfillment?: FulfillmentStatus
  payment?: PaymentStatus
  source?: OrderSource
}

export function parseOrderFilters(params: RawSearchParams): OrderFilters {
  return {
    status: enumParam(params.status, ORDER_STATUSES),
    fulfillment: enumParam(params.fulfillment, FULFILLMENT_STATUSES),
    payment: enumParam(params.payment, PAYMENT_STATUSES),
    source: enumParam(params.source, ORDER_SOURCES),
  }
}

/** URL params for the filters (the API uses `fulfillment_status`, the URL stays short). */
export function orderFilterQuery(filters: OrderFilters): Record<string, string | undefined> {
  return { status: filters.status, fulfillment: filters.fulfillment, payment: filters.payment, source: filters.source }
}

export function orderFilterApiQuery(filters: OrderFilters): Record<string, string | undefined> {
  return {
    status: filters.status,
    fulfillment_status: filters.fulfillment,
    payment_status: filters.payment,
    source: filters.source,
  }
}

export function hasOrderFilters(filters: OrderFilters): boolean {
  return Object.values(filters).some(Boolean)
}
