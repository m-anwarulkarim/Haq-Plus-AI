export type Page<T> = {
  items: T[]
  total: number
  page: number
  page_size: number
}

export type TenantRef = {
  id: string
  name: string
}

export type CurrencyAmount = {
  currency: string
  amount: string
}

export const DEFAULT_PAGE_SIZE = 20
