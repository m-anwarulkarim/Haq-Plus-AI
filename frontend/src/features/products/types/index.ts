export type CategoryRef = { id: string; name: string }

export type Variant = {
  id: string
  external_id: string
  sku: string | null
  title: string | null
  price: string | null
  stock_quantity: number | null
  in_stock: boolean | null
  options: Record<string, unknown> | null
  image_url: string | null
  is_active: boolean
}

export type Product = {
  id: string
  external_id: string
  name: string
  description: string | null
  price: string
  currency: string
  image_url: string | null
  is_active: boolean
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

export type Category = {
  id: string
  external_id: string
  name: string
  parent_id: string | null
  product_count: number
}

export type ProductFilters = {
  query?: string
  category?: string
  inStock?: boolean
  minPrice?: string
  maxPrice?: string
}

export type SyncResult = {
  created: number
  updated: number
  skipped: number
  deactivated: number
}

export type SyncState = {
  status: "idle" | "success" | "error"
  message?: string
  /** Changes on every submit so identical outcomes still re-trigger toasts. */
  nonce?: number
}
