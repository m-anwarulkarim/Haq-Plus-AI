import Link from "next/link"

import { MarkdownView } from "@/features/guide/components/markdown-view"
import { loadGuidePage, tableOfContents } from "@/features/guide/load-guide"

type IntegrationGuideProps = {
  pageSlug?: string
  basePath?: string
  isAdmin?: boolean
}

/** Multi-page feature documentation hub with topic sidebar, content view, and sticky TOC. */
export async function IntegrationGuide({
  pageSlug,
  basePath = "/settings/guide",
  isAdmin = false,
}: IntegrationGuideProps) {
  const { page, pages, source } = await loadGuidePage(pageSlug, isAdmin)
  const toc = tableOfContents(source)
  const currentIndex = pages.findIndex((p) => p.slug === page.slug)
  const prevPage = currentIndex > 0 ? pages[currentIndex - 1] : null
  const nextPage = currentIndex >= 0 && currentIndex < pages.length - 1 ? pages[currentIndex + 1] : null

  return (
    <div className="grid gap-6 lg:grid-cols-[15.5rem_minmax(0,1fr)] 2xl:grid-cols-[15.5rem_minmax(0,1fr)_15rem]">
      {/* Left: Multi-Page Topic Navigation */}
      <nav aria-label="Documentation chapters" className="flex flex-col gap-2">
        <div className="lg:sticky lg:top-4 rounded-lg border bg-card p-2.5">
          <p className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            Feature Guides ({pages.length})
          </p>
          <ul className="flex flex-col gap-1">
            {pages.map((item) => {
              const active = item.slug === page.slug
              return (
                <li key={item.slug}>
                  <Link
                    href={`${basePath}?page=${item.slug}`}
                    className={`flex items-start gap-2.5 rounded-md px-2.5 py-2 text-left transition-colors ${
                      active
                        ? "bg-primary text-primary-foreground font-medium shadow-xs"
                        : "text-muted-foreground hover:bg-muted hover:text-foreground"
                    }`}
                  >
                    <span
                      className={`mt-0.5 font-mono text-[11px] ${
                        active ? "text-primary-foreground/80" : "text-muted-foreground/70"
                      }`}
                    >
                      {item.step}
                    </span>
                    <span className="flex flex-col gap-0.5 min-w-0">
                      <span className="text-xs leading-snug truncate">{item.title}</span>
                      {item.adminOnly && (
                        <span
                          className={`text-[10px] font-semibold uppercase tracking-wide ${
                            active ? "text-primary-foreground/85" : "text-amber-600"
                          }`}
                        >
                          Admin only
                        </span>
                      )}
                    </span>
                  </Link>
                </li>
              )
            })}
          </ul>
        </div>
      </nav>

      {/* Center: Active Feature Documentation Page + Prev/Next Pager */}
      <div className="min-w-0 flex flex-col gap-8">
        <div className="rounded-lg border bg-card p-5 sm:p-7">
          <MarkdownView source={source} />
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          {prevPage ? (
            <Link
              href={`${basePath}?page=${prevPage.slug}`}
              className="flex flex-col gap-1 rounded-lg border bg-card p-4 transition-colors hover:bg-muted/60"
            >
              <span className="text-xs text-muted-foreground">← Previous chapter</span>
              <span className="text-sm font-semibold">
                {prevPage.step}. {prevPage.title}
              </span>
            </Link>
          ) : (
            <div />
          )}
          {nextPage && (
            <Link
              href={`${basePath}?page=${nextPage.slug}`}
              className="flex flex-col gap-1 rounded-lg border bg-card p-4 text-right transition-colors hover:bg-muted/60"
            >
              <span className="text-xs text-muted-foreground">Next chapter →</span>
              <span className="text-sm font-semibold">
                {nextPage.step}. {nextPage.title}
              </span>
            </Link>
          )}
        </div>
      </div>

      {/* Right: On-Page Section Anchors */}
      <nav aria-label="On this page" className="hidden 2xl:block">
        {toc.length > 0 && (
          <div className="sticky top-4 max-h-[calc(100vh-6rem)] overflow-y-auto rounded-lg border bg-card p-3">
            <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
              On this page
            </p>
            <ul className="flex flex-col gap-1 text-sm">
              {toc.map((entry) => (
                <li key={entry.id} className={entry.level === 3 ? "pl-3" : undefined}>
                  <a
                    href={`#${entry.id}`}
                    className="block rounded px-1.5 py-0.5 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
                  >
                    {entry.title}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        )}
      </nav>
    </div>
  )
}
