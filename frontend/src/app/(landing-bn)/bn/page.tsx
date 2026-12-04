import type { Metadata } from "next"

import { LandingPage } from "@/features/landing/components/landing-page"
import { bn } from "@/features/landing/content/bn"
import { buildLandingMetadata } from "@/features/landing/lib/metadata"

export const metadata: Metadata = buildLandingMetadata(bn)

export default function BanglaHome() {
  return <LandingPage content={bn} />
}
