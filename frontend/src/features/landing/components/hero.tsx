import { ArrowRightIcon, CheckIcon } from "lucide-react"
import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"
import { cn } from "cn"

import type { LandingContent } from "../content/types"
import { ChatMock } from "./chat-mock"
import { DashboardTile } from "./dashboard-tile"

export function Hero({ content }: { content: LandingContent }) {
  const { hero } = content
  return (
    <section aria-labelledby="hero-title" className="hq-grain relative isolate overflow-hidden">
      <div aria-hidden className="pointer-events-none absolute -top-40 -right-32 -z-10 size-[34rem] rounded-full bg-hq-accent/25 blur-3xl" />
      <div aria-hidden className="pointer-events-none absolute -bottom-48 -left-40 -z-10 size-[30rem] rounded-full bg-hq-leaf/20 blur-3xl" />
      <div aria-hidden className="hq-dots absolute inset-0 -z-10" />
      <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 pt-12 pb-20 sm:px-6 sm:pt-16 lg:grid-cols-12 lg:gap-8 lg:px-8 lg:pt-24 lg:pb-28">
        <div className="lg:col-span-7">
          <p className="hq-rise inline-flex items-center gap-2 rounded-full border border-hq-ink/15 bg-hq-card/80 px-3.5 py-1.5 text-sm font-medium text-hq-ink">
            <span aria-hidden className="size-1.5 rounded-full bg-hq-accent" />
            {hero.eyebrow}
          </p>
          <h1
            id="hero-title"
            className="hq-display hq-rise mt-6 text-[clamp(2.4rem,6.4vw,5.1rem)] font-semibold text-hq-ink"
            style={{ "--hq-delay": "80ms" } as React.CSSProperties}
          >
            {hero.titleLead}{" "}
            <em className="font-medium text-hq-accent-ink italic [font-synthesis:none]">{hero.titleAccent}</em>
          </h1>
          <p
            className="hq-body-copy hq-rise mt-6 max-w-xl text-lg leading-relaxed text-hq-body sm:text-xl"
            style={{ "--hq-delay": "180ms" } as React.CSSProperties}
          >
            {hero.sub}
          </p>
          <div className="hq-rise mt-9 flex flex-wrap items-center gap-3" style={{ "--hq-delay": "280ms" } as React.CSSProperties}>
            <Link
              href="/login"
              className={cn(
                buttonVariants(),
                "group/cta h-13 gap-2 rounded-2xl bg-hq-accent px-7 text-base font-semibold text-hq-ink shadow-[0_10px_24px_-8px_rgb(255_107_61/0.7)] hover:-translate-y-0.5 hover:bg-hq-accent focus-visible:ring-hq-ink"
              )}
            >
              {hero.primary}
              <ArrowRightIcon className="size-4 transition-transform group-hover/cta:translate-x-0.5" aria-hidden />
            </Link>
            <a
              href="#how-it-works"
              className="inline-flex h-13 items-center rounded-2xl border border-hq-ink/25 px-6 text-base font-semibold text-hq-ink outline-none transition-colors hover:bg-hq-ink hover:text-hq-paper focus-visible:ring-2 focus-visible:ring-hq-accent focus-visible:ring-offset-2 focus-visible:ring-offset-hq-paper"
            >
              {hero.secondary}
            </a>
          </div>
          <ul className="hq-rise mt-10 flex flex-wrap gap-x-6 gap-y-2.5 text-sm font-medium text-hq-body" style={{ "--hq-delay": "380ms" } as React.CSSProperties}>
            {hero.trust.map((t) => (
              <li key={t} className="flex items-center gap-2">
                <span aria-hidden className="grid size-5 place-items-center rounded-full bg-hq-leaf text-white">
                  <CheckIcon className="size-3" strokeWidth={3} />
                </span>
                {t}
              </li>
            ))}
          </ul>
        </div>
        <div className="relative lg:col-span-5">
          <div className="relative mx-auto w-full max-w-[22.5rem] lg:mr-0 lg:ml-auto">
            <div aria-hidden className="absolute -inset-3 -z-10 rotate-2 rounded-[2.25rem] bg-hq-ink/90" />
            <ChatMock content={content} />
            <div className="relative z-10 -mt-8 ml-auto w-fit pr-2 sm:absolute sm:-bottom-10 sm:-left-16 sm:mt-0 sm:ml-0 sm:pr-0 lg:-left-24">
              <DashboardTile content={content} />
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
