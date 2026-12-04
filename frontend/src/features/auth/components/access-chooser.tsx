import { ArrowRight, ShieldCheck, Store } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { enterAdminOpenAction } from "@/features/admin/auth/actions/admin-auth-actions"
import { openTenantAction } from "@/features/auth/actions/auth-actions"
import type { OpenTenant } from "@/lib/access"

function TenantRow({ tenant }: { tenant: OpenTenant }) {
  return (
    <li className="flex items-center justify-between gap-3 py-3">
      <div className="flex min-w-0 items-center gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
          <Store className="size-4" aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-medium">{tenant.name}</p>
          <p className="truncate font-mono text-xs text-muted-foreground">{tenant.slug}</p>
        </div>
        {tenant.is_active ? null : <Badge variant="destructive">Suspended</Badge>}
      </div>
      <form action={openTenantAction}>
        <input type="hidden" name="tenantId" value={tenant.id} />
        <Button type="submit" variant="outline" size="sm">
          Open dashboard
          <ArrowRight aria-hidden />
        </Button>
      </form>
    </li>
  )
}

export function AccessChooser({ tenants }: { tenants: readonly OpenTenant[] }) {
  return (
    <div className="flex flex-col gap-6">
      <Card className="border-slate-800 bg-slate-900 text-slate-50">
        <CardHeader>
          <div className="flex items-center gap-3">
            <span className="flex size-10 items-center justify-center rounded-lg bg-slate-800">
              <ShieldCheck className="size-5 text-sky-300" aria-hidden />
            </span>
            <div>
              <CardTitle className="text-base">Admin dashboard</CardTitle>
              <CardDescription className="text-slate-400">
                Manage every tenant, key, integration, product, order and conversation.
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <form action={enterAdminOpenAction}>
            <Button type="submit" variant="secondary">
              Enter admin dashboard
              <ArrowRight aria-hidden />
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Tenant accounts</CardTitle>
          <CardDescription>Open a store&apos;s own dashboard.</CardDescription>
        </CardHeader>
        <CardContent>
          {tenants.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              No tenants exist yet. Create the first one from the admin dashboard.
            </p>
          ) : (
            <ul className="divide-y">
              {tenants.map((tenant) => (
                <TenantRow key={tenant.id} tenant={tenant} />
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
