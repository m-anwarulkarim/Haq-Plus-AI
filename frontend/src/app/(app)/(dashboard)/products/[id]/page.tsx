import Link from "next/link"
import { notFound } from "next/navigation"

import { ErrorState } from "@/components/shared/error-state"
import { PageHeader } from "@/components/shared/page-header"
import { buttonVariants } from "@/components/ui/button"
import { findProduct } from "@/features/products/api/get-products"
import { ProductDetail } from "@/features/products/components/product-detail"
import type { Product } from "@/features/products/types"
import { messageOrRethrow } from "@/lib/api-server"
import { isUuid } from "@/lib/uuid"

export default async function ProductPage({ params }: PageProps<"/products/[id]">) {
  const { id } = await params
  if (!isUuid(id)) notFound()

  let product: Product | null
  try {
    product = await findProduct(id)
  } catch (error) {
    return <ErrorState description={messageOrRethrow(error)} />
  }
  if (!product) notFound()

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader title={product.name} description={product.sku ? `SKU ${product.sku}` : "Product details"} />
        <Link href="/products" className={buttonVariants({ variant: "outline", size: "sm" })}>
          Back to products
        </Link>
      </div>
      <ProductDetail product={product} />
    </>
  )
}
