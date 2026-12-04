import Link from "next/link"

import { EmptyState } from "@/components/shared/empty-state"
import { Badge } from "@/components/ui/badge"
import type { Category } from "@/features/products/types"
import { cn } from "@/lib/utils"

type Node = { category: Category; depth: number }

/** Depth-first flattening so children render under their parent; orphans become roots. */
export function flattenCategories(categories: readonly Category[]): Node[] {
  const ids = new Set(categories.map((category) => category.id))
  const children = new Map<string | null, Category[]>()
  for (const category of categories) {
    const parent = category.parent_id && ids.has(category.parent_id) ? category.parent_id : null
    children.set(parent, [...(children.get(parent) ?? []), category])
  }
  const result: Node[] = []
  const seen = new Set<string>()
  const visit = (parent: string | null, depth: number) => {
    for (const category of (children.get(parent) ?? []).toSorted((a, b) => a.name.localeCompare(b.name))) {
      if (seen.has(category.id)) continue
      seen.add(category.id)
      result.push({ category, depth })
      visit(category.id, depth + 1)
    }
  }
  visit(null, 0)
  return result
}

export function CategoriesTree({ categories, productsHref }: { categories: readonly Category[]; productsHref: (id: string) => string }) {
  if (categories.length === 0) {
    return <EmptyState title="No categories yet" description="Categories appear after a sync or import that maps a categories path." />
  }
  return (
    <ul className="divide-y rounded-lg border bg-card">
      {flattenCategories(categories).map(({ category, depth }) => (
        <li key={category.id} className="flex items-center justify-between gap-3 px-4 py-2.5" style={{ paddingLeft: `${1 + depth * 1.5}rem` }}>
          <span className={cn("text-sm", depth === 0 && "font-medium")}>{category.name}</span>
          <Link href={productsHref(category.id)} className="no-underline" aria-label={`${category.product_count} products in ${category.name}`}>
            <Badge variant="secondary" className="tabular-nums hover:bg-secondary/70">{category.product_count} products</Badge>
          </Link>
        </li>
      ))}
    </ul>
  )
}
