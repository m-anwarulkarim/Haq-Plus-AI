"use server"

import { z } from "zod"

import { adminApi } from "@/lib/admin-api"
import { requireUuid } from "@/lib/uuid"
import { failure, runAction } from "@/features/admin/shared/server/run-action"
import type { ActionResult } from "@/features/admin/shared/action-result"
import {
  ATTRIBUTE_VALUE_MAX_LENGTH,
  BRAND_MAX_LENGTH,
  DESCRIPTION_MAX_LENGTH,
  IMAGE_URL_MAX_LENGTH,
  NAME_MAX_LENGTH,
  SKU_MAX_LENGTH,
  TAG_MAX_LENGTH,
  type AdminProduct,
} from "@/features/admin/catalog/types"

const MAX_STOCK = 2_000_000_000
const MAX_ATTRIBUTES = 30
const PRICE_PATTERN = /^\d+(\.\d{1,2})?$/
const HTTP_URL = /^https?:\/\/\S+$/

const productSchema = z.object({
  name: z.string().trim().min(1, "Name is required.").max(NAME_MAX_LENGTH, "Name is too long."),
  description: z.string().trim().max(DESCRIPTION_MAX_LENGTH, "Description is too long."),
  price: z
    .string()
    .trim()
    .regex(PRICE_PATTERN, "Enter a price like 1200 or 1200.50."),
  currency: z
    .string()
    .trim()
    .regex(/^[A-Za-z]{3}$/, "Use a 3-letter currency code such as BDT."),
  image_url: z
    .string()
    .trim()
    .max(IMAGE_URL_MAX_LENGTH, "URL is too long.")
    .refine((value) => value === "" || HTTP_URL.test(value), "Use a full http:// or https:// URL."),
  sku: z.string().trim().max(SKU_MAX_LENGTH, "SKU is too long."),
  brand: z.string().trim().max(BRAND_MAX_LENGTH, "Brand is too long."),
  url: z
    .string()
    .trim()
    .max(IMAGE_URL_MAX_LENGTH, "URL is too long.")
    .refine((value) => value === "" || HTTP_URL.test(value), "Use a full http:// or https:// URL."),
  compare_at_price: z
    .string()
    .trim()
    .refine((value) => value === "" || PRICE_PATTERN.test(value), "Enter a price like 1500 or 1500.00."),
  stock_quantity: z
    .string()
    .trim()
    .refine((value) => value === "" || (/^\d+$/.test(value) && Number(value) <= MAX_STOCK), "Enter a whole number of 0 or more."),
  in_stock: z.enum(["", "true", "false"], "Choose availability."),
  tags: z.string().max(2000, "Too many tags."),
  attributes_json: z.string().max(20000),
})

type Attributes = Record<string, string>

function parseTags(text: string): { tags: string[] } | { error: string } {
  const tags = text.split(",").map((tag) => tag.trim()).filter(Boolean)
  return tags.some((tag) => tag.length > TAG_MAX_LENGTH)
    ? { error: `Each tag can be up to ${TAG_MAX_LENGTH} characters.` }
    : { tags: [...new Set(tags)] }
}

function parseAttributes(text: string): { attributes: Attributes | null } | { error: string } {
  let raw: unknown
  try {
    raw = text ? JSON.parse(text) : {}
  } catch {
    return { error: "Attributes are malformed. Reload the page and try again." }
  }
  const parsed = z.record(z.string().min(1).max(100), z.string().max(ATTRIBUTE_VALUE_MAX_LENGTH)).safeParse(raw)
  if (!parsed.success) return { error: `Attribute labels and values must be text (values up to ${ATTRIBUTE_VALUE_MAX_LENGTH} characters).` }
  const entries = Object.entries(parsed.data).filter(([, value]) => value.trim() !== "")
  if (entries.length > MAX_ATTRIBUTES) return { error: `At most ${MAX_ATTRIBUTES} attributes.` }
  return { attributes: entries.length > 0 ? Object.fromEntries(entries) : null }
}

function parseProduct(formData: FormData) {
  const text = (key: string) => String(formData.get(key) ?? "")
  const parsed = productSchema.safeParse({
    name: text("name"),
    description: text("description"),
    price: text("price"),
    currency: text("currency"),
    image_url: text("image_url"),
    sku: text("sku"),
    brand: text("brand"),
    url: text("url"),
    compare_at_price: text("compare_at_price"),
    stock_quantity: text("stock_quantity"),
    in_stock: text("in_stock"),
    tags: text("tags"),
    attributes_json: text("attributes_json"),
  })
  const errors: Record<string, string> = {}
  if (!parsed.success) {
    for (const issue of parsed.error.issues) errors[String(issue.path[0])] ??= issue.message
  }
  const tags = parsed.success ? parseTags(parsed.data.tags) : { tags: [] }
  if ("error" in tags) errors.tags = tags.error
  const attributes = parsed.success ? parseAttributes(parsed.data.attributes_json) : { attributes: null }
  if ("error" in attributes) errors.attributes = attributes.error
  if (!parsed.success || "error" in tags || "error" in attributes) {
    return { ok: false as const, result: failure("Please fix the highlighted fields.", errors) }
  }

  const { description, image_url, currency, sku, brand, url, compare_at_price, stock_quantity, in_stock } = parsed.data
  const core = { name: parsed.data.name, price: parsed.data.price }
  return {
    ok: true as const,
    body: {
      ...core,
      currency: currency.toUpperCase(),
      description: description || null,
      image_url: image_url || null,
      sku: sku || null,
      brand: brand || null,
      url: url || null,
      compare_at_price: compare_at_price || null,
      stock_quantity: stock_quantity === "" ? null : Number(stock_quantity),
      in_stock: in_stock === "" ? null : in_stock === "true",
      tags: tags.tags,
      attributes: attributes.attributes,
      is_active: formData.get("is_active") === "on",
    },
  }
}

export async function createProductAction(
  _previous: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const tenantId = z.uuid("Choose a tenant.").safeParse(formData.get("tenant_id"))
  const parsed = parseProduct(formData)
  if (!tenantId.success) {
    return failure("Please fix the highlighted fields.", {
      ...(parsed.ok ? {} : (parsed.result.fieldErrors ?? {})),
      tenant_id: "Choose a tenant.",
    })
  }
  if (!parsed.ok) return parsed.result

  return runAction(async () => {
    const product = await adminApi<AdminProduct>(`/admin/tenants/${tenantId.data}/products`, {
      method: "POST",
      body: parsed.body,
    })
    return { message: `Product "${product.name}" created.`, redirectTo: `/admin/products/${product.id}` }
  })
}

export async function updateProductAction(
  productId: string,
  _previous: ActionResult,
  formData: FormData,
): Promise<ActionResult> {
  const parsed = parseProduct(formData)
  if (!parsed.ok) return parsed.result

  return runAction(async () => {
    await adminApi(`/admin/products/${requireUuid(productId)}`, { method: "PATCH", body: parsed.body })
    return { message: "Product saved." }
  })
}

export async function deleteProductAction(productId: string, returnTo: string): Promise<ActionResult> {
  return runAction(async () => {
    await adminApi(`/admin/products/${requireUuid(productId)}`, { method: "DELETE" })
    const target = returnTo.startsWith("/admin/") ? returnTo : "/admin/products"
    return { message: "Product deleted.", redirectTo: target }
  })
}
