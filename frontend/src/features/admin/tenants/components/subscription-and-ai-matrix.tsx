"use client"

import { useState, useTransition } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { saveTenantAiSubscriptionAction } from "@/features/admin/tenants/actions/tenant-actions"

const MERCHANT_AI_TOOLS: ReadonlyArray<{ key: string; label: string; desc: string }> = [
  { key: "photo_listing", label: "1. 1-Photo Product Listing + BG Clean", desc: "ONNX background removal + bilingual title, specs & SEO" },
  { key: "order_parser", label: "2. Paste-to-Order Smart Parser", desc: "Messy FB/WhatsApp Bangla text to structured order" },
  { key: "landing_copy", label: "3. Landing Page & 3 FB Boost Ad Copies", desc: "High-converting Bangla funnel copy + FAQs + ad copies" },
  { key: "order_risk", label: "4. COD Fake Order & Return Risk", desc: "Address & courier history risk badge + WhatsApp confirm" },
  { key: "recovery_pitch", label: "5. Incomplete Checkout Recovery Pitch", desc: "Personalized WhatsApp, SMS & moderator call script" },
  { key: "business_brief", label: "6. Daily AI Business Briefing", desc: "Executive Bangla daily store & inventory summary" },
  { key: "review_reply", label: "7. Smart Customer Review Reply", desc: "1-click empathetic/grateful Bangla review replies" },
  { key: "admin_copilot", label: "8. Floating Admin Store Manager Copilot", desc: "Slide-over Bangla store analytics & marketing assistant" },
]

const PORTAL_MENU_ITEMS: ReadonlyArray<{ id: string; label: string }> = [
  { id: "dashboard", label: "Dashboard" },
  { id: "orders", label: "Orders" },
  { id: "products", label: "Products" },
  { id: "categories", label: "Categories" },
  { id: "analytics", label: "Analytics" },
  { id: "integrations", label: "Integrations & Webhooks" },
  { id: "widget", label: "Chat Widget Appearance" },
  { id: "guide", label: "Integration Guide" },
]

type Props = {
  tenantId: string
  initialPlanName: string
  initialMonthlyFee: number
  initialExpiresAt: string | null
  initialAiFeatures: Record<string, boolean>
  initialPortalMenus: string[]
}

function toDateValue(iso: string | null): string {
  if (!iso) return ""
  try {
    return new Date(iso).toISOString().slice(0, 10)
  } catch {
    return ""
  }
}

