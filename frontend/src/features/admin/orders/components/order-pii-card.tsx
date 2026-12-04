"use client"

import { useState } from "react"
import { Eye, EyeOff, Loader2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { revealOrderPiiAction } from "@/features/admin/orders/actions/order-actions"
import type { AdminOrderDetail, OrderPii } from "@/features/admin/orders/types"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import { formatDateTime } from "@/lib/format"

const dash = (value: string | null | undefined) => value ?? "-"

/** Masked contact details; the real values load only after an explicit, audit-logged click. */
export function OrderPiiCard({ order }: { order: AdminOrderDetail }) {
  const [pii, setPii] = useState<OrderPii | null>(null)
  const { pending, run } = useOutcome()
  const erasedAt = pii?.pii_erased_at ?? order.pii_erased_at

  if (erasedAt) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Customer and delivery</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">PII erased on {formatDateTime(erasedAt)}. Only the sale remains.</CardContent>
      </Card>
    )
  }

  const shown = pii ?? order
  return (
    <Card>
      <CardHeader>
        <CardTitle>Customer and delivery</CardTitle>
        <CardDescription>
          {pii ? "Decrypted values. This view was recorded in the audit log." : "Values are masked. Revealing them is recorded in the audit log."}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <KeyValueList
          items={[
            { label: "Name", value: dash(shown.customer_name) },
            { label: "Phone", value: dash(shown.customer_phone) },
            { label: "Email", value: dash(shown.customer_email) },
            { label: "Address", value: dash(shown.shipping_address) },
          ]}
        />
        {pii ? (
          <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => setPii(null)}>
            <EyeOff aria-hidden />
            Hide contact details
          </Button>
        ) : (
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="self-start"
            disabled={pending}
            onClick={() => run(() => revealOrderPiiAction(order.id), (outcome) => outcome.ok && setPii(outcome.data))}
          >
            {pending ? <Loader2 className="animate-spin" aria-hidden /> : <Eye aria-hidden />}
            Reveal contact details
          </Button>
        )}
      </CardContent>
    </Card>
  )
}
