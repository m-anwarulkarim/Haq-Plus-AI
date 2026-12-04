import type { Metadata } from "next"
import { Trash2 } from "lucide-react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { deleteProductAction, updateProductAction } from "@/features/admin/catalog/actions/product-actions"
import { getProduct } from "@/features/admin/catalog/api/product-queries"
import { VariantsManager } from "@/features/admin/catalog/components/variants-manager"
import { ProductForm } from "@/features/admin/catalog/components/product-form"
import { AdminPageHeader } from "@/features/admin/shared/components/admin-page-header"
import { ConfirmActionButton } from "@/features/admin/shared/components/confirm-action-button"
import { KeyValueList } from "@/features/admin/shared/components/key-value-list"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import { formatDateTime } from "@/lib/format"

export const metadata: Metadata = { title: "Product | Platform admin" }

export default async function AdminProductPage({ params }: PageProps<"/admin/products/[id]">) {
  const { id } = await params
  const product = await getProduct(id)
  const returnTo = `/admin/tenants/${product.tenant_id}/products`

  return (
    <>
      <AdminPageHeader
        title={product.name}
        badge={
          <ToneBadge tone={product.is_manual ? "amber" : "neutral"}>
            {product.is_manual ? "Manual" : "Store-synced"}
          </ToneBadge>
        }
        description={`Belongs to ${product.tenant_name}`}
        crumbs={[
          { label: "Products", href: "/admin/products" },
          { label: product.tenant_name, href: `/admin/tenants/${product.tenant_id}` },
          { label: product.name },
        ]}
        actions={
          <ConfirmActionButton
            variant="destructive"
            title={`Delete "${product.name}"?`}
            description="The product is removed from the catalog. Past orders keep their line items."
            confirmLabel="Delete product"
            action={deleteProductAction.bind(null, product.id, returnTo)}
          >
            <Trash2 aria-hidden />
            Delete
          </ConfirmActionButton>
        }
      />
      {product.is_manual ? null : (
        <Alert>
          <AlertDescription>
            This product comes from the store&apos;s API. The next sync overwrites any edits made here,
            and removes it if the store stops listing it.
          </AlertDescription>
        </Alert>
      )}
      <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
        <ProductForm
          action={updateProductAction.bind(null, product.id)}
          submitLabel="Save product"
          product={product}
        />
        <aside className="h-fit rounded-lg border bg-card p-4 lg:order-last">
          <KeyValueList
            items={[
              { label: "External ID", value: <code className="font-mono text-xs">{product.external_id}</code> },
              { label: "SKU", value: product.sku ?? "-" },
              { label: "Last synced", value: product.last_synced_at ? formatDateTime(product.last_synced_at) : "Never" },
              { label: "Image index", value: product.has_image_embedding ? "Indexed" : "Not indexed" },
              { label: "Created", value: formatDateTime(product.created_at) },
              { label: "Updated", value: formatDateTime(product.updated_at) },
            ]}
          />
        </aside>
      </div>
      <VariantsManager
        productId={product.id}
        variants={product.variants ?? []}
        currency={product.currency}
        productPrice={product.price}
      />
    </>
  )
}