export function SubscriptionAndAiMatrix({
  tenantId,
  initialPlanName,
  initialMonthlyFee,
  initialExpiresAt,
  initialAiFeatures,
  initialPortalMenus,
}: Props) {
  const [planName, setPlanName] = useState(initialPlanName || "Enterprise AI")
  const [monthlyFee, setMonthlyFee] = useState(String(initialMonthlyFee ?? 1490))
  const [expiresDate, setExpiresDate] = useState(toDateValue(initialExpiresAt))
  const [aiFeatures, setAiFeatures] = useState<Record<string, boolean>>(() => {
    const base: Record<string, boolean> = {}
    for (const item of MERCHANT_AI_TOOLS) {
      base[item.key] = initialAiFeatures?.[item.key] ?? true
    }
    return base
  })
  const [portalMenus, setPortalMenus] = useState<string[]>(
    initialPortalMenus?.length ? initialPortalMenus : PORTAL_MENU_ITEMS.map((m) => m.id),
  )
  const [pending, startTransition] = useTransition()

  function addDays(days: number) {
    const current = expiresDate ? new Date(`${expiresDate}T23:59:59Z`).getTime() : Date.now()
    const base = Number.isFinite(current) && current > Date.now() ? current : Date.now()
    const next = new Date(base + days * 86_400_000)
    setExpiresDate(next.toISOString().slice(0, 10))
  }

  function applyTierPreset(tier: "starter" | "growth" | "enterprise") {
    if (tier === "starter") {
      setPlanName("Starter AI Plan")
      setMonthlyFee("590")
      setPortalMenus(["dashboard", "products", "widget", "guide"])
      setAiFeatures({
        photo_listing: false,
        order_parser: true,
        landing_copy: false,
        order_risk: false,
        recovery_pitch: false,
        business_brief: false,
        review_reply: true,
        admin_copilot: false,
      })
    } else if (tier === "growth") {
      setPlanName("Growth AI Plan")
      setMonthlyFee("1190")
      setPortalMenus(["dashboard", "orders", "products", "categories", "integrations", "widget", "guide"])
      setAiFeatures({
        photo_listing: true,
        order_parser: true,
        landing_copy: true,
        order_risk: true,
        recovery_pitch: true,
        business_brief: false,
        review_reply: true,
        admin_copilot: false,
      })
    } else {
      setPlanName("Enterprise AI Plan")
      setMonthlyFee("1990")
      setPortalMenus(PORTAL_MENU_ITEMS.map((m) => m.id))
      const all: Record<string, boolean> = {}
      for (const item of MERCHANT_AI_TOOLS) all[item.key] = true
      setAiFeatures(all)
    }
  }

  function toggleMenu(id: string) {
    setPortalMenus((prev) => (prev.includes(id) ? prev.filter((m) => m !== id) : [...prev, id]))
  }

  function onSave() {
    startTransition(async () => {
      const iso = expiresDate ? new Date(`${expiresDate}T23:59:59Z`).toISOString() : null
      const res = await saveTenantAiSubscriptionAction(tenantId, {
        plan_name: planName,
        monthly_fee_bdt: Number(monthlyFee) || 0,
        subscription_expires_at: iso,
        merchant_ai_features: aiFeatures,
        portal_menus: portalMenus,
      })
      if (res.status === "error") {
        toast.error(res.message ?? "Could not save changes.")
        return
      }
      toast.success(res.message ?? "Saved.")
    })
  }

  return (
    <div className="flex max-w-3xl flex-col gap-5">
      {/* Quick Tier Presets */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium text-muted-foreground">Quick Paid Plan Presets:</span>
        <Button type="button" variant="outline" size="sm" onClick={() => applyTierPreset("starter")}>
          Starter AI (৳590)
        </Button>
        <Button type="button" variant="outline" size="sm" onClick={() => applyTierPreset("growth")}>
          Growth AI (৳1,190)
        </Button>
        <Button type="button" variant="outline" size="sm" onClick={() => applyTierPreset("enterprise")}>
          Enterprise AI (৳1,990)
        </Button>
      </div>

      {/* Plan, Fee & Expiry */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="flex flex-col gap-1">
          <label className="text-xs font-medium">AI Plan Name</label>
          <Input value={planName} onChange={(e) => setPlanName(e.target.value)} placeholder="Enterprise AI" />
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-xs font-medium">Monthly Fee (BDT)</label>
          <Input type="number" value={monthlyFee} onChange={(e) => setMonthlyFee(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-xs font-medium">Subscription Expiry (empty = Lifetime)</label>
          <Input type="date" value={expiresDate} onChange={(e) => setExpiresDate(e.target.value)} />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-muted-foreground">Extend expiry:</span>
        <Button type="button" variant="secondary" size="sm" onClick={() => addDays(30)}>+1 Month</Button>
        <Button type="button" variant="secondary" size="sm" onClick={() => addDays(60)}>+2 Months</Button>
        <Button type="button" variant="secondary" size="sm" onClick={() => addDays(180)}>+6 Months</Button>
        <Button type="button" variant="secondary" size="sm" onClick={() => addDays(365)}>+1 Year</Button>
        <Button type="button" variant="ghost" size="sm" onClick={() => setExpiresDate("")}>Set Lifetime</Button>
      </div>

      {/* Client Portal Menu Access */}
      <div className="flex flex-col gap-2 rounded-lg border p-4">
        <div>
          <h3 className="text-sm font-semibold">Client Portal Menu Access (Visible PRO Lock)</h3>
          <p className="text-xs text-muted-foreground">
            Tenants still see every menu in the sidebar, but unchecked menus display a PRO Upgrade Gate.
          </p>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {PORTAL_MENU_ITEMS.map((item) => (
            <label
              key={item.id}
              className="flex cursor-pointer items-center gap-2 rounded-md border p-2 text-xs font-medium"
            >
              <input
                type="checkbox"
                checked={portalMenus.includes(item.id)}
                onChange={() => toggleMenu(item.id)}
              />
              <span>{item.label}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Granular 8 Merchant AI Module Switches */}
      <div className="flex flex-col divide-y rounded-lg border">
        <div className="p-4">
          <h3 className="text-sm font-semibold">Granular Merchant Admin AI Switches (8 Tools)</h3>
          <p className="text-xs text-muted-foreground">
            Control exactly which AI capabilities this tenant&apos;s API key can execute.
          </p>
        </div>
        {MERCHANT_AI_TOOLS.map((tool) => (
          <div key={tool.key} className="flex items-center justify-between gap-4 px-4 py-3">
            <div className="flex flex-col gap-0.5">
              <span className="text-sm font-medium">{tool.label}</span>
              <span className="text-xs text-muted-foreground">{tool.desc}</span>
            </div>
            <Switch
              checked={aiFeatures[tool.key] ?? true}
              disabled={pending}
              onCheckedChange={(next) => setAiFeatures((prev) => ({ ...prev, [tool.key]: next }))}
            />
          </div>
        ))}
      </div>

      <div>
        <Button type="button" disabled={pending} onClick={onSave}>
          {pending ? "Saving..." : "Save Subscription, Menus & AI Switches"}
        </Button>
      </div>
    </div>
  )
}
