"use client"

import type { ReactNode } from "react"

import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"

type TextFieldProps = {
  id: string
  label: string
  value: string
  maxLength: number
  placeholder?: string
  hint?: ReactNode
  error?: string
  multiline?: boolean
  lang?: string
  onChange: (value: string) => void
}

/** Label, input or textarea, character counter and error wiring in one place. */
export function TextField({ id, label, value, maxLength, placeholder, hint, error, multiline, lang, onChange }: TextFieldProps) {
  const describedBy = `${id}-count${hint ? ` ${id}-hint` : ""}${error ? ` ${id}-error` : ""}`
  const shared = {
    id,
    value,
    placeholder,
    lang,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": describedBy,
  } as const
  const over = value.length > maxLength

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={id}>{label}</Label>
        <span id={`${id}-count`} className={over ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>
          {value.length}/{maxLength}
        </span>
      </div>
      {multiline ? (
        <Textarea {...shared} rows={3} onChange={(event) => onChange(event.target.value)} />
      ) : (
        <Input {...shared} onChange={(event) => onChange(event.target.value)} />
      )}
      {hint ? (
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  )
}
