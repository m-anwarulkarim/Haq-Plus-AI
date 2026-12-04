import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"

export default function AdminNotFound() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed bg-card p-16 text-center">
      <p className="text-lg font-semibold">Not found</p>
      <p className="max-w-md text-sm text-muted-foreground">
        This record does not exist any more. It may have been deleted, or the link is wrong.
      </p>
      <Link href="/admin" className={buttonVariants({ variant: "outline", size: "sm" })}>
        Back to overview
      </Link>
    </div>
  )
}
