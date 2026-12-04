"use client"

import { useState, useTransition, type ReactNode } from "react"
import { Loader2 } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import type { ActionResult } from "@/features/admin/shared/action-result"
import { cn } from "@/lib/utils"

type ActionRunButtonProps = {
  action: () => Promise<ActionResult>
  icon: ReactNode
  label: string
  pendingLabel: string
  variant?: "default" | "outline" | "secondary"
  disabled?: boolean
}

/** Runs a non-destructive server action and keeps its outcome visible next to the button. */
export function ActionRunButton({
  action,
  icon,
  label,
  pendingLabel,
  variant = "default",
  disabled = false,
}: ActionRunButtonProps) {
  const [outcome, setOutcome] = useState<ActionResult | null>(null)
  const [pending, startTransition] = useTransition()

  function run() {
    startTransition(async () => {
      const result = await action()
      setOutcome(result)
      if (result.status === "success") toast.success(result.message ?? "Done.")
      else toast.error(result.message ?? "The action failed.")
    })
  }

  return (
    <div className="flex flex-col items-start gap-2">
      <Button type="button" variant={variant} onClick={run} disabled={pending || disabled}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : icon}
        {pending ? pendingLabel : label}
      </Button>
      <p
        role="status"
        aria-live="polite"
        className={cn(
          "text-sm",
          outcome?.status === "error" ? "text-destructive" : "text-muted-foreground",
        )}
      >
        {outcome?.message ?? ""}
      </p>
    </div>
  )
}
