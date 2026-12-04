import Link from "next/link"
import { LogOut, Repeat } from "lucide-react"

import { Button, buttonVariants } from "@/components/ui/button"
import { logoutAction } from "@/features/auth/actions/auth-actions"
import type { Tenant } from "@/features/auth/types"

type UserMenuProps = {
  tenant: Tenant
  /** Open-access mode lets the user hop back to the account chooser. */
  openAccess: boolean
}

export function UserMenu({ tenant, openAccess }: UserMenuProps) {
  return (
    <div className="flex items-center justify-between gap-2 px-2 py-1">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{tenant.name}</p>
        <p className="truncate text-xs text-muted-foreground">{tenant.slug}</p>
      </div>
      <div className="flex items-center">
        {openAccess ? (
          <Link
            href="/login"
            aria-label="Switch account"
            title="Switch account"
            className={buttonVariants({ variant: "ghost", size: "icon" })}
          >
            <Repeat aria-hidden />
          </Link>
        ) : null}
        <form action={logoutAction}>
          <Button type="submit" variant="ghost" size="icon" aria-label="Log out" title="Log out">
            <LogOut aria-hidden />
          </Button>
        </form>
      </div>
    </div>
  )
}
