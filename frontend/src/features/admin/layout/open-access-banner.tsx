import { TriangleAlert } from "lucide-react"

import Link from "next/link"

/** Shown on every admin page while the platform runs without passwords. */
export function OpenAccessBanner() {
  return (
    <div
      role="status"
      className="flex flex-wrap items-center gap-x-2 gap-y-1 border-b border-amber-300 bg-amber-50 px-4 py-2 text-sm text-amber-950"
    >
      <TriangleAlert className="size-4 shrink-0" aria-hidden />
      <span className="font-medium">Open access is on.</span>
      <span>Anyone who can reach this site can administer every tenant.</span>
      <Link href="/admin/system" className="font-medium underline underline-offset-4">
        How to secure it
      </Link>
    </div>
  )
}
