import type { ReactNode } from "react"

import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

const TONES = {
  green: "bg-emerald-100 text-emerald-900",
  red: "bg-red-100 text-red-900",
  amber: "bg-amber-100 text-amber-900",
  neutral: "bg-muted text-muted-foreground",
} as const

export type Tone = keyof typeof TONES

export function ToneBadge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <Badge variant="secondary" className={cn("gap-1.5", TONES[tone])}>
      <span
        aria-hidden
        className={cn(
          "size-1.5 rounded-full",
          tone === "green" && "bg-emerald-600",
          tone === "red" && "bg-red-600",
          tone === "amber" && "bg-amber-600",
          tone === "neutral" && "bg-muted-foreground",
        )}
      />
      {children}
    </Badge>
  )
}

export function TenantStatusBadge({ active }: { active: boolean }) {
  return <ToneBadge tone={active ? "green" : "red"}>{active ? "Active" : "Suspended"}</ToneBadge>
}

export function ActiveBadge({ active }: { active: boolean }) {
  return <ToneBadge tone={active ? "green" : "neutral"}>{active ? "Active" : "Inactive"}</ToneBadge>
}
