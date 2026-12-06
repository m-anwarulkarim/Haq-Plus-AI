"use client"

import { useState, useTransition } from "react"
import { toast } from "sonner"

import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { setTenantFlagAction } from "@/features/admin/tenants/actions/tenant-actions"

type Flag =
  | "is_active"
  | "chat_enabled"
  | "image_search_enabled"
  | "live_call_enabled"
  | "web_push_enabled"
  | "merchant_ai_enabled"

type FeatureSwitchesProps = {
  tenantId: string
  tenantName: string
  initial: Record<Flag, boolean>
}

const ROWS: ReadonlyArray<{ flag: Flag; label: string; description: string }> = [
  {
    flag: "is_active",
    label: "Active",
    description: "Suspended tenants cannot use their API keys, widget or dashboard.",
  },
  {
    flag: "chat_enabled",
    label: "Chat enabled",
    description: "Lets storefront visitors talk to the AI assistant.",
  },
  {
    flag: "image_search_enabled",
    label: "Image search enabled",
    description: "Lets visitors search the catalog by uploading a photo.",
  },
  {
    flag: "live_call_enabled",
    label: "Live voice call enabled (LiveKit)",
    description: "Lets visitors place free browser-to-admin voice calls and lets admins call online visitors back.",
  },
  {
    flag: "web_push_enabled",
    label: "Web Push call wakeup enabled",
    description: "Wakes locked mobile/desktop browsers via VAPID Web Push when a call or callback arrives.",
  },
  {
    flag: "merchant_ai_enabled",
    label: "Merchant Admin AI suite enabled",
    description:
      "Unlocks 1-Photo Auto Product Listing + Background Cleanup, Paste-to-Order, Landing & Ad Copy, COD Risk, Recovery, Daily Brief, Review Reply & Admin Copilot APIs.",
  },
]

export function FeatureSwitches({ tenantId, tenantName, initial }: FeatureSwitchesProps) {
  const [values, setValues] = useState(initial)
  const [confirmSuspend, setConfirmSuspend] = useState(false)
  const [pending, startTransition] = useTransition()

  function apply(flag: Flag, next: boolean) {
    const previous = values[flag]
    setValues((current) => ({ ...current, [flag]: next }))
    startTransition(async () => {
      const result = await setTenantFlagAction(tenantId, flag, next)
      if (result.status === "error") {
        setValues((current) => ({ ...current, [flag]: previous }))
        toast.error(result.message ?? "The change could not be saved.")
        return
      }
      toast.success(result.message ?? "Saved.")
    })
  }

  function onToggle(flag: Flag, next: boolean) {
    if (flag === "is_active" && !next) {
      setConfirmSuspend(true)
      return
    }
    apply(flag, next)
  }

  return (
    <>
      <ul className="flex max-w-2xl flex-col divide-y rounded-lg border">
        {ROWS.map(({ flag, label, description }) => (
          <li key={flag} className="flex items-center justify-between gap-4 p-4">
            <div className="flex flex-col gap-0.5">
              <label htmlFor={`flag-${flag}`} className="text-sm font-medium">
                {label}
              </label>
              <p className="text-xs text-muted-foreground">{description}</p>
            </div>
            <Switch
              id={`flag-${flag}`}
              aria-label={label}
              checked={values[flag]}
              disabled={pending}
              onCheckedChange={(next) => onToggle(flag, next)}
            />
          </li>
        ))}
      </ul>
      <AlertDialog open={confirmSuspend} onOpenChange={setConfirmSuspend}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Suspend {tenantName}?</AlertDialogTitle>
            <AlertDialogDescription>
              The tenant&apos;s API keys, chat widget and dashboard stop working immediately. No
              data is deleted, and you can reactivate the tenant at any time.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <Button type="button" variant="outline" onClick={() => setConfirmSuspend(false)}>
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              onClick={() => {
                setConfirmSuspend(false)
                apply("is_active", false)
              }}
            >
              Suspend tenant
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
