"use client"

import { useState, useTransition } from "react"
import { toast } from "sonner"

import { Switch } from "@/components/ui/switch"
import { setKeyActiveAction } from "@/features/admin/keys/actions/key-actions"

export function KeyActiveSwitch({ keyId, label, initial }: { keyId: string; label: string; initial: boolean }) {
  const [checked, setChecked] = useState(initial)
  const [pending, startTransition] = useTransition()

  function onChange(next: boolean) {
    const previous = checked
    setChecked(next)
    startTransition(async () => {
      const result = await setKeyActiveAction(keyId, next)
      if (result.status === "error") {
        setChecked(previous)
        toast.error(result.message ?? "The change could not be saved.")
        return
      }
      toast.success(result.message ?? "Saved.")
    })
  }

  return (
    <Switch
      checked={checked}
      disabled={pending}
      onCheckedChange={onChange}
      aria-label={`${checked ? "Deactivate" : "Activate"} key ${label}`}
    />
  )
}
