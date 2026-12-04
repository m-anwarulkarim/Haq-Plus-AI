"use client"

import { useEffect } from "react"
import { useRouter } from "next/navigation"
import { toast } from "sonner"

import type { ActionResult } from "@/features/admin/shared/action-result"

/** Toasts the outcome of a server action and follows its redirect, once per submit. */
export function useActionFeedback(result: ActionResult): void {
  const router = useRouter()

  useEffect(() => {
    if (result.status === "idle") return
    if (result.status === "success" && result.message) toast.success(result.message)
    if (result.status === "error" && result.message) toast.error(result.message)
    if (result.status === "success" && result.redirectTo) router.push(result.redirectTo)
    // Keyed on nonce: identical consecutive outcomes must still notify.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [result.nonce])
}
