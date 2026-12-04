import type { JsonObject } from "@/features/integrations/types"
import {
  asObject,
  parsePositiveNumber,
  pickText,
  readFields,
  rowsFromObject,
  rowsToObject,
  type Converted,
  type FieldMeta,
  type Row,
} from "@/features/integrations/draft/shared"

export const PRODUCT_FIELD_KEYS = [
  "items_path", "id", "name", "price", "description", "image_url", "images", "sku", "brand", "url",
  "tags", "stock", "in_stock", "in_stock_true_values", "categories", "category_id", "category_name",
  "category_parent", "compare_at_price", "price_divisor", "currency", "default_currency", "updated_at",
] as const
export type ProductFieldKey = (typeof PRODUCT_FIELD_KEYS)[number]

export const VARIANT_FIELD_KEYS = [
  "path", "id", "sku", "title", "price", "stock", "in_stock", "image_url", "option_name", "option_value",
] as const
export type VariantFieldKey = (typeof VARIANT_FIELD_KEYS)[number]

export const CATEGORY_FEED_KEYS = ["items_path", "id", "name", "parent"] as const
export type CategoryFeedKey = (typeof CATEGORY_FEED_KEYS)[number]

export type OptionsMode = "rows" | "path"

export type ProductsMappingDraft = {
  fields: Record<ProductFieldKey, string>
  attributes: Row[]
  variants: {
    enabled: boolean
    fields: Record<VariantFieldKey, string>
    optionsMode: OptionsMode
    optionsPath: string
    optionRows: Row[]
  }
  categoryFeed: { enabled: boolean; fields: Record<CategoryFeedKey, string> }
}

export type FieldGroup = { title: string; description: string; fields: readonly FieldMeta[] }

export const PRODUCT_GROUPS: readonly FieldGroup[] = [
  {
    title: "Product list and identity",
    description: "Where the products are and how each one is identified. Defaults apply to empty fields.",
    fields: [
      { key: "items_path", label: "Items path", hint: "Path to the list of products. Leave empty when the response is the list itself.", placeholder: "data.items" },
      { key: "id", label: "ID", hint: "Stable unique id (string or number). Default: id.", placeholder: "product_id" },
      { key: "name", label: "Name", hint: "Product title, max 300 characters. Default: name.", placeholder: "title" },
      { key: "description", label: "Description", hint: "Default: description.", placeholder: "description" },
      { key: "sku", label: "SKU", hint: "Optional stock-keeping unit.", placeholder: "sku" },
      { key: "brand", label: "Brand", hint: "Optional.", placeholder: "brand" },
      { key: "url", label: "Product page URL", hint: "Optional link to the product on your shop (http/https).", placeholder: "link" },
      { key: "tags", label: "Tags", hint: "A list or a comma-separated string.", placeholder: "labels" },
      { key: "updated_at", label: "Updated at", hint: "ISO-8601 timestamp or epoch seconds/milliseconds.", placeholder: "modified" },
    ],
  },
  {
    title: "Pricing",
    description: "Prices accept numbers or text such as \"1,299.50\". Use the divisor when your feed sends cents.",
    fields: [
      { key: "price", label: "Price", hint: "Selling price. Default: price.", placeholder: "price_cents" },
      { key: "price_divisor", label: "Price divisor", hint: "Divide every price by this, e.g. 100 when prices are in cents.", placeholder: "100" },
      { key: "compare_at_price", label: "Compare-at price", hint: "The original \"was\" price, shown struck through.", placeholder: "list_price" },
      { key: "currency", label: "Currency path", hint: "Path to a 3-letter currency code.", placeholder: "currency" },
      { key: "default_currency", label: "Default currency", hint: "Used when no valid currency is found. Default: BDT.", placeholder: "BDT" },
    ],
  },
  {
    title: "Images",
    description: "The first valid http(s) image wins; the main image field is tried first.",
    fields: [
      { key: "image_url", label: "Main image", hint: "Default: image_url.", placeholder: "image_url" },
      { key: "images", label: "Image list", hint: "A list (or single value) of URLs or objects with url/src.", placeholder: "images[].url" },
    ],
  },
  {
    title: "Stock",
    description: "HaqPlus never invents stock: with neither field mapped, availability is shown as unknown.",
    fields: [
      { key: "stock", label: "Stock quantity", hint: "Integer quantity. Negative becomes 0.", placeholder: "inventory.available" },
      { key: "in_stock", label: "In-stock flag", hint: "Availability flag or status text. The explicit flag wins over the quantity.", placeholder: "inventory.status" },
      { key: "in_stock_true_values", label: "Values meaning \"in stock\"", hint: "Comma separated, case-insensitive. Default: true, 1, yes, instock, in_stock, available.", placeholder: "InStock, yes" },
    ],
  },
  {
    title: "Categories",
    description: "Point at a list of names, ids, or objects. With objects, set the paths inside each object.",
    fields: [
      { key: "categories", label: "Categories", hint: "A list of names/ids/objects or a comma-separated string.", placeholder: "collections" },
      { key: "category_id", label: "Category id (inside object)", hint: "Default: id.", placeholder: "id" },
      { key: "category_name", label: "Category name (inside object)", hint: "Default: name.", placeholder: "label" },
      { key: "category_parent", label: "Parent category (inside object)", hint: "Builds the category tree.", placeholder: "parent" },
    ],
  },
]

