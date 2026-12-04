import type { ReactNode } from "react"

type MappingSectionProps = {
  title: string
  description: string
  children: ReactNode
  /** Core sections start open, advanced ones collapsed. */
  defaultOpen?: boolean
}

/** Collapsible group inside a mapping editor, built on <details> so it works without extra state. */
export function MappingSection({ title, description, children, defaultOpen = false }: MappingSectionProps) {
  return (
    <details open={defaultOpen} className="group rounded-lg border bg-card">
      <summary className="flex cursor-pointer list-none flex-col gap-0.5 rounded-lg px-4 py-3 focus-visible:outline-2 focus-visible:outline-ring">
        <span className="flex items-center gap-2 text-sm font-medium">
          <span aria-hidden className="text-muted-foreground transition-transform group-open:rotate-90">
            &#9656;
          </span>
          {title}
        </span>
        <span className="pl-5 text-xs text-muted-foreground">{description}</span>
      </summary>
      <div className="flex flex-col gap-4 border-t p-4">{children}</div>
    </details>
  )
}
