"use client"

import { useActionState, useState } from "react"
import Link from "next/link"
import { AlertTriangle } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { buttonVariants } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { describedBy, FormField } from "@/features/integrations/components/form-field"
import { IDLE_RESULT } from "@/features/admin/shared/action-result"
import { CredentialField } from "@/features/admin/shared/components/credential-field"
import { SubmitButton } from "@/features/admin/shared/components/submit-button"
import { useActionFeedback } from "@/features/admin/shared/hooks/use-action-feedback"
import {
  createTenantAction,
  type CreateTenantResult,
} from "@/features/admin/tenants/actions/tenant-actions"
import { slugify } from "@/features/admin/tenants/slugify"
import { NOTES_MAX_LENGTH } from "@/features/admin/tenants/types"

function CredentialsScreen({ credentials }: { credentials: NonNullable<CreateTenantResult["credentials"]> }) {
  return (
    <div className="flex max-w-2xl flex-col gap-4">
      <Alert variant="destructive">
        <AlertTriangle aria-hidden />
        <AlertTitle>Save the secret key now. It is shown only once.</AlertTitle>
        <AlertDescription>
          The server stores only a hash of the secret key, so nobody can read it again. If it is
          lost, rotate the key from the tenant&apos;s API keys page.
        </AlertDescription>
      </Alert>
      <div className="flex flex-col gap-4 rounded-lg border bg-card p-5">
        <p className="text-sm">
          Credentials for <span className="font-medium">{credentials.name}</span>
        </p>
        <CredentialField label="Public key" value={credentials.publicKey} />
        <CredentialField label="Secret key" value={credentials.secretKey} />
      </div>
      <div className="flex flex-wrap gap-2">
        <Link href={`/admin/tenants/${credentials.tenantId}`} className={buttonVariants()}>
          Open tenant
        </Link>
        <Link href="/admin/tenants" className={buttonVariants({ variant: "outline" })}>
          Back to tenants
        </Link>
      </div>
    </div>
  )
}

export function CreateTenantForm() {
  const [state, formAction, pending] = useActionState<CreateTenantResult, FormData>(
    createTenantAction,
    IDLE_RESULT,
  )
  const [name, setName] = useState("")
  const [slug, setSlug] = useState("")
  const [slugEdited, setSlugEdited] = useState(false)
  useActionFeedback(state)
  const errors = state.fieldErrors ?? {}

  if (state.status === "success" && state.credentials) {
    return <CredentialsScreen credentials={state.credentials} />
  }

  return (
    <form action={formAction} className="flex max-w-2xl flex-col gap-5" noValidate>
      <FormField id="name" label="Business name" error={errors.name}>
        <Input
          id="name"
          name="name"
          value={name}
          onChange={(event) => {
            setName(event.target.value)
            if (!slugEdited) setSlug(slugify(event.target.value))
          }}
          autoComplete="off"
          required
          aria-invalid={Boolean(errors.name)}
          aria-describedby={describedBy("name", false, Boolean(errors.name))}
        />
      </FormField>
      <FormField
        id="slug"
        label="Slug"
        hint="Lowercase letters, numbers and hyphens. Suggested from the name; edit it if needed."
        error={errors.slug}
      >
        <Input
          id="slug"
          name="slug"
          value={slug}
          onChange={(event) => {
            setSlug(event.target.value)
            setSlugEdited(true)
          }}
          autoComplete="off"
          spellCheck={false}
          className="font-mono"
          required
          aria-invalid={Boolean(errors.slug)}
          aria-describedby={describedBy("slug", true, Boolean(errors.slug))}
        />
      </FormField>
      <FormField id="contact_email" label="Contact email (optional)" error={errors.contact_email}>
        <Input
          id="contact_email"
          name="contact_email"
          type="email"
          autoComplete="off"
          aria-invalid={Boolean(errors.contact_email)}
          aria-describedby={describedBy("contact_email", false, Boolean(errors.contact_email))}
        />
      </FormField>
      <FormField
        id="notes"
        label="Internal notes (optional)"
        hint="Visible to platform admins only."
        error={errors.notes}
      >
        <Textarea
          id="notes"
          name="notes"
          rows={4}
          maxLength={NOTES_MAX_LENGTH}
          aria-describedby={describedBy("notes", true, Boolean(errors.notes))}
        />
      </FormField>
      <div className="flex gap-2">
        <SubmitButton pending={pending} pendingLabel="Creating...">
          Create tenant
        </SubmitButton>
        <Link href="/admin/tenants" className={buttonVariants({ variant: "ghost" })}>
          Cancel
        </Link>
      </div>
    </form>
  )
}
