import type { LandingContent } from "../content/types"

const ORDERS_PATH = "M2 34 L18 28 L34 31 L50 20 L66 23 L82 12 L98 15 L114 5"
const SALES_PATH = "M2 36 L18 33 L34 29 L50 30 L66 22 L82 18 L98 10 L114 8"

/** Small floating "dashboard" tile with two inline-SVG sparklines. Example shapes only: no numbers. */
export function DashboardTile({ content }: { content: LandingContent }) {
  const { dash, badge } = content.hero.mock
  return (
    <div
      role="img"
      aria-label={`${content.a11y.illustrative}: ${dash.title}`}
      className="hq-float w-56 rounded-2xl border border-hq-ink/10 bg-hq-card p-3.5 shadow-[0_24px_40px_-18px_rgb(14_43_36/0.5)]"
    >
      <div aria-hidden>
        <div className="mb-2 flex items-center justify-between">
          <p className="text-xs font-bold text-hq-ink">{dash.title}</p>
          <span className="rounded-full bg-hq-sun/30 px-2 py-0.5 text-[0.6rem] font-bold tracking-wide text-hq-ink uppercase">{badge}</span>
        </div>
        <Spark label={dash.orders} d={ORDERS_PATH} stroke="#0e2b24" fill="rgb(14 43 36 / 0.08)" />
        <Spark label={dash.sales} d={SALES_PATH} stroke="#e5532d" fill="rgb(255 107 61 / 0.14)" />
        <p className="mt-1.5 text-[0.65rem] text-hq-muted">{dash.caption}</p>
      </div>
    </div>
  )
}

function Spark({ label, d, stroke, fill }: { label: string; d: string; stroke: string; fill: string }) {
  return (
    <div className="mb-1.5">
      <p className="text-[0.65rem] font-semibold text-hq-muted">{label}</p>
      <svg viewBox="0 0 116 40" className="h-9 w-full" preserveAspectRatio="none" aria-hidden>
        <path d={`${d} L114 40 L2 40 Z`} fill={fill} />
        <path d={d} pathLength={1} fill="none" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="hq-draw" />
      </svg>
    </div>
  )
}
