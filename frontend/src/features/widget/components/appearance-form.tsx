"use client"

import { useState, useTransition } from "react"
import { Loader2, RotateCcw, Save } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { resetWidgetAction, saveWidgetAction } from "@/features/widget/actions/widget-actions"
import { ChoiceGroup } from "@/features/widget/components/choice-group"
import { ColorField } from "@/features/widget/components/color-field"
import { PalettePicker } from "@/features/widget/components/palette-picker"
import { TextField } from "@/features/widget/components/text-field"
import { WidgetPreview } from "@/features/widget/components/widget-preview"
import { ConfirmDialog } from "@/features/integrations/components/confirm-dialog"
import { DEFAULT_ACCENT, DEFAULT_PRIMARY } from "@/features/widget/lib/color"
import { draftFromSaved, draftToPayload, validateDraft } from "@/features/widget/lib/draft"
import type { PalettePreset } from "@/features/widget/lib/presets"
import {
  WIDGET_LIMITS,
  type SaveWidgetOutcome,
  type WidgetDraft,
  type WidgetLanguage,
  type WidgetPosition,
  type WidgetScope,
  type WidgetSettingsOut,
  type WidgetTheme,
} from "@/features/widget/types"

type AppearanceFormProps = {
  scope: WidgetScope
  initial: WidgetSettingsOut
}

const THEME_OPTIONS = [
  { value: "solid", label: "Solid" },
  { value: "gradient", label: "Gradient" },
] as const satisfies readonly { value: WidgetTheme; label: string }[]

const POSITION_OPTIONS = [
  { value: "right", label: "Bottom right" },
  { value: "left", label: "Bottom left" },
] as const satisfies readonly { value: WidgetPosition; label: string }[]

const LANGUAGE_OPTIONS = [
  { value: "auto", label: "Auto-detect" },
  { value: "en", label: "English" },
  { value: "bn", label: "বাংলা" },
] as const satisfies readonly { value: WidgetLanguage; label: string }[]

/** Warnings from the API name the colour they refer to; show each under its own field. */
function warningFor(warnings: readonly string[], keyword: "primary" | "accent"): string | undefined {
  return warnings.find((warning) => warning.toLowerCase().includes(keyword))
}

