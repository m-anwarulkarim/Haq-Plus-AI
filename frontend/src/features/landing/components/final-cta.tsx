import { ArrowRightIcon } from "lucide-react"
import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"
import { cn } from "cn"

import type { LandingContent } from "../content/types"

export function FinalCta({ content }: { content: LandingContent }) {
  const { cta } = content
  return (
    <section aria-labelledby="cta-title" className="px-4 pb-20 sm:px-6 sm:pb-28 lg:px-8">
      <div className="relative isolate mx-auto max-w-7xl overflow-hidden rounded-[2rem] bg-hq-ink px-6 py-16 text-center text-hq-paper sm:px-12 sm:py-20">
        <div aria-hidden className="pointer-events-none absolute -top-24 left-1/2 -z-10 size-[26rem] -translate-x-1/2 rounded-full bg-hq-accent/35 blur-3xl" />
        <div aria-hidden className="hq-dots absolute inset-0 -z-10 opacity-40 invert" />
        <h2 id="cta-title" className="hq-display mx-auto max-w-3xl text-[clamp(1.9rem,4.6vw,3.4rem)] font-semibold">
          {cta.title}
        </h2>
        <p className="hq-body-copy mx-auto mt-5 max-w-2xl text-lg leading-relaxed text-hq-paper/80">{cta.body}</p>
        <Link
          href="/login"
          className={cn(
            buttonVariants(),
            "group/cta mt-9 h-13 gap-2 rounded-2xl bg-hq-accent px-8 text-base font-semibold text-hq-ink hover:-translate-y-0.5 hover:bg-hq-accent focus-visible:ring-hq-paper"
          )}
        >
          {cta.primary}
          <ArrowRightIcon className="size-4 transition-transform group-hover/cta:translate-x-0.5" aria-hidden />
        </Link>
        <ul className="mt-9 flex flex-wrap justify-center gap-x-6 gap-y-2 text-sm font-medium text-hq-paper/80">
          {cta.facts.map((f) => (
            <li key={f} className="flex items-center gap-2">
              <span aria-hidden className="size-1.5 rounded-full bg-hq-accent" />
              {f}
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
