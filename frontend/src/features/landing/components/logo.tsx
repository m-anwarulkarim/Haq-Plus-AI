import Link from "next/link"
import { cn } from "cn"

type LogoProps = { href: string; label: string; className?: string; tone?: "dark" | "light" }

/** Wordmark: a small ink mark with a speech-bubble plus, then the name set in the display face. */
export function Logo({ href, label, className, tone = "dark" }: LogoProps) {
  return (
    <Link
      href={href}
      aria-label={label}
      className={cn(
        "group inline-flex min-h-11 items-center gap-2.5 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-hq-accent focus-visible:ring-offset-2 focus-visible:ring-offset-hq-paper",
        className
      )}
    >
      <span
        aria-hidden
        className={cn(
          "grid size-8 place-items-center rounded-[10px] transition-transform group-hover:-rotate-6",
          tone === "dark" ? "bg-hq-ink text-hq-paper" : "bg-hq-paper text-hq-ink"
        )}
      >
        <svg viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-4 3.5V17H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z" />
          <path d="M12 8.5v4M10 10.5h4" stroke="#ff6b3d" />
        </svg>
      </span>
      <span
        className={cn(
          "font-hq-display text-[1.35rem] leading-none font-semibold tracking-tight",
          tone === "dark" ? "text-hq-ink" : "text-hq-paper"
        )}
      >
        HaqPlus
        <span className="ml-1 align-super text-[0.62rem] font-bold tracking-widest text-hq-accent-ink uppercase">
          <span className={tone === "dark" ? "" : "text-hq-accent"}>AI</span>
        </span>
      </span>
    </Link>
  )
}
