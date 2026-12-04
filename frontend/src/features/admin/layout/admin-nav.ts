import {
  Activity,
  BookOpen,
  Building2,
  FolderTree,
  LayoutDashboard,
  MessageSquare,
  Package,
  ScrollText,
  ShoppingCart,
  type LucideIcon,
} from "lucide-react"

export type AdminNavItem = {
  title: string
  href: string
  icon: LucideIcon
  /** Exact match only (the overview must not stay active on every sub-route). */
  exact?: boolean
}

export type AdminNavGroup = {
  label: string
  items: readonly AdminNavItem[]
}

export const adminNav: readonly AdminNavGroup[] = [
  {
    label: "Platform",
    items: [
      { title: "Overview", href: "/admin", icon: LayoutDashboard, exact: true },
      { title: "Tenants", href: "/admin/tenants", icon: Building2 },
    ],
  },
  {
    label: "Data",
    items: [
      { title: "Products", href: "/admin/products", icon: Package },
      { title: "Categories", href: "/admin/categories", icon: FolderTree },
      { title: "Orders", href: "/admin/orders", icon: ShoppingCart },
      { title: "Conversations", href: "/admin/conversations", icon: MessageSquare },
    ],
  },
  {
    label: "Operations",
    items: [
      { title: "Audit log", href: "/admin/audit", icon: ScrollText },
      { title: "System", href: "/admin/system", icon: Activity },
      { title: "Integration guide", href: "/admin/guide", icon: BookOpen },
    ],
  },
]
