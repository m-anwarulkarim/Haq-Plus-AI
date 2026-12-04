import {
  BarChart3,
  BookOpen,
  FolderTree,
  LayoutDashboard,
  MessageSquare,
  Package,
  Plug,
  ShoppingCart,
  type LucideIcon,
} from "lucide-react"

export type NavItem = {
  title: string
  href: string
  icon: LucideIcon
}

export const mainNav: readonly NavItem[] = [
  { title: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { title: "Orders", href: "/orders", icon: ShoppingCart },
  { title: "Products", href: "/products", icon: Package },
  { title: "Categories", href: "/categories", icon: FolderTree },
  { title: "Analytics", href: "/analytics", icon: BarChart3 },
]

export const settingsNav: readonly NavItem[] = [
  { title: "Integrations", href: "/settings/integrations", icon: Plug },
  { title: "Chat widget", href: "/settings/widget", icon: MessageSquare },
  { title: "Integration guide", href: "/settings/guide", icon: BookOpen },
]
