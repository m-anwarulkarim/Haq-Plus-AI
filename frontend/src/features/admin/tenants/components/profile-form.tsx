"use client"

import { useActionState } from "react"

import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { describedBy, FormField } from "@/features/integrations/components/form-field"
import { IDLE_RESULT } from "@/features/admin/shared/action-result"
import { SubmitButton } from "@/features/admin/shared/components/submit-button"
import { useActionFeedback } from "@/features/admin/shared/hooks/use-action-feedback"
import { saveTenantProfileAction } from "@/features/admin/tenants/actions/tenant-actions"
import { NOTES_MAX_LENGTH, type TenantDetail } from "@/features/admin/tenants/types"

export function ProfileForm({ tenant }: { tenant: TenantDetail }) {
  const [state, formAction, pending] = useActionState(
    saveTenantProfileAction.bind(null, tenant.id),
    IDLE_RESULT,
  )
  useActionFeedback(state)
  const errors = state.fieldErrors ?? {}

  return (
    <form action={formAction} className="flex max-w-2xl flex-col gap-5" noValidate>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField id="name" label="Business name" error={errors.name}>
          <Input
            id="name"
            name="name"
            defaultValue={tenant.name}
            autoComplete="off"
            required
            aria-invalid={Boolean(errors.name)}
            aria-describedby={describedBy("name", false, Boolean(errors.name))}
          />
        </FormField>
        <FormField
          id="slug"
          label="Slug"
          hint="Changing the slug does not affect API keys."
          error={errors.slug}
        >
          <Input
            id="slug"
            name="slug"
            defaultValue={tenant.slug}
            autoComplete="off"
            spellCheck={false}
            className="font-mono"
            required
            aria-invalid={Boolean(errors.slug)}
            aria-describedby={describedBy("slug", true, Boolean(errors.slug))}
          />
        </FormField>
      </div>
      <FormField id="contact_email" label="Contact email" error={errors.contact_email}>
        <Input
          id="contact_email"
          name="contact_email"
          type="email"
          defaultValue={tenant.contact_email ?? ""}
          autoComplete="off"
          aria-invalid={Boolean(errors.contact_email)}
          aria-describedby={describedBy("contact_email", false, Boolean(errors.contact_email))}
        />
      </FormField>
      <FormField id="notes" label="Internal notes" hint="Visible to platform admins only." error={errors.notes}>
        <Textarea
          id="notes"
          name="notes"
          rows={4}
          maxLength={NOTES_MAX_LENGTH}
          defaultValue={tenant.notes ?? ""}
          aria-describedby={describedBy("notes", true, Boolean(errors.notes))}
        />
      </FormField>
      <SubmitButton pending={pending} pendingLabel="Saving..." className="self-start">
        Save details
      </SubmitButton>
    </form>
  )
}
