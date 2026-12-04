import Link from "next/link"

import { Badge } from "@/components/ui/badge"
import { buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { formatDateTime } from "@/lib/format"
import type { IntegrationHealth } from "@/features/analytics/types"

function statusOf(health: IntegrationHealth): { label: string; variant: "secondary" | "destructive" | "outline" } {
  if (!health.configured) return { label: "Not configured", variant: "outline" }
  if (health.last_sync_error) return { label: "Sync failing", variant: "destructive" }
  return { label: "Connected", variant: "secondary" }
}

export function IntegrationHealthCard({ health }: { health: IntegrationHealth }) {
  const status = statusOf(health)

  return (
    <Card>
      <CardHeader>
        <CardTitle>Store integration</CardTitle>
        <CardDescription>Product sync and order forwarding.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        <Badge variant={status.variant} className="self-start">
          {status.label}
        </Badge>
        {!health.configured ? (
          <p className="text-muted-foreground">
            Connect your store API so the assistant can see your products and place orders.
          </p>
        ) : (
          <>
            <p>
              Last sync:{" "}
              {health.last_sync_at ? formatDateTime(health.last_sync_at) : "never"}
            </p>
            {health.last_sync_error ? (
              <p className="text-destructive" role="alert">
                {health.last_sync_error}
              </p>
            ) : null}
          </>
        )}
        <Link
          href="/settings/integrations"
          className={buttonVariants({ variant: "outline", size: "sm", className: "self-start" })}
        >
          {health.configured ? "Manage integration" : "Set up integration"}
        </Link>
      </CardContent>
    </Card>
  )
}
