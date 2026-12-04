"use client"

import { useActionState, useState } from "react"

import { Textarea } from "@/components/ui/textarea"
import { IDLE_RESULT } from "@/features/admin/shared/action-result"
import { SubmitButton } from "@/features/admin/shared/components/submit-button"
import { useActionFeedback } from "@/features/admin/shared/hooks/use-action-feedback"
import { saveAssistantInstructionsAction } from "@/features/admin/tenants/actions/tenant-actions"
import { INSTRUCTIONS_MAX_LENGTH, type TenantDetail } from "@/features/admin/tenants/types"
import { cn } from "@/lib/utils"

export function InstructionsForm({ tenant }: { tenant: TenantDetail }) {
  const [state, formAction, pending] = useActionState(
    saveAssistantInstructionsAction.bind(null, tenant.id),
    IDLE_RESULT,
  )
  const [text, setText] = useState(tenant.assistant_instructions ?? "")
  useActionFeedback(state)
  const remaining = INSTRUCTIONS_MAX_LENGTH - text.length

  return (
    <form action={formAction} className="flex max-w-2xl flex-col gap-3">
      <label htmlFor="assistant_instructions" className="text-sm font-medium">
        Assistant instructions
      </label>
      <Textarea
        id="assistant_instructions"
        name="assistant_instructions"
        rows={7}
        maxLength={INSTRUCTIONS_MAX_LENGTH}
        value={text}
        onChange={(event) => setText(event.target.value)}
        aria-describedby="instructions-hint instructions-count"
      />
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p id="instructions-hint" className="max-w-lg text-xs text-muted-foreground">
          Extends how this store&apos;s assistant behaves, for example tone, policies or what to
          recommend first. It cannot override the platform&apos;s safety rules or let the assistant
          act outside the catalog and ordering tools.
        </p>
        <p
          id="instructions-count"
          className={cn("text-xs tabular-nums text-muted-foreground", remaining < 100 && "text-amber-700")}
        >
          {text.length}/{INSTRUCTIONS_MAX_LENGTH}
        </p>
      </div>
      <SubmitButton pending={pending} pendingLabel="Saving..." className="self-start">
        Save instructions
      </SubmitButton>
    </form>
  )
}
