"use server"

import { revalidatePath } from "next/cache"
import { z } from "zod"

import { adminApi } from "@/lib/admin-api"
import { ApiRequestError } from "@/lib/http"
import { requireUuid } from "@/lib/uuid"
import type { Outcome } from "@/features/integrations/types"

const PRICE_PATTERN = /^\d+(\.\d{1,2})?$/
const MAX_STOCK = 2_000_000_000

const optionalPrice = z
  .string()
  .trim()
  .refine((value) => value === "" || PRICE_PATTERN.test(value), "Enter a price like 1200 or 1200.50.")
const optionalStock = z
  .string()
  .trim()
  .refine((value) => value === "" || (/^\d+$/.test(value) && Number(value) <= MAX_STOCK), "Stock must be a whole number of 0 or more.")
const availability = z.enum(["", "true", "false"])

const updateSchema = z.object({
  price: optionalPrice,
  stock_quantity: optionalStock,
  in_stock: availability,
  is_active: z.boolean(),
})

const createSchema = updateSchema.extend({
  title: z.string().trim().max(300, "Title is too long."),
  sku: z.string().trim().max(100, "SKU is too long."),
  image_url: z
    .string()
    .trim()
    .max(1000, "Image URL is too long.")
    .refine((value) => value === "" || /^https?:\/\/\S+$/.test(value), "Use a full http:// or https:// URL."),
  options: z.array(z.object({ label: z.string().trim().max(100), value: z.string().trim().max(100) })).max(10, "At most 10 options."),
})

export type VariantUpdateInput = z.input<typeof updateSchema>
export type VariantCreateInput = z.input<typeof createSchema>

function numbers(data: VariantUpdateInput) {
  return {
    price: data.price.trim() === "" ? null : data.price.trim(),
    stock_quantity: data.stock_quantity.trim() === "" ? null : Number(data.stock_quantity),
    in_stock: data.in_stock === "" ? null : data.in_stock === "true",
    is_active: data.is_active,
  }
}

function invalid(error: z.ZodError): Outcome<never> {
  return { ok: false, status: 422, message: error.issues[0]?.message ?? "Check the variant fields." }
}

async function guarded(task: () => Promise<string>): Promise<Outcome> {
  try {
    const message = await task()
    revalidatePath("/admin", "layout")
    return { ok: true, message, data: undefined }
  } catch (error) {
    if (error instanceof ApiRequestError) return { ok: false, status: error.status, message: error.message }
    throw error
  }
}

export async function createVariantAction(productId: string, input: VariantCreateInput): Promise<Outcome> {
  const parsed = createSchema.safeParse(input)
  if (!parsed.success) return invalid(parsed.error)
  const { options, title, sku, image_url, ...rest } = parsed.data
  const optionPairs = options.filter((option) => option.label && option.value)
  return guarded(async () => {
    await adminApi(`/admin/products/${requireUuid(productId)}/variants`, {
      method: "POST",
      body: {
        ...numbers(rest),
        title: title || null,
        sku: sku || null,
        image_url: image_url || null,
        options: optionPairs.length > 0 ? Object.fromEntries(optionPairs.map((option) => [option.label, option.value])) : null,
      },
    })
    return "Variant added."
  })
}

export async function updateVariantAction(productId: string, variantId: string, input: VariantUpdateInput): Promise<Outcome> {
  const parsed = updateSchema.safeParse(input)
  if (!parsed.success) return invalid(parsed.error)
  return guarded(async () => {
    await adminApi(`/admin/products/${requireUuid(productId)}/variants/${requireUuid(variantId)}`, {
      method: "PATCH",
      body: numbers(parsed.data),
    })
    return "Variant saved."
  })
}

export async function deleteVariantAction(productId: string, variantId: string): Promise<Outcome> {
  return guarded(async () => {
    await adminApi(`/admin/products/${requireUuid(productId)}/variants/${requireUuid(variantId)}`, { method: "DELETE" })
    return "Variant deleted."
  })
}
