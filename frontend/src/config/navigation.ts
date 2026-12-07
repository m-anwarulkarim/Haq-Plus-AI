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
  id: string
  title: string
  href: string
  icon: LucideIcon
}

export const mainNav: readonly NavItem[] = [
  { id: "dashboard", title: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { id: "orders", title: "Orders", href: "/orders", icon: ShoppingCart },
  { id: "products", title: "Products", href: "/products", icon: Package },
  { id: "categories", title: "Categories", href: "/categories", icon: FolderTree },
  { id: "analytics", title: "Analytics", href: "/analytics", icon: BarChart3 },
]

export const settingsNav: readonly NavItem[] = [
  { id: "integrations", title: "Integrations", href: "/settings/integrations", icon: Plug },
  { id: "widget", title: "Chat widget", href: "/settings/widget", icon: MessageSquare },
  { id: "guide", title: "Integration guide", href: "/settings/guide", icon: BookOpen },
]
