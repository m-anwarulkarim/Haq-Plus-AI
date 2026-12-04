"use client"

import { useState } from "react"
import { AlertTriangle, Loader2, RefreshCw, ScanSearch } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  indexImagesAction,
  syncOrdersAction,
  syncProductsAction,
} from "@/features/integrations/actions/integration-actions"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import type {
  IndexResult,
  IntegrationScope,
  OrdersSyncResult,
  SyncResult,
} from "@/features/integrations/types"

type Counts = ReadonlyArray<{ label: string; value: number | undefined }>

function CountGrid({ counts }: { counts: Counts }) {
  const shown = counts.filter((count) => count.value !== undefined)
  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {shown.map(({ label, value }) => (
        <div key={label} className="rounded-md border bg-card p-2.5">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="text-lg font-semibold tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function IncompleteWarning({ pages }: { pages?: number }) {
  return (
    <Alert className="border-amber-300 bg-amber-50 text-amber-950">
      <AlertTriangle aria-hidden />
      <AlertTitle>The read was incomplete</AlertTitle>
      <AlertDescription className="text-amber-900">
        Only {pages ?? 1} page(s) could be read (an error, a repeated page or a safety cap stopped it). Nothing was
        deactivated, so products missing from this partial read are still active. Check the sync history for the cause.
      </AlertDescription>
    </Alert>
  )
}

type SyncKind = "products" | "orders"

type SyncNowPanelProps = {
  scope: IntegrationScope
  kind: SyncKind
  disabled?: boolean
  disabledHint?: string
}

/** Manual sync with the returned counts shown next to the button. */
export function SyncNowPanel({ scope, kind, disabled = false, disabledHint }: SyncNowPanelProps) {
  const { pending, run } = useOutcome()
  const [result, setResult] = useState<SyncResult | OrdersSyncResult | null>(null)

  function start() {
    if (kind === "products") {
      run(() => syncProductsAction(scope), (outcome) => outcome.ok && setResult(outcome.data))
    } else {
      run(() => syncOrdersAction(scope), (outcome) => outcome.ok && setResult(outcome.data))
    }
  }

  const label = kind === "products" ? "Sync products now" : "Sync orders now"
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" onClick={start} disabled={pending || disabled}>
          {pending ? <Loader2 className="animate-spin" aria-hidden /> : <RefreshCw aria-hidden />}
          {pending ? "Syncing..." : label}
        </Button>
        {disabled && disabledHint ? <p className="text-xs text-muted-foreground">{disabledHint}</p> : null}
      </div>
      <div aria-live="polite" className="flex flex-col gap-3">
        {result ? (
          <>
            <CountGrid
              counts={[
                { label: "Created", value: result.created },
                { label: "Updated", value: result.updated },
                { label: "Skipped", value: result.skipped },
                { label: "Deactivated", value: "deactivated" in result ? result.deactivated : undefined },
                { label: "Categories", value: "categories" in result ? result.categories : undefined },
                { label: "Variants", value: "variants" in result ? result.variants : undefined },
                { label: "Pages read", value: result.pages },
              ]}
            />
            {result.complete === false ? <IncompleteWarning pages={result.pages} /> : null}
          </>
        ) : null}
      </div>
    </div>
  )
}

type IndexPanelProps = {
  scope: IntegrationScope
  pending: number
}

export function IndexImagesPanel({ scope, pending: pendingCount }: IndexPanelProps) {
  const { pending, run } = useOutcome()
  const [result, setResult] = useState<IndexResult | null>(null)

  return (
    <div className="flex flex-col gap-3">
      <Button
        type="button"
        variant="outline"
        className="self-start"
        disabled={pending || pendingCount === 0}
        onClick={() => run(() => indexImagesAction(scope), (outcome) => outcome.ok && setResult(outcome.data))}
      >
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : <ScanSearch aria-hidden />}
        {pending ? "Indexing..." : "Index images"}
      </Button>
      <p aria-live="polite" className="text-xs text-muted-foreground">
        {result ? `Indexed ${result.indexed}, failed ${result.failed}, ${result.remaining} remaining.` : ""}
      </p>
    </div>
  )
}
