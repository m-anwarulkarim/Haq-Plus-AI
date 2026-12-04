import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar"
import { AdminAccount } from "@/features/admin/layout/admin-account"
import { AdminSidebar } from "@/features/admin/layout/admin-sidebar"
import { OpenAccessBanner } from "@/features/admin/layout/open-access-banner"
import { isOpenAccess } from "@/lib/access"

export default async function AdminConsoleLayout({ children }: LayoutProps<"/admin">) {
  const openAccess = await isOpenAccess()

  return (
    <SidebarProvider className="admin-shell">
      <AdminSidebar footer={<AdminAccount openAccess={openAccess} />} />
      <SidebarInset>
        {openAccess ? <OpenAccessBanner /> : null}
        <header className="flex h-12 items-center gap-2 border-b bg-card px-4">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <Badge variant="secondary" className="gap-1">
            Platform admin
          </Badge>
          <span className="text-xs text-muted-foreground">Cross-tenant control panel</span>
        </header>
        <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-5 p-4 md:p-6">
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  )
}
