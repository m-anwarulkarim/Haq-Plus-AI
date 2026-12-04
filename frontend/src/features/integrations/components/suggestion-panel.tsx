"use client"

import { Sparkles } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ToneBadge, type Tone } from "@/features/admin/shared/components/status-badges"
import { ProductsPreview } from "@/features/integrations/components/products-preview"
import type { SuggestionConfidence, SuggestionResult } from "@/features/integrations/types"

const CONFIDENCE: Record<SuggestionConfidence, { tone: Tone; label: string; hint: string }> = {
  high: { tone: "green", label: "High confidence", hint: "Nearly every sample item reads cleanly with this mapping." },
  medium: { tone: "amber", label: "Medium confidence", hint: "Some items miss fields. Check the preview below." },
  low: { tone: "red", label: "Low confidence", hint: "Many items fail to read. Fix the mapping by hand." },
}

const EXAMPLE_LIMIT = 80

function exampleText(value: unknown): string {
  const text = typeof value === "string" ? value : JSON.stringify(value)
  return text.length > EXAMPLE_LIMIT ? `${text.slice(0, EXAMPLE_LIMIT)}...` : text
}

type SuggestionPanelProps = {
  suggestion: SuggestionResult
  onApply: () => void
}

export function SuggestionPanel({ suggestion, onApply }: SuggestionPanelProps) {
  const confidence = CONFIDENCE[suggestion.confidence]
  const examples = Object.entries(suggestion.examples)

  return (
    <section aria-label="AI mapping suggestion" className="flex flex-col gap-4 rounded-lg border border-indigo-200 bg-indigo-50/40 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="flex items-center gap-1.5 text-sm font-semibold">
            <Sparkles className="size-4 text-indigo-600" aria-hidden />
            Suggested mapping
          </h3>
          <ToneBadge tone={confidence.tone}>{confidence.label}</ToneBadge>
        </div>
        <Button type="button" onClick={onApply}>
          Apply suggestion
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        {confidence.hint} Confidence is measured from how many sample items normalise successfully, not by the model.
        Applying only fills the form: nothing is saved until you press Save.
      </p>
      {suggestion.notes ? <p className="text-sm">{suggestion.notes}</p> : null}
      {examples.length > 0 ? (
        <div className="overflow-x-auto rounded-lg border bg-background">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Field</TableHead>
                <TableHead>Mapped path</TableHead>
                <TableHead>Example value</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {examples.map(([field, value]) => (
                <TableRow key={field}>
                  <TableCell className="font-mono text-xs">{field}</TableCell>
                  <TableCell className="font-mono text-xs">{exampleText(suggestion.mapping[field] ?? "")}</TableCell>
                  <TableCell className="max-w-72 whitespace-normal break-words text-xs">{exampleText(value)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      ) : null}
      <ProductsPreview result={suggestion.preview} heading="Verification preview (suggested mapping applied)" />
    </section>
  )
}
