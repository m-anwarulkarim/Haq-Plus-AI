"use client"

import { useState, useTransition, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { Loader2 } from "lucide-react"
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
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { SecretRevealDialog } from "@/features/admin/shared/components/secret-reveal-dialog"
import type { ActionResult, RevealedSecret } from "@/features/admin/shared/action-result"

type ConfirmActionButtonProps = {
  /** Trigger button content. */
  children: ReactNode
  title: string
  description: ReactNode
  confirmLabel: string
  /** Receives the typed confirmation text ("" when `requireText` is not set). */
  action: (confirmation: string) => Promise<ActionResult>
  /** The user must type exactly this value before the action is enabled. */
  requireText?: string
  variant?: "default" | "outline" | "ghost" | "destructive"
  size?: "default" | "sm" | "xs" | "icon-sm"
  destructive?: boolean
  ariaLabel?: string
}

/** Trigger + confirm dialog for any mutation. Toasts the result and follows `redirectTo`. */
export function ConfirmActionButton({
  children,
  title,
  description,
  confirmLabel,
  action,
  requireText,
  variant = "outline",
  size = "sm",
  destructive = true,
  ariaLabel,
}: ConfirmActionButtonProps) {
  const router = useRouter()
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState("")
  const [secret, setSecret] = useState<RevealedSecret | null>(null)
  const [pending, startTransition] = useTransition()
  const blocked = requireText !== undefined && typed !== requireText

  function close() {
    setOpen(false)
    setTyped("")
  }

  function confirm() {
    startTransition(async () => {
      const result = await action(typed)
      if (result.status === "error") {
        toast.error(result.message ?? "The action failed.")
        return
      }
      toast.success(result.message ?? "Done.")
      close()
      if (result.secret) setSecret(result.secret)
      if (result.redirectTo) router.push(result.redirectTo)
    })
  }

  return (
    <>
      <Button
        type="button"
        variant={variant}
        size={size}
        aria-label={ariaLabel}
        onClick={() => setOpen(true)}
      >
        {children}
      </Button>
      <AlertDialog open={open} onOpenChange={(next) => (next ? setOpen(true) : close())}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{title}</AlertDialogTitle>
            <AlertDialogDescription>{description}</AlertDialogDescription>
          </AlertDialogHeader>
          {requireText !== undefined ? (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="confirm-text">
                Type <code className="font-mono font-semibold">{requireText}</code> to confirm
              </Label>
              <Input
                id="confirm-text"
                value={typed}
                onChange={(event) => setTyped(event.target.value)}
                autoComplete="off"
                spellCheck={false}
              />
            </div>
          ) : null}
          <AlertDialogFooter>
            <Button type="button" variant="outline" onClick={close} disabled={pending}>
              Cancel
            </Button>
            <Button
              type="button"
              variant={destructive ? "destructive" : "default"}
              onClick={confirm}
              disabled={pending || blocked}
            >
              {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
              {confirmLabel}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      <SecretRevealDialog secret={secret} onClose={() => setSecret(null)} />
    </>
  )
}
