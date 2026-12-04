import Link from "next/link"
import { BookOpen } from "lucide-react"

import { ErrorState } from "@/components/shared/error-state"
import { buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import { getIndexStatus, getIntegration } from "@/features/integrations/api/get-integration"
import { NotConfigured } from "@/features/integrations/components/not-configured"
import { PrivacyNote } from "@/features/integrations/components/privacy-note"
import { SectionHeading } from "@/features/integrations/components/section-heading"
import { IndexImagesPanel, SyncNowPanel } from "@/features/integrations/components/sync-panel"
import { describeInterval, hostOf } from "@/features/integrations/format"
import type { IndexStatus, Integration, IntegrationScope } from "@/features/integrations/types"
import { messageOrRethrow } from "@/lib/api-server"
import { formatDateTime } from "@/lib/format"

type SectionProps = { scope: IntegrationScope; basePath: string; guideHref: string }

function when(value: string | null, fallback: string): string {
  return value ? formatDateTime(value) : fallback
}

function ErrorLine({ error }: { error: string | null }) {
  return error ? <span className="text-destructive">{error}</span> : <>None</>
}

function ProductSyncCard({ scope, integration }: { scope: IntegrationScope; integration: Integration }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Product sync</CardTitle>
        <CardDescription>Reads the catalog from {hostOf(integration.products_url)}.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <KeyValueList
          items={[
            { label: "Schedule", value: describeInterval(integration.sync_interval_minutes) },
            { label: "Last sync", value: when(integration.last_sync_at, "Never") },
            { label: "Last complete sync", value: when(integration.last_full_sync_at, "Never") },
            { label: "Next run", value: integration.sync_interval_minutes ? when(integration.next_sync_at, "Pending") : "Not scheduled" },
            { label: "Failures in a row", value: integration.sync_failure_count },
            { label: "Last error", value: <ErrorLine error={integration.last_sync_error} /> },
          ]}
        />
        <SyncNowPanel scope={scope} kind="products" />
      </CardContent>
    </Card>
  )
}

function OrdersFeedCard({ scope, integration, basePath }: { scope: IntegrationScope; integration: Integration; basePath: string }) {
  const configured = Boolean(integration.orders_sync_url)
  return (
    <Card>
      <CardHeader>
        <CardTitle>Orders feed</CardTitle>
        <CardDescription>
          {configured ? `Reads order status from ${hostOf(integration.orders_sync_url)}.` : "Not set up. "}
          {configured ? null : (
            <Link href={`${basePath}/orders`} className="underline underline-offset-4">
              Set up the orders feed
            </Link>
          )}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <KeyValueList
          items={[
            { label: "Schedule", value: configured ? describeInterval(integration.orders_sync_interval_minutes) : "-" },
            { label: "Last sync", value: when(integration.last_orders_sync_at, "Never") },
            { label: "Next run", value: integration.orders_sync_interval_minutes ? when(integration.next_orders_sync_at, "Pending") : "Not scheduled" },
            { label: "Failures in a row", value: integration.orders_sync_failure_count },
            { label: "Last error", value: <ErrorLine error={integration.last_orders_sync_error} /> },
          ]}
        />
        <SyncNowPanel scope={scope} kind="orders" disabled={!configured} disabledHint="Set an orders sync URL first." />
      </CardContent>
    </Card>
  )
}

function ConnectionCard({ integration, basePath }: { integration: Integration; basePath: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Connection</CardTitle>
        <CardDescription>
          <Link href={`${basePath}/products`} className="underline underline-offset-4">
            Edit connection and mapping
          </Link>
        </CardDescription>
      </CardHeader>
      <CardContent>
        <KeyValueList
          items={[
            { label: "Status", value: <ToneBadge tone="green">Configured</ToneBadge> },
            { label: "Products URL", value: <span className="break-all">{integration.products_url}</span> },
            { label: "Orders push URL", value: <span className="break-all">{integration.orders_url}</span> },
            { label: "Format", value: integration.response_format.toUpperCase() },
            { label: "Auth", value: `${integration.auth_header_name}: ${integration.has_auth_token ? "token saved" : "no token"}` },
            {
              label: "Live order check",
              value: integration.validate_url ? <ToneBadge tone="green">On</ToneBadge> : <ToneBadge tone="neutral">Off</ToneBadge>,
            },
          ]}
        />
      </CardContent>
    </Card>
  )
}

function WebhookCard({ integration, basePath }: { integration: Integration; basePath: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Webhooks and image search</CardTitle>
        <CardDescription>
          <Link href={`${basePath}/webhooks`} className="underline underline-offset-4">
            Manage webhooks
          </Link>
        </CardDescription>
      </CardHeader>
      <CardContent>
        <KeyValueList
          items={[
            {
              label: "Webhook",
              value: integration.webhook_enabled ? <ToneBadge tone="green">Enabled</ToneBadge> : <ToneBadge tone="neutral">Disabled</ToneBadge>,
            },
            { label: "Signing secret", value: integration.has_webhook_secret ? "Set" : "Not set" },
          ]}
        />
      </CardContent>
    </Card>
  )
}

function ImageIndexCard({ scope, status }: { scope: IntegrationScope; status: IndexStatus }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Image search index</CardTitle>
        <CardDescription>Embeds product photos so visitors can search by image.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <KeyValueList
          items={[
            { label: "Indexed", value: status.indexed },
            { label: "Pending", value: status.pending },
            { label: "Failed or no image", value: status.failed_or_without_image },
          ]}
        />
        <IndexImagesPanel scope={scope} pending={status.pending} />
      </CardContent>
    </Card>
  )
}

export async function OverviewSection({ scope, basePath, guideHref }: SectionProps) {
  let integration: Integration | null
  let indexStatus: IndexStatus
  try {
    ;[integration, indexStatus] = await Promise.all([getIntegration(scope), getIndexStatus(scope)])
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <SectionHeading
          title="Overview"
          description="Connect your store so HaqPlus can read the catalog, check orders live, import order status and receive instant updates."
        />
        <Link href={guideHref} className={buttonVariants({ variant: "outline", size: "sm" })}>
          <BookOpen aria-hidden />
          Integration guide
        </Link>
      </div>
      {integration ? (
        <div className="grid gap-5 lg:grid-cols-2">
          <ConnectionCard integration={integration} basePath={basePath} />
          <ProductSyncCard scope={scope} integration={integration} />
          <OrdersFeedCard scope={scope} integration={integration} basePath={basePath} />
          <WebhookCard integration={integration} basePath={basePath} />
          <ImageIndexCard scope={scope} status={indexStatus} />
        </div>
      ) : (
        <NotConfigured basePath={basePath} what="Syncing, webhooks and the orders feed" />
      )}
      <PrivacyNote />
    </div>
  )
}
