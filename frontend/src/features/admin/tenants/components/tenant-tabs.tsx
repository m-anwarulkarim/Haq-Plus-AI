"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"

import { cn } from "@/lib/utils"

const TABS = [
  { label: "Overview", segment: "" },
  { label: "Settings", segment: "/settings" },
  { label: "API keys", segment: "/keys" },
  { label: "Integration", segment: "/integration" },
  { label: "Widget", segment: "/widget" },
  { label: "Products", segment: "/products" },
  { label: "Orders", segment: "/orders" },
  { label: "Conversations", segment: "/conversations" },
] as const

/** Link-based sub-navigation: every tab is its own route. */
export function TenantTabs({ tenantId }: { tenantId: string }) {
  const pathname = usePathname()
  const base = `/admin/tenants/${tenantId}`

  return (
    <nav aria-label="Tenant sections" className="-mb-px flex gap-1 overflow-x-auto border-b">
      {TABS.map(({ label, segment }) => {
        const href = `${base}${segment}`
        const active = segment === "" ? pathname === base : pathname === href || pathname.startsWith(`${href}/`)
        return (
          <Link
            key={label}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-ring",
              active
                ? "border-primary text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {label}
          </Link>
        )
      })}
    </nav>
  )
}
