import "server-only"

import { readFile } from "node:fs/promises"
import path from "node:path"

export type GuidePageMeta = {
  slug: string
  step: string
  title: string
  summary: string
  file: string
  adminOnly?: boolean
}

export const GUIDE_PAGES: ReadonlyArray<GuidePageMeta> = [
  {
    slug: "quickstart",
    step: "01",
    title: "Overview & Quickstart",
    summary: "API keys, modular feature tiers, and architecture overview.",
    file: "01-quickstart.md",
  },
  {
    slug: "catalog-sync",
    step: "02",
    title: "Catalog & Category Sync",
    summary: "JSON, CSV & XML product feeds, field mapping, variants, and pagination.",
    file: "02-catalog-sync.md",
  },
  {
    slug: "orders-and-chat",
    step: "03",
    title: "AI Chat, Orders & Privacy",
    summary: "Widget embed, order push & retries, live verification, and PII protection.",
    file: "03-orders-and-chat.md",
  },
  {
    slug: "webhooks",
    step: "04",
    title: "Real-Time Webhooks",
    summary: "Signed HMAC-SHA256 product, inventory, and order events.",
    file: "04-webhooks.md",
  },
  {
    slug: "live-voice-call",
    step: "05",
    title: "Live Voice Call & Callback",
    summary: "Browser-to-admin LiveKit calling, real presence, and 1-click callbacks.",
    file: "05-live-voice-call.md",
  },
  {
    slug: "web-push-wakeup",
    step: "06",
    title: "Web Push Call Wakeup",
    summary: "Zero-Firebase VAPID Web Push & Service Worker setup for sleeping phones.",
    file: "06-web-push-wakeup.md",
  },
  {
    slug: "merchant-ai-suite",
    step: "07",
    title: "Merchant Admin AI Suite",
    summary: "1-Photo Product Listing + Background Cleanup, Order Parser, Landing Copy, COD Risk & Copilot APIs.",
    file: "08-merchant-ai-suite.md",
  },
  {
    slug: "vps-migration",
    step: "08",
    title: "VPS Setup & Migration",
    summary: "Platform admin guide to deploy or move LiveKit, VAPID, and Docker to any VPS.",
    file: "07-vps-migration.md",
    adminOnly: true,
  },
]

const DOCS_DIR = path.join(process.cwd(), "content", "docs")

export function getVisibleGuidePages(isAdmin = false): GuidePageMeta[] {
  return GUIDE_PAGES.filter((p) => isAdmin || !p.adminOnly)
}

export async function loadGuidePage(
  slug: string | undefined,
  isAdmin = false,
): Promise<{ page: GuidePageMeta; pages: GuidePageMeta[]; source: string }> {
  const pages = getVisibleGuidePages(isAdmin)
  const page = pages.find((p) => p.slug === slug) ?? pages[0]
  const source = await readFile(path.join(DOCS_DIR, page.file), "utf8")
  return { page, pages, source }
}

export type TocEntry = { id: string; title: string; level: 2 | 3 }

/** Lowercase, drop punctuation, spaces to hyphens: stable anchors for headings. */
export function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/`/g, "")
    .replace(/[^\p{L}\p{N}\s-]/gu, "")
    .trim()
    .replace(/\s+/g, "-")
}

/** Level-2/3 headings outside fenced code blocks. */
export function tableOfContents(markdown: string): TocEntry[] {
  const entries: TocEntry[] = []
  const used = new Map<string, number>()
  let fenced = false
  for (const line of markdown.split(/\r?\n/)) {
    if (line.startsWith("```")) fenced = !fenced
    if (fenced) continue
    const match = /^(##|###)\s+(.+)$/.exec(line)
    if (!match) continue
    const title = match[2].replace(/`/g, "").trim()
    const base = slugify(match[2])
    const count = used.get(base) ?? 0
    used.set(base, count + 1)
    entries.push({ id: count === 0 ? base : `${base}-${count}`, title, level: match[1] === "##" ? 2 : 3 })
  }
  return entries
}
