import { ClockIcon, DatabaseIcon, KeyRoundIcon, ShieldCheckIcon, UserCogIcon, type LucideIcon } from "lucide-react"

import type { LandingContent } from "../content/types"
import { SectionHeading } from "./section-heading"

const ICONS: LucideIcon[] = [DatabaseIcon, KeyRoundIcon, ShieldCheckIcon, ClockIcon]

export function Security({ content }: { content: LandingContent }) {
  const { security } = content
  return (
    <section id={security.id} aria-labelledby="security-title" className="scroll-mt-16 py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <SectionHeading id="security-title" eyebrow={security.eyebrow} title={security.title} sub={security.sub} />
        <div className="mt-14 grid gap-5 lg:grid-cols-12">
          <ul className="grid gap-5 sm:grid-cols-2 lg:col-span-8">
            {security.items.map((item, i) => {
              const Icon = ICONS[i] ?? ShieldCheckIcon
              return (
                <li key={item.title} className="rounded-3xl border border-hq-line bg-hq-card p-6 transition-colors hover:border-hq-ink/40">
                  <span aria-hidden className="grid size-11 place-items-center rounded-xl bg-hq-mint text-hq-leaf">
                    <Icon className="size-5" />
                  </span>
                  <h3 className="hq-display mt-4 text-xl font-semibold text-hq-ink">{item.title}</h3>
                  <p className="hq-body-copy mt-2 leading-relaxed text-hq-body">{item.body}</p>
                </li>
              )
            })}
          </ul>
          <div className="relative overflow-hidden rounded-3xl bg-hq-ink-2 p-7 text-hq-paper lg:col-span-4">
            <div aria-hidden className="hq-hatch absolute inset-0 opacity-60 invert" />
            <div className="relative">
              <span aria-hidden className="grid size-11 place-items-center rounded-xl bg-hq-accent text-hq-ink">
                <UserCogIcon className="size-5" />
              </span>
              <h3 className="hq-display mt-4 text-xl font-semibold">{security.operator.title}</h3>
              <p className="hq-body-copy mt-2 leading-relaxed text-hq-paper/80">{security.operator.body}</p>
              <ul className="mt-5 flex flex-wrap gap-2">
                {security.operator.chips.map((c) => (
                  <li key={c} className="rounded-full border border-white/25 px-3 py-1.5 text-sm font-medium">
                    {c}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
