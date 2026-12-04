import { cn } from "cn"

import type { LandingContent } from "../content/types"
import { SectionHeading } from "./section-heading"

export function HowItWorks({ content }: { content: LandingContent }) {
  const { how } = content
  return (
    <section id={how.id} aria-labelledby="how-title" className="relative scroll-mt-16 py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <SectionHeading id="how-title" eyebrow={how.eyebrow} title={how.title} sub={how.sub} />
        <ol className="relative mt-14 grid gap-6 lg:grid-cols-3 lg:gap-8">
          <div aria-hidden className="absolute top-16 right-[16%] left-[16%] hidden border-t-2 border-dashed border-hq-ink/20 lg:block" />
          {how.steps.map((step, i) => (
            <li
              key={step.n}
              className={cn(
                "group relative min-w-0 rounded-3xl border border-hq-line bg-hq-card p-7 shadow-[0_1px_0_#fff_inset] transition-all hover:-translate-y-1 hover:shadow-[0_24px_40px_-24px_rgb(14_43_36/0.45)]",
                i === 1 && "lg:mt-10",
                i === 2 && "lg:mt-20"
              )}
            >
              <span
                aria-hidden
                className={cn(
                  "hq-display grid size-14 place-items-center rounded-2xl text-3xl font-semibold",
                  i === 2 ? "bg-hq-accent text-hq-ink" : "bg-hq-ink text-hq-paper"
                )}
              >
                {step.n}
              </span>
              <h3 className="hq-display mt-6 text-2xl font-semibold text-hq-ink">{step.title}</h3>
              <p className="hq-body-copy mt-3 leading-relaxed text-hq-body">{step.body}</p>
              {step.code ? (
                <code
                  dir="ltr"
                  className="mt-5 block rounded-xl bg-hq-ink px-4 py-3 font-hq-mono text-[0.78rem] break-all whitespace-pre-wrap text-hq-paper"
                >
                  <span className="text-hq-accent">&lt;script</span> src=<span className="text-hq-sun">&quot;…/widget.js&quot;</span>
                  <span className="text-hq-accent">&gt;&lt;/script&gt;</span>
                </code>
              ) : null}
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
