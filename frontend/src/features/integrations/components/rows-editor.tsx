"use client"

import { Plus, Trash2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { newRow, type Row } from "@/features/integrations/draft/shared"
import { NativeSelect } from "@/features/admin/shared/components/native-select"

type RowsEditorProps = {
  idPrefix: string
  rows: readonly Row[]
  onChange: (rows: Row[]) => void
  keyLabel: string
  valueLabel: string
  keyPlaceholder?: string
  valuePlaceholder?: string
  addLabel: string
  emptyText: string
  /** When set, the value cell is a select over these choices. */
  valueChoices?: readonly string[]
  max?: number
}

/** Add/remove editor for `label -> value` pairs (attributes, option labels, status maps). */
export function RowsEditor({
  idPrefix,
  rows,
  onChange,
  keyLabel,
  valueLabel,
  keyPlaceholder,
  valuePlaceholder,
  addLabel,
  emptyText,
  valueChoices,
  max = 50,
}: RowsEditorProps) {
  function update(id: string, patch: Partial<Pick<Row, "key" | "value">>) {
    onChange(rows.map((row) => (row.id === id ? { ...row, ...patch } : row)))
  }

  return (
    <div className="flex flex-col gap-2">
      {rows.length === 0 ? <p className="text-sm text-muted-foreground">{emptyText}</p> : null}
      {rows.map((row, index) => (
        <div key={row.id} className="grid grid-cols-[1fr_1fr_auto] items-center gap-2">
          <Input
            id={`${idPrefix}-key-${index}`}
            aria-label={`${keyLabel} ${index + 1}`}
            value={row.key}
            onChange={(event) => update(row.id, { key: event.target.value })}
            placeholder={keyPlaceholder}
            autoComplete="off"
            spellCheck={false}
          />
          {valueChoices ? (
            <NativeSelect
              aria-label={`${valueLabel} ${index + 1}`}
              value={row.value}
              onChange={(event) => update(row.id, { value: event.target.value })}
            >
              <option value="">Choose...</option>
              {valueChoices.map((choice) => (
                <option key={choice} value={choice}>
                  {choice}
                </option>
              ))}
            </NativeSelect>
          ) : (
            <Input
              aria-label={`${valueLabel} ${index + 1}`}
              value={row.value}
              onChange={(event) => update(row.id, { value: event.target.value })}
              placeholder={valuePlaceholder}
              autoComplete="off"
              spellCheck={false}
            />
          )}
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Remove row ${index + 1}`}
            onClick={() => onChange(rows.filter((candidate) => candidate.id !== row.id))}
          >
            <Trash2 aria-hidden />
          </Button>
        </div>
      ))}
      <Button
        type="button"
        variant="outline"
        size="sm"
        className="self-start"
        disabled={rows.length >= max}
        onClick={() => onChange([...rows, newRow()])}
      >
        <Plus aria-hidden />
        {addLabel}
      </Button>
    </div>
  )
}
