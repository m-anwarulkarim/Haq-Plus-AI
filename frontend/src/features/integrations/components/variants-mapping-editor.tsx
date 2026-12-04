"use client"

import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { FieldGrid } from "@/features/integrations/components/field-grid"
import { describedBy, FormField } from "@/features/integrations/components/form-field"
import { RowsEditor } from "@/features/integrations/components/rows-editor"
import {
  VARIANT_GROUPS,
  type OptionsMode,
  type ProductsMappingDraft,
} from "@/features/integrations/draft/products-mapping"
import { NativeSelect } from "@/features/admin/shared/components/native-select"

type VariantsDraft = ProductsMappingDraft["variants"]

type VariantsMappingEditorProps = {
  draft: VariantsDraft
  onChange: (draft: VariantsDraft) => void
}

export function VariantsMappingEditor({ draft, onChange }: VariantsMappingEditorProps) {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2">
        <Checkbox
          id="variants-enabled"
          checked={draft.enabled}
          onCheckedChange={(checked) => onChange({ ...draft, enabled: checked === true })}
        />
        <Label htmlFor="variants-enabled">Products have variants (size, colour, ...)</Label>
      </div>
      {draft.enabled ? (
        <>
          <p className="text-xs text-muted-foreground">
            All paths are relative to one variant. Up to 200 variants per product are read. CSV is flat and cannot carry variants.
          </p>
          <FieldGrid
            idPrefix="variants"
            fields={VARIANT_GROUPS}
            values={draft.fields}
            onChange={(key, value) => onChange({ ...draft, fields: { ...draft.fields, [key]: value } })}
          />
          <div className="flex flex-col gap-3 rounded-md border p-3">
            <FormField
              id="variants-options-mode"
              label="Variant options"
              hint="Options are the choices that distinguish variants, such as Size or Colour."
            >
              <NativeSelect
                id="variants-options-mode"
                className="max-w-xs"
                value={draft.optionsMode}
                onChange={(event) => onChange({ ...draft, optionsMode: event.target.value as OptionsMode })}
              >
                <option value="rows">Label to path rows</option>
                <option value="path">One path to an object or name/value list</option>
              </NativeSelect>
            </FormField>
            {draft.optionsMode === "rows" ? (
              <RowsEditor
                idPrefix="variant-option"
                rows={draft.optionRows}
                onChange={(optionRows) => onChange({ ...draft, optionRows })}
                keyLabel="Option label"
                valueLabel="Option path"
                keyPlaceholder="Size"
                valuePlaceholder="attrs.size"
                addLabel="Add option"
                emptyText="No options yet. Example: label Size, path attrs.size."
              />
            ) : (
              <div className="grid gap-4 sm:grid-cols-3">
                <FormField id="variants-options-path" label="Options path" hint='An object like {"size":"M"} or a list of name/value pairs.'>
                  <Input
                    id="variants-options-path"
                    value={draft.optionsPath}
                    onChange={(event) => onChange({ ...draft, optionsPath: event.target.value })}
                    placeholder="facets"
                    autoComplete="off"
                    spellCheck={false}
                    aria-describedby={describedBy("variants-options-path", true, false)}
                  />
                </FormField>
                <FormField id="variants-option-name" label="Name key" hint="Inside each pair. Default: name.">
                  <Input
                    id="variants-option-name"
                    value={draft.fields.option_name}
                    onChange={(event) => onChange({ ...draft, fields: { ...draft.fields, option_name: event.target.value } })}
                    placeholder="name"
                    autoComplete="off"
                    aria-describedby={describedBy("variants-option-name", true, false)}
                  />
                </FormField>
                <FormField id="variants-option-value" label="Value key" hint="Inside each pair. Default: value.">
                  <Input
                    id="variants-option-value"
                    value={draft.fields.option_value}
                    onChange={(event) => onChange({ ...draft, fields: { ...draft.fields, option_value: event.target.value } })}
                    placeholder="value"
                    autoComplete="off"
                    aria-describedby={describedBy("variants-option-value", true, false)}
                  />
                </FormField>
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  )
}
