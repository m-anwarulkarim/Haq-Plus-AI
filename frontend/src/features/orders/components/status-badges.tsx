import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import {
  FULFILLMENT_LABELS,
  PAYMENT_LABELS,
  SOURCE_LABELS,
  type FulfillmentStatus,
  type OrderSource,
  type PaymentStatus,
} from "@/features/orders/types"

const NEUTRAL = "bg-muted text-muted-foreground"
const BLUE = "bg-sky-100 text-sky-900 dark:bg-sky-950 dark:text-sky-200"
const INDIGO = "bg-indigo-100 text-indigo-900 dark:bg-indigo-950 dark:text-indigo-200"
const GREEN = "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
const AMBER = "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200"

const FULFILLMENT_TONES: Record<FulfillmentStatus, string> = {
  unfulfilled: AMBER,
  processing: BLUE,
  shipped: INDIGO,
  delivered: GREEN,
  cancelled: NEUTRAL,
  returned: AMBER,
}

const PAYMENT_TONES: Record<PaymentStatus, string> = {
  unpaid: AMBER,
  paid: GREEN,
  partially_paid: BLUE,
  refunded: NEUTRAL,
}

function isFulfillment(value: string): value is FulfillmentStatus {
  return value in FULFILLMENT_LABELS
}

function isPayment(value: string): value is PaymentStatus {
  return value in PAYMENT_LABELS
}

export function FulfillmentBadge({ status }: { status: string }) {
  const known = isFulfillment(status)
  return (
    <Badge variant="secondary" className={cn(known ? FULFILLMENT_TONES[status] : NEUTRAL)}>
      {known ? FULFILLMENT_LABELS[status] : status}
    </Badge>
  )
}

export function PaymentBadge({ status }: { status: string }) {
  const known = isPayment(status)
  return (
    <Badge variant="secondary" className={cn(known ? PAYMENT_TONES[status] : NEUTRAL)}>
      {known ? PAYMENT_LABELS[status] : status}
    </Badge>
  )
}

export function SourceBadge({ source }: { source: OrderSource }) {
  return (
    <Badge variant="outline" className={source === "chat" ? "border-indigo-300 text-indigo-800" : "border-slate-300 text-slate-700"}>
      {SOURCE_LABELS[source]}
    </Badge>
  )
}
