import Link from "next/link"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { EmptyPanel } from "@/features/admin/shared/components/empty-panel"
import { TenantStatusBadge, ToneBadge } from "@/features/admin/shared/components/status-badges"
import { CELL_CLASS, HEAD_CLASS, TableShell } from "@/features/admin/shared/components/table-shell"
import { RowActions } from "@/features/admin/tenants/components/row-actions"
import type { TenantListItem } from "@/features/admin/tenants/types"
import { formatDateTime } from "@/lib/format"

function IntegrationCell({ tenant }: { tenant: TenantListItem }) {
  if (!tenant.integration_configured) return <ToneBadge tone="neutral">Not connected</ToneBadge>
  return (
    <div className="flex flex-col gap-0.5">
      <ToneBadge tone="green">Connected</ToneBadge>
      <span className="text-xs text-muted-foreground">
        {tenant.last_sync_at ? `Synced ${formatDateTime(tenant.last_sync_at)}` : "Never synced"}
      </span>
    </div>
  )
}

export function TenantTable({ tenants, filtered }: { tenants: readonly TenantListItem[]; filtered: boolean }) {
  if (tenants.length === 0) {
    return filtered ? (
      <EmptyPanel title="No tenants match" description="Try a different search term or clear the filters." />
    ) : (
      <EmptyPanel
        title="No tenants yet"
        description="Create the first tenant to issue API keys and connect a store."
        action={{ label: "New tenant", href: "/admin/tenants/new" }}
      />
    )
  }

  return (
    <TableShell>
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/40">
            <TableHead className={HEAD_CLASS}>Tenant</TableHead>
            <TableHead className={HEAD_CLASS}>Status</TableHead>
            <TableHead className={`${HEAD_CLASS} text-right`}>Products</TableHead>
            <TableHead className={`${HEAD_CLASS} text-right`}>Orders</TableHead>
            <TableHead className={`${HEAD_CLASS} text-right`}>Chats</TableHead>
            <TableHead className={HEAD_CLASS}>Last order</TableHead>
            <TableHead className={HEAD_CLASS}>Store connection</TableHead>
            <TableHead className="w-10">
              <span className="sr-only">Actions</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {tenants.map((tenant) => (
            <TableRow key={tenant.id}>
              <TableCell className={CELL_CLASS}>
                <Link href={`/admin/tenants/${tenant.id}`} className="font-medium hover:underline">
                  {tenant.name}
                </Link>
                <p className="font-mono text-xs text-muted-foreground">{tenant.slug}</p>
              </TableCell>
              <TableCell className={CELL_CLASS}>
                <TenantStatusBadge active={tenant.is_active} />
              </TableCell>
              <TableCell className={`${CELL_CLASS} text-right tabular-nums`}>{tenant.products_count}</TableCell>
              <TableCell className={`${CELL_CLASS} text-right tabular-nums`}>{tenant.orders_count}</TableCell>
              <TableCell className={`${CELL_CLASS} text-right tabular-nums`}>{tenant.conversations_count}</TableCell>
              <TableCell className={`${CELL_CLASS} text-muted-foreground`}>
                {tenant.last_order_at ? formatDateTime(tenant.last_order_at) : "No orders"}
              </TableCell>
              <TableCell className={CELL_CLASS}>
                <IntegrationCell tenant={tenant} />
              </TableCell>
              <TableCell className={CELL_CLASS}>
                <RowActions
                  label={tenant.name}
                  actions={[
                    { label: "Overview", href: `/admin/tenants/${tenant.id}` },
                    { label: "Settings", href: `/admin/tenants/${tenant.id}/settings` },
                    { label: "API keys", href: `/admin/tenants/${tenant.id}/keys` },
                    { label: "Integration", href: `/admin/tenants/${tenant.id}/integration` },
                    { label: "Products", href: `/admin/tenants/${tenant.id}/products` },
                    { label: "Orders", href: `/admin/tenants/${tenant.id}/orders` },
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableShell>
  )
}
