import { LandingRoot } from "@/features/landing/components/landing-root"

import "../globals.css"

export default function EnglishLandingLayout({ children }: { children: React.ReactNode }) {
  return <LandingRoot locale="en">{children}</LandingRoot>
}
