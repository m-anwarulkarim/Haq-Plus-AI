import {
  LayersIcon,
  LayoutDashboardIcon,
  MessageSquareTextIcon,
  PackageSearchIcon,
  PlugIcon,
  ScanSearchIcon,
  LanguagesIcon,
  WebhookIcon,
  type LucideIcon,
} from "lucide-react"
import { cn } from "cn"

import type { LandingContent } from "../content/types"
import { BarsArt, BilingualArt, CatalogArt, FormatChips, OrderFlowArt, PhotoArt, TrackArt } from "./features-art"
import { SectionHeading } from "./section-heading"

const ICONS: Record<string, LucideIcon> = {
  orders: MessageSquareTextIcon,
  photo: ScanSearchIcon,
  bilingual: LanguagesIcon,
  api: PlugIcon,
  fresh: WebhookIcon,
  track: PackageSearchIcon,
  dashboard: LayoutDashboardIcon,
  catalog: LayersIcon,
}

/** Bento placement per card; stacked on mobile, 2 columns on tablet, 6 on desktop. */
const SPAN: Record<string, string> = {
  orders: "md:col-span-2 lg:col-span-4",
  photo: "lg:col-span-2",
  bilingual: "lg:col-span-2",
  api: "lg:col-span-2",
  track: "lg:col-span-2 lg:row-span-2",
  fresh: "md:col-span-2 lg:col-span-4",
  dashboard: "lg:col-span-3",
  catalog: "lg:col-span-3",
}

const SURFACE: Record<string, string> = {
  orders: "bg-hq-ink text-hq-paper border-hq-ink",
  fresh: "bg-hq-mint border-hq-leaf/25",
  track: "bg-hq-paper-2 border-hq-line",
}

export function Features({ content }: { content: LandingContent }) {
  const { features } = content
  return (
    <section id={features.id} aria-labelledby="features-title" className="scroll-mt-16 py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <SectionHeading id="features-title" eyebrow={features.eyebrow} title={features.title} sub={features.sub} />
        <ul className="mt-14 grid gap-4 md:grid-cols-2 lg:grid-cols-6 lg:gap-5">
          {features.items.map((item) => {
            const Icon = ICONS[item.id] ?? LayersIcon
            const dark = item.id === "orders"
            return (
              <li
                key={item.id}
                className={cn(
                  "group relative flex flex-col overflow-hidden rounded-3xl border p-7 transition-all hover:-translate-y-0.5 hover:shadow-[0_26px_44px_-26px_rgb(14_43_36/0.55)]",
                  SURFACE[item.id] ?? "border-hq-line bg-hq-card",
                  SPAN[item.id]
                )}
              >
                {dark ? (
                  <div aria-hidden className="pointer-events-none absolute -top-16 -right-16 size-56 rounded-full bg-hq-accent/30 blur-3xl" />
                ) : null}
                <span
                  aria-hidden
                  className={cn(
                    "grid size-11 place-items-center rounded-xl",
                    dark ? "bg-hq-accent text-hq-ink" : "bg-hq-ink text-hq-paper"
                  )}
                >
                  <Icon className="size-5" />
                </span>
                <h3 className={cn("hq-display mt-5 text-2xl font-semibold", dark ? "text-hq-paper" : "text-hq-ink")}>{item.title}</h3>
                <p className={cn("hq-body-copy mt-2.5 leading-relaxed", dark ? "max-w-2xl text-hq-paper/80" : "text-hq-body")}>
                  {item.body}
                </p>
                {item.id === "orders" ? <OrderFlowArt /> : null}
                {item.id === "catalog" ? <CatalogArt /> : null}
                {item.id === "photo" ? <PhotoArt content={content} /> : null}
                {item.id === "bilingual" ? <BilingualArt /> : null}
                {item.id === "api" ? <FormatChips content={content} /> : null}
                {item.id === "track" ? <TrackArt content={content} /> : null}
                {item.id === "dashboard" ? <BarsArt /> : null}
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}
