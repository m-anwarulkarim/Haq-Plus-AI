import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"

export default function OrderNotFound() {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-12 text-center">
      <p className="font-medium">Order not found</p>
      <Link href="/orders" className={buttonVariants({ variant: "outline", size: "sm" })}>Back to orders</Link>
    </div>
  )
}
