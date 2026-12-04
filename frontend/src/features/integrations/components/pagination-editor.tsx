"use client"

import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { FieldGrid } from "@/features/integrations/components/field-grid"
import {
  capFields,
  PAGINATION_FIELDS,
  PAGINATION_LABELS,
  PAGINATION_META,
  PAGINATION_TYPES,
  type PaginationDraft,
  type PaginationType,
} from "@/features/integrations/draft/pagination"
import { NativeSelect } from "@/features/admin/shared/components/native-select"

type PaginationEditorProps = {
  idPrefix: string
  draft: PaginationDraft
  onChange: (draft: PaginationDraft) => void
}

export function PaginationEditor({ idPrefix, draft, onChange }: PaginationEditorProps) {
  const shown = [...PAGINATION_FIELDS[draft.type], ...capFields(draft.type)].map((key) => PAGINATION_META[key])

  return (
    <div className="flex flex-col gap-4">
      <div className="flex max-w-sm flex-col gap-1.5">
        <Label htmlFor={`${idPrefix}-type`}>Pagination type</Label>
        <NativeSelect
          id={`${idPrefix}-type`}
          value={draft.type}
          onChange={(event) => onChange({ ...draft, type: event.target.value as PaginationType })}
          aria-describedby={`${idPrefix}-type-hint`}
        >
          {PAGINATION_TYPES.map((type) => (
            <option key={type} value={type}>
              {PAGINATION_LABELS[type].label}
            </option>
          ))}
        </NativeSelect>
        <p id={`${idPrefix}-type-hint`} className="text-xs text-muted-foreground">
          {PAGINATION_LABELS[draft.type].hint}
        </p>
      </div>
      {shown.length > 0 ? (
        <FieldGrid
          idPrefix={idPrefix}
          fields={shown}
          values={draft.fields}
          onChange={(key, value) => onChange({ ...draft, fields: { ...draft.fields, [key]: value } })}
        />
      ) : null}
      {draft.type === "next_url" ? (
        <div className="flex items-center gap-2">
          <Checkbox
            id={`${idPrefix}-link-header`}
            checked={draft.link_header}
            onCheckedChange={(checked) => onChange({ ...draft, link_header: checked === true })}
          />
          <Label htmlFor={`${idPrefix}-link-header`}>
            Also follow the <code>Link: &lt;...&gt;; rel=&quot;next&quot;</code> response header
          </Label>
        </div>
      ) : null}
    </div>
  )
}
