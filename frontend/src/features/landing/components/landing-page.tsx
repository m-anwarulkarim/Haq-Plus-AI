import type { LandingContent } from "../content/types"
import { ComingNext } from "./coming-next"
import { DataSection } from "./data-section"
import { Faq } from "./faq"
import { Features } from "./features"
import { FinalCta } from "./final-cta"
import { Footer } from "./footer"
import { Header } from "./header"
import { Hero } from "./hero"
import { HowItWorks } from "./how-it-works"
import { JsonLd } from "./json-ld"
import { Security } from "./security"

/** The whole landing page; both languages render through this one component. */
export function LandingPage({ content }: { content: LandingContent }) {
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[100] focus:rounded-xl focus:bg-hq-ink focus:px-5 focus:py-3 focus:text-hq-paper focus:ring-2 focus:ring-hq-accent focus:outline-none"
      >
        {content.a11y.skip}
      </a>
      <Header content={content} />
      <main id="main" tabIndex={-1} className="outline-none">
        <Hero content={content} />
        <HowItWorks content={content} />
        <Features content={content} />
        <DataSection content={content} />
        <Security content={content} />
        <ComingNext content={content} />
        <Faq content={content} />
        <FinalCta content={content} />
      </main>
      <Footer content={content} />
      <JsonLd content={content} />
    </>
  )
}
