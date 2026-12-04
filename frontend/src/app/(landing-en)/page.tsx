import type { Metadata } from "next"

import { LandingPage } from "@/features/landing/components/landing-page"
import { en } from "@/features/landing/content/en"
import { buildLandingMetadata } from "@/features/landing/lib/metadata"

export const metadata: Metadata = buildLandingMetadata(en)

export default function EnglishHome() {
  return <LandingPage content={en} />
}
