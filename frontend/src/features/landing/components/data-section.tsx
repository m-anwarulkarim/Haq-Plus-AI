import { ArrowRightIcon, CheckIcon, SparklesIcon } from "lucide-react"

import type { LandingContent } from "../content/types"
import { SectionHeading } from "./section-heading"

const SAMPLE_PREVIEW = ["Cotton T-Shirt", "Running Shoes", "Canvas Bag"]

export function DataSection({ content }: { content: LandingContent }) {
  const { data } = content
  return (
    <section aria-labelledby="data-title" className="relative isolate overflow-hidden bg-hq-ink py-20 text-hq-paper sm:py-28">
      <div aria-hidden className="pointer-events-none absolute -top-24 left-1/3 -z-10 size-[28rem] rounded-full bg-hq-leaf/25 blur-3xl" />
      <div className="mx-auto grid max-w-7xl gap-14 px-4 sm:px-6 lg:grid-cols-12 lg:gap-10 lg:px-8">
        <div className="lg:col-span-6">
          <SectionHeading id="data-title" tone="dark" eyebrow={data.eyebrow} title={data.title} sub={data.sub} />
          <ul className="mt-10 flex flex-col gap-6">
            {data.points.map((p) => (
              <li key={p.title} className="flex gap-4">
                <span aria-hidden className="mt-1 grid size-7 shrink-0 place-items-center rounded-full bg-hq-accent text-hq-ink">
                  <CheckIcon className="size-4" strokeWidth={3} />
                </span>
                <div>
                  <h3 className="text-lg font-semibold text-hq-paper">{p.title}</h3>
                  <p className="hq-body-copy mt-1 leading-relaxed text-hq-paper/75">{p.body}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <div className="lg:col-span-6">
          <div
            role="img"
            aria-label={`${content.a11y.illustrative}: ${data.mapping.title}`}
            className="rounded-3xl border border-white/10 p-5 shadow-[0_40px_80px_-30px_rgb(0_0_0/0.6)] sm:p-7"
            style={{ background: "linear-gradient(160deg, rgb(255 255 255 / 0.09), rgb(255 255 255 / 0.03))" }}
          >
            <div aria-hidden>
              <div className="flex flex-wrap gap-2 font-hq-mono text-xs font-bold">
                {data.formats.map((f, i) => (
                  <span
                    key={f.name}
                    className={i === 0 ? "rounded-lg bg-hq-paper px-3 py-2 text-hq-ink" : "rounded-lg border border-white/20 px-3 py-2 text-hq-paper/80"}
                  >
                    {f.name}
                    <span className="ml-2 font-sans font-medium opacity-70">{f.hint}</span>
                  </span>
                ))}
              </div>
              <p className="mt-6 text-xs font-bold tracking-wider text-hq-paper/60 uppercase">{data.mapping.title}</p>
              <div className="mt-3 flex flex-col gap-2 font-hq-mono text-sm" dir="ltr">
                {data.mapping.rows.map((r) => (
                  <div key={r.from} className="flex items-center gap-3 rounded-xl bg-black/25 px-3.5 py-2.5">
                    <span className="flex-1 truncate text-hq-paper/90">{r.from}</span>
                    <ArrowRightIcon className="size-4 shrink-0 text-hq-accent" />
                    <span className="flex-1 truncate font-bold text-hq-sun">{r.to}</span>
                  </div>
                ))}
              </div>
              <div className="mt-4 flex flex-wrap items-center gap-2 text-xs font-semibold">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-hq-accent/20 px-3 py-1.5 text-hq-accent">
                  <SparklesIcon className="size-3.5" />
                  {data.mapping.suggested}
                </span>
                <ArrowRightIcon className="size-3.5 text-hq-paper/50" />
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-400/20 px-3 py-1.5 text-emerald-300">
                  <CheckIcon className="size-3.5" />
                  {data.mapping.confirm}
                </span>
              </div>
              <div className="mt-6 rounded-2xl border border-white/10 bg-black/20 p-4">
                <div className="flex items-center justify-between gap-3">
                  <span className="rounded-lg bg-hq-paper px-3.5 py-2 text-xs font-bold text-hq-ink">{data.mapping.test}</span>
                  <span className="flex items-center gap-1.5 text-xs text-emerald-300">
                    <span className="size-2 rounded-full bg-emerald-400" />
                    {data.mapping.testOk}
                  </span>
                </div>
                <div className="mt-3 grid grid-cols-3 gap-2 text-[0.72rem] text-hq-paper/80">
                  {SAMPLE_PREVIEW.map((n) => (
                    <span key={n} className="truncate rounded-lg bg-white/5 px-2.5 py-2">
                      {n}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
