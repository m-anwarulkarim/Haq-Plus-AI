import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { TenantStatusBadge } from "@/features/admin/shared/components/status-badges"
import { getTenantDetail } from "@/features/admin/tenants/api/tenant-queries"
import { OpenAsTenantButton } from "@/features/admin/tenants/components/open-as-tenant-button"
import { TenantTabs } from "@/features/admin/tenants/components/tenant-tabs"
import { isOpenAccess } from "@/lib/access"

export default async function TenantLayout({ children, params }: LayoutProps<"/admin/tenants/[id]">) {
  const { id } = await params
  const [tenant, openAccess] = await Promise.all([getTenantDetail(id), isOpenAccess()])

  return (
    <>
      <div className="flex flex-col gap-4">
        <AdminPageHeader
          title={tenant.name}
          badge={<TenantStatusBadge active={tenant.is_active} />}
          description={<span className="font-mono text-xs">{tenant.slug}</span>}
          crumbs={[{ label: "Tenants", href: "/admin/tenants" }, { label: tenant.name }]}
          actions={openAccess ? <OpenAsTenantButton tenantId={tenant.id} /> : null}
        />
        <TenantTabs tenantId={tenant.id} />
      </div>
      {children}
    </>
  )
}
