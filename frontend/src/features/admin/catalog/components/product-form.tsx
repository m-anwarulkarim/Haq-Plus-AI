"use client"

import { useActionState, useState } from "react"

import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { ProductThumb } from "@/features/admin/catalog/components/product-thumb"
import {
  DEFAULT_PRODUCT_CURRENCY,
  DESCRIPTION_MAX_LENGTH,
  BRAND_MAX_LENGTH,
  IMAGE_URL_MAX_LENGTH,
  NAME_MAX_LENGTH,
  SKU_MAX_LENGTH,
  type AdminProduct,
} from "@/features/admin/catalog/types"
import type { ActionResult } from "@/features/admin/shared/action-result"
import { IDLE_RESULT } from "@/features/admin/shared/action-result"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { SubmitButton } from "@/features/admin/shared/components/submit-button"
import { useActionFeedback } from "@/features/admin/shared/hooks/use-action-feedback"
import type { TenantRef } from "@/features/admin/shared/types"
import { describedBy, FormField } from "@/features/integrations/components/form-field"
import { RowsEditor } from "@/features/integrations/components/rows-editor"
import { rowsFromObject, type Row } from "@/features/integrations/draft/shared"

type ProductFormProps = {
  action: (previous: ActionResult, formData: FormData) => Promise<ActionResult>
  submitLabel: string
  product?: AdminProduct
  /** Create mode: tenants to choose from, with an optional preselection. */
  tenants?: readonly TenantRef[]
  defaultTenantId?: string
}

