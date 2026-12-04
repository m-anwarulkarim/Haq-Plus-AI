import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"
import { cn } from "cn"

import type { LandingContent } from "../content/types"
import { LangSwitch } from "./lang-switch"
import { Logo } from "./logo"
import { MobileNav } from "./mobile-nav"

export function Header({ content }: { content: LandingContent }) {
  return (
    <header className="sticky top-0 z-40 border-b border-hq-line/80 bg-hq-paper/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 px-3 sm:gap-4 sm:px-6 lg:px-8">
        <Logo href={content.path} label="HaqPlus AI" />
        <nav aria-label={content.a11y.mainNav} className="hidden items-center gap-1 lg:flex">
          {content.nav.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="inline-flex min-h-11 items-center rounded-lg px-3.5 text-[0.95rem] font-medium text-hq-body outline-none transition-colors hover:bg-hq-paper-2 hover:text-hq-ink focus-visible:ring-2 focus-visible:ring-hq-accent"
            >
              {item.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <LangSwitch content={content} />
          <Link
            href="/login"
            className="hidden min-h-11 items-center rounded-lg px-3.5 text-[0.95rem] font-medium text-hq-ink outline-none hover:bg-hq-paper-2 focus-visible:ring-2 focus-visible:ring-hq-accent lg:inline-flex"
          >
            {content.header.signIn}
          </Link>
          <Link
            href="/login"
            className={cn(
              buttonVariants(),
              "hidden h-11 rounded-xl bg-hq-ink px-5 text-[0.95rem] font-semibold text-hq-paper shadow-[0_1px_0_rgb(255_255_255/0.15)_inset] hover:-translate-y-px hover:bg-hq-ink-2 focus-visible:ring-hq-accent lg:inline-flex"
            )}
          >
            {content.header.cta}
          </Link>
          <MobileNav content={content} />
        </div>
      </div>
    </header>
  )
}
