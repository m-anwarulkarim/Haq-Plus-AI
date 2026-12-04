"use client"

import { useState } from "react"
import { Pencil, Plus, Trash2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import {
  createVariantAction,
  deleteVariantAction,
  updateVariantAction,
  type VariantCreateInput,
} from "@/features/admin/catalog/actions/variant-actions"
import { NativeSelect } from "@/features/admin/shared/components/native-select"
import { ToneBadge } from "@/features/admin/shared/components/status-badges"
import { ConfirmDialog } from "@/features/integrations/components/confirm-dialog"
import { FormField } from "@/features/integrations/components/form-field"
import { RowsEditor } from "@/features/integrations/components/rows-editor"
import { useOutcome } from "@/features/integrations/components/use-outcome"
import type { Row } from "@/features/integrations/draft/shared"
import { StockBadge } from "@/features/products/components/stock-badge"
import { optionsLabel } from "@/features/products/components/variants-table"
import type { Variant } from "@/features/products/types"
import { formatMoney } from "@/lib/format"

type Editing = { mode: "create" } | { mode: "edit"; variant: Variant }

type FormState = {
  title: string
  sku: string
  price: string
  stock: string
  inStock: "" | "true" | "false"
  imageUrl: string
  active: boolean
  options: Row[]
}

function initialState(variant?: Variant): FormState {
  return {
    title: variant?.title ?? "",
    sku: variant?.sku ?? "",
    price: variant?.price ?? "",
    stock: variant?.stock_quantity === null || variant?.stock_quantity === undefined ? "" : String(variant.stock_quantity),
    inStock: variant?.in_stock === null || variant?.in_stock === undefined ? "" : variant.in_stock ? "true" : "false",
    imageUrl: variant?.image_url ?? "",
    active: variant?.is_active ?? true,
    options: [],
  }
}

const isManual = (variant: Variant) => variant.external_id.startsWith("manual-")

type VariantsManagerProps = { productId: string; variants: readonly Variant[]; currency: string; productPrice: string }

export function VariantsManager({ productId, variants, currency, productPrice }: VariantsManagerProps) {
  const [editing, setEditing] = useState<Editing | null>(null)
  const [form, setForm] = useState<FormState>(initialState())
  const [deleting, setDeleting] = useState<Variant | null>(null)
  const { pending, run } = useOutcome()

  function open(next: Editing) {
    setForm(initialState(next.mode === "edit" ? next.variant : undefined))
    setEditing(next)
  }

  function save() {
    if (!editing) return
    const shared = { price: form.price, stock_quantity: form.stock, in_stock: form.inStock, is_active: form.active }
    if (editing.mode === "edit") {
      run(() => updateVariantAction(productId, editing.variant.id, shared), (outcome) => outcome.ok && setEditing(null))
      return
    }
    const input: VariantCreateInput = {
      ...shared,
      title: form.title,
      sku: form.sku,
      image_url: form.imageUrl,
      options: form.options.map((row) => ({ label: row.key, value: row.value })),
    }
    run(() => createVariantAction(productId, input), (outcome) => outcome.ok && setEditing(null))
  }

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((current) => ({ ...current, [key]: value }))

  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold">Variants ({variants.length})</h2>
        <Button type="button" size="sm" variant="outline" onClick={() => open({ mode: "create" })}>
          <Plus aria-hidden />
          Add variant
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Variants synced from the store are overwritten by the next sync, and variants the store stops sending are removed. Manual variants are never touched by a sync.
      </p>
      {variants.length === 0 ? (
        <p className="text-sm text-muted-foreground">No variants.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Variant</TableHead>
                <TableHead>Options</TableHead>
                <TableHead>SKU</TableHead>
                <TableHead className="text-right">Price</TableHead>
                <TableHead>Availability</TableHead>
                <TableHead>Source</TableHead>
                <TableHead><span className="sr-only">Actions</span></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {variants.map((variant) => (
                <TableRow key={variant.id}>
                  <TableCell className="font-medium">{variant.title ?? variant.external_id}</TableCell>
                  <TableCell className="whitespace-normal text-xs">{optionsLabel(variant.options)}</TableCell>
                  <TableCell className="font-mono text-xs">{variant.sku ?? "-"}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatMoney(variant.price ?? productPrice, currency)}</TableCell>
                  <TableCell>
                    <StockBadge stockQuantity={variant.stock_quantity} inStock={variant.in_stock} />
                    {variant.is_active ? null : <p className="text-xs text-muted-foreground">Inactive</p>}
                  </TableCell>
                  <TableCell>
                    <ToneBadge tone={isManual(variant) ? "amber" : "neutral"}>{isManual(variant) ? "Manual" : "Synced"}</ToneBadge>
                  </TableCell>
                  <TableCell>
                    <div className="flex justify-end gap-1">
                      <Button type="button" variant="ghost" size="icon-sm" aria-label={`Edit ${variant.title ?? variant.external_id}`} onClick={() => open({ mode: "edit", variant })}>
                        <Pencil aria-hidden />
                      </Button>
                      <Button type="button" variant="ghost" size="icon-sm" aria-label={`Delete ${variant.title ?? variant.external_id}`} onClick={() => setDeleting(variant)}>
                        <Trash2 aria-hidden />
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <Dialog open={editing !== null} onOpenChange={(next) => !next && setEditing(null)}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{editing?.mode === "edit" ? "Edit variant" : "Add variant"}</DialogTitle>
            <DialogDescription>
              {editing?.mode === "edit"
                ? "Price, stock and availability can be changed. Title, SKU and options are fixed once created."
                : "Leave the price empty to sell it at the product price."}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 sm:grid-cols-2">
            {editing?.mode === "create" ? (
              <>
                <FormField id="variant-title" label="Title">
                  <Input id="variant-title" value={form.title} onChange={(event) => set("title", event.target.value)} autoComplete="off" />
                </FormField>
                <FormField id="variant-sku" label="SKU">
                  <Input id="variant-sku" value={form.sku} onChange={(event) => set("sku", event.target.value)} autoComplete="off" />
                </FormField>
              </>
            ) : null}
            <FormField id="variant-price" label="Price">
              <Input id="variant-price" inputMode="decimal" value={form.price} onChange={(event) => set("price", event.target.value)} placeholder={productPrice} autoComplete="off" />
            </FormField>
            <FormField id="variant-stock" label="Stock quantity">
              <Input id="variant-stock" inputMode="numeric" value={form.stock} onChange={(event) => set("stock", event.target.value)} placeholder="unknown" autoComplete="off" />
            </FormField>
            <FormField id="variant-in-stock" label="Availability">
              <NativeSelect id="variant-in-stock" value={form.inStock} onChange={(event) => set("inStock", event.target.value as FormState["inStock"])}>
                <option value="">Unknown</option>
                <option value="true">In stock</option>
                <option value="false">Out of stock</option>
              </NativeSelect>
            </FormField>
            <div className="flex items-center gap-2 self-end pb-1">
              <Switch id="variant-active" checked={form.active} onCheckedChange={(checked) => set("active", checked)} aria-label="Active" />
              <label htmlFor="variant-active" className="text-sm">Active</label>
            </div>
          </div>
          {editing?.mode === "create" ? (
            <>
              <FormField id="variant-image" label="Image URL">
                <Input id="variant-image" value={form.imageUrl} onChange={(event) => set("imageUrl", event.target.value)} placeholder="https://..." autoComplete="off" />
              </FormField>
              <div className="flex flex-col gap-1.5">
                <span className="text-sm font-medium">Options</span>
                <RowsEditor
                  idPrefix="new-variant-option"
                  rows={form.options}
                  onChange={(options) => set("options", options)}
                  keyLabel="Option name"
                  valueLabel="Option value"
                  keyPlaceholder="Size"
                  valuePlaceholder="M"
                  addLabel="Add option"
                  emptyText="No options."
                  max={10}
                />
              </div>
            </>
          ) : null}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setEditing(null)} disabled={pending}>Cancel</Button>
            <Button type="button" onClick={save} disabled={pending}>{pending ? "Saving..." : "Save variant"}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(next) => !next && setDeleting(null)}
        title="Delete this variant?"
        description={deleting && !isManual(deleting) ? "This variant comes from the store and will be recreated by the next sync unless the store stops sending it." : "The variant is removed from the product."}
        confirmLabel="Delete variant"
        pending={pending}
        onConfirm={() => deleting && run(() => deleteVariantAction(productId, deleting.id), () => setDeleting(null))}
      />
    </section>
  )
}

