import "server-only"

import { readFile } from "node:fs/promises"
import path from "node:path"

/**
 * The guide ships inside frontend/ (a copy of docs/INTEGRATION_GUIDE.md) so the Docker
 * build, which only contains this folder, can serve it. Read at request time on the server.
 */
const GUIDE_PATH = path.join(process.cwd(), "content", "integration-guide.md")

export async function loadGuide(): Promise<string> {
  return readFile(GUIDE_PATH, "utf8")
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
