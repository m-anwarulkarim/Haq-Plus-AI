import Link from "next/link"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { StatTile } from "@/features/admin/shared/components/stat-tile"
import { TenantStatusBadge, ToneBadge } from "@/features/admin/shared/components/status-badges"
import type { TenantDetail } from "@/features/admin/tenants/types"
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge"
import { ORDER_STATUSES } from "@/features/orders/types"
import { describeInterval } from "@/features/integrations/format"
import { formatDateTime, formatMoney } from "@/lib/format"

const QUICK_LINKS = [
  { label: "Edit settings", segment: "settings", hint: "Name, status, assistant behaviour" },
  { label: "Manage API keys", segment: "keys", hint: "Issue, rotate or revoke keys" },
  { label: "Store integration", segment: "integration", hint: "Connection, mapping, webhooks, order feed" },
  { label: "Browse products", segment: "products", hint: "Catalog the assistant sells" },
] as const

function IntegrationHealthCard({ tenant }: { tenant: TenantDetail }) {
  const integration = tenant.integration
  const failedPushes = tenant.order_status_breakdown.failed ?? 0
  const integrationLink = `/admin/tenants/${tenant.id}/integration`

  return (
    <Card>
      <CardHeader>
        <CardTitle>Integration health</CardTitle>
        <CardDescription>
          <Link href={integrationLink} className="underline underline-offset-4">Open integration</Link>
        </CardDescription>
      </CardHeader>
      <CardContent>
        {integration ? (
          <KeyValueList
            items={[
              {
                label: "Product sync",
                value: integration.last_sync_error ? <ToneBadge tone="red">Failing</ToneBadge> : <ToneBadge tone="green">Healthy</ToneBadge>,
              },
              { label: "Last sync", value: integration.last_sync_at ? formatDateTime(integration.last_sync_at) : "Never" },
              { label: "Schedule", value: describeInterval(integration.sync_interval_minutes) },
              {
                label: "Last error",
                value: integration.last_sync_error ? <span className="text-destructive">{integration.last_sync_error}</span> : "None",
              },
              {
                label: "Webhook",
                value: <ToneBadge tone={integration.webhook_enabled ? "green" : "neutral"}>{integration.webhook_enabled ? "Enabled" : "Disabled"}</ToneBadge>,
              },
              {
                label: "Orders feed",
                value: !integration.orders_sync_url ? (
                  <ToneBadge tone="neutral">Not set up</ToneBadge>
                ) : integration.last_orders_sync_error ? (
                  <span className="text-destructive">{integration.last_orders_sync_error}</span>
                ) : (
                  `Last sync ${integration.last_orders_sync_at ? formatDateTime(integration.last_orders_sync_at) : "never"}`
                ),
              },
              {
                label: "Failed order pushes",
                value: failedPushes > 0 ? (
                  <Link href={`/admin/tenants/${tenant.id}/orders?status=failed`} className="font-medium text-destructive underline underline-offset-4">{failedPushes}</Link>
                ) : (
                  0
                ),
              },
            ]}
          />
        ) : (
          <p className="text-sm text-muted-foreground">No store connection yet.</p>
        )}
      </CardContent>
    </Card>
  )
}

function SalesList({ tenant }: { tenant: TenantDetail }) {
  if (tenant.sales_30d.length === 0) {
    return <p className="text-sm text-muted-foreground">No confirmed sales in the last 30 days.</p>
  }
  return (
    <ul className="flex flex-col gap-1">
      {tenant.sales_30d.map(({ currency, amount }) => (
        <li key={currency} className="text-2xl font-semibold tabular-nums">
          {formatMoney(amount, currency)}
        </li>
      ))}
    </ul>
  )
}

export function TenantOverview({ tenant }: { tenant: TenantDetail }) {
  const base = `/admin/tenants/${tenant.id}`

  return (
    <div className="flex flex-col gap-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Products" value={tenant.products_count} />
        <StatTile label="Orders" value={tenant.orders_count} hint={`${tenant.confirmed_orders_30d} confirmed in 30 days`} />
        <StatTile label="Conversations" value={tenant.conversations_count} />
        <StatTile
          label="API keys"
          value={`${tenant.keys.active}/${tenant.keys.total}`}
          hint={tenant.keys.last_used_at ? `Last used ${formatDateTime(tenant.keys.last_used_at)}` : "Never used"}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Sales, last 30 days</CardTitle>
            <CardDescription>Confirmed orders only.</CardDescription>
          </CardHeader>
          <CardContent>
            <SalesList tenant={tenant} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Order status</CardTitle>
            <CardDescription>All time, by status.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-2">
              {ORDER_STATUSES.map((status) => (
                <li key={status} className="flex items-center justify-between">
                  <OrderStatusBadge status={status} />
                  <span className="text-sm tabular-nums">{tenant.order_status_breakdown[status] ?? 0}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <IntegrationHealthCard tenant={tenant} />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Account</CardTitle>
          </CardHeader>
          <CardContent>
            <KeyValueList
              items={[
                { label: "Status", value: <TenantStatusBadge active={tenant.is_active} /> },
                { label: "Slug", value: <code className="font-mono text-xs">{tenant.slug}</code> },
                { label: "Contact", value: tenant.contact_email ?? "Not set" },
                {
                  label: "Chat",
                  value: <ToneBadge tone={tenant.chat_enabled ? "green" : "neutral"}>{tenant.chat_enabled ? "Enabled" : "Disabled"}</ToneBadge>,
                },
                {
                  label: "Image search",
                  value: <ToneBadge tone={tenant.image_search_enabled ? "green" : "neutral"}>{tenant.image_search_enabled ? "Enabled" : "Disabled"}</ToneBadge>,
                },
                {
                  label: "Store connection",
                  value: tenant.integration ? "Connected" : "Not connected",
                },
                { label: "Last order", value: tenant.last_order_at ? formatDateTime(tenant.last_order_at) : "No orders yet" },
                { label: "Created", value: formatDateTime(tenant.created_at) },
              ]}
            />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Quick links</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col divide-y">
              {QUICK_LINKS.map(({ label, segment, hint }) => (
                <li key={segment}>
                  <Link href={`${base}/${segment}`} className="flex flex-col gap-0.5 py-2.5 hover:text-primary">
                    <span className="text-sm font-medium">{label}</span>
                    <span className="text-xs text-muted-foreground">{hint}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
