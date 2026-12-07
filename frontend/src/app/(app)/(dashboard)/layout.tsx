import { ErrorState } from "@/components/shared/error-state"
import { AppSidebar } from "@/components/layout/app-sidebar"
import { PortalUpgradeGate } from "@/components/layout/portal-upgrade-gate"
import { UserMenu } from "@/components/layout/user-menu"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { getTenant } from "@/features/auth/api/get-tenant"
import { isOpenAccess } from "@/lib/access"
import { messageOrRethrow } from "@/lib/api-server"
import type { Tenant } from "@/features/auth/types"

function formatExpiryLabel(tenant: Tenant): string {
  if (tenant.is_subscription_expired) return "Expired"
  if (!tenant.subscription_expires_at) return "Active"
  const days = Math.ceil((new Date(tenant.subscription_expires_at).getTime() - Date.now()) / 86_400_000)
  return days <= 0 ? "Expired" : `${days}d left`
}

export default async function DashboardLayout({ children }: LayoutProps<"/">) {
  let tenant: Tenant
  const openAccess = await isOpenAccess()
  try {
    tenant = await getTenant()
  } catch (error) {
    return (
      <main className="mx-auto w-full max-w-xl p-6">
        <ErrorState description={messageOrRethrow(error)} />
      </main>
    )
  }

  return (
    <SidebarProvider>
      <AppSidebar
        allowedMenus={tenant.portal_menus}
        footer={<UserMenu tenant={tenant} openAccess={openAccess} />}
      />
      <SidebarInset>
        <header className="flex h-14 items-center justify-between gap-2 border-b px-4">
          <div className="flex items-center gap-2">
            <SidebarTrigger />
            <Separator orientation="vertical" className="h-4" />
            <span className="text-sm text-muted-foreground">{tenant.name}</span>
          </div>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
              tenant.is_subscription_expired
                ? "border-destructive/40 bg-destructive/10 text-destructive"
                : "border-amber-300 bg-amber-50 text-amber-950"
            }`}
          >
            {tenant.plan_name ?? "Enterprise AI"} • {formatExpiryLabel(tenant)}
          </span>
        </header>
        <main className="flex flex-1 flex-col gap-6 p-6">
          <PortalUpgradeGate tenant={tenant}>{children}</PortalUpgradeGate>
        </main>
      </SidebarInset>
    </SidebarProvider>
  )
}
