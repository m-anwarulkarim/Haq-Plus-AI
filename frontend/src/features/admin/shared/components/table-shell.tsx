import type { ReactNode } from "react"

/** Bordered, horizontally scrollable frame for dense admin tables. */
export function TableShell({ children }: { children: ReactNode }) {
  return <div className="overflow-hidden rounded-lg border bg-card">{children}</div>
}

export const HEAD_CLASS = "h-9 text-xs font-medium uppercase tracking-wide text-muted-foreground"
export const CELL_CLASS = "py-2"
