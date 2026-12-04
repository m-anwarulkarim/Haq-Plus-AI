import { PhoneCallIcon, PlugIcon, StoreIcon, type LucideIcon } from "lucide-react"

import { Badge } from "@/components/ui/badge"

import type { LandingContent } from "../content/types"
import { SectionHeading } from "./section-heading"

const ICONS: LucideIcon[] = [PhoneCallIcon, PlugIcon, StoreIcon]

export function ComingNext({ content }: { content: LandingContent }) {
  const { next } = content
  return (
    <section aria-labelledby="next-title" className="bg-hq-paper-2 py-20 sm:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <SectionHeading id="next-title" eyebrow={next.eyebrow} title={next.title} sub={next.sub} />
        <ul className="mt-12 grid gap-5 md:grid-cols-3">
          {next.items.map((item, i) => {
            const Icon = ICONS[i] ?? PlugIcon
            return (
              <li key={item.title} className="hq-hatch relative rounded-3xl border-2 border-dashed border-hq-ink/30 p-6">
                <div className="flex items-center justify-between gap-3">
                  <span aria-hidden className="grid size-11 place-items-center rounded-xl bg-hq-paper text-hq-ink ring-1 ring-hq-line">
                    <Icon className="size-5" />
                  </span>
                  <Badge className="h-7 rounded-full bg-hq-sun px-3 text-xs font-bold tracking-wide text-hq-ink uppercase">{next.badge}</Badge>
                </div>
                <h3 className="hq-display mt-5 text-xl font-semibold text-hq-ink">{item.title}</h3>
                <p className="hq-body-copy mt-2 leading-relaxed text-hq-body">{item.body}</p>
              </li>
            )
          })}
        </ul>
        <p className="hq-body-copy mt-8 max-w-2xl text-hq-body">{next.note}</p>
      </div>
    </section>
  )
}
