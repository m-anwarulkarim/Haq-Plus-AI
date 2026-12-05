"use client"

import { TriangleAlert } from "lucide-react"

import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { contrastRatio, isHex, isLowWhiteContrast, TEXT_LIGHT } from "@/features/widget/lib/color"

type ColorFieldProps = {
  id: string
  label: string
  hint: string
  value: string
  fallback: string
  error?: string
  /** Warning text from the API for the saved colour (the live check wins while editing). */
  apiWarning?: string
  onChange: (value: string) => void
}

/** Native colour picker + hex input, with a live "white text on this colour" contrast warning. */
export function ColorField({ id, label, hint, value, fallback, error, apiWarning, onChange }: ColorFieldProps) {
  const lowContrast = isLowWhiteContrast(value)
  const ratio = isHex(value) ? contrastRatio(value, TEXT_LIGHT).toFixed(1) : null
  const warning = lowContrast
    ? `White text on this colour has a contrast of ${ratio}:1 (4.5:1 is recommended). The widget switches to dark text automatically, but you may want a deeper shade.`
    : null
  const shownWarning = warning ?? apiWarning ?? null

  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`${id}-hex`}>{label}</Label>
      <div className="flex items-center gap-2">
        <input
          type="color"
          aria-label={`${label} picker`}
          value={isHex(value) ? value.toLowerCase() : fallback}
          onChange={(event) => onChange(event.target.value)}
          className="size-10 shrink-0 cursor-pointer rounded-lg border border-input bg-transparent p-1"
        />
        <Input
          id={`${id}-hex`}
          value={value}
          maxLength={7}
          spellCheck={false}
          autoComplete="off"
          aria-invalid={error ? true : undefined}
          aria-describedby={`${id}-hint${error ? ` ${id}-error` : ""}`}
          onChange={(event) => onChange(event.target.value.trim())}
          className="max-w-36 font-mono"
        />
      </div>
      <p id={`${id}-hint`} className="text-xs text-muted-foreground">
        {hint}
      </p>
      {error ? (
        <p id={`${id}-error`} role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
      {shownWarning ? (
        <p className="flex items-start gap-1.5 rounded-md border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">
          <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          <span>{shownWarning}</span>
        </p>
      ) : null}
    </div>
  )
}
