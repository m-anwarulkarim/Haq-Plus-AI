"use client"

import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { FieldGrid } from "@/features/integrations/components/field-grid"
import { MappingSection } from "@/features/integrations/components/mapping-section"
import { RowsEditor } from "@/features/integrations/components/rows-editor"
import {
  ORDER_GROUPS,
  ORDER_ITEM_FIELDS,
  type OrdersMappingDraft,
} from "@/features/integrations/draft/orders-mapping"
import { FULFILLMENT_STATUSES, PAYMENT_STATUSES } from "@/features/orders/types"

type OrdersMappingEditorProps = {
  draft: OrdersMappingDraft
  onChange: (draft: OrdersMappingDraft) => void
}

export function OrdersMappingEditor({ draft, onChange }: OrdersMappingEditorProps) {
  return (
    <div className="flex flex-col gap-3">
      {ORDER_GROUPS.map((group, index) => (
        <MappingSection key={group.title} title={group.title} description={group.description} defaultOpen={index === 0}>
          <FieldGrid
            idPrefix={`order-map-${index}`}
            fields={group.fields}
            values={draft.fields}
            onChange={(key, value) => onChange({ ...draft, fields: { ...draft.fields, [key]: value } })}
          />
        </MappingSection>
      ))}
      <MappingSection
        title="Order items"
        description="Line items of each order. Paths are relative to one item."
        defaultOpen={draft.items.enabled}
      >
        <div className="flex items-center gap-2">
          <Checkbox
            id="order-items-enabled"
            checked={draft.items.enabled}
            onCheckedChange={(checked) => onChange({ ...draft, items: { ...draft.items, enabled: checked === true } })}
          />
          <Label htmlFor="order-items-enabled">Read line items from the feed</Label>
        </div>
        {draft.items.enabled ? (
          <FieldGrid
            idPrefix="order-items"
            fields={ORDER_ITEM_FIELDS}
            values={draft.items.fields}
            onChange={(key, value) =>
              onChange({ ...draft, items: { ...draft.items, fields: { ...draft.items.fields, [key]: value } } })
            }
          />
        ) : null}
      </MappingSection>
      <MappingSection
        title="Status map"
        description="Your status words to one of HaqPlus's fulfilment statuses. Unmapped values become processing."
        defaultOpen={draft.statusMap.length > 0}
      >
        <RowsEditor
          idPrefix="status-map"
          rows={draft.statusMap}
          onChange={(statusMap) => onChange({ ...draft, statusMap })}
          keyLabel="Store status"
          valueLabel="Fulfilment status"
          keyPlaceholder="Dispatched"
          addLabel="Add status"
          emptyText="No custom statuses. Our own names (shipped, delivered...) are understood as they are."
          valueChoices={FULFILLMENT_STATUSES}
        />
      </MappingSection>
      <MappingSection
        title="Payment status map"
        description="Your payment words to unpaid, paid, partially_paid or refunded. Unmapped values become unpaid."
        defaultOpen={draft.paymentMap.length > 0}
      >
        <RowsEditor
          idPrefix="payment-map"
          rows={draft.paymentMap}
          onChange={(paymentMap) => onChange({ ...draft, paymentMap })}
          keyLabel="Store payment status"
          valueLabel="Payment status"
          keyPlaceholder="COD"
          addLabel="Add payment status"
          emptyText="No custom payment statuses."
          valueChoices={PAYMENT_STATUSES}
        />
      </MappingSection>
    </div>
  )
}
