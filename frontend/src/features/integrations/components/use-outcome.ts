"use client"

import { useTransition } from "react"
import { toast } from "sonner"

import type { Outcome } from "@/features/integrations/types"

/**
 * Runs a server action returning an Outcome. Toasts failures (and successes unless `quiet`)
 * and hands the outcome to `onDone` so callers can render results inline.
 */
export function useOutcome() {
  const [pending, startTransition] = useTransition()

  function run<T>(
    task: () => Promise<Outcome<T>>,
    onDone?: (outcome: Outcome<T>) => void,
    options: { quiet?: boolean } = {},
  ): void {
    startTransition(async () => {
      const outcome = await task()
      if (!outcome.ok) toast.error(outcome.message)
      else if (!options.quiet) toast.success(outcome.message)
      onDone?.(outcome)
    })
  }

  return { pending, run }
}
