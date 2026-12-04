import { AlertTriangle } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import type { FieldCoverage } from "@/features/integrations/types"

const RAW_SAMPLE_LIMIT = 6000

export function PreviewWarnings({ warnings }: { warnings: readonly string[] }) {
  if (warnings.length === 0) return null
  return (
    <Alert className="border-amber-300 bg-amber-50 text-amber-950">
      <AlertTriangle aria-hidden />
      <AlertTitle>
        {warnings.length === 1 ? "1 warning" : `${warnings.length} warnings`} - review before saving
      </AlertTitle>
      <AlertDescription className="text-amber-900">
        <ul className="mt-1 list-disc space-y-1 pl-4">
          {warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      </AlertDescription>
    </Alert>
  )
}

export function CoverageBars({ coverage }: { coverage: Readonly<Record<string, FieldCoverage>> }) {
  const entries = Object.entries(coverage)
  if (entries.length === 0) return null
  return (
    <section aria-label="Field coverage" className="flex flex-col gap-2">
      <h3 className="text-sm font-medium">Field coverage</h3>
      <ul className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
        {entries.map(([field, { present, total }]) => {
          const ratio = total === 0 ? 0 : present / total
          return (
            <li key={field} className="flex flex-col gap-1">
              <div className="flex items-baseline justify-between text-xs">
                <span className="font-mono">{field}</span>
                <span className="tabular-nums text-muted-foreground">
                  {present}/{total}
                </span>
              </div>
              <div
                role="meter"
                aria-label={`${field} present in ${present} of ${total} items`}
                aria-valuemin={0}
                aria-valuemax={total}
                aria-valuenow={present}
                className="h-1.5 overflow-hidden rounded-full bg-muted"
              >
                <div
                  className={ratio >= 0.9 ? "h-full bg-emerald-500" : ratio >= 0.5 ? "h-full bg-amber-500" : "h-full bg-red-500"}
                  style={{ width: `${Math.round(ratio * 100)}%` }}
                />
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/** The API masks secrets and contact details before returning the sample; it is shown read-only. */
export function RawSample({ sample }: { sample: unknown }) {
  const text = JSON.stringify(sample, null, 2) ?? ""
  const clipped = text.length > RAW_SAMPLE_LIMIT
  return (
    <details className="rounded-lg border">
      <summary className="cursor-pointer px-3 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-ring">
        Raw sample (first items, sensitive values masked)
      </summary>
      <pre className="max-h-80 overflow-auto border-t bg-muted/40 p-3 text-xs leading-relaxed">
        {clipped ? `${text.slice(0, RAW_SAMPLE_LIMIT)}\n... (truncated)` : text}
      </pre>
    </details>
  )
}

export function HttpSummary({
  status,
  contentType,
  count,
  extra,
}: {
  status: number
  contentType: string
  count: number
  extra?: string
}) {
  return (
    <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
      <div>
        <dt className="text-xs text-muted-foreground">HTTP status</dt>
        <dd className="font-medium tabular-nums">{status}</dd>
      </div>
      <div>
        <dt className="text-xs text-muted-foreground">Content type</dt>
        <dd className="font-mono text-xs">{contentType || "unknown"}</dd>
      </div>
      <div>
        <dt className="text-xs text-muted-foreground">Items detected</dt>
        <dd className="font-medium tabular-nums">{count}</dd>
      </div>
      {extra ? (
        <div>
          <dt className="text-xs text-muted-foreground">Extra</dt>
          <dd className="text-xs">{extra}</dd>
        </div>
      ) : null}
    </dl>
  )
}
