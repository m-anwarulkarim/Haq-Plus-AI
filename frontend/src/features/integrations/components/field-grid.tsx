import { Input } from "@/components/ui/input"
import { describedBy, FormField } from "@/features/integrations/components/form-field"
import type { FieldMeta } from "@/features/integrations/draft/shared"

type FieldGridProps = {
  idPrefix: string
  fields: readonly FieldMeta[]
  values: Readonly<Record<string, string>>
  onChange: (key: string, value: string) => void
}

/** Controlled text inputs generated from field metadata (label, hint, example placeholder). */
export function FieldGrid({ idPrefix, fields, values, onChange }: FieldGridProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {fields.map(({ key, label, hint, placeholder }) => {
        const id = `${idPrefix}-${key}`
        return (
          <FormField key={key} id={id} label={label} hint={hint || undefined}>
            <Input
              id={id}
              value={values[key] ?? ""}
              onChange={(event) => onChange(key, event.target.value)}
              placeholder={placeholder}
              autoComplete="off"
              spellCheck={false}
              aria-describedby={describedBy(id, Boolean(hint), false)}
            />
          </FormField>
        )
      })}
    </div>
  )
}
