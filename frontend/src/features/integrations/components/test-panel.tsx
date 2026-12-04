"use client"

import { useState } from "react"
import { Loader2, PlugZap, Sparkles } from "lucide-react"
import { toast } from "sonner"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { previewProductsAction, suggestMappingAction } from "@/features/integrations/actions/integration-actions"
import { ProductsPreview } from "@/features/integrations/components/products-preview"
import { SuggestionPanel } from "@/features/integrations/components/suggestion-panel"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import type { Converted } from "@/features/integrations/draft/shared"
import type {
  ConnectionTestInput,
  IntegrationScope,
  PreviewResult,
  SuggestionResult,
} from "@/features/integrations/types"

type Mode = "preview" | "suggest"

type TestPanelProps = {
  scope: IntegrationScope
  buildInput: () => Converted<ConnectionTestInput>
  onApply: (suggestion: SuggestionResult) => void
}

/** Test connection / AI suggestion for the current unsaved form. Never writes anything. */
export function TestPanel({ scope, buildInput, onApply }: TestPanelProps) {
  const { pending, run } = useOutcome()
  const [mode, setMode] = useState<Mode | null>(null)
  const [preview, setPreview] = useState<PreviewResult | null>(null)
  const [suggestion, setSuggestion] = useState<SuggestionResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  function start(next: Mode) {
    const input = buildInput()
    if (!input.ok) {
      setError(input.error)
      toast.error(input.error)
      return
    }
    setMode(next)
    setError(null)
    if (next === "preview") {
      setSuggestion(null)
      run(() => previewProductsAction(scope, input.value), (outcome) => {
        if (outcome.ok) setPreview(outcome.data)
        else setError(outcome.message)
      }, { quiet: true })
      return
    }
    run(() => suggestMappingAction(scope, input.value), (outcome) => {
      if (outcome.ok) {
        setSuggestion(outcome.data)
        setPreview(null)
      } else setError(outcome.message)
    })
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="outline" disabled={pending} onClick={() => start("preview")}>
          {pending && mode === "preview" ? <Loader2 className="animate-spin" aria-hidden /> : <PlugZap aria-hidden />}
          {pending && mode === "preview" ? "Reading feed..." : "Test connection and preview"}
        </Button>
        <Button type="button" variant="outline" disabled={pending} onClick={() => start("suggest")}>
          {pending && mode === "suggest" ? <Loader2 className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
          {pending && mode === "suggest" ? "Asking the AI..." : "Suggest mapping with AI"}
        </Button>
        <p className="text-xs text-muted-foreground">
          Uses the values above exactly as typed, reads only the first page and never saves anything.
        </p>
      </div>
      <div aria-live="polite" className="flex flex-col gap-4">
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {preview ? <ProductsPreview result={preview} /> : null}
        {suggestion ? (
          <SuggestionPanel
            suggestion={suggestion}
            onApply={() => {
              onApply(suggestion)
              toast.success("Suggestion applied to the form. Review it, then press Save.")
            }}
          />
        ) : null}
      </div>
    </div>
  )
}
