import { cn } from "cn"

type Props = {
  id: string
  eyebrow: string
  title: string
  sub?: string
  tone?: "light" | "dark"
  className?: string
}

/** Shared section header: eyebrow, display title (h2) and optional lead paragraph. */
export function SectionHeading({ id, eyebrow, title, sub, tone = "light", className }: Props) {
  const dark = tone === "dark"
  return (
    <div className={cn("max-w-3xl", className)}>
      <p className={cn("flex items-center gap-3 text-sm font-bold tracking-[0.14em] uppercase", dark ? "text-hq-accent" : "text-hq-accent-ink")}>
        <span aria-hidden className={cn("h-px w-8", dark ? "bg-hq-accent" : "bg-hq-accent-ink")} />
        {eyebrow}
      </p>
      <h2 id={id} className={cn("hq-display mt-4 text-[clamp(1.9rem,4.2vw,3.2rem)] font-semibold", dark ? "text-hq-paper" : "text-hq-ink")}>
        {title}
      </h2>
      {sub ? (
        <p className={cn("hq-body-copy mt-4 text-lg leading-relaxed", dark ? "text-hq-paper/75" : "text-hq-body")}>{sub}</p>
      ) : null}
    </div>
  )
}
