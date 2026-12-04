import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { FormField } from "@/features/integrations/components/form-field"
import { SYNC_INTERVAL_OPTIONS } from "@/features/integrations/types"

type ScheduleSelectProps = {
  id: string
  label: string
  hint: string
  value: string
  onChange: (value: string) => void
  /** A stored interval that is not one of the presets must stay selectable. */
  disabled?: boolean
}

export function ScheduleSelect({ id, label, hint, value, onChange, disabled }: ScheduleSelectProps) {
  const custom = value !== "" && !SYNC_INTERVAL_OPTIONS.some((option) => option.value === value)
  return (
    <FormField id={id} label={label} hint={hint}>
      <NativeSelect id={id} value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled} aria-describedby={`${id}-hint`}>
        {SYNC_INTERVAL_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
        {custom ? <option value={value}>{`Every ${value} minutes (custom)`}</option> : null}
      </NativeSelect>
    </FormField>
  )
}
