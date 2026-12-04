import type { ReactNode } from "react"

import { cn } from "@/lib/utils"

type StatTileProps = {
  label: string
  value: ReactNode
  hint?: ReactNode
  /** Semantic colour only when the number signals a problem. */
  tone?: "default" | "warning" | "danger"
}

export function StatTile({ label, value, hint, tone = "default" }: StatTileProps) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border bg-card p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      <div
        className={cn(
          "text-2xl font-semibold tabular-nums tracking-tight",
          tone === "warning" && "text-amber-700",
          tone === "danger" && "text-red-700",
        )}
      >
        {value}
      </div>
      {hint ? <p className="text-xs text-muted-foreground">{hint}</p> : null}
    </div>
  )
}
