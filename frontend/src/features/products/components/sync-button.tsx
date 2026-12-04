"use client"

import { useActionState, useEffect } from "react"
import { Loader2, RefreshCw } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { syncProductsAction } from "@/features/products/actions/sync-products"
import type { SyncState } from "@/features/products/types"

const INITIAL_STATE: SyncState = { status: "idle" }

export function SyncButton() {
  const [state, formAction, pending] = useActionState(syncProductsAction, INITIAL_STATE)

  useEffect(() => {
    if (state.status === "success") toast.success(state.message)
    if (state.status === "error") toast.error(state.message)
  }, [state])

  return (
    <form action={formAction}>
      <Button type="submit" disabled={pending}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : <RefreshCw aria-hidden />}
        {pending ? "Syncing..." : "Sync now"}
      </Button>
    </form>
  )
}
