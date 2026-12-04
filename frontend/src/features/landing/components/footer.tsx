import Link from "next/link"

import type { LandingContent } from "../content/types"
import { Logo } from "./logo"

const linkClass =
  "inline-flex min-h-11 items-center rounded-md text-hq-body outline-none hover:text-hq-ink hover:underline focus-visible:ring-2 focus-visible:ring-hq-accent"

export function Footer({ content }: { content: LandingContent }) {
  const year = new Date().getFullYear()
  const { footer } = content
  return (
    <footer className="border-t border-hq-line bg-hq-paper-2/60">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-12 lg:px-8">
        <div className="md:col-span-6">
          <Logo href={content.path} label="HaqPlus AI" />
          <p className="hq-body-copy mt-3 max-w-sm leading-relaxed text-hq-body">{footer.tagline}</p>
        </div>
        <nav aria-label={content.a11y.footerNav} className="grid grid-cols-2 gap-8 md:col-span-6">
          <div>
            <p className="text-sm font-bold tracking-wider text-hq-ink uppercase">{footer.product}</p>
            <ul className="mt-2">
              {content.nav.map((n) => (
                <li key={n.href}>
                  <a href={n.href} className={linkClass}>
                    {n.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-sm font-bold tracking-wider text-hq-ink uppercase">{footer.account}</p>
            <ul className="mt-2">
              <li>
                <Link href="/login" className={linkClass}>
                  {content.header.signIn}
                </Link>
              </li>
              <li>
                <Link href={content.lang.en.href} lang="en" hrefLang="en" className={linkClass}>
                  {content.lang.en.label}
                </Link>
              </li>
              <li>
                <Link href={content.lang.bn.href} lang="bn" hrefLang="bn" className={linkClass}>
                  {content.lang.bn.label}
                </Link>
              </li>
            </ul>
          </div>
        </nav>
      </div>
      <div className="border-t border-hq-line">
        <p className="mx-auto max-w-7xl px-4 py-5 text-sm text-hq-muted sm:px-6 lg:px-8">
          © {year} {footer.rights}
        </p>
      </div>
    </footer>
  )
}