export function ProductForm({ action, submitLabel, product, tenants, defaultTenantId }: ProductFormProps) {
  const [state, formAction, pending] = useActionState(action, IDLE_RESULT)
  const [imageUrl, setImageUrl] = useState(product?.image_url ?? "")
  const [name, setName] = useState(product?.name ?? "")
  const [active, setActive] = useState(product?.is_active ?? true)
  const [attributes, setAttributes] = useState<Row[]>(() => rowsFromObject(product?.attributes, "attr"))
  const attributesJson = JSON.stringify(
    Object.fromEntries(attributes.filter((row) => row.key.trim() && row.value.trim()).map((row) => [row.key.trim(), row.value.trim()])),
  )
  useActionFeedback(state)
  const errors = state.fieldErrors ?? {}

  return (
    <form action={formAction} className="flex max-w-2xl flex-col gap-5" noValidate>
      {tenants ? (
        <FormField id="tenant_id" label="Tenant" error={errors.tenant_id}>
          <NativeSelect
            id="tenant_id"
            name="tenant_id"
            defaultValue={defaultTenantId ?? ""}
            required
            aria-invalid={Boolean(errors.tenant_id)}
          >
            <option value="" disabled>
              Choose a tenant
            </option>
            {tenants.map((tenant) => (
              <option key={tenant.id} value={tenant.id}>
                {tenant.name}
              </option>
            ))}
          </NativeSelect>
        </FormField>
      ) : null}
      <FormField id="name" label="Name" error={errors.name}>
        <Input
          id="name"
          name="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          maxLength={NAME_MAX_LENGTH}
          autoComplete="off"
          required
          aria-invalid={Boolean(errors.name)}
          aria-describedby={describedBy("name", false, Boolean(errors.name))}
        />
      </FormField>
      <FormField id="description" label="Description" error={errors.description}>
        <Textarea
          id="description"
          name="description"
          rows={4}
          maxLength={DESCRIPTION_MAX_LENGTH}
          defaultValue={product?.description ?? ""}
          aria-describedby={describedBy("description", false, Boolean(errors.description))}
        />
      </FormField>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField id="price" label="Price" error={errors.price}>
          <Input
            id="price"
            name="price"
            inputMode="decimal"
            defaultValue={product?.price ?? ""}
            placeholder="1200.00"
            autoComplete="off"
            required
            aria-invalid={Boolean(errors.price)}
            aria-describedby={describedBy("price", false, Boolean(errors.price))}
          />
        </FormField>
        <FormField id="currency" label="Currency" hint="3-letter code, e.g. BDT." error={errors.currency}>
          <Input
            id="currency"
            name="currency"
            defaultValue={product?.currency ?? DEFAULT_PRODUCT_CURRENCY}
            maxLength={3}
            autoComplete="off"
            className="uppercase"
            required
            aria-invalid={Boolean(errors.currency)}
            aria-describedby={describedBy("currency", true, Boolean(errors.currency))}
          />
        </FormField>
      </div>
      <FormField id="image_url" label="Image URL" error={errors.image_url}>
        <div className="flex items-start gap-3">
          <Input
            id="image_url"
            name="image_url"
            type="url"
            value={imageUrl}
            onChange={(event) => setImageUrl(event.target.value)}
            maxLength={IMAGE_URL_MAX_LENGTH}
            placeholder="https://..."
            autoComplete="off"
            aria-invalid={Boolean(errors.image_url)}
            aria-describedby={describedBy("image_url", false, Boolean(errors.image_url))}
          />
          <ProductThumb imageUrl={/^https?:\/\/\S+$/.test(imageUrl) ? imageUrl : null} name={name || "Product"} />
        </div>
      </FormField>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField id="sku" label="SKU" error={errors.sku}>
          <Input id="sku" name="sku" defaultValue={product?.sku ?? ""} maxLength={SKU_MAX_LENGTH} autoComplete="off" />
        </FormField>
        <FormField id="brand" label="Brand" error={errors.brand}>
          <Input id="brand" name="brand" defaultValue={product?.brand ?? ""} maxLength={BRAND_MAX_LENGTH} autoComplete="off" />
        </FormField>
        <FormField id="compare_at_price" label="Compare-at price" hint="The original price shown struck through." error={errors.compare_at_price}>
          <Input
            id="compare_at_price"
            name="compare_at_price"
            inputMode="decimal"
            defaultValue={product?.compare_at_price ?? ""}
            autoComplete="off"
            aria-invalid={Boolean(errors.compare_at_price)}
            aria-describedby={describedBy("compare_at_price", true, Boolean(errors.compare_at_price))}
          />
        </FormField>
        <FormField id="url" label="Product page URL" error={errors.url}>
          <Input id="url" name="url" type="url" defaultValue={product?.url ?? ""} placeholder="https://..." autoComplete="off" aria-invalid={Boolean(errors.url)} />
        </FormField>
        <FormField id="stock_quantity" label="Stock quantity" hint="Empty means unknown." error={errors.stock_quantity}>
          <Input
            id="stock_quantity"
            name="stock_quantity"
            inputMode="numeric"
            defaultValue={product?.stock_quantity ?? ""}
            autoComplete="off"
            aria-invalid={Boolean(errors.stock_quantity)}
            aria-describedby={describedBy("stock_quantity", true, Boolean(errors.stock_quantity))}
          />
        </FormField>
        <FormField id="in_stock" label="Availability" error={errors.in_stock}>
          <NativeSelect
            id="in_stock"
            name="in_stock"
            defaultValue={product?.in_stock === null || product?.in_stock === undefined ? "" : String(product.in_stock)}
          >
            <option value="">Unknown</option>
            <option value="true">In stock</option>
            <option value="false">Out of stock</option>
          </NativeSelect>
        </FormField>
      </div>
      <FormField id="tags" label="Tags" hint="Comma separated, up to 50 characters each." error={errors.tags}>
        <Input id="tags" name="tags" defaultValue={(product?.tags ?? []).join(", ")} autoComplete="off" aria-describedby={describedBy("tags", true, Boolean(errors.tags))} />
      </FormField>
      <div className="flex flex-col gap-2">
        <span className="text-sm font-medium">Attributes</span>
        <p className="text-xs text-muted-foreground">Free facts shown to the assistant, such as Fabric: Linen (max 30).</p>
        <input type="hidden" name="attributes_json" value={attributesJson} />
        <RowsEditor
          idPrefix="product-attribute"
          rows={attributes}
          onChange={setAttributes}
          keyLabel="Attribute label"
          valueLabel="Attribute value"
          keyPlaceholder="Fabric"
          valuePlaceholder="Linen"
          addLabel="Add attribute"
          emptyText="No attributes."
          max={30}
        />
        {errors.attributes ? <p role="alert" className="text-xs text-destructive">{errors.attributes}</p> : null}
      </div>
      <div className="flex items-center gap-3">
        <input type="hidden" name="is_active" value={active ? "on" : "off"} />
        <Switch id="is_active" aria-label="Active" checked={active} onCheckedChange={setActive} />
        <label htmlFor="is_active" className="text-sm font-medium">
          Active (visible to the assistant and storefront)
        </label>
      </div>
      <SubmitButton pending={pending} pendingLabel="Saving..." className="self-start">
        {submitLabel}
      </SubmitButton>
    </form>
  )
}
