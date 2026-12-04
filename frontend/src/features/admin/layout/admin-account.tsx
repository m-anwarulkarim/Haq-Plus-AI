import { LogOut, Repeat } from "lucide-react"

import { Button } from "@/components/ui/button"
import { adminSignOutAction } from "@/features/admin/auth/actions/admin-auth-actions"

/** Sidebar footer: who is signed in and how to leave. */
export function AdminAccount({ openAccess }: { openAccess: boolean }) {
  return (
    <div className="flex items-center justify-between gap-2 px-2 py-1">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">Platform admin</p>
        <p className="truncate text-xs text-sidebar-foreground/60">
          {openAccess ? "Open access, no password" : "Signed in with admin secret"}
        </p>
      </div>
      <form action={adminSignOutAction}>
        <Button
          type="submit"
          variant="ghost"
          size="icon"
          aria-label={openAccess ? "Switch account" : "Sign out"}
          title={openAccess ? "Switch account" : "Sign out"}
          className="text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
        >
          {openAccess ? <Repeat aria-hidden /> : <LogOut aria-hidden />}
        </Button>
      </form>
    </div>
  )
}
