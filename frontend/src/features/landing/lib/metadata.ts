import type { Metadata } from "next"

import type { LandingContent } from "../content/types"

const DEFAULT_SITE_URL = "http://localhost:30001"

/** Public base URL; optional env with a safe default. */
export function getSiteUrl(): string {
  const raw = process.env.NEXT_PUBLIC_SITE_URL?.trim() || DEFAULT_SITE_URL
  return raw.replace(/\/+$/, "")
}

export function buildLandingMetadata(content: LandingContent): Metadata {
  const { meta } = content
  return {
    metadataBase: new URL(getSiteUrl()),
    title: { absolute: meta.title },
    description: meta.description,
    applicationName: meta.siteName,
    alternates: {
      canonical: content.path,
      languages: { en: "/", bn: "/bn", "x-default": "/" },
    },
    openGraph: {
      type: "website",
      siteName: meta.siteName,
      title: meta.ogTitle,
      description: meta.ogDescription,
      url: content.path,
      locale: meta.ogLocale,
      alternateLocale: content.locale === "en" ? ["bn_BD"] : ["en_US"],
    },
    twitter: { card: "summary", title: meta.ogTitle, description: meta.ogDescription },
    robots: { index: true, follow: true },
  }
}
