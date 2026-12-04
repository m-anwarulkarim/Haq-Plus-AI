import Link from "next/link"
import { cn } from "cn"

import type { LandingContent } from "../content/types"

/** Segmented EN | বাংলা switch. Plain links, so it works without JavaScript. */
export function LangSwitch({ content, className }: { content: LandingContent; className?: string }) {
  const options = [content.lang.en, content.lang.bn] as const
  const current = content.locale
  return (
    <div
      role="group"
      aria-label={content.a11y.languageSwitchLabel}
      className={cn("inline-flex rounded-full border border-hq-line bg-hq-card p-0.5", className)}
    >
      {options.map((opt, i) => {
        const code = i === 0 ? "en" : "bn"
        const active = code === current
        return (
          <Link
            key={code}
            href={opt.href}
            lang={code}
            hrefLang={code}
            aria-current={active ? "true" : undefined}
            aria-label={opt.label}
            className={cn(
              "inline-flex min-h-11 min-w-10 items-center justify-center rounded-full px-2.5 text-sm sm:min-w-11 sm:px-3 font-semibold transition-colors outline-none focus-visible:ring-2 focus-visible:ring-hq-accent focus-visible:ring-offset-1",
              active
                ? "bg-hq-ink text-hq-paper"
                : "text-hq-body hover:bg-hq-paper-2 hover:text-hq-ink"
            )}
          >
            {opt.short}
          </Link>
        )
      })}
    </div>
  )
}
