import { listKeys } from "@/features/admin/keys/api/key-queries"
import { CreateKeyForm } from "@/features/admin/keys/components/create-key-form"
import { KeysTable } from "@/features/admin/keys/components/keys-table"

export default async function TenantKeysPage({ params }: PageProps<"/admin/tenants/[id]/keys">) {
  const { id } = await params
  const keys = await listKeys(id)

  return (
    <div className="flex flex-col gap-5">
      <KeysTable keys={keys} />
      <div className="rounded-lg border bg-card p-4">
        <CreateKeyForm tenantId={id} />
        <p className="mt-3 text-xs text-muted-foreground">
          The secret key is shown once after creation and is never stored in readable form.
        </p>
      </div>
    </div>
  )
}
