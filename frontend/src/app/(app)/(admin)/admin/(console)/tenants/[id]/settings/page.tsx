import type { ReactNode } from "react"

import { getTenantDetail } from "@/features/admin/tenants/api/tenant-queries"
import { DangerZone } from "@/features/admin/tenants/components/danger-zone"
import { FeatureSwitches } from "@/features/admin/tenants/components/feature-switches"
import { InstructionsForm } from "@/features/admin/tenants/components/instructions-form"
import { ErasureCard, RetentionForm } from "@/features/admin/tenants/components/privacy-controls"
import { ProfileForm } from "@/features/admin/tenants/components/profile-form"
import { SubscriptionAndAiMatrix } from "@/features/admin/tenants/components/subscription-and-ai-matrix"

function Section({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4 rounded-lg border bg-card p-5">
      <div>
        <h2 className="text-sm font-semibold">{title}</h2>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      {children}
    </section>
  )
}

export default async function TenantSettingsPage({ params }: PageProps<"/admin/tenants/[id]/settings">) {
  const { id } = await params
  const tenant = await getTenantDetail(id)

  return (
    <div className="flex flex-col gap-5">
      <Section title="Details" description="Identity and internal contact information.">
        <ProfileForm tenant={tenant} />
      </Section>
      <Section title="Status and features" description="Changes apply immediately.">
        <FeatureSwitches
          tenantId={tenant.id}
          tenantName={tenant.name}
          initial={{
            is_active: tenant.is_active,
            chat_enabled: tenant.chat_enabled,
            image_search_enabled: tenant.image_search_enabled,
            live_call_enabled: tenant.live_call_enabled ?? true,
            web_push_enabled: tenant.web_push_enabled ?? true,
            merchant_ai_enabled: tenant.merchant_ai_enabled ?? true,
          }}
        />
      </Section>
      <Section
        title="Subscription plan, portal menu locks & granular AI features"
        description="Set paid AI plan tier, expiry date, visible PRO menu locks, and individual Merchant AI tool switches."
      >
        <SubscriptionAndAiMatrix
          tenantId={tenant.id}
          initialPlanName={tenant.plan_name ?? "Enterprise AI"}
          initialMonthlyFee={tenant.monthly_fee_bdt ?? 1490}
          initialExpiresAt={tenant.subscription_expires_at ?? null}
          initialAiFeatures={tenant.merchant_ai_features ?? {}}
          initialPortalMenus={tenant.portal_menus ?? []}
        />
      </Section>
      <Section title="Assistant behaviour" description="Per-tenant guidance appended to the assistant's prompt.">
        <InstructionsForm tenant={tenant} />
      </Section>
      <Section
        title="Privacy: customer data retention"
        description="How long order contact details (name, phone, email, shipping address) are kept. They are always encrypted at rest."
      >
        <RetentionForm tenant={tenant} />
      </Section>
      <Section title="Privacy: customer data erasure" description="Remove one customer's personal data on request.">
        <ErasureCard tenant={tenant} />
      </Section>
      <DangerZone tenant={tenant} />
    </div>
  )
}
