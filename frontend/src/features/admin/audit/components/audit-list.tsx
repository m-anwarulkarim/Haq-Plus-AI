import Link from "next/link"

import { AuditDetails } from "@/features/admin/audit/components/audit-details"
import type { AuditEntry } from "@/features/admin/audit/types"
import { EmptyPanel } from "@/features/admin/shared/components/empty-panel"
import { formatDateTime } from "@/lib/format"

export function AuditList({ entries, compact = false }: { entries: readonly AuditEntry[]; compact?: boolean }) {
  if (entries.length === 0) {
    return <EmptyPanel title="No activity" description="Changes made by platform admins are recorded here." />
  }

  return (
    <ul className="divide-y overflow-hidden rounded-lg border bg-card">
      {entries.map((entry) => (
        <li key={entry.id}>
          <details className="group">
            <summary className="flex cursor-pointer flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5 text-sm hover:bg-muted/40 focus-visible:outline-2 focus-visible:outline-ring">
              <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs">{entry.action}</code>
              <span className="min-w-0 flex-1 truncate">{entry.summary}</span>
              {entry.tenant_name && !compact ? (
                <span className="text-xs text-muted-foreground">{entry.tenant_name}</span>
              ) : null}
              <time dateTime={entry.created_at} className="text-xs text-muted-foreground">
                {formatDateTime(entry.created_at)}
              </time>
            </summary>
            <div className="flex flex-col gap-3 border-t bg-muted/20 px-4 py-3">
              <AuditDetails details={entry.details} />
              <p className="text-xs text-muted-foreground">
                By {entry.actor}
                {entry.tenant_id && entry.tenant_name ? (
                  <>
                    {" "}on{" "}
                    <Link href={`/admin/tenants/${entry.tenant_id}`} className="underline underline-offset-4">
                      {entry.tenant_name}
                    </Link>
                  </>
                ) : null}
              </p>
            </div>
          </details>
        </li>
      ))}
    </ul>
  )
}
