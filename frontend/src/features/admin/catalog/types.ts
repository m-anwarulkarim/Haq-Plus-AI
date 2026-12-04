import type { CategoryRef, Variant } from "@/features/products/types"

export type AdminProduct = {
  id: string
  tenant_id: string
  tenant_name: string
  external_id: string
  is_manual: boolean
  name: string
  description: string | null
  price: string
  currency: string
  image_url: string | null
  has_image_embedding: boolean
  is_active: boolean
  created_at: string
  updated_at: string
  sku?: string | null
  brand?: string | null
  url?: string | null
  compare_at_price?: string | null
  stock_quantity?: number | null
  in_stock?: boolean | null
  tags?: string[]
  attributes?: Record<string, unknown> | null
  source_updated_at?: string | null
  last_synced_at?: string | null
  categories?: CategoryRef[]
  variants?: Variant[]
}

export const ACTIVE_FILTERS = ["all", "active", "inactive"] as const
export type ActiveFilter = (typeof ACTIVE_FILTERS)[number]

export const NAME_MAX_LENGTH = 300
export const DESCRIPTION_MAX_LENGTH = 5000
export const IMAGE_URL_MAX_LENGTH = 1000
export const DEFAULT_PRODUCT_CURRENCY = "BDT"
export const SKU_MAX_LENGTH = 100
export const BRAND_MAX_LENGTH = 200
export const TAG_MAX_LENGTH = 50
export const ATTRIBUTE_VALUE_MAX_LENGTH = 300

export type ProductListFilters = {
  category?: string
  inStock?: boolean
  minPrice?: string
  maxPrice?: string
}
