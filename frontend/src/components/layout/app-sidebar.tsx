"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"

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

function NavGroup({ label, items }: { label: string; items: readonly NavItem[] }) {
  const pathname = usePathname()

  return (
    <SidebarGroup>
      <SidebarGroupLabel>{label}</SidebarGroupLabel>
      <SidebarMenu>
        {items.map(({ title, href, icon: Icon }) => (
          <SidebarMenuItem key={href}>
            <SidebarMenuButton
              isActive={pathname === href || pathname.startsWith(`${href}/`)}
              render={<Link href={href} />}
            >
              <Icon />
              <span>{title}</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        ))}
      </SidebarMenu>
    </SidebarGroup>
  )
}

export function AppSidebar({ footer }: { footer: ReactNode }) {
  return (
    <Sidebar>
      <SidebarHeader className="px-4 py-3 text-lg font-semibold">
        HaqPlus AI
      </SidebarHeader>
      <SidebarContent>
        <NavGroup label="Workspace" items={mainNav} />
        <NavGroup label="Settings" items={settingsNav} />
      </SidebarContent>
      <SidebarFooter>{footer}</SidebarFooter>
    </Sidebar>
  )
}
