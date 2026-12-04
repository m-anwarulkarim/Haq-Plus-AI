import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import type { SystemInfo } from "@/features/admin/system/types"

export function StatusStrip({ system }: { system: SystemInfo }) {
  return (
    <div
      aria-label="System status"
      className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border bg-card px-4 py-2.5 text-sm"
    >
      <span className="flex items-center gap-2">
        <span className="text-muted-foreground">Database</span>
        <ToneBadge tone={system.db_ok ? "green" : "red"}>{system.db_ok ? "OK" : "Down"}</ToneBadge>
      </span>
      <span className="flex items-center gap-2">
        <span className="text-muted-foreground">LLM</span>
        <ToneBadge tone={system.llm_configured ? "green" : "red"}>
          {system.llm_configured ? "Configured" : "Not configured"}
        </ToneBadge>
      </span>
      <span className="flex items-center gap-2">
        <span className="text-muted-foreground">Environment</span>
        <span className="font-medium">{system.environment}</span>
      </span>
      <span className="flex items-center gap-2">
        <span className="text-muted-foreground">Version</span>
        <span className="font-mono text-xs">{system.version}</span>
      </span>
    </div>
  )
}
