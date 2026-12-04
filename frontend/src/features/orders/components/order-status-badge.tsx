import { AlertTriangle, CheckCircle2, Clock, XCircle, type LucideIcon } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import type { OrderStatus } from "@/features/orders/types"

const STATUS_STYLES: Record<OrderStatus, { label: string; icon: LucideIcon; className: string }> = {
  pending: {
    label: "Pending",
    icon: Clock,
    className: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  },
  confirmed: {
    label: "Confirmed",
    icon: CheckCircle2,
    className: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
  },
  failed: {
    label: "Failed",
    icon: AlertTriangle,
    className: "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
  },
  cancelled: {
    label: "Cancelled",
    icon: XCircle,
    className: "bg-muted text-muted-foreground",
  },
}

export function OrderStatusBadge({ status }: { status: OrderStatus }) {
  const style = STATUS_STYLES[status] ?? STATUS_STYLES.pending
  const Icon = style.icon

  return (
    <Badge variant="secondary" className={cn("gap-1", style.className)}>
      <Icon aria-hidden />
      {style.label}
    </Badge>
  )
}
