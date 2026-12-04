import { cn } from "cn"

import { fraunces, instrument } from "../lib/fonts-latin"
import type { Locale } from "../content/types"

type Props = { locale: Locale; fontClassName?: string; children: React.ReactNode }

/** Root <html>/<body> for a landing route. `lang` is set per route; Bangla adds its font class. */
export function LandingRoot({ locale, fontClassName, children }: Props) {
  return (
    <html
      lang={locale}
      className={cn(fraunces.variable, instrument.variable, fontClassName, "antialiased")}
    >
      <body className={cn("hq", locale === "bn" && "hq-bn")}>{children}</body>
    </html>
  )
}
