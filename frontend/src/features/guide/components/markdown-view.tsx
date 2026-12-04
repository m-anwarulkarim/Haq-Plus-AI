import type { ComponentProps, ReactNode } from "react"
import Markdown, { type Components } from "react-markdown"
import remarkGfm from "remark-gfm"

import { slugify } from "@/features/guide/load-guide"
import { cn } from "@/lib/utils"

function textOf(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node)
  if (Array.isArray(node)) return node.map(textOf).join("")
  if (node && typeof node === "object" && "props" in node) return textOf((node.props as { children?: ReactNode }).children)
  return ""
}

/** Builds heading renderers whose ids match the table of contents (duplicates get -1, -2...). */
function createComponents(): Components {
  const used = new Map<string, number>()
  const heading = (Tag: "h1" | "h2" | "h3" | "h4", className: string) =>
    function Heading({ children }: ComponentProps<"h2">) {
      const base = slugify(textOf(children))
      const count = used.get(base) ?? 0
      used.set(base, count + 1)
      const id = Tag === "h2" || Tag === "h3" ? (count === 0 ? base : `${base}-${count}`) : undefined
      return (
        <Tag id={id} className={cn("scroll-mt-20", className)}>
          {children}
        </Tag>
      )
    }

  return {
    h1: heading("h1", "mb-4 text-3xl font-semibold tracking-tight"),
    h2: heading("h2", "mb-3 mt-10 border-b pb-2 text-xl font-semibold tracking-tight"),
    h3: heading("h3", "mb-2 mt-7 text-base font-semibold"),
    h4: heading("h4", "mb-2 mt-5 text-sm font-semibold"),
    p: ({ children }) => <p className="my-3 leading-7">{children}</p>,
    ul: ({ children }) => <ul className="my-3 list-disc space-y-1.5 pl-6 leading-7">{children}</ul>,
    ol: ({ children }) => <ol className="my-3 list-decimal space-y-1.5 pl-6 leading-7">{children}</ol>,
    hr: () => <hr className="my-8" />,
    blockquote: ({ children }) => <blockquote className="my-4 border-l-4 pl-4 text-muted-foreground">{children}</blockquote>,
    a: ({ href, children }) => (
      <a href={href} className="font-medium underline underline-offset-4" {...(href?.startsWith("http") ? { target: "_blank", rel: "noopener noreferrer" } : {})}>
        {children}
      </a>
    ),
    table: ({ children }) => (
      <div className="my-4 overflow-x-auto rounded-lg border">
        <table className="w-full border-collapse text-sm">{children}</table>
      </div>
    ),
    thead: ({ children }) => <thead className="bg-muted/50">{children}</thead>,
    th: ({ children }) => <th className="border-b px-3 py-2 text-left font-medium">{children}</th>,
    td: ({ children }) => <td className="border-b px-3 py-2 align-top">{children}</td>,
    pre: ({ children }) => (
      <pre className="my-4 overflow-x-auto rounded-lg border bg-slate-950 p-4 text-xs leading-relaxed text-slate-100 [&_code]:bg-transparent [&_code]:p-0 [&_code]:text-inherit">
        {children}
      </pre>
    ),
    code: ({ children, className }) => (
      <code className={cn("rounded bg-muted px-1.5 py-0.5 font-mono text-[0.85em]", className)}>{children}</code>
    ),
  }
}

/** Renders trusted guide markdown. Raw HTML is never rendered (no rehype-raw). */
export function MarkdownView({ source }: { source: string }) {
  return (
    <article className="max-w-3xl text-sm">
      <Markdown remarkPlugins={[remarkGfm]} components={createComponents()}>
        {source}
      </Markdown>
    </article>
  )
}
