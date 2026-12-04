import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"
import { cn } from "@/lib/utils"

type AdminPaginationProps = {
  page: number
  pageSize: number
  total: number
  hrefForPage: (page: number) => string
}

const WINDOW = 2

function visiblePages(page: number, totalPages: number): number[] {
  const first = Math.max(1, page - WINDOW)
  const last = Math.min(totalPages, page + WINDOW)
  return Array.from({ length: last - first + 1 }, (_, index) => first + index)
}

/** Server-rendered pager with a result range; driven by URL search params. */
export function AdminPagination({ page, pageSize, total, hrefForPage }: AdminPaginationProps) {
  if (total === 0) return null
  const totalPages = Math.max(1, Math.ceil(total / pageSize))
  const from = (page - 1) * pageSize + 1
  const to = Math.min(total, page * pageSize)

  return (
    <nav aria-label="Pagination" className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-sm text-muted-foreground">
        Showing {from}-{to} of {total}
      </p>
      {totalPages > 1 ? (
        <div className="flex items-center gap-1">
          {page > 1 ? (
            <Link href={hrefForPage(page - 1)} className={buttonVariants({ variant: "outline", size: "sm" })}>
              Previous
            </Link>
          ) : null}
          {visiblePages(page, totalPages).map((number) => (
            <Link
              key={number}
              href={hrefForPage(number)}
              aria-current={number === page ? "page" : undefined}
              className={cn(
                buttonVariants({ variant: number === page ? "default" : "ghost", size: "sm" }),
                "min-w-7 tabular-nums",
              )}
            >
              {number}
            </Link>
          ))}
          {page < totalPages ? (
            <Link href={hrefForPage(page + 1)} className={buttonVariants({ variant: "outline", size: "sm" })}>
              Next
            </Link>
          ) : null}
        </div>
      ) : null}
    </nav>
  )
}
