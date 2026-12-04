import type { MetadataRoute } from "next"

import { getSiteUrl } from "@/features/landing/lib/metadata"

export default function robots(): MetadataRoute.Robots {
  const base = getSiteUrl()
  return {
    rules: [{ userAgent: "*", allow: ["/", "/bn"], disallow: ["/dashboard", "/admin", "/settings", "/orders", "/products", "/categories", "/analytics", "/login", "/session-expired"] }],
    sitemap: `${base}/sitemap.xml`,
  }
}
