import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"

/** Shown by sections that need a saved store connection first. */
export function NotConfigured({ basePath, what }: { basePath: string; what: string }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-12 text-center">
      <p className="font-medium">No store connection yet</p>
      <p className="max-w-md text-sm text-muted-foreground">
        {what} needs a saved connection. Add your products and orders URLs first.
      </p>
      <Link href={`${basePath}/products`} className={buttonVariants({ variant: "outline", size: "sm" })}>
        Set up the connection
      </Link>
    </div>
  )
}
