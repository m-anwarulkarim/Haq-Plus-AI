"use client"

import { useState } from "react"
import { RotateCw } from "lucide-react"

import { Button } from "@/components/ui/button"
import { ConfirmDialog } from "@/features/integrations/components/confirm-dialog"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import type { Outcome } from "@/features/integrations/types"

type RetryPushButtonProps = {
  onRetry: () => Promise<Outcome>
  permanent: boolean
  size?: "sm" | "default"
}

/** Re-sends a failed order to the store (same Idempotency-Key). Only rendered for failed orders. */
export function RetryPushButton({ onRetry, permanent, size = "sm" }: RetryPushButtonProps) {
  const [open, setOpen] = useState(false)
  const { pending, run } = useOutcome()

  return (
    <>
      <Button type="button" variant="outline" size={size} onClick={() => setOpen(true)}>
        <RotateCw aria-hidden />
        Retry push
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title="Retry sending this order to the store?"
        description={
          permanent
            ? "The store rejected this order permanently. Retrying only helps after the cause (see the reason) is fixed on the store side."
            : "The order is re-sent with the same idempotency key, so the store will not create a duplicate."
        }
        confirmLabel="Retry push"
        destructive={false}
        pending={pending}
        onConfirm={() => run(onRetry, () => setOpen(false))}
      />
    </>
  )
}
