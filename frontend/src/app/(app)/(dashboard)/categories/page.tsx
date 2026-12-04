import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { getCategories } from "@/features/products/api/get-products"
import { CategoriesTree } from "@/features/products/components/categories-tree"
import type { Category } from "@/features/products/types"
import { messageOrRethrow } from "@/lib/api-server"

export default async function CategoriesPage() {
  let categories: Category[]
  try {
    categories = await getCategories()
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }

  return (
    <>
      <PageHeader title="Categories" description="How your catalog is organised, with product counts." />
      <CategoriesTree categories={categories} productsHref={(id) => `/products?category=${encodeURIComponent(id)}`} />
    </>
  )
}
