"use client"

import type { ReactNode } from "react"
import { usePathname } from "next/navigation"
import { CheckCircle2, Crown, Lock } from "lucide-react"

import { mainNav, settingsNav } from "@/config/navigation"
import type { Tenant } from "@/features/auth/types"

const ALL_ITEMS = [...mainNav, ...settingsNav]

const PAID_AI_TIERS = [
  {
    name: "Starter AI Plan",
    price: "৳590 / month",
    badge: "Starter",
    features: [
      "AI Storefront Chat Assistant",
      "Paste-to-Order & Smart Review Reply",
      "Catalog & Widget Setup",
    ],
  },
  {
    name: "Growth AI Plan",
    price: "৳1,190 / month",
    badge: "Most Popular",
    features: [
      "1-Photo Auto Product Listing + Background Cleanup",
      "Live Browser-to-Admin Voice Call + Web Push Wakeup",
      "Landing Copy, 3 FB Ads, COD Risk & Recovery Pitch",
      "Real-Time Webhooks & Order Push",
    ],
  },
  {
    name: "Enterprise AI Plan",
    price: "৳1,990 / month",
    badge: "Full Suite",
    features: [
      "All 12 AI & Voice Calling Modules Unlocked",
      "Full Analytics, Orders & Category Portal",
      "Daily AI Business Brief & Admin Store Copilot",
      "Priority Support & Multi-Key API Access",
    ],
  },
]

function menuIdForPath(pathname: string): string | null {
  for (const item of ALL_ITEMS) {
    if (pathname === item.href || pathname.startsWith(`${item.href}/`)) {
      return item.id
    }
  }
  return null
}

export function PortalUpgradeGate({
  tenant,
  children,
}: {
  tenant: Tenant
  children: ReactNode
}) {
  const pathname = usePathname()
  const expired = Boolean(tenant.is_subscription_expired)
  const currentMenu = menuIdForPath(pathname)
  const allowed = tenant.portal_menus
  const menuLocked = Boolean(
    currentMenu && allowed && allowed.length > 0 && !allowed.includes(currentMenu),
  )

  if (!expired && !menuLocked) {
    return <>{children}</>
  }

  const lockedTitle = ALL_ITEMS.find((i) => i.id === currentMenu)?.title ?? "Premium Module"

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-6 py-4">
      <div className="flex flex-col gap-2 rounded-2xl border bg-card p-6 shadow-xs">
        <div className="flex items-center gap-2 text-amber-600">
          {expired ? <Crown className="size-5" /> : <Lock className="size-5" />}
          <span className="text-xs font-bold uppercase tracking-wider">
            {expired ? "AI Subscription Renewal Required" : `Current Plan: ${tenant.plan_name ?? "Starter AI"}`}
          </span>
        </div>
        <h1 className="text-xl font-bold">
          {expired
            ? "আপনার AI ও কলিং সাবস্ক্রিপশনের মেয়াদ শেষ হয়েছে"
            : `“${lockedTitle}” আনলক করতে উচ্চতর AI প্ল্যানে আপগ্রেড করুন`}
        </h1>
        <p className="text-sm text-muted-foreground">
          {expired
            ? "আপনার API কী ও চ্যাট/কলিং সার্ভিস পুনরায় সচল করতে নিচের যেকোনো পেইড প্ল্যান রিনিউ করুন।"
            : "এই মেনুটি আপনার বর্তমান সাবস্ক্রিপশন টিয়ারে আনলক করা নেই। নিচের যেকোনো প্রো প্ল্যানে আপগ্রেড করলে সাথে সাথে সব ফিচার খুলে যাবে।"}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {PAID_AI_TIERS.map((tier) => (
          <div key={tier.name} className="flex flex-col justify-between gap-4 rounded-2xl border bg-card p-5">
            <div className="flex flex-col gap-2">
              <span className="w-fit rounded-full bg-secondary px-2.5 py-0.5 text-[11px] font-semibold">
                {tier.badge}
              </span>
              <h2 className="text-base font-bold">{tier.name}</h2>
              <div className="text-xl font-black text-primary">{tier.price}</div>
              <ul className="mt-2 flex flex-col gap-1.5 border-t pt-3 text-xs text-muted-foreground">
                {tier.features.map((f) => (
                  <li key={f} className="flex items-start gap-1.5">
                    <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-emerald-600" />
                    <span>{f}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-xl bg-muted p-2.5 text-center text-xs font-medium">
              প্ল্যান সক্রিয় করতে সাপোর্ট / অ্যাডমিনে যোগাযোগ করুন
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
