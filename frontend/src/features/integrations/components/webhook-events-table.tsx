import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { EmptyState } from "@/components/shared/empty-state"
import { ToneBadge, type Tone } from "@/features/admin/shared/components/status-badges"
import type { WebhookEvent } from "@/features/integrations/types"
import { formatDateTime } from "@/lib/format"

const STATUS_TONES: Record<string, Tone> = {
  processed: "green",
  failed: "red",
  ignored: "neutral",
  duplicate: "neutral",
}

export function WebhookEventsTable({ events }: { events: readonly WebhookEvent[] }) {
  if (events.length === 0) {
    return (
      <EmptyState
        title="No events received yet"
        description="Deliveries from your store appear here for 30 days. Only the event type, status and error are kept, never the payload."
      />
    )
  }
  return (
    <div className="overflow-x-auto rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Event</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Received</TableHead>
            <TableHead>Error</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {events.map((event) => (
            <TableRow key={event.id}>
              <TableCell>
                <p className="font-mono text-xs font-medium">{event.event_type}</p>
                <p className="max-w-56 truncate font-mono text-[11px] text-muted-foreground" title={event.event_id}>
                  {event.event_id}
                </p>
              </TableCell>
              <TableCell>
                <ToneBadge tone={STATUS_TONES[event.status] ?? "neutral"}>{event.status}</ToneBadge>
              </TableCell>
              <TableCell className="whitespace-nowrap text-sm">{formatDateTime(event.received_at)}</TableCell>
              <TableCell className="max-w-md whitespace-normal text-xs text-destructive">{event.error ?? ""}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
