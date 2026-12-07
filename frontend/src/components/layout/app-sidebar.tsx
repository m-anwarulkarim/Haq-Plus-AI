"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Lock } from "lucide-react"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"
import { mainNav, settingsNav, type NavItem } from "@/config/navigation"

function NavGroup({
  label,
  items,
  allowedMenus,
}: {
  label: string
  items: readonly NavItem[]
  allowedMenus?: string[]
}) {
  const pathname = usePathname()

  return (
    <SidebarGroup>
      <SidebarGroupLabel>{label}</SidebarGroupLabel>
      <SidebarMenu>
        {items.map(({ id, title, href, icon: Icon }) => {
          const isLocked = Boolean(allowedMenus && allowedMenus.length > 0 && !allowedMenus.includes(id))
          return (
            <SidebarMenuItem key={href}>
              <SidebarMenuButton
                isActive={pathname === href || pathname.startsWith(`${href}/`)}
                render={<Link href={href} />}
              >
                <Icon />
                <span className="flex-1">{title}</span>
                {isLocked && (
                  <span className="inline-flex items-center gap-0.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">
                    <Lock className="size-2.5" /> PRO
                  </span>
                )}
              </SidebarMenuButton>
            </SidebarMenuItem>
          )
        })}
      </SidebarMenu>
    </SidebarGroup>
  )
}

export function AppSidebar({
  footer,
  allowedMenus,
}: {
  footer: ReactNode
  allowedMenus?: string[]
}) {
  return (
    <Sidebar>
      <SidebarHeader className="px-4 py-3 text-lg font-semibold">
        HaqPlus AI
      </SidebarHeader>
      <SidebarContent>
        <NavGroup label="Workspace" items={mainNav} allowedMenus={allowedMenus} />
        <NavGroup label="Settings" items={settingsNav} allowedMenus={allowedMenus} />
      </SidebarContent>
      <SidebarFooter>{footer}</SidebarFooter>
    </Sidebar>
  )
}
