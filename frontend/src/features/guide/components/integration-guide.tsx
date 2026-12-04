import { MarkdownView } from "@/features/guide/components/markdown-view"
import { loadGuide, tableOfContents } from "@/features/guide/load-guide"

/** The store-integration guide with a sticky table of contents on wide screens. */
export async function IntegrationGuide() {
  const source = await loadGuide()
  const toc = tableOfContents(source)

  return (
    <div className="grid gap-8 xl:grid-cols-[1fr_16rem]">
      <MarkdownView source={source} />
      <nav aria-label="Guide contents" className="hidden xl:block">
        <div className="sticky top-4 max-h-[calc(100vh-6rem)] overflow-y-auto rounded-lg border bg-card p-3">
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">On this page</p>
          <ul className="flex flex-col gap-1 text-sm">
            {toc.map((entry) => (
              <li key={entry.id} className={entry.level === 3 ? "pl-3" : undefined}>
                <a href={`#${entry.id}`} className="block rounded px-1.5 py-0.5 text-muted-foreground hover:bg-muted hover:text-foreground">
                  {entry.title}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </nav>
    </div>
  )
}
