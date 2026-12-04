"use client"

import { useActionState, useState } from "react"
import { Plus } from "lucide-react"

import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { IDLE_RESULT } from "@/features/admin/shared/action-result"
import { SecretRevealDialog } from "@/features/admin/shared/components/secret-reveal-dialog"
import { SubmitButton } from "@/features/admin/shared/components/submit-button"
import { useActionFeedback } from "@/features/admin/shared/hooks/use-action-feedback"
import { createKeyAction } from "@/features/admin/keys/actions/key-actions"

export function CreateKeyForm({ tenantId }: { tenantId: string }) {
  const [state, formAction, pending] = useActionState(createKeyAction.bind(null, tenantId), IDLE_RESULT)
  const [dismissedNonce, setDismissedNonce] = useState<number | undefined>(undefined)
  useActionFeedback(state)
  const secret = state.nonce !== dismissedNonce ? (state.secret ?? null) : null

  return (
    <>
      <form key={state.status === "success" ? state.nonce : "form"} action={formAction} className="flex flex-wrap items-end gap-3" noValidate>
        <div className="flex min-w-56 flex-col gap-1.5">
          <Label htmlFor="key-label">New key label</Label>
          <Input
            id="key-label"
            name="label"
            placeholder="e.g. Storefront widget"
            maxLength={100}
            autoComplete="off"
            aria-invalid={Boolean(state.fieldErrors?.label)}
          />
        </div>
        <SubmitButton pending={pending} pendingLabel="Creating...">
          <Plus aria-hidden />
          Create key
        </SubmitButton>
      </form>
      <SecretRevealDialog secret={secret} onClose={() => setDismissedNonce(state.nonce)} />
    </>
  )
}
