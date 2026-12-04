"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"

import { cn } from "@/lib/utils"

const SECTIONS = [
  { label: "Overview", segment: "" },
  { label: "Connection and products", segment: "/products" },
  { label: "Orders feed", segment: "/orders" },
  { label: "Webhooks", segment: "/webhooks" },
  { label: "File import", segment: "/import" },
  { label: "Sync history", segment: "/history" },
] as const

/** Link-based sub-navigation shared by the tenant and admin integration areas. */
export function IntegrationSubnav({ basePath }: { basePath: string }) {
  const pathname = usePathname()
  return (
    <nav aria-label="Integration sections" className="flex gap-1 overflow-x-auto border-b">
      {SECTIONS.map(({ label, segment }) => {
        const href = `${basePath}${segment}`
        const active = segment === "" ? pathname === basePath : pathname === href || pathname.startsWith(`${href}/`)
        return (
          <Link
            key={label}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-ring",
              active ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {label}
          </Link>
        )
      })}
    </nav>
  )
}
