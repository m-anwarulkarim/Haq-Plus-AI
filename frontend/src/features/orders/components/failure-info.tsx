import { formatDateTime } from "@/lib/format"
import type { OrderCore } from "@/features/orders/types"

type FailureInfoProps = {
  order: Pick<OrderCore, "status" | "failure_reason" | "failure_kind" | "push_attempts" | "next_push_at">
  /** Full explanation (detail pages) or the compact list variant. */
  detailed?: boolean
}

/** Why a push to the store failed, whether it will be retried, and when. */
export function FailureInfo({ order, detailed = false }: FailureInfoProps) {
  if (order.status !== "failed") return null
  const permanent = order.failure_kind === "permanent"
  const retryText = permanent
    ? "Permanent: the store rejected it, no automatic retry."
    : order.next_push_at
      ? `Retryable: next attempt ${formatDateTime(order.next_push_at)}.`
      : "Retryable, but automatic retries are used up."

  return (
    <div className="flex max-w-64 flex-col gap-0.5 text-xs">
      <span className="text-destructive">{order.failure_reason ?? "No reason recorded"}</span>
      <span className="text-muted-foreground">
        {order.push_attempts} attempt{order.push_attempts === 1 ? "" : "s"}. {order.failure_kind ? retryText : null}
      </span>
      {detailed && permanent ? (
        <span className="text-muted-foreground">Fix the cause in your store first; retrying the same order will likely be rejected again.</span>
      ) : null}
    </div>
  )
}
