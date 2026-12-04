import { ToneBadge } from "@/features/admin/shared/components/status-badges"

type StockBadgeProps = {
  stockQuantity?: number | null
  inStock?: boolean | null
}

/** In stock / out of stock / unknown, with the quantity when the store reports one. */
export function StockBadge({ stockQuantity, inStock }: StockBadgeProps) {
  if (inStock === false) return <ToneBadge tone="red">Out of stock</ToneBadge>
  if (inStock === true) {
    return <ToneBadge tone="green">{typeof stockQuantity === "number" ? `In stock (${stockQuantity})` : "In stock"}</ToneBadge>
  }
  if (typeof stockQuantity === "number") return <ToneBadge tone={stockQuantity > 0 ? "green" : "red"}>{stockQuantity}</ToneBadge>
  return <ToneBadge tone="neutral">Unknown</ToneBadge>
}
