import { CheckIcon, SendHorizontalIcon, ShirtIcon } from "lucide-react"
import { cn } from "cn"

import type { ChatLine, LandingContent } from "../content/types"

type Props = { content: LandingContent }

const STAGGER_MS = 420
const FIRST_DELAY_MS = 500

/** The hero widget, built from HTML/CSS only. Illustrative: neutral product names, no real data. */
export function ChatMock({ content }: Props) {
  const { mock } = content.hero
  return (
    <div
      role="img"
      aria-label={`${content.a11y.illustrative}: ${mock.widgetTitle}`}
      className="relative w-full max-w-[22.5rem] overflow-hidden rounded-[1.75rem] border border-hq-ink/10 bg-hq-card shadow-[0_30px_60px_-20px_rgb(14_43_36/0.45),0_2px_0_rgb(255_255_255/0.7)_inset]"
    >
      <div aria-hidden>
        <div className="flex items-center gap-3 bg-hq-ink px-4 py-3 text-hq-paper">
          <span className="grid size-9 place-items-center rounded-full bg-hq-accent text-hq-ink">
            <ShirtIcon className="size-[18px]" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm leading-tight font-semibold">{mock.widgetTitle}</p>
            <p className="flex items-center gap-1.5 text-xs text-hq-paper/70">
              <span className="hq-pulse size-1.5 rounded-full bg-emerald-400" />
              {mock.widgetStatus}
            </p>
          </div>
          <span className="flex rounded-full bg-white/10 p-0.5 text-[0.65rem] font-bold">
            {mock.langToggle.map((l, i) => (
              <span key={l} className={cn("rounded-full px-2 py-1", i === (content.locale === "en" ? 0 : 1) ? "bg-hq-paper text-hq-ink" : "text-hq-paper/70")}>
                {l}
              </span>
            ))}
          </span>
        </div>
        <div className="flex flex-col gap-2.5 bg-[linear-gradient(180deg,#fbf8f1,#f1ebdc)] p-4">
          {mock.chat.map((line, i) => (
            <Line
              key={i}
              line={line}
              style={{ "--hq-delay": `${FIRST_DELAY_MS + i * STAGGER_MS}ms` } as React.CSSProperties}
            />
          ))}
          <div
            className="hq-rise ml-auto inline-flex items-center gap-1.5 rounded-full bg-hq-leaf px-3 py-1.5 text-xs font-semibold text-white"
            style={{ "--hq-delay": `${FIRST_DELAY_MS + mock.chat.length * STAGGER_MS}ms` } as React.CSSProperties}
          >
            <CheckIcon className="size-3.5" />
            {mock.confirmButton}
          </div>
        </div>
        <div className="flex items-center gap-2 border-t border-hq-line bg-hq-card px-4 py-3">
          <span className="flex-1 rounded-full bg-hq-paper px-3.5 py-2 text-xs text-hq-muted">{mock.inputPlaceholder}</span>
          <span className="grid size-8 place-items-center rounded-full bg-hq-ink text-hq-paper">
            <SendHorizontalIcon className="size-4" />
          </span>
        </div>
      </div>
    </div>
  )
}

function Line({ line, style }: { line: ChatLine; style: React.CSSProperties }) {
  const base = "hq-rise text-[0.8rem] leading-snug"
  if (line.kind === "customer") {
    return (
      <p style={style} className={cn(base, "ml-auto max-w-[82%] rounded-2xl rounded-br-md bg-hq-ink px-3.5 py-2 text-hq-paper")}>
        {line.text}
      </p>
    )
  }
  if (line.kind === "assistant") {
    return (
      <p style={style} className={cn(base, "max-w-[82%] rounded-2xl rounded-bl-md bg-hq-paper-2 px-3.5 py-2 text-hq-ink")}>
        {line.text}
      </p>
    )
  }
  if (line.kind === "options") {
    return (
      <ul style={style} className={cn(base, "flex max-w-[92%] flex-col gap-1.5")}>
        {line.items.map((it) => (
          <li key={it.name} className="flex items-center gap-2.5 rounded-xl border border-hq-line bg-white p-2">
            <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-hq-mint text-hq-leaf">
              <ShirtIcon className="size-[18px]" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold text-hq-ink">{it.name}</span>
              <span className="block text-[0.7rem] text-hq-muted">{it.note}</span>
            </span>
            <span className="font-semibold text-hq-ink">{it.price}</span>
          </li>
        ))}
      </ul>
    )
  }
  return (
    <div style={style} className={cn(base, "max-w-[92%] rounded-2xl rounded-bl-md border border-dashed border-hq-ink/30 bg-white p-3")}>
      <p className="mb-1.5 text-[0.65rem] font-bold tracking-wider text-hq-accent-ink uppercase">{line.title}</p>
      {line.rows.map((r) => (
        <p key={r.label} className="flex justify-between gap-3 py-0.5 text-hq-body">
          <span>{r.label}</span>
          <span className="shrink-0 font-medium text-hq-ink">{r.value}</span>
        </p>
      ))}
      <p className="mt-1.5 flex justify-between border-t border-dashed border-hq-ink/25 pt-1.5 text-sm font-bold text-hq-ink">
        <span>{line.totalLabel}</span>
        <span>{line.total}</span>
      </p>
      <p className="mt-1.5 text-hq-muted">{line.confirmHint}</p>
    </div>
  )
}
