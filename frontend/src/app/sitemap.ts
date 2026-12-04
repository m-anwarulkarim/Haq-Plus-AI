import type { MetadataRoute } from "next"

import { getSiteUrl } from "@/features/landing/lib/metadata"

export default function sitemap(): MetadataRoute.Sitemap {
  const base = getSiteUrl()
  const languages = { en: `${base}/`, bn: `${base}/bn` }
  return [
    { url: `${base}/`, alternates: { languages } },
    { url: `${base}/bn`, alternates: { languages } },
  ]
}
