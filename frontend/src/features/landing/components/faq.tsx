import { PlusIcon } from "lucide-react"

import type { LandingContent } from "../content/types"
import { SectionHeading } from "./section-heading"

/** Native <details> disclosures: keyboard and screen-reader accessible with zero client JS. */
export function Faq({ content }: { content: LandingContent }) {
  const { faq } = content
  return (
    <section id={faq.id} aria-labelledby="faq-title" className="scroll-mt-16 py-20 sm:py-28">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 sm:px-6 lg:grid-cols-12 lg:gap-16 lg:px-8">
        <div className="lg:sticky lg:top-28 lg:col-span-4 lg:self-start">
          <SectionHeading id="faq-title" eyebrow={faq.eyebrow} title={faq.title} />
        </div>
        <div className="flex flex-col gap-3 lg:col-span-8">
          {faq.items.map((item, i) => (
            <details
              key={item.q}
              open={i === 0}
              className="group rounded-2xl border border-hq-line bg-hq-card transition-colors open:border-hq-ink/40 open:bg-white hover:border-hq-ink/30"
            >
              <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 rounded-2xl px-5 py-3 text-left text-lg font-semibold text-hq-ink outline-none focus-visible:ring-2 focus-visible:ring-hq-accent [&::-webkit-details-marker]:hidden">
                <span>{item.q}</span>
                <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-full bg-hq-paper-2 text-hq-ink transition-transform duration-200 group-open:rotate-45 group-open:bg-hq-accent">
                  <PlusIcon className="size-4" />
                </span>
              </summary>
              <p className="hq-body-copy px-5 pb-5 leading-relaxed text-hq-body">{item.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  )
}
