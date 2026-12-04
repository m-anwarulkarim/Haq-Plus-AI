import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"

export default function ProductNotFound() {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-12 text-center">
      <p className="font-medium">Product not found</p>
      <p className="text-sm text-muted-foreground">It may have been removed, or it is not among the first 2,000 products.</p>
      <Link href="/products" className={buttonVariants({ variant: "outline", size: "sm" })}>Back to products</Link>
    </div>
  )
}
