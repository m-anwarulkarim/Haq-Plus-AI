"use client"

import { useActionState, useState } from "react"
import { UserX } from "lucide-react"

import { Input } from "@/components/ui/input"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { IDLE_RESULT, type ActionResult } from "@/features/admin/shared/action-result"
import { ConfirmActionButton } from "@/features/admin/shared/components/confirm-action-button"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { SubmitButton } from "@/features/admin/shared/components/submit-button"
import { useActionFeedback } from "@/features/admin/shared/hooks/use-action-feedback"
import { eraseCustomerDataAction, saveRetentionAction } from "@/features/admin/tenants/actions/tenant-actions"
import {
  ERASE_CONFIRMATION,
  PII_RETENTION_MAX_DAYS,
  PII_RETENTION_MIN_DAYS,
  type EraseCounts,
  type EraseIdentifier,
  type TenantDetail,
} from "@/features/admin/tenants/types"
import { describedBy, FormField } from "@/features/integrations/components/form-field"

export function RetentionForm({ tenant }: { tenant: TenantDetail }) {
  const [state, formAction, pending] = useActionState(saveRetentionAction.bind(null, tenant.id), IDLE_RESULT)
  useActionFeedback(state)
  const error = state.fieldErrors?.pii_retention_days

  return (
    <form action={formAction} className="flex max-w-xl flex-col gap-4" noValidate>
      <FormField
        id="pii_retention_days"
        label="Keep customer details for (days)"
        hint={`Leave empty to keep forever. Otherwise ${PII_RETENTION_MIN_DAYS} to ${PII_RETENTION_MAX_DAYS}. A daily job erases the name, phone, email and address of older orders (by the store's order date when known); the sale itself stays.`}
        error={error}
      >
        <Input
          id="pii_retention_days"
          name="pii_retention_days"
          inputMode="numeric"
          defaultValue={tenant.pii_retention_days ?? ""}
          placeholder="Keep forever"
          autoComplete="off"
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy("pii_retention_days", true, Boolean(error))}
        />
      </FormField>
      <SubmitButton pending={pending} pendingLabel="Saving..." className="self-start">
        Save retention
      </SubmitButton>
    </form>
  )
}

const LABELS: Record<EraseIdentifier, { label: string; placeholder: string; type: string }> = {
  phone: { label: "Phone number", placeholder: "01712345678", type: "tel" },
  email: { label: "Email address", placeholder: "customer@example.com", type: "email" },
  customer_ref: { label: "Chat visitor reference", placeholder: "visitor id from an order", type: "text" },
}

export function ErasureCard({ tenant }: { tenant: TenantDetail }) {
  const [identifier, setIdentifier] = useState<EraseIdentifier>("phone")
  const [value, setValue] = useState("")
  const [counts, setCounts] = useState<EraseCounts | null>(null)
  const meta = LABELS[identifier]

  async function erase(confirmation: string): Promise<ActionResult> {
    const result = await eraseCustomerDataAction(tenant.id, identifier, value, confirmation)
    if (result.counts) {
      setCounts(result.counts)
    }
    return result
  }

  return (
    <div className="flex max-w-xl flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        Erases one customer on request: the name, phone, email, address and lookup hashes of every matching order, the
        verified-lookup state, the chat conversation checkpoints and the long-term memories of that customer. Orders and
        totals stay. This cannot be undone and is recorded in the audit log without the identifier.
      </p>
      <div className="grid gap-4 sm:grid-cols-[12rem_1fr]">
        <FormField id="erase-identifier" label="Find customer by">
          <NativeSelect id="erase-identifier" value={identifier} onChange={(event) => setIdentifier(event.target.value as EraseIdentifier)}>
            <option value="phone">Phone</option>
            <option value="email">Email</option>
            <option value="customer_ref">Chat visitor reference</option>
          </NativeSelect>
        </FormField>
        <FormField id="erase-value" label={meta.label}>
          <Input id="erase-value" type={meta.type} value={value} onChange={(event) => setValue(event.target.value)} placeholder={meta.placeholder} autoComplete="off" />
        </FormField>
      </div>
      <div>
        {value.trim() ? (
          <ConfirmActionButton
            variant="destructive"
            title="Erase this customer's data?"
            description={`All contact details, conversation state and memories matching this ${meta.label.toLowerCase()} in ${tenant.name} are permanently erased.`}
            confirmLabel="Erase customer data"
            requireText={ERASE_CONFIRMATION}
            action={erase}
          >
            <UserX aria-hidden />
            Erase customer data
          </ConfirmActionButton>
        ) : (
          <p className="text-xs text-muted-foreground">Enter the customer&apos;s {meta.label.toLowerCase()} to enable erasure.</p>
        )}
      </div>
      {counts ? (
        <Alert>
          <AlertTitle>Erasure complete</AlertTitle>
          <AlertDescription>
            {counts.orders_erased} orders erased, {counts.conversations_cleared} conversations cleared, {counts.memories_removed} memories removed.
          </AlertDescription>
        </Alert>
      ) : null}
    </div>
  )
}
