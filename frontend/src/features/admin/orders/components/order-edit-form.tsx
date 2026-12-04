"use client"

import { useActionState } from "react"

import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { updateOrderAction } from "@/features/admin/orders/actions/order-actions"
import {
  EXTERNAL_ID_MAX_LENGTH,
  FAILURE_REASON_MAX_LENGTH,
  TRACKING_NUMBER_MAX_LENGTH,
  TRACKING_URL_MAX_LENGTH,
  type AdminOrderDetail,
} from "@/features/admin/orders/types"
import { IDLE_RESULT } from "@/features/admin/shared/action-result"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { SubmitButton } from "@/features/admin/shared/components/submit-button"
import { useActionFeedback } from "@/features/admin/shared/hooks/use-action-feedback"
import { describedBy, FormField } from "@/features/integrations/components/form-field"
import {
  FULFILLMENT_LABELS,
  FULFILLMENT_STATUSES,
  ORDER_STATUSES,
  PAYMENT_LABELS,
  PAYMENT_STATUSES,
} from "@/features/orders/types"

export function OrderEditForm({ order }: { order: AdminOrderDetail }) {
  const [state, formAction, pending] = useActionState(updateOrderAction.bind(null, order.id), IDLE_RESULT)
  useActionFeedback(state)
  const errors = state.fieldErrors ?? {}

  return (
    <form action={formAction} className="flex flex-col gap-4" noValidate>
      <FormField id="status" label="Order status" error={errors.status}>
        <NativeSelect id="status" name="status" defaultValue={order.status}>
          {ORDER_STATUSES.map((value) => (
            <option key={value} value={value}>{value.charAt(0).toUpperCase() + value.slice(1)}</option>
          ))}
        </NativeSelect>
      </FormField>
      <FormField id="fulfillment_status" label="Fulfilment status" error={errors.fulfillment_status}>
        <NativeSelect id="fulfillment_status" name="fulfillment_status" defaultValue={order.fulfillment_status}>
          {FULFILLMENT_STATUSES.map((value) => (
            <option key={value} value={value}>{FULFILLMENT_LABELS[value]}</option>
          ))}
        </NativeSelect>
      </FormField>
      <FormField id="payment_status" label="Payment status" error={errors.payment_status}>
        <NativeSelect id="payment_status" name="payment_status" defaultValue={order.payment_status}>
          {PAYMENT_STATUSES.map((value) => (
            <option key={value} value={value}>{PAYMENT_LABELS[value]}</option>
          ))}
        </NativeSelect>
      </FormField>
      <FormField id="tracking_number" label="Tracking number" error={errors.tracking_number}>
        <Input id="tracking_number" name="tracking_number" defaultValue={order.tracking_number ?? ""} maxLength={TRACKING_NUMBER_MAX_LENGTH} autoComplete="off" />
      </FormField>
      <FormField id="tracking_url" label="Tracking URL" error={errors.tracking_url}>
        <Input id="tracking_url" name="tracking_url" type="url" defaultValue={order.tracking_url ?? ""} maxLength={TRACKING_URL_MAX_LENGTH} placeholder="https://..." autoComplete="off" aria-invalid={Boolean(errors.tracking_url)} />
      </FormField>
      <FormField id="external_order_id" label="External order ID" hint="The order's ID in the store's own system." error={errors.external_order_id}>
        <Input
          id="external_order_id"
          name="external_order_id"
          defaultValue={order.external_order_id ?? ""}
          maxLength={EXTERNAL_ID_MAX_LENGTH}
          autoComplete="off"
          aria-describedby={describedBy("external_order_id", true, Boolean(errors.external_order_id))}
        />
      </FormField>
      <FormField id="failure_reason" label="Failure reason" error={errors.failure_reason}>
        <Textarea id="failure_reason" name="failure_reason" rows={3} maxLength={FAILURE_REASON_MAX_LENGTH} defaultValue={order.failure_reason ?? ""} />
      </FormField>
      <SubmitButton pending={pending} pendingLabel="Saving..." className="self-start">
        Save changes
      </SubmitButton>
    </form>
  )
}