export function AppearanceForm({ scope, initial }: AppearanceFormProps) {
  const [saved, setSaved] = useState<WidgetSettingsOut>(initial)
  const [draft, setDraft] = useState<WidgetDraft>(() => draftFromSaved(initial))
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [confirmReset, setConfirmReset] = useState(false)
  const [pending, startTransition] = useTransition()

  const savedDraft = draftFromSaved(saved)
  const patch = (changes: Partial<WidgetDraft>) => {
    setDraft((current) => ({ ...current, ...changes }))
    setErrors((current) => Object.fromEntries(Object.entries(current).filter(([field]) => !(field in changes))))
  }

  function applyOutcome(outcome: SaveWidgetOutcome, resetDraft: boolean) {
    if (!outcome.ok) {
      setErrors(outcome.fieldErrors)
      toast.error(outcome.message)
      return
    }
    setErrors({})
    setSaved(outcome.data)
    if (resetDraft) setDraft(draftFromSaved(outcome.data))
    toast.success(outcome.message)
  }

  function save() {
    const problems = validateDraft(draft)
    setErrors(problems)
    if (Object.keys(problems).length > 0) {
      toast.error("Fix the highlighted fields first.")
      return
    }
    startTransition(async () => applyOutcome(await saveWidgetAction(scope, draftToPayload(draft)), false))
  }

  function reset() {
    startTransition(async () => {
      applyOutcome(await resetWidgetAction(scope), true)
      setConfirmReset(false)
    })
  }

  const primaryWarning = draft.primary_color === savedDraft.primary_color ? warningFor(saved.warnings, "primary") : undefined
  const accentWarning = draft.accent_color === savedDraft.accent_color ? warningFor(saved.warnings, "accent") : undefined

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
      <div className="flex flex-col gap-5">
        <Card>
          <CardHeader>
            <CardTitle>Colours</CardTitle>
            <CardDescription>Brand colours for the launcher, header, customer messages and buttons.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            <PalettePicker
              primary={draft.primary_color}
              accent={draft.accent_color}
              onPick={(preset: PalettePreset) => patch({ primary_color: preset.primary, accent_color: preset.accent })}
            />
            <div className="grid gap-5 sm:grid-cols-2">
              <ColorField
                id="primary-color"
                label="Primary colour"
                hint="Header, launcher and customer message bubbles."
                value={draft.primary_color}
                fallback={DEFAULT_PRIMARY}
                error={errors.primary_color}
                apiWarning={primaryWarning}
                onChange={(value) => patch({ primary_color: value })}
              />
              <ColorField
                id="accent-color"
                label="Accent colour"
                hint="Send button, order card border and focus rings."
                value={draft.accent_color}
                fallback={DEFAULT_ACCENT}
                error={errors.accent_color}
                apiWarning={accentWarning}
                onChange={(value) => patch({ accent_color: value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label>Style</Label>
              <ChoiceGroup label="Theme" value={draft.theme} options={THEME_OPTIONS} onChange={(theme) => patch({ theme })} />
              <p className="text-xs text-muted-foreground">Gradient blends your primary colour into a lighter shade.</p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Text and branding</CardTitle>
            <CardDescription>Leave a field empty to use the default shown as its placeholder.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            <div className="grid gap-5 sm:grid-cols-2">
              <TextField
                id="widget-title"
                label="Title"
                value={draft.title}
                maxLength={WIDGET_LIMITS.title}
                placeholder={saved.defaults.title}
                error={errors.title}
                onChange={(title) => patch({ title })}
              />
              <TextField
                id="launcher-label"
                label="Launcher label"
                value={draft.launcher_label}
                maxLength={WIDGET_LIMITS.launcherLabel}
                placeholder="e.g. Chat with us"
                hint="Optional text pill next to the chat button."
                error={errors.launcher_label}
                onChange={(launcher_label) => patch({ launcher_label })}
              />
            </div>
            <TextField
              id="greeting-en"
              label="Greeting (English)"
              multiline
              value={draft.greeting_en}
              maxLength={WIDGET_LIMITS.greeting}
              placeholder={saved.defaults.greeting_en}
              error={errors.greeting_en}
              onChange={(greeting_en) => patch({ greeting_en })}
            />
            <TextField
              id="greeting-bn"
              label="Greeting (বাংলা)"
              multiline
              lang="bn"
              value={draft.greeting_bn}
              maxLength={WIDGET_LIMITS.greeting}
              placeholder={saved.defaults.greeting_bn}
              error={errors.greeting_bn}
              onChange={(greeting_bn) => patch({ greeting_bn })}
            />
            <TextField
              id="logo-url"
              label="Logo URL"
              value={draft.logo_url}
              maxLength={WIDGET_LIMITS.logoUrl}
              placeholder="https://example.com/logo.png"
              hint="Square image, https only. Shown in the header; falls back to the chat icon."
              error={errors.logo_url}
              onChange={(logo_url) => patch({ logo_url })}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Layout and language</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-5 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label>Position</Label>
              <ChoiceGroup label="Position" value={draft.position} options={POSITION_OPTIONS} onChange={(position) => patch({ position })} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label>Default language</Label>
              <ChoiceGroup
                label="Default language"
                value={draft.default_language}
                options={LANGUAGE_OPTIONS}
                onChange={(default_language) => patch({ default_language })}
              />
              <p className="text-xs text-muted-foreground">Auto uses the page language, then the browser language.</p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Pre-chat customer info</CardTitle>
            <CardDescription>
              Ask visitors for their details before starting a chat. Saved once so the AI does not ask again at checkout.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {scope.kind !== "admin" && saved.lead_fields_locked ? (
              <p className="text-xs font-medium text-amber-600">
                These fields are locked by the platform admin for this store.
              </p>
            ) : null}
            <label className="flex items-center gap-2.5 text-sm">
              <input
                type="checkbox"
                checked={draft.require_name}
                disabled={scope.kind !== "admin" && saved.lead_fields_locked}
                onChange={(e) => patch({ require_name: e.target.checked })}
                className="size-4 accent-primary"
              />
              <span>Require Name (নাম)</span>
            </label>
            <label className="flex items-center gap-2.5 text-sm">
              <input
                type="checkbox"
                checked={draft.require_phone}
                disabled={scope.kind !== "admin" && saved.lead_fields_locked}
                onChange={(e) => patch({ require_phone: e.target.checked })}
                className="size-4 accent-primary"
              />
              <span>Require Mobile Number (মোবাইল নম্বর)</span>
            </label>
            <label className="flex items-center gap-2.5 text-sm">
              <input
                type="checkbox"
                checked={draft.require_email}
                disabled={scope.kind !== "admin" && saved.lead_fields_locked}
                onChange={(e) => patch({ require_email: e.target.checked })}
                className="size-4 accent-primary"
              />
              <span>Require Gmail / Email (জিমেইল)</span>
            </label>
            {scope.kind === "admin" ? (
              <label className="mt-1 flex items-center gap-2.5 border-t pt-3 text-sm font-medium">
                <input
                  type="checkbox"
                  checked={draft.lead_fields_locked}
                  onChange={(e) => patch({ lead_fields_locked: e.target.checked })}
                  className="size-4 accent-primary"
                />
                <span>Lock for store owner (prevent tenant from changing these)</span>
              </label>
            ) : null}
          </CardContent>
        </Card>

        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" onClick={save} disabled={pending}>
            {pending ? <Loader2 className="animate-spin" aria-hidden /> : <Save aria-hidden />}
            Save appearance
          </Button>
          <Button type="button" variant="outline" onClick={() => setConfirmReset(true)} disabled={pending}>
            <RotateCcw aria-hidden />
            Reset to defaults
          </Button>
        </div>
      </div>

      <aside className="lg:sticky lg:top-4 lg:self-start" aria-label="Preview">
        <WidgetPreview draft={draft} defaults={saved.defaults} />
      </aside>

      <ConfirmDialog
        open={confirmReset}
        onOpenChange={setConfirmReset}
        title="Reset appearance?"
        description="Colours, texts, logo, position and language go back to the defaults. This is saved immediately."
        confirmLabel="Reset to defaults"
        pending={pending}
        onConfirm={reset}
      />
    </div>
  )
}
