import { ErrorState } from "@/components/shared/error-state"
import { AppSidebar } from "@/components/layout/app-sidebar"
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
      <AppSidebar footer={<UserMenu tenant={tenant} openAccess={openAccess} />} />
      <SidebarInset>
        <header className="flex h-14 items-center gap-2 border-b px-4">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <span className="text-sm text-muted-foreground">{tenant.name}</span>
        </header>
        <main className="flex flex-1 flex-col gap-6 p-6">{children}</main>
      </SidebarInset>
    </SidebarProvider>
  )
}
