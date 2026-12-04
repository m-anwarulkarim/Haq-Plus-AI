import {
  ArrowRightIcon,
  BadgeCheckIcon,
  BoxesIcon,
  CameraIcon,
  ClipboardListIcon,
  LockKeyholeIcon,
  PaletteIcon,
  ReceiptTextIcon,
  ScanSearchIcon,
  SearchIcon,
  ShirtIcon,
  TagIcon,
} from "lucide-react"

import type { LandingContent } from "../content/types"

/** Small decorative visuals for individual bento cards. All aria-hidden: the card text carries the meaning. */

export function PhotoArt({ content }: { content: LandingContent }) {
  const { photoMock } = content.features
  return (
    <div aria-hidden className="mt-6 flex items-center gap-3">
      <span className="grid size-16 shrink-0 place-items-center rounded-2xl border-2 border-dashed border-hq-ink/30 bg-hq-card text-hq-ink">
        <CameraIcon className="size-6" />
      </span>
      <ScanSearchIcon className="size-5 shrink-0 text-hq-accent-ink" />
      <div className="min-w-0 flex-1">
        <p className="mb-1.5 text-[0.7rem] font-bold tracking-wider text-hq-muted uppercase">{photoMock.label}</p>
        <div className="flex gap-1.5">
          {photoMock.matches.map((m) => (
            <span key={m} className="grid size-11 place-items-center rounded-xl bg-hq-mint text-hq-leaf" title={m}>
              <ShirtIcon className="size-5" />
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

export function BilingualArt() {
  return (
    <div aria-hidden className="mt-6 flex items-center gap-3 font-hq-display text-4xl font-semibold text-hq-ink">
      <span className="grid size-14 place-items-center rounded-2xl bg-hq-ink text-hq-paper">Aa</span>
      <span className="text-hq-accent-ink">⇄</span>
      <span lang="bn" className="grid size-14 place-items-center rounded-2xl bg-hq-accent">অ</span>
    </div>
  )
}

export function FormatChips({ content }: { content: LandingContent }) {
  return (
    <div aria-hidden className="mt-6 flex gap-2 font-hq-mono text-xs font-bold text-hq-ink">
      {content.data.formats.map((f) => (
        <span key={f.name} className="rounded-lg border border-hq-ink/20 bg-hq-card px-2.5 py-1.5">
          {f.name}
        </span>
      ))}
    </div>
  )
}

export function TrackArt({ content }: { content: LandingContent }) {
  const { trackMock } = content.features
  return (
    <div aria-hidden className="mt-6 flex flex-col gap-2 text-[0.8rem]">
      <p className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-hq-ink px-3.5 py-2 text-hq-paper">{trackMock.ask}</p>
      <p className="flex max-w-[92%] items-start gap-2 rounded-2xl rounded-bl-md bg-hq-card px-3.5 py-2 text-hq-ink ring-1 ring-hq-line">
        <LockKeyholeIcon className="mt-0.5 size-4 shrink-0 text-hq-accent-ink" />
        {trackMock.verify}
      </p>
      <p className="max-w-[92%] rounded-2xl rounded-bl-md bg-hq-mint px-3.5 py-2 font-hq-mono text-[0.72rem] text-hq-ink">
        {trackMock.masked}
      </p>
    </div>
  )
}

export function BarsArt() {
  const heights = [38, 56, 44, 72, 60, 88]
  return (
    <div aria-hidden className="mt-6 flex h-16 items-end gap-1.5">
      {heights.map((h, i) => (
        <span key={i} className="w-5 rounded-t-md bg-hq-ink/85 first:bg-hq-ink/40 last:bg-hq-accent" style={{ height: `${h}%` }} />
      ))}
    </div>
  )
}

/** Find, details, summary, confirm: icon-only so it needs no translation. */
export function OrderFlowArt() {
  const steps = [SearchIcon, ClipboardListIcon, ReceiptTextIcon, BadgeCheckIcon]
  return (
    <div aria-hidden className="mt-8 flex items-center gap-1.5 sm:gap-3">
      {steps.map((Icon, i) => (
        <span key={i} className="flex items-center gap-1.5 sm:gap-3">
          <span className={i === steps.length - 1 ? "grid size-10 place-items-center rounded-2xl bg-hq-accent sm:size-12 text-hq-ink" : "grid size-10 place-items-center rounded-2xl sm:size-12 border border-white/25 text-hq-paper"}>
            <Icon className="size-5" />
          </span>
          {i < steps.length - 1 ? <ArrowRightIcon className="size-4 text-hq-paper/50" /> : null}
        </span>
      ))}
    </div>
  )
}

export function CatalogArt() {
  const icons = [TagIcon, PaletteIcon, BoxesIcon, ShirtIcon]
  return (
    <div aria-hidden className="mt-6 flex gap-2">
      {icons.map((Icon, i) => (
        <span key={i} className="grid size-11 place-items-center rounded-xl bg-hq-paper-2 text-hq-ink">
          <Icon className="size-5" />
        </span>
      ))}
    </div>
  )
}
