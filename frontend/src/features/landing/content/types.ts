/** One shared shape for both language versions, so every component renders from the same structure. */

export type Locale = "en" | "bn"

export type NavLink = { label: string; href: string }

export type ChatLine =
  | { kind: "customer"; text: string }
  | { kind: "assistant"; text: string }
  | {
      kind: "options"
      items: { name: string; price: string; note: string }[]
    }
  | {
      kind: "summary"
      title: string
      rows: { label: string; value: string }[]
      totalLabel: string
      total: string
      confirmHint: string
    }

export type Feature = {
  id: string
  title: string
  body: string
  /** Layout hint for the bento grid. */
  size: "wide" | "tall" | "base"
}

export type LandingContent = {
  locale: Locale
  path: "/" | "/bn"
  meta: {
    title: string
    description: string
    ogTitle: string
    ogDescription: string
    siteName: string
    ogLocale: string
  }
  a11y: {
    skip: string
    mainNav: string
    footerNav: string
    openMenu: string
    closeMenu: string
    menuTitle: string
    menuDescription: string
    languageSwitchLabel: string
    illustrative: string
  }
  nav: NavLink[]
  header: { signIn: string; cta: string }
  lang: {
    en: { label: string; short: string; href: string }
    bn: { label: string; short: string; href: string }
  }
  hero: {
    eyebrow: string
    titleLead: string
    titleAccent: string
    sub: string
    primary: string
    secondary: string
    trust: string[]
    mock: {
      widgetTitle: string
      widgetStatus: string
      langToggle: string[]
      chat: ChatLine[]
      confirmButton: string
      inputPlaceholder: string
      dash: {
        title: string
        orders: string
        sales: string
        caption: string
      }
      badge: string
    }
  }
  how: {
    id: string
    eyebrow: string
    title: string
    sub: string
    steps: { n: string; title: string; body: string; code?: string }[]
  }
  features: {
    id: string
    eyebrow: string
    title: string
    sub: string
    items: Feature[]
    photoMock: { label: string; matches: string[] }
    trackMock: { ask: string; verify: string; masked: string }
  }
  data: {
    eyebrow: string
    title: string
    sub: string
    formats: { name: string; hint: string }[]
    mapping: {
      title: string
      rows: { from: string; to: string }[]
      suggested: string
      confirm: string
      test: string
      testOk: string
    }
    points: { title: string; body: string }[]
  }
  security: {
    id: string
    eyebrow: string
    title: string
    sub: string
    items: { title: string; body: string }[]
    operator: { title: string; body: string; chips: string[] }
  }
  next: {
    eyebrow: string
    title: string
    sub: string
    badge: string
    items: { title: string; body: string }[]
    note: string
  }
  faq: {
    id: string
    eyebrow: string
    title: string
    items: { q: string; a: string }[]
  }
  cta: { title: string; body: string; primary: string; facts: string[] }
  footer: { tagline: string; rights: string; product: string; account: string }
  jsonLd: { description: string }
}
