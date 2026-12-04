import { ArrowRight } from "lucide-react"

type Details = Record<string, unknown>

type Change = { field: string; before: unknown; after: unknown }

function isRecord(value: unknown): value is Details {
  return typeof value === "object" && value !== null && !Array.isArray(value)
}

function isDiff(value: unknown): value is { old: unknown; new: unknown } {
  return isRecord(value) && "old" in value && "new" in value
}

/** Splits details into old->new changes and plain facts. Handles `{changes: {...}}` and bare diffs. */
function split(details: Details): { changes: Change[]; facts: Array<[string, unknown]> } {
  const source = isRecord(details.changes) ? details.changes : details
  const changes: Change[] = []
  const facts: Array<[string, unknown]> = []
  for (const [field, value] of Object.entries(source)) {
    if (isDiff(value)) changes.push({ field, before: value.old, after: value.new })
    else facts.push([field, value])
  }
  return { changes, facts }
}

function show(value: unknown): string {
  if (value === null || value === undefined || value === "") return "empty"
  return typeof value === "string" ? value : JSON.stringify(value)
}

export function AuditDetails({ details }: { details: Details | null }) {
  if (!details || Object.keys(details).length === 0) {
    return <p className="text-xs text-muted-foreground">No further details were recorded.</p>
  }
  const { changes, facts } = split(details)

  return (
    <div className="flex flex-col gap-3 text-xs">
      {changes.length > 0 ? (
        <ul className="flex flex-col gap-1.5">
          {changes.map(({ field, before, after }) => (
            <li key={field} className="flex flex-wrap items-center gap-2">
              <code className="rounded bg-muted px-1.5 py-0.5 font-mono">{field}</code>
              <span className="max-w-xs break-all rounded bg-red-50 px-1.5 py-0.5 text-red-900 line-through decoration-red-300">
                {show(before)}
              </span>
              <ArrowRight className="size-3 text-muted-foreground" aria-label="changed to" />
              <span className="max-w-xs break-all rounded bg-emerald-50 px-1.5 py-0.5 text-emerald-900">
                {show(after)}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
      {facts.length > 0 ? (
        <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1">
          {facts.map(([key, value]) => (
            <div key={key} className="contents">
              <dt className="text-muted-foreground">{key}</dt>
              <dd className="break-all font-mono">{show(value)}</dd>
            </div>
          ))}
        </dl>
      ) : null}
    </div>
  )
}
