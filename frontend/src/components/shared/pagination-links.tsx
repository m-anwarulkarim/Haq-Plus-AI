import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"

type PaginationLinksProps = {
  page: number
  hasNext: boolean
  hrefForPage: (page: number) => string
}

/** Server-rendered prev/next pager driven entirely by URL search params. */
export function PaginationLinks({ page, hasNext, hrefForPage }: PaginationLinksProps) {
  if (page <= 1 && !hasNext) return null

  return (
    <nav aria-label="Pagination" className="flex items-center justify-between">
      {page > 1 ? (
        <Link href={hrefForPage(page - 1)} className={buttonVariants({ variant: "outline", size: "sm" })}>
          Previous
        </Link>
      ) : (
        <span />
      )}
      <span className="text-sm text-muted-foreground">Page {page}</span>
      {hasNext ? (
        <Link href={hrefForPage(page + 1)} className={buttonVariants({ variant: "outline", size: "sm" })}>
          Next
        </Link>
      ) : (
        <span />
      )}
    </nav>
  )
}
