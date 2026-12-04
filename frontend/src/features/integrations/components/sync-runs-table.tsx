import Link from "next/link"

import { EmptyState } from "@/components/shared/empty-state"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ToneBadge, type Tone } from "@/features/admin/shared/components/status-badges"
import type { JsonObject, SyncRun } from "@/features/integrations/types"
import { formatDateTime } from "@/lib/format"
import { cn } from "@/lib/utils"

export const RUN_KINDS = ["products", "orders"] as const
export type RunKind = (typeof RUN_KINDS)[number]

const STATUS_TONES: Record<string, Tone> = { success: "green", partial: "amber", failed: "red" }
const COUNT_LABELS: ReadonlyArray<[string, string]> = [
  ["created", "created"],
  ["updated", "updated"],
  ["skipped", "skipped"],
  ["deactivated", "deactivated"],
  ["categories", "categories"],
  ["variants", "variants"],
  ["pages", "pages"],
]

function durationText(run: SyncRun): string {
  if (!run.finished_at) return "running"
  const seconds = Math.max(0, (Date.parse(run.finished_at) - Date.parse(run.started_at)) / 1000)
  return seconds < 60 ? `${seconds.toFixed(1)} s` : `${Math.floor(seconds / 60)} m ${Math.round(seconds % 60)} s`
}

function countsText(counts: JsonObject | null): string {
  if (!counts) return "-"
  const parts = COUNT_LABELS.flatMap(([key, label]) =>
    typeof counts[key] === "number" ? [`${counts[key]} ${label}`] : [],
  )
  if (counts.complete === false) parts.push("incomplete")
  return parts.length > 0 ? parts.join(", ") : "-"
}

export function KindFilter({ basePath, active }: { basePath: string; active: RunKind | undefined }) {
  const items: ReadonlyArray<{ value: RunKind | undefined; label: string }> = [
    { value: undefined, label: "All" },
    { value: "products", label: "Products" },
    { value: "orders", label: "Orders" },
  ]
  return (
    <nav aria-label="Filter sync runs by kind" className="flex flex-wrap gap-2">
      {items.map(({ value, label }) => (
        <Link
          key={label}
          href={value ? `${basePath}?kind=${value}` : basePath}
          aria-current={value === active ? "page" : undefined}
          className={cn(
            "rounded-full border px-3 py-1 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
            value === active ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted",
          )}
        >
          {label}
        </Link>
      ))}
    </nav>
  )
}

export function SyncRunsTable({ runs }: { runs: readonly SyncRun[] }) {
  if (runs.length === 0) {
    return <EmptyState title="No sync runs yet" description="Every manual, scheduled, webhook and import run is recorded here." />
  }
  return (
    <div className="overflow-x-auto rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Started</TableHead>
            <TableHead>Kind</TableHead>
            <TableHead>Trigger</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Counts</TableHead>
            <TableHead>Duration</TableHead>
            <TableHead>Error</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {runs.map((run) => (
            <TableRow key={run.id}>
              <TableCell className="whitespace-nowrap text-sm">{formatDateTime(run.started_at)}</TableCell>
              <TableCell className="capitalize">{run.kind}</TableCell>
              <TableCell className="capitalize">{run.trigger}</TableCell>
              <TableCell>
                <ToneBadge tone={STATUS_TONES[run.status] ?? "neutral"}>{run.status}</ToneBadge>
              </TableCell>
              <TableCell className="max-w-64 whitespace-normal text-xs">{countsText(run.counts)}</TableCell>
              <TableCell className="whitespace-nowrap text-xs tabular-nums">{durationText(run)}</TableCell>
              <TableCell className="max-w-md whitespace-normal text-xs text-destructive">{run.error ?? ""}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