export const VARIANT_GROUPS: readonly FieldMeta[] = [
  { key: "path", label: "Variants path", hint: "From the product to its variant list. Required for variants.", placeholder: "options" },
  { key: "id", label: "Variant id", hint: "Falls back to SKU, title, then the option values.", placeholder: "id" },
  { key: "sku", label: "Variant SKU", hint: "", placeholder: "sku" },
  { key: "title", label: "Variant title", hint: "", placeholder: "title" },
  { key: "price", label: "Variant price", hint: "Absent means the same as the product price.", placeholder: "price_cents" },
  { key: "stock", label: "Variant stock", hint: "Same rules as product stock.", placeholder: "qty" },
  { key: "in_stock", label: "Variant in-stock flag", hint: "", placeholder: "available" },
  { key: "image_url", label: "Variant image", hint: "", placeholder: "image" },
]

export const CATEGORY_FEED_FIELDS: readonly FieldMeta[] = [
  { key: "items_path", label: "Items path", hint: "Where the category list is in the categories feed.", placeholder: "data" },
  { key: "id", label: "Category id", hint: "Default: id.", placeholder: "id" },
  { key: "name", label: "Category name", hint: "Default: name.", placeholder: "name" },
  { key: "parent", label: "Parent", hint: "Optional parent id for the tree.", placeholder: "parent_id" },
]

const ATTRIBUTE_LIMIT = 30

export function emptyProductsMapping(): ProductsMappingDraft {
  return productsMappingFromSaved(null)
}

export function productsMappingFromSaved(saved: JsonObject | null): ProductsMappingDraft {
  const source = asObject(saved)
  const fields = readFields(source, PRODUCT_FIELD_KEYS)
  const trueValues = source?.in_stock_true_values
  fields.in_stock_true_values = Array.isArray(trueValues) ? trueValues.map((value) => String(value)).join(", ") : ""

  const variants = asObject(source?.variants)
  const options = variants?.options
  const optionsObject = asObject(options)
  const feed = asObject(source?.category_feed)

  return {
    fields,
    attributes: rowsFromObject(source?.attributes, "attr"),
    variants: {
      enabled: variants !== null,
      fields: readFields(variants, VARIANT_FIELD_KEYS),
      optionsMode: typeof options === "string" ? "path" : "rows",
      optionsPath: typeof options === "string" ? options : "",
      optionRows: rowsFromObject(optionsObject, "opt"),
    },
    categoryFeed: { enabled: feed !== null, fields: readFields(feed, CATEGORY_FEED_KEYS) },
  }
}

function parseTrueValues(text: string): Array<string | boolean> {
  return text
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean)
    .map((part) => (part.toLowerCase() === "true" ? true : part.toLowerCase() === "false" ? false : part))
}

function variantsPayload(draft: ProductsMappingDraft["variants"]): Converted<JsonObject | null> {
  if (!draft.enabled) return { ok: true, value: null }
  if (!draft.fields.path.trim()) return { ok: false, error: "Variants: set the variants path, or turn variants off." }

  const payload: JsonObject = pickText(draft.fields, VARIANT_FIELD_KEYS)
  if (draft.optionsMode === "path") {
    if (draft.optionsPath.trim()) payload.options = draft.optionsPath.trim()
  } else {
    const rows = rowsToObject(draft.optionRows, "Variant options")
    if (!rows.ok) return rows
    if (Object.keys(rows.value).length > 0) payload.options = rows.value
  }
  return { ok: true, value: payload }
}

/** Builds the API `products_mapping`: empty values are omitted, never sent. */
export function productsMappingToPayload(draft: ProductsMappingDraft): Converted<JsonObject | null> {
  const payload: JsonObject = pickText(draft.fields, PRODUCT_FIELD_KEYS.filter(
    (key) => key !== "price_divisor" && key !== "in_stock_true_values",
  ))

  const divisor = parsePositiveNumber(draft.fields.price_divisor, "Price divisor")
  if (!divisor.ok) return divisor
  if (divisor.value !== null) payload.price_divisor = divisor.value

  const trueValues = parseTrueValues(draft.fields.in_stock_true_values)
  if (trueValues.length > 0) payload.in_stock_true_values = trueValues

  const currency = draft.fields.default_currency.trim()
  if (currency && !/^[A-Za-z]{3}$/.test(currency)) {
    return { ok: false, error: "Default currency must be a 3-letter code such as BDT." }
  }
  if (currency) payload.default_currency = currency.toUpperCase()

  const attributes = rowsToObject(draft.attributes, "Attributes")
  if (!attributes.ok) return attributes
  const count = Object.keys(attributes.value).length
  if (count > ATTRIBUTE_LIMIT) return { ok: false, error: `Attributes: at most ${ATTRIBUTE_LIMIT} rows.` }
  if (count > 0) payload.attributes = attributes.value

  const variants = variantsPayload(draft.variants)
  if (!variants.ok) return variants
  if (variants.value) payload.variants = variants.value

  if (draft.categoryFeed.enabled) {
    const feed = pickText(draft.categoryFeed.fields, CATEGORY_FEED_KEYS)
    if (Object.keys(feed).length > 0) payload.category_feed = feed
  }

  return { ok: true, value: Object.keys(payload).length > 0 ? payload : null }
}
